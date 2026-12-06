"""Train/export a hand-card image classifier from labeled crop folders.

Expected structure:
  card_crops/train/<card-key>/*.jpg
  card_crops/val/<card-key>/*.jpg
Each folder name must match the canonical card key used by ROYAL AI.
"""
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--output", default="models/royal_ai_hand_classifier")
    parser.add_argument("--epochs", type=int, default=80)
    parser.add_argument("--imgsz", type=int, default=224)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--android-assets", default="android/app/src/main/assets")
    args = parser.parse_args()

    root = Path(args.data).resolve()
    for split in ("train", "val"):
        if not (root / split).is_dir():
            raise SystemExit(f"Missing crop split: {root / split}")
    classes = sorted(p.name for p in (root / "train").iterdir() if p.is_dir())
    val_classes = sorted(p.name for p in (root / "val").iterdir() if p.is_dir())
    if len(classes) < 100:
        raise SystemExit("Expected at least 100 card classes; full-card coverage is required.")
    if classes != val_classes:
        raise SystemExit("Train and validation class folders must match exactly.")
    for split in ("train", "val"):
        empty = [name for name in classes if not any((root / split / name).glob("*"))]
        if empty:
            raise SystemExit(f"Empty {split} classes: {', '.join(empty[:10])}")

    from ultralytics import YOLO

    model = YOLO("yolo11n-cls.pt")
    result = model.train(
        data=str(root),
        epochs=args.epochs,
        imgsz=args.imgsz,
        device=args.device,
        project=args.output,
        name="train",
        patience=15,
        workers=4,
    )
    best = Path(result.save_dir) / "weights" / "best.pt"
    if not best.is_file():
        raise SystemExit("Training finished without best.pt")
    trained = YOLO(str(best))
    trained.val(data=str(root), imgsz=args.imgsz, device=args.device)
    export_path = trained.export(format="tflite", imgsz=args.imgsz)
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    import shutil
    shutil.copy2(export_path, output / "royal_ai_hand_classifier.tflite")
    manifest = output / "royal_ai_hand_classes.json"
    manifest.write_text(json.dumps(classes, indent=2), encoding="utf-8")
    android_assets = Path(args.android_assets).resolve()
    android_assets.mkdir(parents=True, exist_ok=True)
    shutil.copy2(output / "royal_ai_hand_classifier.tflite", android_assets / "royal_ai_hand_classifier.tflite")
    shutil.copy2(manifest, android_assets / "royal_ai_hand_classes.json")
    print(f"Exported {output / 'royal_ai_hand_classifier.tflite'}")


if __name__ == "__main__":
    main()
