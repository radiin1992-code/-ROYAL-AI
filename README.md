# ROYAL AI

An Android-first Clash Royale strategy research project. The first release focuses on a local battle simulator, deterministic decision engine, card/elixir state models, and replay analysis. It does not automate or inject input into live Clash Royale matches.

## Goals
- Run lightweight Python components on a single Android phone.
- Represent cards, elixir, towers, units, lanes, and battle phases.
- Choose actions in a sandbox simulator.
- Evaluate strategies against scripted opponents and improve them from recorded episodes.
- Later add screenshot-based state recognition and a simple Android interface.

## Current status
Scaffold / Phase 1. This is not a trained competitive agent and does not control the official game.

## Run
Python 3.10+:
```bash
python -m royal_ai
python -m unittest discover -s tests -v
```

On Android, use a Python environment that supports standard-library Python. No cloud server is required.

## Project layout
- `royal_ai/models.py`: battle state and action data models
- `royal_ai/engine.py`: legal action checks and turn simulation
- `royal_ai/agent.py`: baseline decision policy
- `royal_ai/cards.py`: starter card definitions
- `royal_ai/cli.py`: local sandbox match
- `tests/`: automated tests
