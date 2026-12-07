"""Fetch labelled Clash Royale deployment-audio references for local research.

The source archive contains copyrighted Supercell audio. Files are downloaded
only to a git-ignored local cache; never commit or redistribute the audio.
This is a reference-data acquisition step, not a trained classifier.
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

SOURCE_REPOSITORY = "Henrylq/Clash-Royale-SFX"
SOURCE_COMMIT = "c2d7d67271113cb9fe3ad896d9d03dd7f49eed52"
TREE_URL = (
    "https://api.github.com/repos/" + SOURCE_REPOSITORY
    + "/git/trees/" + SOURCE_COMMIT + "?recursive=1"
)
RAW_URL = (
    "https://raw.githubusercontent.com/" + SOURCE_REPOSITORY
    + "/" + SOURCE_COMMIT + "/"
)
DEPLOY_EVENT = re.compile(r"(deploy|spawn|summon)", re.IGNORECASE)


def canonical_folder(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def select_references(tree: list[dict], catalog: dict, per_card: int = 4):
    """Select labelled deployment cues, preferring non-voice SFX."""
    cards = {
        canonical_folder(card["name"]): card["key"]
        for card in catalog["cards"] if card.get("playable_from_hand")
    }
    grouped: dict[str, list[dict]] = {}
    for entry in tree:
        path = entry.get("path", "")
        if entry.get("type") != "blob" or not path.startswith("Cards/"):
            continue
        parts = path.split("/")
        if len(parts) < 3 or not path.lower().endswith(".ogg"):
            continue
        card_key = cards.get(canonical_folder(parts[1]))
        if not card_key or not DEPLOY_EVENT.search(parts[-1]):
            continue
        name = parts[-1].lower()
        # Prefer actual deployment SFX over voice-only lines and evolution
        # variants; retain those only if there are no better samples.
        score = (
            2 if ("_vo_" in name or "voice" in name) else 0,
            1 if ("evo" in name or "evolution" in name or "hero" in name) else 0,
            len(path),
        )
        grouped.setdefault(card_key, []).append({
            "card": card_key, "path": path, "size": int(entry.get("size") or 0),
            "_score": score,
        })
    selected = []
    for card_key in sorted(grouped):
        items = sorted(grouped[card_key], key=lambda item: item["_score"])[:per_card]
        for item in items:
            item.pop("_score", None)
            selected.append(item)
    coverage = sorted(grouped)
    return selected, coverage


def fetch(url: str, retries: int = 3) -> bytes:
    error = None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(
                url, headers={"User-Agent": "ROYAL-AI-local-reference-fetcher/1.0"}
            )
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError) as exc:
            error = exc
            time.sleep(1.0 + attempt)
    raise RuntimeError(f"Unable to fetch {url}: {error}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=".audio-reference-cache")
    parser.add_argument("--catalog", default="assets/card_catalog.json")
    parser.add_argument("--per-card", type=int, default=4)
    args = parser.parse_args()
    if args.per_card < 1 or args.per_card > 12:
        raise SystemExit("--per-card must be between 1 and 12")

    catalog = json.loads(Path(args.catalog).read_text(encoding="utf-8"))
    tree_data = json.loads(fetch(TREE_URL).decode("utf-8"))
    if tree_data.get("truncated"):
        raise SystemExit("Source tree was truncated; refusing incomplete references")
    selected, coverage = select_references(tree_data.get("tree", []), catalog, args.per_card)
    if not selected:
        raise SystemExit("No card deployment-audio references matched the catalogue")

    destination = Path(args.out)
    destination.mkdir(parents=True, exist_ok=True)
    records = []
    for item in selected:
        relative = Path(item["path"])
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_file() or target.stat().st_size != item["size"]:
            data = fetch(RAW_URL + urllib.parse.quote(item["path"], safe="/"))
            if len(data) != item["size"]:
                raise RuntimeError(
                    f"Size mismatch for {item['path']}: expected {item['size']}, got {len(data)}"
                )
            target.write_bytes(data)
        records.append({
            "card": item["card"], "path": str(relative),
            "size": target.stat().st_size,
        })

    manifest = {
        "schema_version": 1,
        "source_repository": SOURCE_REPOSITORY,
        "source_commit": SOURCE_COMMIT,
        "source_notice": (
            "Audio is copyrighted by Supercell. Personal/non-commercial reference "
            "only; do not redistribute these files."
        ),
        "selected_file_count": len(records),
        "card_coverage": coverage,
        "cards_with_audio": len(coverage),
        "cards_without_deploy_audio": sorted(
            card["key"] for card in catalog["cards"]
            if card.get("playable_from_hand") and card["key"] not in coverage
        ),
        "files": records,
    }
    (destination / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Downloaded {len(records)} deployment-audio references for "
        f"{len(coverage)} of {catalog['playable_card_count']} playable cards "
        f"to {destination}"
    )


if __name__ == "__main__":
    main()
