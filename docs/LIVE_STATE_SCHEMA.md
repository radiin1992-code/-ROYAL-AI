# Live Kotlin → Python game-state contract

Contract version: `schema_version: 1`.

Android emits one JSON object for each accepted screenshot. Python rejects
malformed base state and stale timestamped observations. Unknown card labels
remain null and are never converted into guessed cards.

## Fields

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | integer | Contract version; currently 1 |
| `observed_at_ms` | integer | Android wall-clock observation time |
| `screen_width`, `screen_height` | integer | Exact screenshot dimensions |
| `orientation` | string | `landscape` for live Clash Royale gameplay |
| `match_phase` | string | OCR timer-derived broad phase |
| `timer_seconds` | integer | OCR-read match timer |
| `elixir` | integer | Visually estimated 0–10 elixir |
| `player_side` | string | `blue` or `red` |
| `hand_slots` | array[4] | Canonical card key or null for each slot |
| `available_cards` | array[string] | Non-null recognized hand cards |
| `units` | array[object] | Visible battlefield troop detections |
| `towers` | array[object] | Visible tower detections; may be empty |
| `vision_confidence` | number | Highest accepted troop/tower detector score |
| `audio_observation` | object | Optional timing-only audio metadata |

Each unit may contain `name`, `side`, `lane`, `progress`,
`screen_x`, `screen_y`, and `confidence`. Normalized screen coordinates
are in [0, 1]. Side and lane must be explicitly classified before a unit can
influence tactical state. Missing coordinates remain untracked.

Each tower contains `name`, `type` (`king`, `princess`, or `unknown`),
`side` (`blue`, `red`, or null), normalized `screen_x`/`screen_y`,
and `confidence`. `hp` remains null until a calibrated tower-health reader
exists. The strategy must not invent tower HP from a detection box.

## Validation

- Unknown schema versions are rejected.
- Timestamped observations older than 5 seconds or more than 1.5 seconds in
  the future are rejected.
- Elixir must be finite and within 0–10.
- Timer must be an integer within 0–600 seconds.
- Exactly four hand slots are required.
- Unknown card labels become null; they are never playable.
- Malformed unit records and unknown side/lane values are excluded.
- Tower records require a valid type, optional known side, normalized position,
  and finite confidence in [0, 1].
- Live Android observations must be landscape, with width greater than height; portrait frames are rejected before tactical decisions.
- Android screenshot dimensions and orientation are retained as source facts.

The Python test adapter may omit timestamps for deterministic fixtures.
Android live observations always include them. A valid JSON contract does not
prove model accuracy or game acceptance of an action.
