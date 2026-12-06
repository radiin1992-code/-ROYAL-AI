"""Train and export the battlefield unit detector as float32 TFLite.

The dataset must be a YOLO-format dataset whose class names map onto ROYAL AI
card keys. Class names are normalised with ``canonical_card_for_unit`` so the
exported manifest matches what ``OnDeviceVision.kt`` expects; an unmapped class
stops the run instead of being silently dropped.

Example:
    python training/train_detector.py \
        --data datasets/public/data.yaml --output models/royal_ai_detector \
        --epochs 40 --imgsz 640 --min-map50 0.25
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

# Allow running this file directly as well as importing it from the tests.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from royal_ai.opponent import canonical_card_for_unit  # noqa: E402


def canonical_classes(names):
    """Map dataset class names to canonical card keys.

    Returns (mapping, unmapped, collisions). ``mapping`` preserves the dataset
    index order so label ids stay valid after the rewrite.
    """
    mapping = []
    unmapped = []
    collisions = []
    seen = {}
    for index, raw in enumerate(names):
        key = canonical_card_for_unit(raw) or canonical_card_for_unit(
            str(raw).replace("-", "_").replace(" ", "_")
        )
        if not key:
            unmapped.append((index, raw))
            mapping.append(None)
            continue
        # Side-prefixed labels are intentionally merged; duplicate aliases
        # on the same side remain an error to avoid silently hiding bad data.
        if key in seen:
            previous = str(names[seen[key]]).lower()
            current = str(raw).lower()
            sides = (previous.startswith("ally_") and current.startswith("enemy_")) or (
                previous.startswith("enemy_") and current.startswith("ally_")
            )
            if not sides:
                collisions.append((seen[key], index, raw, key))
        else:
            seen[key] = index
        mapping.append(key)
    return mapping, unmapped, collisions


def remap_yolo_label_ids(source_yaml, mapping, classes):
    """Merge duplicate dataset classes and rewrite YOLO label IDs in-place."""
    import yaml

    data = yaml.safe_load(Path(source_yaml).read_text(encoding="utf-8"))
    root_value = data.get("path", Path(source_yaml).resolve().parent)
    root = Path(root_value)
    if not root.is_absolute():
        root = (Path(source_yaml).resolve().parent / root).resolve()
    class_to_new = {name: index for index, name in enumerate(classes)}
    old_to_new = {index: class_to_new[name] for index, name in enumerate(mapping)}
    for split in ("train", "val", "test"):
        value = data.get(split)
        if value is None:
            continue
        image_dir = Path(str(value))
        if not image_dir.is_absolute():
            image_dir = root / image_dir
        if image_dir.name == "images":
            label_dir = image_dir.parent / "labels"
        else:
            label_dir = image_dir.parent / "labels" / image_dir.name
        if not label_dir.exists():
            raise SystemExit(f"YOLO label directory not found for {split}: {label_dir}")
        for label_file in label_dir.rglob("*.txt"):
            rewritten = []
            for line in label_file.read_text(encoding="utf-8").splitlines():
                parts = line.split()
                if not parts:
                    continue
                old_id = int(parts[0])
                if old_id not in old_to_new:
                    raise SystemExit(f"Unknown class id {old_id} in {label_file}")
                parts[0] = str(old_to_new[old_id])
                rewritten.append(" ".join(parts))
            label_file.write_text("\\n".join(rewritten) + ("\\n" if rewritten else ""), encoding="utf-8")


def _load_names(path):
    import yaml

    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    names = data.get("names")
    if names is None:
        raise SystemExit("data.yaml has no 'names' entry")
    if isinstance(names, dict):
        names = [names[key] for key in sorted(names)]
    if not isinstance(names, list) or not names:
        raise SystemExit("data.yaml 'names' must be a non-empty list")
    return data, [str(name) for name in names]


def write_dataset_yaml(source_yaml, classes, destination):
    """Rewrite data.yaml with canonical class names, keeping dataset paths."""
    import yaml

    data, _ = _load_names(source_yaml)
    root = Path(source_yaml).resolve().parent
    resolved = {}
    for key in ("path", "train", "val", "test"):
        value = data.get(key)
        if value is None:
            continue
        value = str(value)
        if key == "path":
            resolved[key] = str((root / value).resolve()) if not Path(value).is_absolute() else value
        else:
            # Values are relative to 'path' in Ultralytics datasets.
            base = Path(resolved.get("path", root))
            resolved[key] = value if Path(value).is_absolute() else str((base / value).resolve())
    resolved["names"] = list(classes)
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(yaml.safe_dump(resolved, sort_keys=False, allow_unicode=True),
                           encoding="utf-8")
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, help="Path to a YOLO data.yaml")
    parser.add_argument("--output", default="models/royal_ai_detector")
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--imgsz", type=int, default=416)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--model", default="yolo11n.pt")
    parser.add_argument("--min-map50", type=float, default=0.25,
                        help="Abort without writing a model below this mAP50.")
    args = parser.parse_args()

    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)

    _, names = _load_names(args.data)
    mapping, unmapped, collisions = canonical_classes(names)
    if unmapped:
        listing = ", ".join(f"{index}:{name}" for index, name in unmapped)
        raise SystemExit(
            "These dataset classes have no ROYAL AI card key: " + listing +
            ". Add them to royal_ai/opponent.py before training."
        )
    classes = list(dict.fromkeys(mapping))
    remap_yolo_label_ids(args.data, mapping, classes)
    prepared = write_dataset_yaml(args.data, classes, output / "detector_dataset.yaml")

    from ultralytics import YOLO

    model = YOLO(args.model)
    result = model.train(
        data=str(prepared),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        project=str(output / "runs"),
        name="detector",
        patience=10,
        workers=2,
    )
    best = Path(result.save_dir) / "weights" / "best.pt"
    if not best.is_file():
        raise SystemExit("Training finished without best.pt")

    trained = YOLO(str(best))
    metrics = trained.val(data=str(prepared), imgsz=args.imgsz, device=args.device)
    results = dict(getattr(metrics, "results_dict", {}) or {})
    map50 = float(results.get("metrics/mAP50(B)", 0.0) or 0.0)
    if map50 < args.min_map50:
        raise SystemExit(
            f"mAP50 {map50:.3f} is below the {args.min_map50:.2f} gate; "
            "no model was written so the app keeps failing closed."
        )

    export_path = trained.export(format="tflite", imgsz=args.imgsz, half=False)
    shutil.copy2(export_path, output / "royal_ai_detector.tflite")
    (output / "royal_ai_detector_classes.json").write_text(
        json.dumps(classes, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    report = {
        "class_count": len(classes),
        "metrics": results,
        "map50": map50,
        "model": args.model,
        "image_size": args.imgsz,
        "epochs_requested": args.epochs,
        "source_dataset": str(Path(args.data).resolve()),
        "note": "Candidate only. Validate on held-out Redmi Note 11 footage "
                "before enabling live gestures.",
    }
    (output / "validation.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
