# ROYAL AI

Android-first, local Clash Royale-inspired strategy sandbox. This repository contains an independent battle simulator and a tactical heuristic agent. It is not an official-game client, a trained competitive bot, or an automation tool for live online matches.

## Implemented
- Full observable sandbox state: both players' hands, draw piles, elixir, deployed troops, lanes, tower health and remaining time.
- Tactical lane evaluation: estimates incoming damage and tower danger, then prioritizes defending the threatened lane.
- Counter selection: favors tank-killers against high-health threats, splash units against groups, and defensive buildings against win-condition pushes.
- Elixir discipline: considers reserve elixir before committing to an expensive attack, while allowing emergency defense.
- Push planning: deploys win conditions behind the frontline, supports existing pushes, and chooses abstract back/middle/bridge/defensive placement zones.
- Spell discipline: avoids wasting spells on isolated low-value troops and prefers clustered or urgent targets.
- Sandbox combat with troop movement, attacks, tower defense, spell damage, elixir regeneration, card rotation and match termination.
- AI-versus-AI simulation and automated regression tests.
- Optional portrait screenshot observer using OpenCV, configurable normalized screen regions, card-face template matching, troop appearance matching, and optional timer OCR.
- Screenshot advisor that turns recognized hand, elixir, and troop positions into a proposed tactical card and normalized placement.
- Opponent card-cycle history based only on cards actually observed being played; hidden opponent hand is never fabricated.
- Normalized placement planner that proposes lane and deployment-zone coordinates for review.

## Important limitations
The card catalogue and statistics are illustrative abstractions, not official live-game data. Combat and placement are simplified strategy-model rules. This project does not yet include screen recognition, live match observation, official game networking, a graphical interface, a trained neural policy, or Android packaging. It does not read or control the official Clash Royale app and should not be described as a finished competitive live-game bot.

## Run
Requires Python 3.10+:

```bash
python -m royal_ai
python -m unittest discover -s tests -v
```

On Android, use a Python environment with Python 3.10+; screenshot observation additionally requires OpenCV (`pip install opencv-python`). The simulator itself uses only the standard library.

## Structure
- `royal_ai/models.py` — state and action models
- `royal_ai/cards.py` — illustrative card catalogue and starter deck
- `royal_ai/engine.py` — sandbox combat and placement rules
- `royal_ai/agent.py` — tactical decision policy
- `royal_ai/match.py` — AI-versus-AI match runner
- `royal_ai/cli.py` — terminal summary
- `tests/` — automated tests
