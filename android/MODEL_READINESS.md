# Android model readiness

The companion APK is intentionally fail-closed.

The ARM button is enabled only when all four assets exist in
`app/src/main/assets/`:

- `royal_ai_detector.tflite`
- `royal_ai_detector_classes.json` (at least 50 canonical battlefield classes)
- `royal_ai_hand_detector.tflite`
- `royal_ai_hand_classes.json` (at least 100 playable card classes)

Runtime readiness now also requires at least 50 detector labels and 100 hand
labels and rejects duplicate labels. This still does not validate semantic
class mapping or model quality. A release candidate still requires:
1. matching preprocessing and tensor layouts,
2. held-out precision/recall and confusion-matrix evaluation,
3. replay-frame tests at the target phone resolution,
4. a physical Redmi Note 11 performance and touch-coordinate test.

Do not enable live automation merely because the files exist. The public
Clash Royale datasets reviewed so far do not establish complete, clearly
licensed coverage of both the full battlefield class set and the current full
card collection. The 154-category public dataset documents only a 2.6 Hog
Cycle card dataset, so it cannot validate an all-card hand classifier.
