# ROYAL AI

Android-first, local Clash Royale-inspired strategy sandbox. This repository contains an independent battle simulator, tactical heuristic agent, and experimental screenshot advisor. It is not an official-game client or a trained competitive bot.

## Implemented
- Local two-side battle state, elixir, hands, draw piles, troop deployments, towers, lane evaluation, card rotation, spells, and match termination.
- Tactical defense, counter-role selection, lane pressure, elixir reserve, push support, and placement-zone recommendations.
- AI-versus-AI sandbox and automated regression tests.
- Optional portrait screenshot observer using OpenCV, configurable normalized regions, card-face template matching, troop appearance matching, and optional timer OCR.
- Screenshot advisor that maps recognized cards and approximate troop positions to a proposed card and normalized placement.
- Command-line screenshot analysis with human-readable or JSON output:
  `python -m royal_ai.vision_cli path/to/screenshot.png`
  `python -m royal_ai.vision_cli path/to/screenshot.png --json`

## Required setup for screenshot analysis
Install Python 3.10+ and OpenCV (`pip install opencv-python`). Add tightly cropped, game-resolution-matched card images to `assets/card_templates/` and troop images to `assets/unit_templates/`, using canonical card keys as filenames. Timer OCR additionally requires Tesseract and pytesseract. Template matching is sensitive to scaling, effects, animation, and overlapping units; inspect warnings and verify results.

## Important limitations
The simulator uses illustrative card statistics and simplified combat rules, not official live-game data. Screenshot recognition is experimental and requires real templates and calibration. A single screenshot cannot reliably reveal hidden opponent cards, exact tower health, troop health, or animation state. The advisor does not tap, drag, inject input, connect to the official game, or play online matches. It provides analysis only; it is not a finished autonomous competitive player.

## Run
```bash
python -m royal_ai
python -m unittest discover -s tests -v
```

The simulator uses only the Python standard library. Screenshot analysis additionally requires OpenCV; OCR is optional.

## Structure
- `royal_ai/models.py` — state and action models
- `royal_ai/cards.py` — illustrative card catalogue
- `royal_ai/engine.py` — sandbox combat and placement rules
- `royal_ai/agent.py` — tactical decision policy
- `royal_ai/observer.py` — screenshot perception
- `royal_ai/advisor.py` — screenshot-to-advice pipeline
- `royal_ai/vision_cli.py` — screenshot analysis command
- `royal_ai/match.py` — AI-versus-AI match runner
- `tests/` — automated tests
