# ROYAL AI

Clash Royale strategy research project: tactical sandbox, matchup knowledge,
opponent memory, screenshot analysis, and a guarded Android companion.

## Card reference catalog

`assets/card_catalog.json` contains a current reference snapshot of 127
entries: 123 cards playable from the four-card hand and four Tower Troops.
Every playable card has a card-art URL. The catalog records card identity,
type, rarity, elixir cost, arena, evolution/hero/champion flags, and whether
the entry can appear in the hand. Tower Troops are separated from hand cards.

The catalog is reference data, not a trained vision model. The JSON includes
source and attribution notes. Card artwork remains the property of its
respective owners; this project is unofficial and is not affiliated with
Supercell.

## Android companion: embedded Python

The Android app now bundles the pure-Python strategy package using Chaquopy.
The strategy layer no longer requires a separate Python process, Termux
session, or localhost HTTP bridge. The app includes explicit Start/STOP
controls and only considers gestures while Clash Royale is the active app.

The Android Accessibility source uses the Android screenshot and gesture APIs.
The companion APK build is checked by the **Android companion build** GitHub
Actions workflow.

## External research intake

The reviewed audio, vision, cycle-tracking, dataset, and Android capture sources,
including licensing and compatibility decisions, are recorded in
[`docs/EXTERNAL_RESEARCH.md`](docs/EXTERNAL_RESEARCH.md). Audio playback
currently supplies only a secondary timing cue; it does not yet identify a
card by name. See that document for the precise integration boundary.

## Important vision/model status

The app does **not** yet contain trained detector weights or a trained
hand-card classifier. The on-device decoder and preprocessing pipeline are
implemented, but the adapter intentionally returns no action until both
validated TFLite models and matching class manifests are packaged.
This is fail-closed behavior: it will not guess a card or drag a random slot.

The Python engine can consume a structured state containing the four hand
slots, measured elixir, timer, and detected arena units. The hand crops use
the four calibrated card centers instead of splitting the screen into equal
quarters. The elixir value is measured from the pink meter pixels rather than
relying on OCR for a tiny numeral. The Android detector must
produce that state from the screenshot before the strategy can make a live
decision. The app now contains a float32 TFLite YOLO decoder (YOLOv8/11 and
YOLOv5-style output layouts), four-slot hand classifier preprocessing, NMS,
letterbox coordinate restoration, and on-device OCR for the match timer and
elixir HUD. It refuses to act when either OCR value or model confidence is
missing.

## Model training

Training code is in `training/train_detector.py`. It accepts a properly
licensed YOLO-format dataset and exports a TFLite model. The pipeline is
documented in `models/README.md`.

Public dataset coverage is incomplete or license-limited:
- The Hugging Face dataset `SudhishNeel/clash-royale-detection` advertises
  208 arena classes, but its license field is `other`; terms must be clarified
  before using it for a distributed model.
- The Roboflow CC BY 4.0 dataset advertises 107 classes and warns that its
  annotations are imperfect and its coverage is incomplete. It cannot alone
  satisfy a complete all-card detector.

Arena troop detection and hand-card recognition are distinct tasks. Both must
be validated on held-out footage from multiple devices before live automation
can be enabled.

## Strategy and memory

- Card reference snapshot and matchup rules for major threats.
- Conservative fallback profiles for catalogued troop/building cards; unknown
  spell effects are deliberately not auto-cast.
- Opponent card-cycle and approximate elixir tracking from newly observed
  deployments, with uncertainty retained when the hidden hand is unknown.
- Opponent probable-hand/counter information is used only after eight distinct
  opponent cards have been observed.
- Conservative tactical scoring, defensive counter selection, and balanced
  lane placement.
- Correct four-card hand cycling and normal/double-elixir timing in the local
  sandbox.
- Deterministic policy tournament against five deck archetypes, with invalid
  action tracking and automated Python regression tests.

Card balance and abilities change over time. The card profile table is a
simplified research abstraction, not a live authoritative game-stat feed.

## Repeatable battlefield detector training

A manual GitHub Actions workflow, **Train battlefield detector candidate**, now
downloads the public Roboflow Clash Royale dataset by bobwatson (CC BY 4.0,
145 classes, approximately 1.8k images), trains a YOLO11n candidate, evaluates
it, and exports a TFLite candidate plus its class manifest and validation
metrics as a workflow artifact.

Before running it, add a Roboflow API key as the repository Actions secret
`ROBOFLOW_API_KEY`. Then open Actions → Train battlefield detector candidate
→ Run workflow. The default run uses 25 epochs, 416px images, and CPU training.
The workflow is manual so it does not consume Actions minutes on every push.

This produces a **candidate detector only**. It is not automatically copied
into the Android app: dataset labels and runtime class mapping must first be
checked against ROYAL AI's expected unit names, and the model must pass
held-out match footage evaluation. The dataset publisher reports 145 classes
and CC BY 4.0; its published metrics are not a guarantee of accuracy on this
app's screenshots. Attribution and license details are retained in the
training workflow and source dataset page.

## Four-card hand recognition training

A second workflow, **Train hand-card classifier candidate**, uses the public
EVGENY Roboflow classification dataset v12 (22,656 processed images, 109 classes, CC BY 4.0).
It normalizes folder labels to the app's canonical card keys, checks that train
and validation classes match, trains YOLO11n-cls, exports float32 TFLite, and
stores validation metrics and a class manifest as an artifact. The workflow
starts when its training code changes or can be run manually from Actions.
The dataset covers 109 classes, not all 123 playable catalog entries, so
unrepresented cards remain unrecognized rather than guessed. Its source
images are a useful training base but are not a substitute for held-out
screenshots from the actual in-game hand on the target phone. The model stays
an artifact candidate until that device validation is completed.

## Build the APK with both trained models

After both training workflows have completed successfully and uploaded their
artifacts, **Build Android APK with trained models** starts automatically. It
locates the latest successful detector and hand-classifier runs, downloads
both artifacts, checks model file sizes and class manifests, and enforces
minimum validation gates (detector mAP50 0.25; hand-classifier top-1 accuracy
0.60) before copying the four model files into Android assets and building the
APK. The output artifact is named `royal-ai-trained-models-debug-apk`. The
workflow can also be started manually from Actions. If either model is missing
or fails its validation gate, it stops instead of packaging an incomplete or
low-confidence app.

## Tests

```bash
python -m pip install opencv-python
python -m unittest discover -s tests -v
python -m royal_ai
```

## Current verification

- Python regression tests run in GitHub Actions (55 tests, including the
  perception tests below).
- Android APK compilation runs in GitHub Actions.
- The APK has not yet been installed or tested on a physical Redmi Note 11.
- Screenshot geometry is now shared between the Python observer and the Kotlin
  classifier: hand slots are cropped at the calibrated card centers
  (0.311 / 0.498 / 0.687 / 0.875) instead of equal quarters of the hand bar,
  and the elixir crop covers the whole meter (0.285–0.955 screen width).
- Every troop and building in the card catalogue now maps to a canonical arena
  unit key, so detected `hog` / `mortar` / `skeleton_dragons` etc. reach the
  strategy and the opponent cycle instead of being silently dropped.
- `tests/test_vision_pipeline.py` checks the hand-slot crops, the elixir meter
  measurement and the unit-label mapping on generated frames. These are
  geometry and plumbing checks, not accuracy measurements on real gameplay.
- No trained all-card model is packaged, so the app is not yet a working
  autonomous live-match player. The classifier and detector must still be
  trained on the matching datasets, copied into Android assets, and evaluated
  on Redmi Note 11 screenshots before any live gesture is enabled.
