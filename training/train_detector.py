"""Train/export a small detector from a licensed YOLO-format dataset."""
import argparse
import json
from pathlib import Path
import shutil
import yaml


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
    for key in ("train", "val"):
        image_path = Path(data[key])
        if not image_path.is_absolute():
            image_path = (data_path.parent / image_path).resolve()
        if not image_path.exists():
            raise SystemExit(f"Missing {key} image path: {image_path}")
    return names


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

    names = validate_dataset(args.data)
    from ultralytics import YOLO

    model = YOLO("yolo11n.pt")
    result = model.train(
        data=str(Path(args.data).resolve()),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        project=args.output,
        name="train",
        patience=20,
        workers=4,
        cache=False,
    )
    best = Path(result.save_dir) / "weights" / "best.pt"
    if not best.is_file():
        raise SystemExit("Training finished without best.pt")
    trained = YOLO(str(best))
    metrics = trained.val(data=str(Path(args.data).resolve()), imgsz=args.imgsz, device=args.device)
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
