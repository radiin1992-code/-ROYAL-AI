"""Create labeled ROYAL AI visual templates from a clean screenshot crop.

Example:
  python tools/collect_template.py screenshot.png mega_knight --box 120,240,220,350 --kind unit
  python tools/collect_template.py screenshot.png hog_rider --box 20,800,120,950 --kind card

Coordinates are x1,y1,x2,y2 in source-image pixels. Do not crop UI labels,
damage numbers, selection glows, subtitles, or red/blue annotation overlays.
"""
import argparse
from pathlib import Path
import cv2


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("image")
    parser.add_argument("label")
    parser.add_argument("--box", required=True, help="x1,y1,x2,y2")
    parser.add_argument("--kind", choices=("card", "unit"), required=True)
    args = parser.parse_args()
    image = cv2.imread(args.image)
    if image is None:
        parser.error("Could not read screenshot")
    try:
        x1, y1, x2, y2 = [int(value) for value in args.box.split(",")]
    except Exception:
        parser.error("--box must be x1,y1,x2,y2")
    h, w = image.shape[:2]
    if not (0 <= x1 < x2 <= w and 0 <= y1 < y2 <= h):
        parser.error("Crop coordinates are outside the screenshot")
    crop = image[y1:y2, x1:x2]
    if crop.shape[0] < 24 or crop.shape[1] < 24:
        parser.error("Crop is too small; use a clear, tight crop")
    destination = Path("assets") / ("card_templates" if args.kind == "card" else "unit_templates")
    destination.mkdir(parents=True, exist_ok=True)
    output = destination / (args.label.lower().replace(" ", "_") + ".png")
    if output.exists():
        parser.error(f"{output} already exists; choose a different label or remove the old file")
    if not cv2.imwrite(str(output), crop):
        parser.error("Could not write template")
    print(f"Saved {output}")


if __name__ == "__main__":
    main()
