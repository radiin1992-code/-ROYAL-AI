## Architecture and module boundaries

See [ROYAL AI independent subsystem architecture](docs/ROYAL_AI_MODULE_ARCHITECTURE.md) for the separate contracts for hand cards, elixir, timer, arena/map, troops, towers, audio/card sounds, strategy, placement, touch input, post-action verification, and diagnostics.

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

The Android app is intentionally fail-closed. Live automation is armed only
when three pinned TFLite models (troops, towers, and hand cards), exact class
manifests, a source-license copy, and a SHA-256 provenance manifest are present
and pass runtime tensor checks.

The build converts upstream CRBot checkpoints; it does not train models.
Hand labels are canonicalized against the current Python card keys during
export. Unknown or colliding hand labels stop the export. TFLite smoke inference
checks graph execution and tensor compatibility, not real-game accuracy.

The troop and tower checkpoints are separate. Tower detections report object
type, visible side only when explicitly encoded in the class label, position,
and confidence. Tower HP remains null until a calibrated reader exists.
Neither a model file nor a successful APK build proves that the model recognizes
current Clash Royale footage correctly.

The on-device pipeline includes float32 YOLO decoding, NMS, letterbox
coordinate restoration, four-slot hand detection, timer OCR, and visual elixir
meter estimation. Unknown card labels remain unknown. The service verifies
card selection with a fresh screenshot before sending the arena tap and
reports subsequent hand-slot change separately from gesture dispatch.

See android/MODEL_READINESS.md and models/README.md for the model contract,
provenance, and the remaining physical-device acceptance tests.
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

## Model asset provenance and validation

The Android build invokes tools/export_vision_models.py. It downloads pinned
troops.pt, towers.pt, and cards.pt checkpoints from the reviewed CRBot revision,
exports float32 TFLite, canonicalizes hand labels, checks tensor dimensions and
types, runs a finite-input interpreter smoke test, and writes model/label
checksums plus provenance metadata.

This is checkpoint conversion, not training. The repository does not contain
the training/ scripts described by older documentation. The upstream CRBot
README identifies its current combined arena detector as a separate ignored
training artifact; the checked-in troop and tower checkpoints are therefore
packaged as distinct detectors rather than described as a validated combined
model.

The generated models are produced in the build workspace and are not committed
as binary source assets. The runtime verifies the exact manifest hashes before
arming. This establishes asset integrity and TFLite compatibility only; held-out
precision/recall, hand top-1 accuracy, current-game class coverage, and
physical-device behavior remain unverified.

## Tests

```bash
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
python -m royal_ai
```

## Current verification

- Python regression tests run in GitHub Actions with pinned dependencies.
- Android CI converts and validates the three model checkpoints, then builds
  the debug APK and uploads it only if the artifact exists.
- Generated-frame tests verify geometry and contract behavior; they do not
  measure recognition accuracy on real matches.
- No physical Redmi Note 11 validation has been completed.
- The APK must not be described as a production-ready autonomous player until
  held-out vision metrics and real-device action verification pass.
