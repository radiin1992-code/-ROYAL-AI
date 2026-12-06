# Training pipeline

Two models are needed for the Android companion. Neither is committed: the app
stays fail-closed until both are trained, validated on the target phone, and
copied into `android/app/src/main/assets/`.

```bash
python -m pip install -r training/requirements.txt
```

## 1. Battlefield detector

`fetch_public_dataset.py` builds a YOLO dataset from the public Hugging Face
dataset `SudhishNeel/clash-royale-detection` (no login, no API key). It keeps
the real-arena synthetic frames with their pixel boxes, maps every dataset
class through `royal_ai.opponent.canonical_card_for_unit`, writes YOLO labels,
and reports the classes it could not map instead of relabelling them.

```bash
python training/fetch_public_dataset.py --out datasets/public --limit 1500 --accept-license
python training/train_detector.py --data datasets/public/data.yaml --output models/royal_ai_detector
```

`train_detector.py` rewrites `data.yaml` with canonical card keys, aborts on any
unmapped class or key collision, trains YOLO11n, exports float32 TFLite, and
refuses to write a model below `--min-map50` (default 0.25). Output:
`royal_ai_detector.tflite`, `royal_ai_detector_classes.json`, `validation.json`.

The dataset licence field is `other` (fan-made research data): the download
needs `--accept-license`, and any redistributed model must re-check those terms.

## 2. Hand-card classifier

`train_hand_classifier.py` needs a classification dataset of hand-slot crops in
`train/` + `valid/` (or `val/`) class folders. It normalises the folder names to
canonical card keys, requires at least 100 classes, trains YOLO11n-cls and
exports `royal_ai_hand_classifier.tflite` with a class manifest.

## 3. Device validation

`prepare_screen_recording.py` turns a portrait match recording into arena
frames and the four calibrated hand-slot crops, with an empty `card_key` column
in `hand_labels.csv` for a human to fill in. Card names are never guessed.

```bash
python training/prepare_screen_recording.py --video match.mp4 --out datasets/match_01 --battle-start 60
```

## CI

- **Train battlefield detector candidate** - manual; converts 1500 public
  images, trains 25 epochs at 512px, uploads the gated candidate.
- **Train hand-card classifier candidate** - manual; needs the `ROBOFLOW_API_KEY`
  secret plus workspace/project/version inputs, because the classification
  dataset is not hosted publicly.
- **Build Android APK with trained models** - runs after either training
  workflow succeeds, enforces mAP50 >= 0.25 and top-1 >= 0.60, copies the four
  asset files, and builds the APK. Without passing candidates it stops instead
  of packaging an incomplete app.
