e synchronized. Regression tests now assert that enabling a generic audio event cannot change the inferred card or confidence.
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


## Public Actions retry checkpoint (2026-12-07)

- Repository visibility was changed to public by the repository owner so
  standard GitHub-hosted runner usage can be retried under public-repository
  policy.
- This commit intentionally changes documentation only; it is a safe
  pull-request synchronization event to request fresh Python and Android CI.
- Passing CI and a newly uploaded APK artifact are still required before
  declaring the build complete.


## Hand-model label contract repair (2026-12-07)

- The pinned upstream hand checkpoint contains label variants not accepted by the prior runtime mapper: `beserker`, `mega-miner`, `mirror`, `mystery-card`, `snowball`, `snowball-evo`, and `spirit-empress`.
- Added explicit aliases for the misspelled Berserker label, Mega Miner to the catalogue's Mighty Miner key, Snowball, and Snowball Evolution. The evolution retains a distinct detector label and reuses the base Giant Snowball combat profile.
- The exporter now validates recognized names against the complete card catalogue, not only the subset with fixed-elixir combat profiles. This allows identification of catalogue cards such as Mirror and Spirit Empress without claiming their action policy has a supported cost/effect model.
- The upstream mystery-card placeholder is retained as `unknown_card`; it is not present in the playable profile table, so the policy must not issue a placement for it.
- Root and Chaquopy-embedded opponent/card modules are synchronized. New regression tests cover these exact label variants and placeholder handling.
- CI must pass on the final synchronized commit before a current APK is available.
