"""Command-line screenshot advisor.

Usage:
    python -m royal_ai.vision_cli path/to/screenshot.png
    python -m royal_ai.vision_cli path/to/screenshot.png --json
"""
import argparse
import json
from dataclasses import asdict

from .advisor import ScreenshotAdvisor


def analyze(path, advisor=None):
    advice = (advisor or ScreenshotAdvisor()).analyze(path)
    observation = advice.observation
    return {
        "recommendation": {
            "kind": advice.action.kind,
            "card": advice.action.card,
            "lane": advice.action.lane,
            "placement": advice.action.placement,
            "target": asdict(advice.target) if advice.target else None,
            "explanation": advice.explanation,
        },
        "observation": {
            "width": observation.width,
            "height": observation.height,
            "elixir_estimate": observation.elixir,
            "recognized_hand": list(observation.own_hand),
            "visible_units": [asdict(unit) for unit in observation.visible_units],
            "timer_seconds": observation.timer_seconds,
            "warnings": list(observation.warnings),
        },
        "automation": {
            "screen_control": False,
            "note": "This tool analyzes one supplied image and prints advice. It does not control the game."
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Analyze one landscape match screenshot and suggest a move.")
    parser.add_argument("screenshot", help="Path to a PNG/JPEG screenshot")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    args = parser.parse_args(argv)
    try:
        result = analyze(args.screenshot)
    except Exception as exc:
        parser.exit(2, f"Could not analyze screenshot: {exc}\n")
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    rec = result["recommendation"]
    print("ROYAL AI — SCREENSHOT ADVISOR")
    print(rec["explanation"])
    if rec["target"]:
        print("Suggested normalized target:", rec["target"])
    print("Recognized hand:", ", ".join(result["observation"]["recognized_hand"]) or "none")
    print("Elixir estimate:", result["observation"]["elixir_estimate"])
    for warning in result["observation"]["warnings"]:
        print("WARNING:", warning)


if __name__ == "__main__":
    main()
