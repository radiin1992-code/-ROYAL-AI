# Real-match dataset required for the new vision pipeline

The existing CRBot checkpoints are converted upstream weights, not models trained
or validated by this repository on current Clash Royale matches. Do not infer
accuracy from a green CI run or a successful TFLite smoke test.

## Data needed before training

Collect gameplay screenshots/frames from actual matches on the target device.
Keep the full landscape frame, including:
- all four visible hand slots,
- the complete elixir bar,
- the match timer,
- both sides of the arena and river,
- visible troops and towers.

Use multiple different matches and game phases. Do not put adjacent frames from
one match in both training and evaluation splits. Keep original resolution and
do not resize or crop source frames before annotation.

## Labels

Each annotated frame needs:
- card identity and bounding box for each visible hand slot,
- elixir value,
- timer value,
- troop class, bounding box, and team ownership when visually confirmed,
- tower class and bounding box; leave ownership unknown when ambiguous,
- a match identifier and frame timestamp.

Unknown/occluded objects must remain unlabelled rather than guessed. The
evaluation split must contain whole matches that were never used for training.

## Release requirements

The model manifest must report held-out metrics for hand recognition, troop
and tower detection, elixir reading, and timer reading. Runtime live actions
remain disabled until the thresholds in ../android/MODEL_READINESS.md are met.

A single screenshot is enough to begin checking screen geometry and identify
the real UI regions, but it is not enough to train or certify the full vision
system. No screenshot is uploaded by this repository automatically.
