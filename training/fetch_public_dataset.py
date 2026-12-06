"""Build a YOLO detection dataset from the public Clash Royale arena dataset.

Source: ``SudhishNeel/clash-royale-detection`` on Hugging Face (public, no
login, no API key). Frames are real-arena synthetic composites with real unit
cut-outs and pixel boxes, or the author's hand-graded crop tracks.

Only classes that map onto a ROYAL AI card key are written. Everything else is
dropped and reported, never relabelled.

The publisher's license field is ``other``: it is fan-made research data, so
the download requires ``--accept-license`` and the output must not be
redistributed as a model without checking the source terms.

Example:
    python training/fetch_public_dataset.py \
        --out datasets/public --limit 1500 --accept-license
"""
import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

# Allow running this file directly as well as importing it from the tests.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from royal_ai.opponent import canonical_card_for_unit  # noqa: E402

REPO = "https://huggingface.co/datasets/SudhishNeel/clash-royale-detection"
PARQUET = REPO + "/parquet/{config}/train/{shard}.parquet"
CLASSES = REPO + "/resolve/main/classes.txt"


def fetch_bytes(url, retries=3):
    import time

    last = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=120) as response:
                return response.read()
        except Exception as exc:  # pragma: no cover - network
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise SystemExit(f"Could not download {url}: {last}")


def load_class_names(text):
    return [line.strip() for line in str(text).splitlines() if line.strip()]


def build_class_map(names):
    """Map dataset class index -> canonical card key, dropping unmapped ones."""
    index_to_key = {}
    dropped = []
    for index, raw in enumerate(names):
        key = canonical_card_for_unit(raw) or canonical_card_for_unit(
            raw.replace("-", "_").replace(" ", "_")
        )
        if key:
            index_to_key[index] = key
        else:
            dropped.append(raw)
    keys = sorted(set(index_to_key.values()))
    lookup = {key: position for position, key in enumerate(keys)}
    remap = {index: lookup[key] for index, key in index_to_key.items()}
    return keys, remap, dropped


def split_for(image_id):
    digest = hashlib.sha256(str(image_id).encode("utf-8")).hexdigest()
    return "val" if int(digest[:8], 16) % 5 == 0 else "train"


def convert(rows, class_names, out_dir, limit):
    """Write images and YOLO labels; returns a report dict."""
    out = Path(out_dir)
    keys, remap, dropped = build_class_map(class_names)
    if not keys:
        raise SystemExit("No dataset class maps to a ROYAL AI card key.")

    written = 0
    boxes_written = 0
    skipped_boxes = 0
    empty = 0
    for row in rows:
        if limit and written >= limit:
            break
        image = row.get("image") or {}
        data = image.get("bytes")
        if not data:
            continue
        image_id = str(row.get("image_id") or f"row{written}")
        split = split_for(image_id)
        folder = out / "images" / split
        labels = out / "labels" / split
        folder.mkdir(parents=True, exist_ok=True)
        labels.mkdir(parents=True, exist_ok=True)
        name = image_id if image_id.lower().endswith((".jpg", ".jpeg", ".png")) else image_id + ".jpg"
        (folder / name).write_bytes(data)

        objects = row.get("objects") or {}
        bboxes = objects.get("bbox") or []
        categories = objects.get("category") or []
        width = float(row.get("width") or 0) or 568.0
        height = float(row.get("height") or 0) or 896.0
        lines = []
        for box, category in zip(bboxes, categories):
            key_index = remap.get(int(category))
            if key_index is None:
                skipped_boxes += 1
                continue
            x0, y0, x1, y1 = [float(value) for value in box]
            cx = (x0 + x1) / 2.0 / width
            cy = (y0 + y1) / 2.0 / height
            bw = abs(x1 - x0) / width
            bh = abs(y1 - y0) / height
            if not (0.0 <= cx <= 1.0 and 0.0 <= cy <= 1.0) or bw <= 0 or bh <= 0:
                skipped_boxes += 1
                continue
            lines.append(f"{key_index} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")
        (labels / (Path(name).stem + ".txt")).write_text("\n".join(lines), encoding="utf-8")
        boxes_written += len(lines)
        if not lines:
            empty += 1
        written += 1

    data_yaml = out / "data.yaml"
    import yaml

    data_yaml.write_text(yaml.safe_dump({
        "path": str(out.resolve()),
        "train": "images/train",
        "val": "images/val",
        "names": keys,
    }, sort_keys=False), encoding="utf-8")
    (out / "classes.txt").write_text("\n".join(keys), encoding="utf-8")
    report = {
        "source": REPO,
        "config": "synthetic_arena",
        "images": written,
        "boxes": boxes_written,
        "boxes_from_unmapped_classes": skipped_boxes,
        "images_without_boxes": empty,
        "classes": len(keys),
        "dropped_dataset_classes": dropped,
        "license": "dataset license field is 'other' - fan-made research data",
    }
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                     encoding="utf-8")
    return report


def iter_rows(parquet_path, batch_size=64):
    import pyarrow.parquet as pq

    handle = pq.ParquetFile(str(parquet_path))
    for batch in handle.iter_batches(batch_size=batch_size):
        for row in batch.to_pylist():
            yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="datasets/public")
    parser.add_argument("--config", default="synthetic_arena",
                        choices=("synthetic_arena", "crops", "crops_predicted"))
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--limit", type=int, default=1500,
                        help="Maximum images to write (0 = the whole shard).")
    parser.add_argument("--local-parquet", help="Use an already downloaded shard.")
    parser.add_argument("--accept-license", action="store_true",
                        help="Acknowledge the dataset licence before downloading.")
    args = parser.parse_args()

    if not args.accept_license:
        raise SystemExit(
            "The dataset licence field is 'other' (fan-made research data). "
            "Re-run with --accept-license after reading " + REPO
        )

    parquet_path = args.local_parquet
    if not parquet_path:
        url = PARQUET.format(config=args.config, shard=args.shard)
        target = Path(args.out) / ".cache" / f"{args.config}-{args.shard}.parquet"
        target.parent.mkdir(parents=True, exist_ok=True)
        print(f"Downloading {url}")
        target.write_bytes(fetch_bytes(url))
        parquet_path = str(target)

    class_names = load_class_names(fetch_bytes(CLASSES).decode("utf-8"))
    report = convert(iter_rows(parquet_path), class_names, args.out, args.limit)
    print(json.dumps({key: value for key, value in report.items()
                      if key != "dropped_dataset_classes"}, ensure_ascii=False))
    print(f"Dropped {len(report['dropped_dataset_classes'])} dataset classes "
          "with no ROYAL AI card key.")


if __name__ == "__main__":
    main()
