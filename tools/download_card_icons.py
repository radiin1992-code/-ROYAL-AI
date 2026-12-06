"""Download official fan-use card artwork into a reference-art folder.

Source: the public ``RoyaleAPI/cr-api-assets`` repository (``cards-150/``).
Every file is matched to a canonical ROYAL AI card key; keys that are not
playable from the hand are skipped. The artwork is copyrighted by its owners
and is used here only to recognise cards inside the game client.

Example:
    python tools/download_card_icons.py --out assets/card_art

Important: these full card icons are reference artwork, NOT calibrated in-game
hand-slot templates. Do not feed them directly to ScreenshotObserver; capture
actual in-match hand crops for that purpose.
"""
import argparse
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

LISTING = ("https://api.github.com/repos/RoyaleAPI/cr-api-assets/"
           "contents/cards-150?ref=master")
RAW = "https://raw.githubusercontent.com/RoyaleAPI/cr-api-assets/master/cards-150/{name}"


def canonical_key(value):
    value = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", str(value).strip())
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def playable_keys(catalog_path):
    catalog = json.loads(Path(catalog_path).read_text(encoding="utf-8"))
    return {canonical_key(card["key"]) for card in catalog["cards"]
            if card.get("playable_from_hand")}


def plan(listing, allowed):
    """Return ([(card_key, file_name)], skipped) for the remote listing."""
    selected = []
    skipped = []
    for entry in listing:
        name = entry.get("name") or ""
        if not name.lower().endswith(".png"):
            continue
        stem = name[:-4]
        # "-ev1"/"-ev2" are evolution card frames; the base art is what the
        # hand slot shows and what the classifier should learn.
        if re.search(r"-ev\d+$", stem) or stem.endswith("-hero"):
            skipped.append((stem, "variant"))
            continue
        key = canonical_key(stem)
        if key not in allowed:
            skipped.append((stem, "not playable from hand"))
            continue
        selected.append((key, name))
    return selected, skipped


def fetch(url, retries=3):
    last = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                return response.read()
        except urllib.error.URLError as exc:  # pragma: no cover - network
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise SystemExit(f"Could not download {url}: {last}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="assets/card_art")
    parser.add_argument("--catalog", default="assets/card_catalog.json")
    parser.add_argument("--height", type=int, default=108,
                        help="Template height in pixels; the observer searches "
                             "scales around this size on any screen density.")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    import cv2
    import numpy as np

    listing = json.loads(fetch(LISTING).decode("utf-8"))
    if not isinstance(listing, list):
        raise SystemExit("Unexpected GitHub listing response")
    selected, skipped = plan(listing, playable_keys(args.catalog))
    if args.limit:
        selected = selected[:args.limit]

    destination = Path(args.out)
    destination.mkdir(parents=True, exist_ok=True)
    written = []
    for key, name in selected:
        raw = fetch(RAW.format(name=name))
        image = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
        if image is None or image.size == 0:
            raise SystemExit(f"Downloaded {name} is not a decodable image")
        height = args.height
        width = max(1, int(round(image.shape[1] * height / image.shape[0])))
        resized = cv2.resize(image, (width, height), interpolation=cv2.INTER_AREA)
        target = destination / f"{key}.png"
        if not cv2.imwrite(str(target), resized):
            raise SystemExit(f"Could not write {target}")
        written.append(key)

    (destination / "provenance.json").write_text(json.dumps({
        "source": "https://github.com/RoyaleAPI/cr-api-assets (cards-150)",
        "license": "Card artwork belongs to Supercell; unofficial fan use only.",
        "artwork_files": written,
        "skipped": skipped,
        "template_height": args.height,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(written)} card artwork files to {destination}")
    print(f"Skipped {len(skipped)} listing entries")


if __name__ == "__main__":
    main()
