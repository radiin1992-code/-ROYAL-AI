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

## Current live automation status — important
The repository still does **not** contain a working Android AccessibilityService/input adapter. `LiveRunner` is the tested decision and controller interface only; it cannot tap or drag by itself. Screenshot perception also requires real, correctly cropped card and troop templates, and template matching alone is not reliable under all animations, effects, and overlaps. No claim is made that the bot can autonomously play live ranked matches or that it is perfect.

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
- `royal_ai/live.py` — guarded live-decision loop and controller contract
- `royal_ai/agent.py` — tactical decision policy
- `royal_ai/engine.py` — simplified local battle simulator
- `tests/` — automated regression tests

## Card data note
The card reference is a snapshot, not a live feed. Card balance, costs, evolutions, abilities, and game rules can change. Verify current in-game details before relying on tactical assumptions.
