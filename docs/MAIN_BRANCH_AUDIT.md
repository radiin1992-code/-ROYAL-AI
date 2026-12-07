# ROYAL AI main-branch audit

Audit baseline: `main` at `ae7d4e4d20d75ba286a1eb26b8e4acb4b42243c8`
(2026-12-07). This is a source review, not a physical-device acceptance report.

## Confirmed architecture

- Android app: Kotlin AccessibilityService, Android screenshot API, TFLite,
  ML Kit OCR, and Chaquopy.
- Python strategy: `royal_ai/`, mirrored under
  `android/app/src/main/python/royal_ai/`.
- Shared card reference data: `assets/card_catalog.json`.
- Android model assets are generated during the Android workflow and are not
  committed as binary source files.
- CI contains Python regression and Android model-export/build workflows.

## Source issues corrected

1. **Screen orientation contract.** The Android screen geometry and frame
   guards now consistently require landscape screenshots, matching the
   orientation of live Clash Royale matches and the calibrated hand-row/arena layout.
2. **Arena coordinate guard.** The arena-target validator now applies the
   same landscape geometry contract as card-slot mapping.
3. **Hand-card assignment.** A visual detection can populate at most one hand
   slot. Ambiguous overlapping slot windows are resolved by nearest-center
   assignment, with stronger confidence as a tie-breaker.
4. **Failed-action recovery.** An uncertain card selection or placement uses a
   short cooldown and a maximum of three attempts for the same card/slot. A
   different available card may still be played during the cooldown. After the
   retry budget is exhausted, the affected slot remains blocked until a fresh
   screenshot confirms that its card changed. Unit tests cover cooldown,
   attempt limits, slot changes, and invalid commands.
5. **Screen-space spell targeting.** Strategy scoring now requires a real local
   cluster of at least two observed troops before spending an area spell; two
   detections merely sharing a lane are not enough. The runtime centers the
   spell on the densest local group and ignores distant outliers.
6. **Motion-aware lane urgency.** Tracked unit motion vectors now flow into the
   tactical state. An enemy moving toward the player's tower adds a bounded
   urgency bonus to that lane; malformed or non-finite motion values are
   rejected. The normalized motion vector is carried through the root and
   embedded Unit models. The strategy never treats audio alone as a card identity.
7. **Mobile detector cost.** Candidate boxes are confidence-sorted and capped
   at 400 before quadratic NMS to bound worst-case CPU work.
8. **Model readiness cost.** Model integrity validation is synchronized and
   both successful and failed results are cached for the process lifetime.
   Android app assets are immutable after installation, so repeating three
   model hash checks and interpreter initialization every second is unnecessary.
9. **Live UI wording.** The main action is labelled START LIVE AI rather than
   describing the app as a supervised test. The status still honestly reports
   that real-match recognition and device touch calibration are unverified.
10. **Phone-sized controls.** The main activity now wraps controls and the long
   diagnostics panel in a scroll view so STOP ALL remains reachable on smaller
   displays.
11. **Python runtime parity.** The seven embedded strategy/runtime modules are
   kept byte-identical to their root Python counterparts and checked by CI.
12. **Fresh action commands.** Android validates command expiry before delayed
   gesture dispatch and verifies card selection from a fresh screenshot before
   sending the arena tap.
13. **Diagnostics.** The app surfaces screenshot geometry, inference time,
    detection count, hand recognition, tower detections, state parsing,
    decision, action status, latency, and last error.

15. **Python screenshot observer alignment.** The offline screenshot observer now rejects portrait frames, uses the landscape hand/elixir geometry, and reads the centered match clock rather than a top-right crop. Card-template ambiguity is calculated between distinct card identities (not scale variants of the same template), and a single card template cannot fill multiple hand slots. Regression coverage was added for landscape validation, centered clock geometry, and duplicate template assignment.

14. **Landscape gameplay guard.** The live game frame, hand-card slot mapping, arena coordinates, and card-selection verification now all require landscape screenshots. Python also rejects portrait dimensions before it can emit a live command. Regression tests cover accepted landscape geometry and rejected portrait geometry.

## Regression fixture consistency

- The sandbox observer rejects portrait screenshots by design because its
  hand-row and arena geometry are calibrated for landscape gameplay. One
  legacy test still supplied a portrait frame while expecting a successful
  observation; its fixture and the screenshot-advisor fake fixture are now
  landscape so the test exercises the supported contract.

## Opponent-cycle scoring correction

- The strategy previously gave one of our cards a score bonus when the opponent
  had recently played a card with the same name. The opponent's unavailable
  cycle is information about the opponent's deck, not evidence that our
  identically named card is stronger or safer to play.
- Removed that unrelated bonus from the tactical score. Existing opponent
  probable-hand counter penalties and elixir estimates remain the relevant
  opponent-aware inputs.
- Added `tests/test_agent_policy.py` to assert that changing only the
  opponent's recently played card cannot change our own card choice.
- Updated the embedded Android strategy copy and verified it is byte-identical
  to the root strategy source.

## Android/Python hand-state response contract

- The Android service consumes the JSON returned by
  `royal_ai.android_runtime.analyze_state`, not the raw vision input. Before
  this correction, successful Python responses omitted `hand_slots`, although
  Android used that field to verify a pending card play and release retry
  lockouts. As a result, the service treated every returned hand as unknown
  and could not reliably confirm whether the game consumed a card.
- Both successful response paths (play and wait) now include the four
  canonical hand slots and their confidence values. The root Python package
  and Chaquopy-embedded package are byte-identical.
- Python regression tests assert the response contract for both a play
  command and a wait decision. Android's detection counter now reads
  `tracked_units`, matching the actual Python response schema.

## Latest live placement recovery review

- The retry counter and dispatch gate are now connected: after a failed or
  unconfirmed placement, the same card/slot waits through its cooldown, may
  retry while fewer than three attempts have been used, and then remains
  blocked until a fresh hand observation confirms that slot changed.
- A regression was found and corrected in the Android dispatch condition:
  the previous outer condition excluded the blocked card/slot forever, even
  after the cooldown expired. The service now delegates eligibility to the
  same tested guard used by the Kotlin unit tests.
- Kotlin tests cover cooldown behavior, retry exhaustion, alternate cards,
  changed hand slots, invalid slots, and the actual dispatch decision.

## Sandbox combat correctness fixes

- Splash troops now apply one hit to each of up to three nearby targets rather
  than multiplying all damage onto a single target.
- Area spells in the sandbox affect only the densest observed local cluster;
  multiple same-lane detections without spatial proximity are not treated as
  one spell target.
- Defeated troops are excluded from later attack and tower target selection in
  the same simulation tick.

## Additional screenshot-advisor safeguards

- The screenshot advisor now advances opponent elixir regeneration on every
  readable timer frame, rather than only when a card is detected.
- It tracks persistent opponent detections across frames by card, lane and
  side-relative progress, avoiding repeated counts of the same troop.
- Missing timer OCR no longer causes the same visible troop to be counted as a
  fresh play on every screenshot.
- A fresh countdown resets screenshot-advisor opponent memory before the new
  frame is processed.
- The screenshot advisor matches persistent troops across frames by card,
  lane and progress, instead of treating a time interval as proof of a new play.

## Latest runtime and CI reliability fixes

- Live action commands now remain valid for 4.5 seconds from the source
  screenshot. This covers the Android preview and fresh-screenshot card
  selection verification while remaining below the service's 5-second maximum.
- Android foreground authorization now prefers the current active window. If
  that is unavailable, the last Accessibility package event is accepted only
  while it is at most 1.5 seconds old; stale or future event ages fail closed.
- Foreground package freshness has focused Kotlin unit tests.
- Python CI can be started manually. Both workflows no longer cancel an
  already-running validation job on each new push.
- Android packaging now runs the Python strategy regression suite before model
  export and APK assembly, so a build cannot be published with a broken Python
  strategy package.

## Sandbox and foreground edge cases

- Screenshot-free sandbox matches now cluster spell targets by simulated lane
  progress. This restores spell damage in deterministic policy matches without
  fabricating screenshot coordinates; distant troops remain outside the radius.
- Explicit empty or duplicate eight-card sandbox decks are rejected rather than
  silently replacing an empty deck with the starter deck.
- Android automation falls back to Accessibility package events only while
  the event is fresh; a stale remembered game package cannot authorize a move.

## Model and gameplay limits

- The exporter converts three pinned upstream TFLite checkpoints: troops,
  towers, and four-card hand. It does not train them.
- Model hashes, license provenance, class manifests, tensor types/shapes, and
  smoke inference are checked. Those checks do not prove semantic accuracy on
  current Clash Royale footage.
- The troop side classifier uses explicit class prefixes when available and
  otherwise requires a confident health-bar color. Ambiguous ownership is
  dropped instead of guessed.
- Tower detections do not invent tower HP. No calibrated tower-health reader
  is currently implemented.
- The strategy is a heuristic policy built on simplified card profiles. It is
  not a perfect clone of the live game engine and does not have held-out
  accuracy measurements.
- The card selection verifier, gesture callback, and later hand-slot change
  are separate evidence stages. An Android gesture callback alone does not
  prove the game accepted the move.

## Verification status

- Automated Python and Android workflows are configured.
- The latest observed workflow runs fail before any job steps are reported;
  no runner/step logs are available from those attempts. This is not evidence
  that the source tests passed or failed.
- No current APK artifact has been verified from the latest source.
- No Redmi Note 11 live-match run has been completed in this audit.
- Do not call the app production-ready until both workflows complete, an APK
  artifact is downloaded and inspected, and real-device placement/recognition
  is measured in live matches.

## Partial hand-recognition recovery

- The live vision pipeline intentionally leaves uncertain hand slots as null.
  The previous hand-cycle tracker discarded its entire baseline whenever any
  one of the four slots was unknown. That meant one persistently uncertain
  slot could prevent the player-play counter from ever advancing, even when
  another slot visibly changed from one recognized card to another.
- The tracker now permits unchanged unknown slots, counts only a stable
  one-slot transition where both old and new card identities are known, and
  uses a stable unknown/known transition only to refresh its baseline.
- Added regression coverage for partial hands, ambiguous dropouts, baseline
  recovery, and subsequent confirmed plays. The root and Android-embedded
  Python runtime files are synchronized.


## Opponent tracking from either player side

- The live runtime accepts either `blue` or `red` as the local player's side, but the opponent-cycle tracker previously counted only `red` deployments. When the local player was `red`, enemy `blue` deployments were silently ignored, so opponent deck, cycle, and elixir context became incomplete.
- `OpponentCycle.update_frame` now accepts an explicit `opponent_side` (defaulting to `red` for existing callers) and validates it. The Android runtime passes the actual opposing side derived from `player_side`.
- Added regression tests for blue-side opponent observations and invalid side values. Root and embedded Android opponent/runtime modules are synchronized.


## External card-art and deployment-audio reference acquisition

- The repository already contains `tools/download_card_icons.py`, which downloads canonical card artwork for local reference. Those card portraits are not battlefield troop crops and must not be treated as proof of in-match unit recognition.
- Added `tools/download_card_audio_references.py`. It pins the public sound archive to commit `c2d7d67271113cb9fe3ad896d9d03dd7f49eed52`, maps per-card folders to the canonical playable-card catalogue, selects deployment/spawn/summon OGG samples, checks byte sizes, and writes a coverage/provenance manifest.
- The sound archive states that its audio is owned by Supercell and offered for educational, archival, and non-commercial reference only. Downloaded audio is written to the git-ignored `.audio-reference-cache/`; it is not committed or redistributed.
- The current source archive has deployment-like sound files for only a subset of playable cards (78 of 123 in the inspected snapshot). Missing sound cues must remain unknown rather than being fabricated.
- Added unit tests for label mapping, deployment-event filtering, and preference for base non-voice samples.
- This is reference-data acquisition only. The Android capture service still emits generic acoustic features and does not yet classify a card from these samples. Do not claim audio card recognition until a fingerprint/classifier is implemented, evaluated on mixed live-game audio, and integrated into the runtime.


## Audio feature and evidence-integrity corrections

- Android playback capture now computes a real FFT-based magnitude-weighted spectral centroid and eight normalized spectral-band energy values from each captured PCM frame. The previous field name was incorrectly populated by a zero-crossing proxy; that mismatch is corrected.
- These spectral values are descriptors, not card identities. The runtime still emits a null `card_match` until a validated card-specific template/classifier is implemented.
- Removed the previous behavior that treated any recent sound event as corroboration for whichever enemy troop happened to appear in the same frame. Generic audio may be a tower hit, spell impact, emote, music, or another event; it must not increase opponent-cycle confidence or assign a card identity.
- Root and Android-embedded opponent-cycle code are synchronized. Regression tests now assert that enabling a generic audio event cannot change the inferred card or confidence.
- The deployment-audio reference downloader remains a local research-data tool. Its samples are not yet transformed into a validated classifier or integrated into the Android runtime.


## Runtime schema type validation

- The live state parser now rejects booleans and non-integer values for `schema_version`. Python treats `True == 1`; without an explicit type guard, a malformed boolean version could pass the protocol gate.
- Added a regression test and synchronized the Android-embedded runtime with the root package.


- Extracted the FFT feature processor into a small testable Kotlin component. Android unit tests cover a 1 kHz synthetic tone, silence, normalized band-energy totals, and invalid sample rates. These tests validate the signal-processing implementation, not card-recognition accuracy.


## Movement tracking stability

- Consecutive-frame unit velocity now uses an exponential moving average after the first measured movement vector. The first valid vector remains immediate; later frame-to-frame detector jitter is smoothed before it reaches lane-urgency scoring and defensive placement.
- Added a regression test that checks the expected smoothing response. Root and Android-embedded tracking modules are synchronized.


## Full repository inventory and latest failure triage (2026-12-07)

- The recursive Git tree for `main` was read successfully at the audit
  checkpoint. It contained 85 tracked files and was not truncated. The
  inventory covered Android/Kotlin sources and tests, root Python modules and
  tests, the Chaquopy-embedded Python package, model/export tooling, catalog
  and documentation, Gradle configuration, and both GitHub Actions workflows.
- The two latest push workflows at the inspected checkpoint were Python run
  `47810135964` and Android run `47810136047`. Both ended in failure.
- Both jobs were reported as completed/failure with `steps: null` and
  `logs_url: null`. A retry was requested for each; attempt 2 again failed
  within seconds and returned no step summaries or usable job log. This is
  evidence of a pre-step job failure, not evidence that Python tests or Gradle
  compilation themselves failed. The exact GitHub runner/service cause remains
  unconfirmed and must not be guessed.
- The Python workflow's configured steps are checkout, Python 3.11 setup,
  pinned test dependency installation, unittest discovery, and the sandbox
  match command. The Android workflow additionally installs Java 17, runs the
  Python suite, installs the pinned export stack, converts three model
  checkpoints, runs Gradle unit tests/build, and uploads the debug APK.
- No successful artifact was returned for the inspected failed Android run.
  No current APK was downloaded or inspected, and no physical-device match test
  was performed.
- Documentation was corrected to align the external research inventory with
  the actual three-checkpoint exporter (troops, tower objects, and hand cards),
  to distinguish tower-object detection from tower-HP reading, and to state
  that generic audio is not card-identity evidence.
- This inventory is a repository-wide file accounting plus targeted source
  review, not a claim that every runtime behavior has passed. The project
  remains unverified for real-match accuracy, complete spell recognition,
  card-specific audio recognition, and accepted on-device placements.
