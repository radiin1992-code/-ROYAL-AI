# ROYAL AI external research and asset intake

This file records public projects reviewed for the live-game perception stack.
References are research inputs, not endorsements, and are not automatically
copied into the APK.

## Audio

| Source | What it provides | Integration decision |
|---|---|---|
| [Henrylq/Clash-Royale-SFX](https://github.com/Henrylq/Clash-Royale-SFX) | Large organized archive of extracted game sounds by card/unit and event | Reference only. The repository states the audio belongs to Supercell and limits use to educational/archive/non-commercial purposes; do not redistribute its WAV/OGG files in this APK. |
| [Benantana/Clash-Royale-Sound-Effects](https://github.com/Benantana/Clash-Royale-Sound-Effects) | Card/unit sound-effect WAV references | Reference only; inspect the source's terms before any reuse. |
| [Keschler/cr-bot](https://github.com/Keschler/cr-bot) | AudioCardCNN model, log-mel feature pipeline, predictor, and a small audio checkpoint | Architecture and feature-pipeline reference. The repository is GPL-3.0; its sound archive is extracted game audio. The checkpoint is not bundled until model provenance, redistribution rights, class coverage, and real-match accuracy are verified. The project itself documents a Linux x86-64 CPU target, not Android. |
| [ClashSense](https://github.com/linden0/clash-sense) | Example audio/card-cycle research | Research reference; its documented spoken-card classification is not evidence of reliable recognition from mixed live game playback. |
| [Royaledle Audio](https://www.royaledle.com/audio) | Demonstrates that many, but not all, cards have distinguishable sound cues | Supports a confidence-gated, multi-sensor design; silent/shared sounds must remain unknown. |

## Visual perception and live tracking

| Source | What it provides | Integration decision |
|---|---|---|
| [Keschler/cr-bot](https://github.com/Keschler/cr-bot) | Live frame pipeline, opponent trackers, detector/hand checkpoints, action evaluation | Architecture and test reference. Its large detector weights and Linux-only runtime are not copied into the phone APK without conversion, device profiling, and license review. |
| [rohin19/ERA](https://github.com/rohin19/ERA) | YOLOv8 live opponent-card tracking example; published classes cover only eight cards | Useful limited-class baseline reference, not a complete Clash Royale model. Repository has no declared license, so binaries are not redistributed. |
| [shougangu/CycleTracker](https://github.com/shougangu/CycleTracker) | Card-cycle, elixir and timer tracking from screenshots | Algorithm reference for temporal state tracking. |
| [wty-yy/Clash-Royale-Dataset](https://github.com/wty-yy/Clash-Royale-Dataset) | Visual object labels, OCR and hand-card dataset layout | Dataset/label reference. Its own README marks key annotations as unfinished; not treated as a complete training set. |
| [wty-yy/Clash-Royale-Detection-Dataset](https://github.com/wty-yy/Clash-Royale-Detection-Dataset) | MIT-licensed generation tooling for detection data | Tooling reference; underlying game imagery/assets still require separate rights review. |
| [LCodingX/ClashVision](https://github.com/LCodingX/ClashVision) | Synthetic/live dataset generation, arena masks, troop and spell validation assets | Visual pipeline reference. Check asset provenance and license before copying any binary assets. |
| [SudhishNeel/clash-royale-detection](https://huggingface.co/datasets/SudhishNeel/clash-royale-detection) | 27.5k labeled crops and 174 labels | Not included: Hugging Face marks license as "other", so redistribution/model use terms need clarification. |
| [Clash-Quant](https://github.com/rohin19/Clash-Quant) | Live card detection, opponent elixir and deck monitoring | Reference only; its documented workflow depends on external Roboflow API and screen-capture setup. |

## Android audio-capture constraints

[Android AudioPlaybackCaptureConfiguration](https://developer.android.com/reference/android/media/AudioPlaybackCaptureConfiguration)
documents that playback capture requires explicit MediaProjection consent and is
limited by the source app's audio usage and capture policy. If Clash Royale
blocks playback capture on a device/build, the audio stream may be silent.
ROYAL AI therefore treats audio as optional and never assumes that capture is
working merely because the service started.

## Current implementation boundary

- Android playback capture is user-approved, local-only, and does not use the microphone.
- Audio currently emits timing/energy observations, not card identities.
- A sound event can only weakly corroborate a newly visible enemy deployment; it cannot create a card play on its own.
- Visual detection and four-card hand recognition still require compatible, validated model assets. No placeholder model is presented as complete.
- Offline model training is not part of live match operation. Model conversion/packaging, if later approved, is a build-time step and must not silently train on the user's device.
