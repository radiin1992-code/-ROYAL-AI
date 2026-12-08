# Model artifacts and provenance

No trained weights are committed to this repository. The Android workflow
downloads three pinned checkpoints from the public CRBot repository and
converts them to float32 TFLite:

1. troops.pt → royal_ai_detector.tflite (battlefield troop detections).
2. towers.pt → royal_ai_tower_detector.tflite (tower-object detections).
3. cards.pt → royal_ai_hand_detector.tflite (four-card hand detections).

The upstream repository revision and MIT license are pinned in
tools/export_vision_models.py. The exporter writes model and label SHA-256
hashes, source revision, class counts, tensor shapes/types, preprocessing
assumptions, and smoke-inference status to
royal_ai_model_manifest.json. It also canonicalizes hand labels against
royal_ai.cards.CARDS; unknown or colliding labels stop the export instead
of becoming playable card identities.

This process is checkpoint conversion, not training. The upstream CRBot README
describes its current combined arena model as a separate ignored training
artifact, not as the checked-in troops.pt checkpoint. Therefore the
separately exported troop and tower checkpoints are treated as distinct
detectors and are not represented as one fully validated all-object model.

The repository does not currently contain the training/ scripts previously
referenced by older documentation. No manual annotation or training workflow
is required to build the app. However, the available public checkpoints have
not been validated against a held-out set of current Clash Royale matches.
The model manifest proves asset integrity and TFLite compatibility only; it
does not prove detector precision/recall, card top-1 accuracy, or successful
gameplay automation.

## Reproduce the Android model export

Run:
  python -m pip install -r requirements-export.txt
  python tools/export_vision_models.py

The exporter:
- downloads only the pinned upstream revision,
- verifies the reviewed MIT license text,
- validates class counts and unique labels,
- rejects hand labels that do not map to canonical playable card keys,
- exports float32 TFLite without embedded NMS,
- verifies NCHW/NHWC input and YOLO output dimensions,
- invokes each TFLite interpreter with a finite smoke input,
- writes provenance and checksums for Android runtime verification.

Unknown tower side and tower HP remain unknown. The app must not derive HP from
a bounding box or assume a tower label is correct merely because a model file
exists.

## Model quality acceptance

Before calling this a production-ready live player, evaluate on held-out
screenshots and recordings from multiple devices, including the target Redmi
Note 11. Report per-class precision/recall, confusion matrices, missed-object
rates, hand top-1 accuracy, elixir error, timer OCR error, and end-to-end
latency. Keep match/player splits separate so adjacent frames from one match
cannot leak across training and evaluation sets.

The upstream project license applies to the upstream software; it does not
independently establish ownership or licensing of Clash Royale artwork or
training imagery. This is an unofficial project and is not affiliated with
Supercell.


## Live-action release gate

The Android runtime additionally requires a held-out evaluation object in the
model manifest. It is not enough to export the CRBot weights successfully.
The required metrics and minimum sample counts are documented in
`android/MODEL_READINESS.md`. The exporter deliberately resets evaluation to
`not_evaluated` on every checkpoint export so metrics from old weights cannot
be reused accidentally.
