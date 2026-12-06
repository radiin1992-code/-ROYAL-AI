"""Train/export a small detector from a licensed YOLO-format dataset.

Training is kept CPU-friendly for the phone-only development workflow.
"""
import argparse
import json
from pathlib import Path
import shutil
import yaml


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


def validate_dataset(path):
    data_path = Path(path).resolve()
    if not data_path.is_file():
        raise SystemExit(f"Dataset YAML not found: {data_path}")
    data = yaml.safe_load(data_path.read_text(encoding="utf-8"))
    names = data.get("names")
    if isinstance(names, dict):
        names = [names[k] for k in sorted(names, key=lambda x: int(x))]
    if not isinstance(names, list) or len(names) < 100:
        raise SystemExit("Expected a complete arena class list (at least 100 classes).")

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

    normalized_yaml = data_path.parent / "royal_ai_normalized_data.yaml"
    normalized_yaml.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    print("Resolved training data:", data["train"])
    print("Resolved validation data:", data["val"])
    return names, normalized_yaml


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--output", default="models/royal_ai_detector")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--android-assets", default="android/app/src/main/assets")
    args = parser.parse_args()

    names, normalized_data = validate_dataset(args.data)
    from ultralytics import YOLO

    model = YOLO("yolo11n.pt")
    result = model.train(
        data=str(normalized_data),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        project=args.output,
        name="train",
        patience=5,
        workers=2,
        cache=False,
        fraction=0.25,
    )
    best = Path(result.save_dir) / "weights" / "best.pt"
    if not best.is_file():
        raise SystemExit("Training finished without best.pt")
    trained = YOLO(str(best))
    metrics = trained.val(data=str(normalized_data), imgsz=args.imgsz, device=args.device)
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
    (output / "validation.json").write_text(json.dumps(metrics.results_dict, indent=2), encoding="utf-8")
    print(f"Exported {output / 'royal_ai_detector.tflite'}")


if __name__ == "__main__":
    main()
