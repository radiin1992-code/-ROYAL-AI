# ROYAL AI external research and asset intake

This file records public projects reviewed for the live-game perception stack.
References are research inputs, not endorsements, and are not automatically
copied into the APK unless their license and runtime compatibility are checked.

## Audio

| Source | What it provides | Integration decision |
|---|---|---|
| [Henrylq/Clash-Royale-SFX](https://github.com/Henrylq/Clash-Royale-SFX) | Large organized archive of extracted game sounds by card/unit and event | Reference only. Extracted game audio is not bundled or redistributed. |
| [Benantana/Clash-Royale-Sound-Effects](https://github.com/Benantana/Clash-Royale-Sound-Effects) | Card/unit sound-effect WAV references | Reference only; do not copy audio into the APK. |
| [Keschler/cr-bot](https://github.com/Keschler/cr-bot) | AudioCardCNN model, log-mel feature pipeline, predictor, and a small audio checkpoint | GPL-3.0 repository; the sound archive is extracted game audio. Not bundled. The checkpoint's training-data provenance and mobile accuracy are not independently validated. |
| [ClashSense](https://github.com/linden0/clash-sense) | Example audio/card-cycle research | Research reference; spoken-card classification is not evidence of reliable recognition from mixed live playback. |
| [Royaledle Audio](https://www.royaledle.com/audio) | Demonstrates that many, but not all, cards have distinguishable sound cues | Audio remains optional; silent/shared sounds must remain unknown. |

## Visual perception and live tracking

| Source | What it provides | Integration decision |
|---|---|---|
| [AndreNijman/CRBot](https://github.com/AndreNijman/CRBot) | MIT-licensed project containing separate YOLO card-bar and troop model weights | Build workflow downloads the pinned card and troop weights, exports float32 TFLite, and validates class maps/tensor shapes before APK packaging. The upstream project documents its missing combined arena checkpoint; this integration does not claim tower detection. |
| [rohin19/ERA](https://github.com/rohin19/ERA) | YOLOv8 live opponent-card tracking example; published classes cover eight cards | Limited-class research baseline; not bundled because no repository license was declared. |
| [shougangu/CycleTracker](https://github.com/shougangu/CycleTracker) | Card-cycle, elixir and timer tracking from screenshots | Algorithm reference for temporal state tracking. |
| [wty-yy/Clash-Royale-Dataset](https://github.com/wty-yy/Clash-Royale-Dataset) | Visual object labels, OCR and hand-card dataset layout | Dataset/label reference. Some annotations are unfinished; not treated as a complete training set. |
| [wty-yy/Clash-Royale-Detection-Dataset](https://github.com/wty-yy/Clash-Royale-Detection-Dataset) | MIT-licensed generation tooling for detection data | Tooling reference; underlying game imagery/assets still require separate rights review. |
| [LCodingX/ClashVision](https://github.com/LCodingX/ClashVision) | Synthetic/live dataset generation, arena masks, troop and spell validation assets | Visual pipeline reference. Check asset provenance and license before copying any binary assets. |
| [SudhishNeel/clash-royale-detection](https://huggingface.co/datasets/SudhishNeel/clash-royale-detection) | 27.5k labeled crops and 174 labels | Not included: dataset license is marked "other". |
| [Clash-Quant](https://github.com/rohin19/Clash-Quant) | Live card detection, opponent elixir and deck monitoring | Reference only; its workflow depends on external screen-capture setup. |

## Android audio-capture constraints

[Android AudioPlaybackCaptureConfiguration](https://developer.android.com/reference/android/media/AudioPlaybackCaptureConfiguration)
requires explicit MediaProjection consent and is limited by the source app's
audio usage and capture policy. If Clash Royale blocks playback capture, the
stream may be silent. Audio is therefore an optional timing cue and is never
treated as a card identity in the current app.

## Current implementation boundary

- Android playback capture is user-approved, local-only, and does not use the microphone.
- Audio currently emits timing/energy observations, not card identities.
- A sound event can only weakly corroborate a newly visible enemy deployment; it cannot create a card play on its own.
- The Android build fetches pinned public card-bar and troop model weights, converts them to TFLite at build time, and validates tensor/class-map compatibility. This is model export, not model training.
- The troop model does not provide a complete tower-health detector. The strategy treats tower health as unknown unless a future validated model/OCR path provides it.
- The four-card hand is detected with a YOLO card-bar model rather than a separate image classifier.
- The imported model outputs are experimental. A successful export/build is not a measured live-match accuracy result.
- No offline or on-device training is part of live match operation.
