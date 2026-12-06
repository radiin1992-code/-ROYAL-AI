# Live strategy research notes

Research notes for turning visible match information into adaptive Clash Royale decisions. These notes describe desired policy behavior; they do not imply that Android vision already recognizes all signals.

## Primary references

- Supercell Support, 1v1 Battle: https://support.clashroyale.com/hc/en-us/articles/49484904683803-1v1-Battle
- Supercell Support, Elixir: https://support.supercell.com/clash-royale/en/articles/elixir.html
- Google Play editorial, advanced Clash Royale tips: https://play.google.com/store/apps/editorial?hl=en-US&id=mc_games_editorialevergreen_postinstall_advanced_tips_for_clash_royale_gamehub_fcp
- Mohamed Light channel: https://www.youtube.com/@MohamedLight
- Public gameplay analysis referencing Mohamed Light's cycle style: https://www.aayyy.com/clash-royale/how-to-play-mohamed-light-cycle-deck/

## Policy requirements

1. **Track elixir advantage, not just individual cards.** Estimate opponent elixir from confirmed deployments and elapsed time. Keep an uncertainty range; never assume the opponent has zero elixir just because a play was not observed.
2. **Respect the standard elixir phases.** In ordinary 1v1, generation is 1x for the first two minutes, 2x in the third minute, 2x in the first overtime minute, and 3x in the fifth minute. Other modes can differ; identify the mode before applying this schedule.
3. **Track the four-card return cycle.** A played card returns after four other cards are played. Count only confirmed plays and do not infer a hidden hand as certain.
4. **Build balanced deck roles.** Evaluate win condition, support, air defense, spell coverage, building/counter coverage, and average cost together.
5. **Defend efficiently, then evaluate a counter-push.** Prefer a lower-cost reliable answer when it handles the threat. If friendly units survive, consider supporting them rather than starting an unrelated push.
6. **Punish investments selectively.** If the opponent commits a high-cost card in one lane, consider opposite-lane pressure only when the player's elixir, hand, and defensive coverage make it safe.
7. **Value spells by targets hit.** Prefer meaningful troop/building value; avoid spending a spell on an isolated low-value target without a tactical reason.
8. **Adapt to the current balance and opponent behavior.** Pro gameplay provides examples and scenario coverage, not fixed sequences to replay. Matchups, levels, evolutions, modes, and balance changes vary.
9. **Evaluate decisions from replays.** Log the observation, confidence, chosen card and placement, opponent response, and outcome. Tune policy only against annotated match evidence.

## Required observations

- Four hand-card identities, with confidence per slot.
- Player elixir estimate, timer, and mode/phase.
- Arena detections with class, bounding box, confidence, side, and lane.
- Confirmed opponent card plays and a cycle history.
- Tower health only when visually measurable and calibrated.
- Stable frame-to-frame tracking so one persistent troop is not counted as repeated deployments.

## Current engineering gaps

The Python ScreenshotObserver uses template matching, but card and unit template folders do not contain calibrated in-match crops. The card icon downloader now writes reference artwork to assets/card_art by default; full card icons are not interchangeable with crops from the live hand UI and must not be treated as validated templates. The Android OnDeviceVision still requires trained TFLite detector and hand-classifier assets and does not call the Python OpenCV observer. Current generated-frame tests do not establish real-match recognition accuracy. Tower health is not calibrated.

## Acceptance gates before autonomous placement

- Calibrate card-hand recognition from actual match screenshots at the target phone's screen geometry.
- Validate unit recognition with overlapping troops, spell effects, animations, and both lanes.
- Measure false positives and missed detections on held-out real footage.
- Compare opponent-cycle and elixir estimates with manually annotated plays.
- Verify touch placement and a reliable stop control in a controlled friendly match.
- Keep automation disabled whenever vision confidence, frame freshness, or game foreground checks fail.

