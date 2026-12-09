# ROYAL AI Android companion

The Android app embeds the Python strategy package with Chaquopy. It does not
require Termux, a separately running localhost bridge, or a second process.

## Requirements

- Android 11 (API 30) or newer.
- ARM64 device (the current APK filters to `arm64-v8a`).
- User-granted Accessibility permission for screenshot capture and gestures.
- Clash Royale installed.

## Build

The Android companion build workflow exports three upstream YOLO checkpoints
(troops, towers, and hand cards) into float32 TFLite assets, validates their tensor layouts and class manifests,
then runs `gradle assembleDebug`. The output is a debug APK artifact.

The build-time export is not model training and is not proof of real-game
accuracy. The app now requires at least 50 detector labels and 100 hand labels,
plus compatible float32 tensors. This is only a packaging/readiness gate.
The exact upstream class manifests and model provenance must still be checked
against the current game and evaluated on held-out screenshots.

## Runtime behavior

- Accessibility is disarmed by default and has a visible STOP ALL control.
- The service only processes frames while Clash Royale is foregrounded.
- A card tap is followed by a fresh screenshot; the arena tap is sent only
  after the selected card is visually confirmed.
- A confirmed Android gesture callback is not treated as proof that the game
  accepted the placement. Subsequent frames are used to detect a hand-slot
  transition; the dashboard reports dispatch and hand-transition evidence separately.
- Vision errors and model readiness failures are surfaced in the app status.

Accessibility permission is sensitive and must be granted manually by the
device owner. The app does not modify the game client, bypass anti-cheat, or
guarantee that a dispatched action is accepted.


## Independent runtime components

The Android runtime's module boundaries and acceptance contracts are documented in
[ROYAL AI subsystem architecture](../docs/ROYAL_AI_MODULE_ARCHITECTURE.md).
The touch command now passes through the standalone
`PlacementCommandValidator` before screen coordinates or Accessibility
gestures are created. Android accepting a gesture is still not proof that the
game consumed the card; the service's post-action screenshot verification is
a separate stage.
