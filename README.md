# ROYAL AI

Clash Royale strategy research project: local battle sandbox, tactical matchup logic, opponent memory, screenshot analysis, and a guarded live-decision loop.

## Added in this revision
- Opponent elixir/cycle estimates are now passed into the tactical agent.
- When the estimate is confidently low, the agent can favor opposite-lane pressure; unknown elixir is never treated as zero.
- Persistent play sequence indices remain correct after the history list is truncated.
- Screenshot perception preserves all four hand slots, including unknown slots, so a recognized card cannot silently be mapped to the wrong card position.
- `LiveRunner` adds a guarded frame-by-frame execution contract, disarm-by-default behavior, exact card-slot mapping, and duplicate-command protection.

## Existing strategy and memory
- Card reference snapshot with broad card types and elixir costs.
- Matchup rules for Mega Knight, Hog Rider, Balloon, Golem, Sparky, Graveyard, Goblin Barrel, Lava Hound, Royal Giant, and P.E.K.K.A.
- Persistent observed opponent plays, estimated elixir regeneration, and approximate 4-card cycle return.
- Local two-side sandbox and AI-vs-AI match runner.

## Android Accessibility companion
An Android companion source project now lives under `android/`. It requests the system Accessibility permission, captures screenshots using the Android Accessibility screenshot API, and can dispatch a card drag gesture. It only sends input while the active app is Clash Royale and has explicit Start/STOP controls.

The companion communicates with a loopback-only Python bridge:
```bash
python -m pip install opencv-python-headless
python -m royal_ai.http_bridge
``
The Android app's Start button arms the Python bridge; STOP disarms it. Build the APK with the GitHub Actions workflow named **Android companion build** and download its artifact from the workflow run.

## Visual recognition data
The observer now performs multi-scale template matching and rejects close/ambiguous card matches rather than guessing. Use `tools/collect_template.py` to create labeled crops from clean game screenshots. The repository does not include real card/unit image datasets yet, so recognition will intentionally refuse to play until templates are added and calibrated.

## Android Accessibility companion
An Android companion source project now lives under `android/`. It requests the system Accessibility permission, captures screenshots using the Android Accessibility screenshot API, and can dispatch a card drag gesture. It only sends input while the active app is Clash Royale and has explicit Start/STOP controls.

The companion communicates with a loopback-only Python bridge:
```bash
python -m pip install opencv-python-headless
python -m royal_ai.http_bridge
```
The Android app's Start button arms the Python bridge; STOP disarms it. Build the APK with the GitHub Actions workflow named **Android companion build** and download its artifact from the workflow run.

## Visual recognition data
The observer now performs multi-scale template matching and rejects close/ambiguous card matches rather than guessing. Use `tools/collect_template.py` to create labeled crops from clean game screenshots. The repository does not include real card/unit image datasets yet, so recognition will intentionally refuse to play until templates are added and calibrated.

## Current live automation status — important
The repository now contains Android AccessibilityService source and a local bridge, but these have not yet been built and device-tested. The Android app requires a separate Python bridge process running on the same phone; the source is not a self-contained APK with the strategy engine embedded. No claim is made that the bot can autonomously play live matches reliably or that it is perfect.

A screenshot cannot reveal the opponent's hidden hand or exact elixir. Elixir is a model estimate based on confirmed card plays and observed match time; if observation starts mid-match, the estimate is uncertain. Only positively identified card plays should be recorded.

## Run tests and sandbox
```bash
python -m pip install opencv-python
python -m unittest discover -s tests -v
python -m royal_ai
python -m royal_ai.vision_cli path/to/screenshot.png --json
```

## Live runner integration contract
A platform adapter must provide `place_card(slot, x, y)` and pass current screenshot frames to `LiveRunner.process_frame(frame)`. Automation is disarmed by default and requires an explicit `arm()` call. The adapter must translate normalized targets into device coordinates and verify successful deployment from a subsequent frame before allowing another command. The Android adapter is not yet implemented.

## Structure
- `royal_ai/knowledge.py` — card reference and matchup rules
- `royal_ai/opponent_memory.py` — persistent observed-play, cycle, and elixir model
- `royal_ai/observer.py` — screenshot perception and hand-slot mapping
- `royal_ai/advisor.py` — screenshot-to-strategy pipeline
- `royal_ai/live.py` — guarded live-decision loop
- `royal_ai/http_bridge.py` — loopback screenshot/action bridge
- `android/` — Android Accessibility companion source
- `tools/collect_template.py` — manually labeled visual template collector
- `royal_ai/agent.py` — tactical decision policy
- `royal_ai/engine.py` — simplified local battle simulator
- `tests/` — automated regression tests

## Card data note
The card reference is a snapshot, not a live feed. Card balance, costs, evolutions, abilities, and game rules can change. Verify current in-game details before relying on tactical assumptions.
