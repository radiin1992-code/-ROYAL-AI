# ROYAL AI

An Android-friendly Clash Royale strategy research project with a local sandbox, tactical policy, card reference, matchup rules, and persistent opponent-history tools.

## Implemented
- A local two-side simulator and AI-vs-AI match runner.
- Tactical defense and lane selection, with explicit matchup bonuses for known threats.
- A 127-entry card reference snapshot (123 standard cards and 4 tower troops), including card names, elixir costs, and broad card types.
- Explicit matchup notes for Mega Knight, Hog Rider, Balloon, Golem, Sparky, Graveyard, Goblin Barrel, Lava Hound, Royal Giant, and P.E.K.K.A.
- Persistent opponent play history, estimated elixir, and approximate 4-card return-cycle tracking in `royal_ai/opponent_memory.py`.
- Screenshot advisor and JSON CLI output.

## Opponent memory
Call `OpponentMemory.start_match()` at match start, then call `record_play(card_name, time_remaining, cost, confidence)` only when a card play is positively identified. The tracker estimates elixir regeneration, remembers recent cards, and estimates which cards have not yet cycled back. Its elixir estimate is approximate: it depends on correct match timing and confirmed card costs.

## Card knowledge and limitations
The card reference is a snapshot, not a live feed. Matchup rules are strategic heuristics, not guaranteed counters; levels, evolutions, tower troops, support cards, and balance changes matter. The local combat simulator still uses simplified illustrative stats and does not simulate all 127 cards, evolutions, heroes, abilities, or official interactions. Unknown cards must not be treated as known.

## Screenshot analysis
Install OpenCV with `pip install opencv-python`, add cropped templates to `assets/card_templates/` and `assets/unit_templates/`, then run:
```bash
python -m royal_ai.vision_cli path/to/screenshot.png --json
python -m unittest discover -s tests -v
```
Timer OCR is optional and requires Tesseract plus pytesseract.

## Important
The project does not connect to, tap, drag in, or autonomously operate the official Clash Royale client. Screenshot recognition needs real templates and calibration. A screenshot cannot reveal the opponent's hidden hand or exact elixir; the memory tracker only estimates from positively observed plays and elapsed time.

## Sources
Card names, types, and elixir-cost snapshot: RoyaleTools, “Clash Royale cards”, stats snapshot dated Dec 2, 2026: https://www.royaletools.com/cards. Unofficial fan reference; not endorsed by Supercell.
