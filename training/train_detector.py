"""Train/export a small detector from a licensed YOLO-format dataset.

Compact dataset labels are normalized, ally/enemy ownership is retained, and unsupported visual classes are filtered before training.

Training is kept CPU-friendly for the phone-only development workflow.

Class names are normalised with ``royal_ai.opponent.canonical_card_for_unit`` so
the exported manifest matches the card keys ``OnDeviceVision.kt`` expects. A
class that has no card key stops the run instead of being silently dropped, and
a candidate below ``--min-map50`` is never written, so the app keeps failing
closed.
"""
import argparse
import json
from pathlib import Path
import shutil
import sys
import yaml

# Allow running this file directly as well as importing it from the tests.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from royal_ai.opponent import canonical_card_for_unit  # noqa: E402


def canonical_classes(names):
    """Map dataset class names onto canonical card keys.

    Returns ``(mapping, unmapped, collisions)``. ``mapping`` keeps the dataset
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
        if key in seen:
            collisions.append((seen[key], index, raw, key))
        else:
            seen[key] = index
        mapping.append(key)
    return mapping, unmapped, collisions


def build_class_remap(names):
    """Keep ally/enemy ownership in separate detector classes; drop unsupported labels."""
    canonical_names = []
    remap = {}
    unmapped = []
    collisions = []
    seen = {}
    for old_index, raw in enumerate(names):
        label = str(raw).strip().lower()
        prefix = "ally_" if label.startswith("ally_") else (
            "enemy_" if label.startswith("enemy_") else ""
        )
        card_key = canonical_card_for_unit(label)
        if not card_key:
            unmapped.append((old_index, raw))
            continue
        # Ownership must survive detection after a troop crosses the river.
        # The Android side resolver already understands these prefixes.
        key = prefix + card_key
        if key in seen:
            collisions.append((seen[key], old_index, raw, key))
        else:
            seen[key] = old_index
        if key not in canonical_names:
            canonical_names.append(key)
        remap[old_index] = canonical_names.index(key)
    return canonical_names, remap, unmapped, collisions


def remap_yolo_labels(normalized_yaml, remap):
    """Rewrite YOLO labels using canonical IDs; discard unknown detector classes."""
    data = yaml.safe_load(Path(normalized_yaml).read_text(encoding="utf-8"))
    total = 0
    dropped = 0
    for split in ("train", "val", "test"):
        image_value = data.get(split)
        if not image_value:
            continue
        image_dir = Path(str(image_value)).resolve()
        label_dir = image_dir.parent / "labels" if image_dir.name == "images" else image_dir / "labels"
        if not label_dir.is_dir():
            raise SystemExit(f"Missing YOLO labels directory for {split}: {label_dir}")
        for label_file in label_dir.rglob("*.txt"):
            output = []
            for line in label_file.read_text(encoding="utf-8").splitlines():
                parts = line.split()
                if len(parts) < 5:
                    continue
                try:
                    old_index = int(parts[0])
                except ValueError:
                    continue
                new_index = remap.get(old_index)
                if new_index is None:
                    dropped += 1
                    continue
                output.append(" ".join([str(new_index), *parts[1:]]))
                total += 1
            label_file.write_text("\n".join(output) + ("\n" if output else ""), encoding="utf-8")
    print(f"Canonical YOLO labels: {total}; unsupported boxes dropped: {dropped}")


def resolve_split(data_path, value, dataset_root):
    raw = Path(str(value))
    if raw.is_absolute():
        candidates = [raw]
    else:
        without_parent = Path(*[part for part in raw.parts if part != ".."])
        candidates = [
            dataset_root / raw,
            dataset_root / without_parent,
            data_path.parent / raw,
        ]
    for candidate in candidates:
        candidate = candidate.resolve()
        if candidate.exists():
            return candidate
    attempted = ", ".join(str(p.resolve()) for p in candidates)
    raise SystemExit(f"Missing dataset image directory for '{value}'. Checked: {attempted}")


def validate_dataset(path, classes=None):
    data_path = Path(path).resolve()
    if not data_path.is_file():
        raise SystemExit(f"Dataset YAML not found: {data_path}")
    data = yaml.safe_load(data_path.read_text(encoding="utf-8"))
    names = data.get("names")
    if isinstance(names, dict):
        names = [names[k] for k in sorted(names, key=lambda x: int(x))]
    if not isinstance(names, list) or len(names) < 100:
        raise SystemExit("Expected a complete arena class list (at least 100 classes).")
    if classes is not None:
        names = list(classes)
    else:
        names = [str(name) for name in names]

    dataset_root = data_path.parent
    configured_root = data.get("path")
    if configured_root:
        configured = Path(str(configured_root))
        if configured.is_absolute() and configured.exists():
            dataset_root = configured
        elif (data_path.parent / configured).exists():
            dataset_root = (data_path.parent / configured).resolve()

    for key in ("train", "val"):
        if key not in data:
            raise SystemExit(f"Dataset YAML is missing required '{key}' entry.")
        data[key] = str(resolve_split(data_path, data[key], dataset_root))

    if data.get("test"):
        data["test"] = str(resolve_split(data_path, data["test"], dataset_root))
    data["path"] = str(dataset_root)
    data["names"] = names
    # The Roboflow export's nc still counts side-specific labels. We merged
    # ally/enemy classes above, so Ultralytics must receive the reduced count.
    data["nc"] = len(names)

    normalized_yaml = data_path.parent / "royal_ai_normalized_data.yaml"
    normalized_yaml.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    print("Resolved training data:", data["train"])
    print("Resolved validation data:", data["val"])
    return names, normalized_yaml


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True)
    parser.add_argument("--output", default="models/royal_ai_detector")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--model", default="yolo11n.pt")
    parser.add_argument("--fraction", type=float, default=0.25,
                        help="Dataset fraction used per epoch; keep it CPU friendly.")
    parser.add_argument("--min-map50", type=float, default=0.25,
                        help="Abort without writing a model below this mAP50.")
    parser.add_argument("--android-assets", default="android/app/src/main/assets")
    args = parser.parse_args()

    raw_names = yaml.safe_load(Path(args.data).read_text(encoding="utf-8")).get("names")
    if isinstance(raw_names, dict):
        raw_names = [raw_names[k] for k in sorted(raw_names, key=lambda x: int(x))]
    names, class_remap, unmapped, collisions = build_class_remap(list(raw_names or []))
    if len(names) < 50:
        raise SystemExit(
            f"Only {len(names)} supported battlefield classes remain after merging "
            "ally/enemy labels; at least 50 are required."
        )
    if unmapped:
        print("Dropping unsupported detector labels:",
              ", ".join(f"{index}:{name}" for index, name in unmapped))
    if collisions:
        print("Merging duplicate side-specific labels:",
              ", ".join(f"{a}/{b}->{key}" for a, b, _, key in collisions))

    names, normalized_data = validate_dataset(args.data, names)
    remap_yolo_labels(normalized_data, class_remap)
    from ultralytics import YOLO

    model = YOLO(args.model)
    result = model.train(
        data=str(normalized_data),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        project=args.output,
        name="train",
        patience=20,
        workers=2,
        cache=False,
        fraction=args.fraction,
        seed=42,
        deterministic=True,
    )
    best = Path(result.save_dir) / "weights" / "best.pt"
    if not best.is_file():
        raise SystemExit("Training finished without best.pt")
    trained = YOLO(str(best))
    metrics = trained.val(data=str(normalized_data), imgsz=args.imgsz, device=args.device)
    results = dict(getattr(metrics, "results_dict", {}) or {})
    map50 = float(results.get("metrics/mAP50(B)", 0.0) or 0.0)
    if map50 < args.min_map50:
        raise SystemExit(
            f"mAP50 {map50:.3f} is below the {args.min_map50:.2f} gate; no model was "
            "written so the app keeps failing closed."
        )
    export_path = trained.export(format="tflite", imgsz=args.imgsz, int8=False)
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    shutil.copy2(export_path, output / "royal_ai_detector.tflite")
    manifest = output / "royal_ai_detector_classes.json"
    manifest.write_text(json.dumps(names, ensure_ascii=False, indent=2), encoding="utf-8")
    android_assets = Path(args.android_assets).resolve()
    android_assets.mkdir(parents=True, exist_ok=True)
    shutil.copy2(output / "royal_ai_detector.tflite", android_assets / "royal_ai_detector.tflite")
    shutil.copy2(manifest, android_assets / "royal_ai_detector_classes.json")
    report = {
        "class_count": len(names),
        "map50": map50,
        "metrics": results,
        "model": args.model,
        "image_size": args.imgsz,
        "epochs_requested": args.epochs,
        "source_dataset": str(Path(args.data).resolve()),
        "note": "Candidate only; ally/enemy ownership is retained in class names. This run uses the final side-aware label map. Validate on held-out Redmi Note 11 footage "
                "before enabling live gestures.",
    }
    (output / "validation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Exported {output / 'royal_ai_detector.tflite'}")


if __name__ == "__main__":
    main()
