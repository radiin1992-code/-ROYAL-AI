# Training pipeline

Two models are needed by the Android companion. Neither is committed: the app
stays fail-closed until both are trained, checked on the phone, and copied into
`android/app/src/main/assets/`.

```bash
python -m pip install -r training/requirements.txt
```

## 1. Battlefield detector

`fetch_public_dataset.py` builds a YOLO dataset from the public Hugging Face
dataset `SudhishNeel/clash-royale-detection` (no login, no API key). It keeps
the arena frames with their pixel boxes, maps every dataset class through
`royal_ai.opponent.canonical_card_for_unit`, writes YOLO labels, and reports the
classes it could not map instead of relabelling them.

```bash
python training/fetch_public_dataset.py --out datasets/public --limit 1500 --accept-license
python training/train_detector.py --data datasets/public/data.yaml --output models/royal_ai_detector
```

`train_detector.py` normalises `data.yaml` with canonical card keys, aborts on
an unmapped class or a key collision, trains YOLO11n on a CPU-friendly fraction
of the data, exports float32 TFLite, and refuses to write a candidate below
`--min-map50` (default 0.25). Output: `royal_ai_detector.tflite`,
`royal_ai_detector_classes.json`, `validation.json`, plus a copy in the Android
assets when that directory exists.

The dataset licence field is `other` (fan-made research data), so the download
requires `--accept-license` and any redistributed model must re-check those
terms.

## 2. Hand-card classifier

`train_hand_classifier.py` trains from a classification dataset of hand-slot
crops in class folders, normalises the folder names to canonical card keys and
exports `royal_ai_hand_classifier.tflite` with its class manifest:

```bash
python training/train_hand_classifier.py --data datasets/hand_cards \
  --output models/hand_classifier_candidate --epochs 4 --imgsz 160 \
  --batch 32 --device cpu --max-train-per-class 160 --max-eval-per-class 40
```

## 3. Device footage

`prepare_screen_recording.py` turns a portrait match recording into arena
frames and the four calibrated hand-slot crops used by `OnDeviceVision`, and
writes `video_manifest.json` plus `hand_labels.csv` with an empty `card_key`
column. Card names are never guessed; a human fills the labels in.

```bash
python training/prepare_screen_recording.py --video match.mp4 --out datasets/match_01 --battle-start 60
```

## CI

- **Train battlefield detector candidate** (`train-battlefield-detector.yml`) -
  manual; trains and uploads a gated detector candidate.
- **Train hand-card classifier candidate** (`train-hand-classifier.yml`) - runs
  on training changes and manually; needs the `ROBOFLOW_API_KEY` secret and
  downloads the CC BY 4.0 card dataset before training.
- **Build Android APK with trained models** (`build-trained-android.yml`) -
  packages the app from the validated candidates. Without passing candidates it
  stops instead of shipping an app that cannot see the arena.
