# ROYAL AI main-branch audit

Audit baseline: `main` at `89f6b081098c3b55a02d886652501123339358f4`
(2026-12-07). This report records source-level findings, not physical-device
validation.

## Confirmed architecture

- Android app: Kotlin AccessibilityService, Android screenshot API, TFLite,
  ML Kit OCR, and Chaquopy.
- Python strategy: `royal_ai/`, mirrored under
  `android/app/src/main/python/royal_ai/`.
- Shared card reference data: `assets/card_catalog.json`.
- Android model assets are generated during the Android workflow; they are
  not committed in the source tree.
- The recursive main-branch tree contained only `android.yml` and
  `python.yml` under `.github/workflows/`. README references to separate
  model-training workflows were not present in that tree.

## Root causes and risks verified in source

1. **Opaque vision failures.** `OnDeviceVision.analyze` returned `null` for
   every exception and for missing hand/HUD observations. The UI could only
   say that models were missing, not why a frame was rejected.
2. **Weak model readiness gate.** Runtime readiness checked that manifests were
   non-empty and that TFLite tensors had compatible ranks/types/class counts.
   It did not enforce the documented minimum class coverage, duplicate-label
   rejection, or prove that labels map to the live game's cards.
3. **External model provenance.** `tools/export_vision_models.py` downloads
   pinned `.pt` files from the CRBot GitHub revision and exports TFLite at
   build time. This is conversion of upstream checkpoints, not model training.
   Export shape checks do not establish precision/recall or current-game
   recognition accuracy.
4. **Selection verification bypassed.** The service contained a
   `verifyCardSelection` screenshot-based verifier, but the live placement
   path used a direct second tap instead. Thus it could send a placement tap
   without confirming that the game had selected the intended card.
5. **Stale Android instructions.** `android/README.md` described a separately
   running localhost Python bridge and Termux, which contradicts the actual
   embedded Chaquopy runtime.
6. **Model filename documentation drift.** The Android runtime and export
   script use `royal_ai_hand_detector.tflite`; the readiness document
   previously listed `royal_ai_hand_classifier.tflite`.

## Changes made on main

- `OnDeviceVision.kt`: report exact model-validation and frame-analysis
  failures; retry failed readiness checks rather than permanently caching
  `false`; enforce at least 50 detector labels and 100 hand labels and reject
  duplicate manifest labels. A passing tensor check is explicitly not treated
  as accuracy validation.
- `RoyalAccessibilityService.kt`: use the existing fresh-screenshot
  selection verifier before sending the arena tap; one clearly negative
  selection result may be retried, while an unknown result aborts.
- `MainActivity.kt`: show the current vision diagnostic string.
- `android/README.md`: document the embedded Python runtime and the actual
  model-export/build boundary.

## Still unverified / blockers

- The upstream detector and hand checkpoint label lists have not been
  semantically reconciled with the current card catalog in this audit.
- No held-out Redmi Note 11 gameplay frames were available, so detector
  precision, hand top-1 accuracy, side classification, elixir reading, timer
  OCR, and placement geometry remain unverified.
- A successful Android build does not prove model quality or that the game
  accepts a placement.
- The current service does not yet expose a complete per-action status record
  (recommended, dispatched, observed, confirmed/unconfirmed) in the dashboard.
- The model training workflows described in the root README are absent from
  the audited main-branch workflow tree and need reconciliation.
