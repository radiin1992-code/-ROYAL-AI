# ROYAL AI Android companion

This is a source companion, not a pre-installed or pre-authorized bot.

## Requirements
- Android 11 (API 30) or newer.
- The ROYAL AI Python bridge running on the same phone at 127.0.0.1:8765.
- Real card and unit templates installed in the Python project's assets folders.

## Build
The GitHub Actions Android workflow builds a debug APK artifact. Install it manually, open it, enable the accessibility service in Android Settings, then start the bridge and explicitly arm the companion.

## Safety and limitations
- The service is disarmed by default and has a visible STOP control.
- It sends gestures only when the active package is com.supercell.clashroyale.
- Accessibility permission is sensitive and is granted manually by the device owner.
- Screenshot recognition quality depends on actual templates and screen calibration.
- The app does not evade anti-cheat, modify the game, or guarantee a successful deployment.
- The bridge is loopback-only; do not expose it on a LAN or public interface.
