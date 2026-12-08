# Android model readiness

The companion APK is intentionally fail-closed. Live AI is armed only when
three pinned TFLite models, their exact label files, and a provenance manifest
are present and pass runtime checks.

Required files in `app/src/main/assets/`:

- `royal_ai_detector.tflite` — troop detector; at least 50 labels.
- `royal_ai_detector_classes.json` — detector labels in model output order.
- `royal_ai_tower_detector.tflite` — tower-object detector.
- `royal_ai_tower_classes.json` — tower labels in model output order.
- `royal_ai_hand_detector.tflite` — four-card hand detector; at least 100
  canonical playable-card labels.
- `royal_ai_hand_classes.json` — canonical card keys in model output order.
- `royal_ai_model_manifest.json` — source revision, license, checkpoint and
  output SHA-256 values, class counts, tensor shapes/types, and smoke-test state.
- `THIRD_PARTY_CRBOT_LICENSE.txt` — pinned upstream MIT license text.

The build-time exporter checks class-label uniqueness, canonicalizes every
hand-model label against the repository card keys, verifies tensor layout and
shape, runs one TFLite smoke inference, and writes provenance hashes. Android
recomputes the asset hashes and validates the three interpreters before
enabling ARM.

These checks establish asset integrity and runtime compatibility only. They
do not establish precision/recall, correct class semantics on current game
footage, or successful card recognition on a phone.

A release candidate still requires:
1. held-out precision/recall and confusion-matrix evaluation,
2. held-out four-card hand top-1 accuracy and per-card coverage,
3. replay-frame tests at the target phone resolution,
4. physical Redmi Note 11 performance and touch-coordinate testing,
5. explicit confirmation that unknown tower side and tower HP remain unknown.

The pinned CRBot checkpoints are upstream model conversions, not models trained
by this repository. Their public code repository is MIT-licensed, but this
does not certify their game-asset training data or recognition quality. The
project remains unofficial and is not affiliated with Supercell.


## Release gate (added in the from-scratch rewrite)

The Android runtime now requires an explicit held-out gameplay evaluation in
`royal_ai_model_manifest.json`. A successful TFLite conversion, checksum,
tensor-shape check, or zero-input smoke inference is not sufficient to enable
live actions.

The evaluation must be match-separated and report at least:
- 5 held-out matches and 200 held-out frames,
- hand top-1 accuracy >= 98%,
- troop precision and recall >= 90%,
- tower precision and recall >= 95%,
- elixir mean absolute error <= 0.5,
- timer exact accuracy >= 98%.

The exporter resets this report to `not_evaluated` whenever it exports the
upstream checkpoints. Therefore the current upstream checkpoints remain
ineligible for live play until they are evaluated against real gameplay data.
This is intentional: it prevents a green APK build from being mistaken for a
working autonomous player.
