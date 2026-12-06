# ROYAL AI

Android-first, local Clash Royale strategy research sandbox. This repository contains an independent toy battle simulator and an explainable heuristic agent. It is not an official-game client, a trained competitive bot, or an automation tool for live online matches.

## What is implemented
- Python battle-state models for two sides, lanes, units, towers, elixir and card rotation.
- A deterministic sandbox engine with card deployment, spell damage, unit movement, tower damage and match termination.
- A baseline strategy agent that selects affordable cards using lane pressure and card roles.
- AI-versus-AI simulation and unit tests.
- A lightweight standard-library-only runtime suitable for experimenting on Android.

## Important limitations
The sandbox uses illustrative card statistics and simplified combat rules. It does not reproduce the official game's full rules, current card catalogue, matchmaking, visuals, or networking. Screenshot recognition, replay import, a graphical interface, learned policies and Android packaging are not implemented yet. Do not treat this as a finished or competitive Clash Royale AI.

## Run
Requires Python 3.10+:

```bash
python -m royal_ai
python -m unittest discover -s tests -v
```

On Android, use a Python environment that supports Python 3.10+ and the standard library. No paid server or cloud runtime is needed for the sandbox.

## Structure
- `royal_ai/models.py` — state and action models
- `royal_ai/cards.py` — illustrative card catalogue and starter deck
- `royal_ai/engine.py` — sandbox combat rules
- `royal_ai/agent.py` — explainable baseline strategy
- `royal_ai/match.py` — AI-versus-AI match runner
- `royal_ai/cli.py` — terminal summary
- `tests/` — automated tests
