# ROYAL AI — مستقل‌سازی کامل زیرسیستم‌ها

این سند قرارداد معماری است؛ هر زیرسیستم باید فایل، ورودی/خروجی، خطا و تست مستقل داشته باشد. سبز شدن کامپایل به‌تنهایی به معنی تشخیص درست یا اجرای موفق بازی نیست.

## مسیر داده

```text
Android screenshot / game audio
        |
        +--> FrameCapture --> FrameValidator
        |                       |
        |                       +--> HandCardRecognizer (4 slots)
        |                       +--> ElixirMeterReader (0..10)
        |                       +--> MatchTimerReader
        |                       +--> ArenaMapSegmenter (river, lanes, playable area)
        |                       +--> UnitDetector + UnitTracker (friendly/enemy)
        |                       +--> TowerDetector + TowerHealthReader
        |
        +--> GameAudioCapture --> AudioFeatureExtractor --> CardSoundClassifier
                                                            |
                                                            v
                         ObservationFusion + Confidence/ freshness checks
                                                            |
                                      OpponentCycle / MatchState
                                                            |
                                      StrategyEngine (recommend only)
                                                            |
                                      PlacementPlanner (legal target)
                                                            |
                                      PlacementCommandValidator
                                                            |
                                      TouchInputController (Accessibility)
                                                            |
                                      PostActionVerifier (selected card, hand change)
                                                            |
                                      Telemetry / HUD / per-module diagnostics
```

## قرارداد مستقل هر ماژول

| ماژول | مسئولیت واحد | خروجی لازم | شرط شکست امن |
|---|---|---|---|
| FrameCapture | گرفتن فریم و ابعاد واقعی | Bitmap + timestamp + rotation | فریم قدیمی/خالی رد شود |
| FrameValidator | نسبت تصویر، رزولوشن، cropها | frame معتبر | مختصات نامعتبر = بدون حرکت |
| HandCardRecognizer | چهار جای کارت و هویت هر کارت | دقیقاً ۴ slot؛ unknown مجاز | کارت ناشناخته حدس زده نشود |
| CardCatalog | نام canonical، هزینه و نوع کارت | metadata نسخه‌دار | کارت ناشناخته قابل بازی نباشد |
| ElixirMeterReader | پرشدگی نوار اکسیر خود بازیکن | مقدار ۰ تا ۱۰ + confidence | نوار اشتباه/نامعلوم = عدم اقدام |
| MatchTimerReader | OCR تایمر و تشخیص فاز بازی | ثانیه + confidence | تایمر نامعلوم = عدم اقدام |
| ArenaMapSegmenter | محدوده زمین، رودخانه، پل‌ها، خطوط و سمت‌ها | polygon/normalized regions | مختصات بیرون زمین رد شود |
| UnitDetector | تشخیص نیروها/ساختمان‌ها و کلاس | boxes + class + score | تشخیص مبهم فقط مشاهده شود |
| UnitTracker | اتصال تشخیص‌های متوالی | track id، سرعت و جهت | track ناپایدار تهدید قطعی نشود |
| TowerDetector | مکان و نوع برج‌ها | tower boxes | برج گمشده حدس زده نشود |
| TowerHealthReader | خواندن نوار/عدد جان برج | HP تخمینی + confidence | مقدار نامطمئن وارد تصمیم حیاتی نشود |
| GameAudioCapture | دریافت صدای بازی با مجوز Android | PCM + sample rate + timestamp | نبود مجوز/صدا یعنی audio unavailable |
| AudioFeatureExtractor | ویژگی طیفی/زمانی مستقل از مدل | feature vector | داده بی‌کیفیت کنار گذاشته شود |
| CardSoundClassifier | تشخیص صدای کارت از داده برچسب‌خورده | card id + calibrated score | طیف خام به‌تنهایی هویت کارت نیست |
| ObservationFusion | ادغام تصویر و صدا بدون دوباره‌شماری | وضعیت یکپارچه + منبع هر مشاهده | اختلاف تصویر/صدا = unknown |
| OpponentCycle | حافظه کارت‌های مصرف‌شده حریف | چرخه/هزینه/عدم قطعیت | صدای مبهم کارت ثبت نکند |
| StrategyEngine | انتخاب کارت از دست معتبر | wait یا play proposal | هزینه/دست/اکسیر نامعتبر = wait |
| PlacementPlanner | تعیین هدف مجاز روی زمین | normalized target + reason | هدف بیرون زمین رد شود |
| PlacementCommandValidator | اعتبار کارت، slot، مختصات، انقضا | command معتبر immutable | هر فیلد ناقص = reject |
| TouchInputController | لمس انتخاب کارت و هدف | callback اندروید | dispatch موفق را معادل قبول بازی نداند |
| PostActionVerifier | بررسی انتخاب کارت و مصرف شدن آن | confirmed / rejected / unknown | unknown هرگز موفق گزارش نشود |
| Telemetry/HUD | نمایش سلامت هر ماژول | وضعیت، latency، خطای دقیق | خطای یک ماژول پنهان نشود |

## قرارداد داده و واحدها

- مختصات بین‌ماژولی فقط normalized در بازه ۰ تا ۱ است؛ تبدیل به پیکسل فقط در TouchInputController و با ابعاد همان screenshot انجام می‌شود.
- زمان observation با ساعت monotonic ثبت می‌شود؛ timestamp دیواری برای سنجش تازگی فریم مناسب نیست.
- هر خروجی تشخیص باید value، confidence، observed_at_ms، source و status داشته باشد.
- unknown یک مقدار معتبر است؛ هرگز به کارت، اکسیر، تایمر، برج یا سمت ساختگی تبدیل نشود.
- صدای بازی فقط با رضایت/مجوز سیستم و API پشتیبانی‌شده Android قابل دریافت است. صدای کارت باید با نمونه‌های واقعی و برچسب‌خورده آموزش/ارزیابی شود؛ FFT یا تشخیص شدت صدا، کارت را شناسایی نمی‌کند.
- دسترسی Accessibility فقط gesture را به Android تحویل می‌دهد. تأیید callback اندروید اثبات نمی‌کند خود بازی کارت را پذیرفته است.

## وضعیت واقعی فعلی (صادقانه)

در مخزن فعلی چند جزء جدا از قبل وجود دارد: HandSlotAssignment، ScreenGeometry، AudioSpectrum، ForegroundGuard، PlacementRetryGuard، مدل‌های Python و تست‌های مستقل. اما OnDeviceVision هنوز چند نوع تشخیص را در یک کلاس جمع کرده و RoyalAccessibilityService هنوز چرخهٔ capture، تصمیم و لمس را هماهنگ می‌کند.

صدای فعلی فقط capture/ویژگی‌های طیفی و دادهٔ تشخیصی است؛ classifier معتبر برای نام کارت‌ها وجود ندارد. خواندن اکسیر و HP برج نیز باید روی ویدئو/فریم‌های واقعی دستگاه کالیبره و ارزیابی شود. بنابراین این سند ادعای تکمیل آن قابلیت‌ها نیست.

## ترتیب پیاده‌سازی و دروازهٔ پذیرش

1. ابتدا قراردادها و تست‌های واحد هر ماژول.
2. جداسازی capture و validation فریم.
3. جداسازی دست کارت، اکسیر و تایمر؛ تست روی مجموعهٔ فریم‌های واقعی.
4. جداسازی نقشه، نیروها، trackها، برج‌ها و HP؛ تست با ground-truth.
5. ساخت دیتاست صدای کارت و classifier مستقل؛ تا قبل از ارزیابی، صدا فقط سیگنال کمکی است.
6. ادغام مشاهده‌ها و سیاست تصمیم؛ replay روی مسابقات کامل و سنجش false-positive.
7. جدا کردن touch controller و verifier؛ تست مختصات و چرخهٔ انتخاب/تأیید.
8. فقط پس از عبور همهٔ معیارها، فعال کردن اجرای خودکار.

هیچ APK نباید قابلیت تشخیص قطعی یا کارت‌گذاری موفق را ادعا کند مگر همان ادعا روی مسابقات جدا از دادهٔ آموزش، روی دستگاه هدف و با ثبت نتیجهٔ واقعی تأیید شده باشد.

## Components now extracted into independent source files

- `ElixirMeterReader.kt`: reads the player's elixir meter and reports value, pixel ratio, sample count, and status. Its pixel-source entry point is deterministic and separately tested. The thresholds/coordinates remain provisional and must be calibrated against real device screenshots.
- `MatchTimerReader.kt`: parses OCR timer candidates separately from ML Kit OCR acquisition. It rejects candidates outside the top-center HUD and rejects conflicting readings.
- `CardSoundClassifier.kt`: conservative labelled-template matcher over the audio spectrum. It returns UNKNOWN when no templates exist, the feature vector is invalid, or the match is ambiguous. The repository does not yet contain a labelled per-card audio template pack; therefore this is a tested classifier framework, not a claim of working card-sound recognition.
- `PlacementCommandValidator.kt`: validates card ID, hand slot, normalized target, and command expiry before any touch is planned.
- `CardPlacementTouchPlanner.kt`: converts the validated command into separate card-selection and arena-target points using the exact screenshot dimensions. Accessibility dispatch and visual confirmation remain in the service layer.

Corresponding JVM tests are in `android/app/src/test/java/com/radiin/royalai/` for the timer parser, elixir pixel reader, sound-template classifier, placement validator, and touch planner.


- `ArenaMapGeometry.kt`: isolated normalized arena-zone/lane interpretation and own-ground placement checks. It is a geometry contract, not an image segmentation model; it relies on a correctly calibrated landscape screenshot and card-specific spell legality remains separate.
- `ArenaMapGeometryTest.kt`: verifies own/enemy halves, lanes, river exclusion, out-of-frame rejection, and ordinary troop placement bounds.


## Additional extracted components

- `CardCatalog.kt`: Android-side canonical name, elixir cost, and card-kind reference table generated from the same checked-in catalogue snapshot used by `royal_ai/knowledge.py`. It is a static snapshot and does not auto-update game balance data. Vision observations now include `hand_card_metadata` with catalog-known status and nullable cost/type rather than fabricating missing values.
- `TroopSideClassifier.kt`: isolated ownership estimation from the health-bar strip above each detected troop. It rejects ambiguous colors and never falls back to arena half. `OnDeviceVision` delegates ownership inference to this component.
- `UnitTracker.kt`: associates nearby detections across frames by canonical unit name and team, producing short-lived track IDs with expiry. It is a conservative nearest-neighbour tracker, not a Kalman/motion-prediction system; the IDs are attached to frame observations.
- `TowerHealthReader.kt`: spatially parses an unambiguous numeric OCR label near a detected tower. It does not yet infer HP from bar fill or validate max HP against tower level; absent/ambiguous OCR stays null.

Each of these modules has a dedicated JVM test class. The arena geometry tests also cover the center lane as a valid ground area; lane classification is descriptive and does not itself make the center unplayable.


- `HandCardRecognizer.kt`: owns the bottom-hand crop and maps detector outputs to four stable card slots. The TFLite inference callback and canonical-name resolver are injected; missing/low-quality slots remain unknown. `OnDeviceVision` now delegates its hand crop/slot assignment to this component.


- `UnitDetector.kt`: semantic stage between raw YOLO boxes and strategy observations. It filters detections to arena bounds, resolves explicit dataset ownership or delegates to the health-bar classifier, and refuses unknown ownership. `OnDeviceVision` now delegates troop semantics to it.
- `TowerDetector.kt`: filters and normalizes tower boxes, tower type, and explicit team labels. It does not infer a side when the detector label does not provide one. `OnDeviceVision` now delegates tower semantics to it.


- `YoloOutputDecoder.kt`: pure tensor decoder for anchor-first/feature-first YOLO output, with optional objectness, confidence filtering, letterbox reversal, bounded candidate processing, and class-aware non-maximum suppression. `OnDeviceVision.detectObjects` now delegates output decoding/NMS to this module; TensorFlow model invocation and image preprocessing remain in `OnDeviceVision`.


- `YoloImagePreprocessor.kt`: owns letterbox resize/padding and float32 RGB NCHW/NHWC tensor creation. Its pure geometry calculation is separately tested. The caller owns the prepared bitmap and recycles it after inference.
- `YoloOutputDecoder.kt`: consumes the raw model tensor and returns normalized detections with confidence filtering and class-aware NMS. The shared raw model invocation remains in `OnDeviceVision`, but decoding is now separate and reusable by troop, tower, and hand models.


- `YoloModelRunner.kt`: owns per-frame invocation of an already-loaded TFLite detector: reads tensor dimensions, prepares the input, calls `Interpreter.run`, and delegates output decoding. It does not own model asset loading, provenance validation, or interpreter lifecycle.


## Runtime integrations completed in the current branch

- `VisionModelSession.kt` now owns the runtime lifecycle for all three TFLite interpreters and their label maps. `OnDeviceVision` delegates model construction and close operations to this session. Partial initialization is closed on failure; the session is published only after all three models pass tensor and label validation.
- `RoyalAccessibilityService` records a monotonic capture timestamp and calls `FrameValidator` before perception. Rejected frames do not reach the strategy path.
- The service snapshots the four-card hand before a placement proposal, records visual card-selection evidence and Android arena-gesture callback separately, then passes before/after observations to `PostActionVerifier`. Only its evidence-based CONFIRMED state is reported as game card consumption. Dispatch callback alone is insufficient.
- Stopping automation clears pending placement evidence. Frame age is measured with the monotonic clock, not wall-clock time.

These integrations are code-complete in the branch but are not yet certified by a successful Android build or a physical-device match test. The held-out visual/audio data requirements above remain unchanged.
