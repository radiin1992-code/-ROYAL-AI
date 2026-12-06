# Live strategy research notes

This document translates public Clash Royale strategy material into implementation requirements for ROYAL AI. It is a design reference, not a claim that the current Android vision system already detects every signal.

## Sources reviewed

- Supercell's beginner strategy guide, surfaced through Google Play editorial: https://play.google.com/store/apps/editorial?hl=en_US&id=mc_editorialevergreen_post_install_clash_royale_beginner_tips_fcp
- Mohamed Light's public video channel and recent competitive videos: https://www.youtube.com/@MohamedLight
- Mohamed Light's recent 2.6 cycle / top-ladder video listing: https://digitalcreators.jp/en/channel/en/UCjFrTvMA5zvCnb9EAX9MNVw/videos/
- Official Clash Royale Esports coverage, including CRL match analysis: https://www.youtube.com/@ClashRoyaleEsports

## Strategy principles to encode

1. **Elixir efficiency:** compare the estimated cost of a response with the observed threat; do not spend the full bar without a tactical reason. Keep uncertainty explicit because opponent elixir is hidden.
2. **Defense before unsupported aggression:** score threats by lane, proximity, damage potential, and tower condition. A dangerous push should override a low-confidence offensive opportunity.
3. **Counter-push conversion:** after a successful defense, evaluate surviving friendly units and support them rather than starting an unrelated push.
4. **Deck synergy:** evaluate the eight-card deck as a system (win condition, support, spell coverage, air defense, building/counter coverage), not as eight independent strongest cards.
5. **Cycle awareness:** track only confirmed opponent deployments. Estimate what may be in hand with uncertainty; never treat an inferred hand as ground truth.
6. **Lane pressure and adaptation:** compare both lanes, enemy tower state, friendly surviving units, and recent opponent responses. Avoid a fixed left/right preference.
7. **Replay-based evaluation:** log observations, confidence, chosen action, and outcome so bad decisions can be diagnosed and policy weights adjusted from evidence.

## Required live observations

- Four card-hand identities with per-slot confidence.
- Player elixir estimate and match clock.
- Arena unit detections with class, bounding box, confidence, side, and lane.
- Tower health / damage state where visually readable.
- Confirmed spell effects and newly deployed opponent cards, separated from persistent troops.
- Stable frame-to-frame tracks so one troop is not counted as a new play every frame.

## Current implementation gaps

The Python ScreenshotObserver has a template-matching path, but the card and unit template directories currently contain only README files. The Android app's OnDeviceVision still requires trained TFLite detector and hand-classifier assets and does not call the Python OpenCV observer. Current generated-frame tests validate geometry and plumbing, not real-match recognition accuracy. Tower HP is not calibrated, and opponent hand inference must remain probabilistic.

## Acceptance gates before enabling automatic placement

- Card-hand recognition tested on real match screenshots at the target phone's display geometry.
- Unit detection tested on real frames with overlapping troops, animations, spells, and both lanes.
- False-positive / missed-detection rates measured on held-out footage.
- Opponent cycle estimates checked against manually annotated plays.
- Placement preview and touch dispatch verified in live friendly matches, with a reliable STOP control.
- No ARM enablement based solely on the presence of files; assets must pass shape, class-map, confidence, and real-frame validation.

Public pro gameplay should inform general principles and scenario coverage, not be copied as fixed move sequences. Matchups, card levels, balance changes, and opponent choices vary.
