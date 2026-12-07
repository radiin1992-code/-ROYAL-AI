"""Train/export a hand-card classifier from a Roboflow classification folder.

The dataset's class folders are normalized to ROYAL AI card keys. The
validation split is kept separate and metrics are written beside the TFLite
candidate. This produces a candidate model, not a guarantee of in-game
accuracy: held-out device recordings are still required.
"""
import argparse
import json
import re
import shutil
from pathlib import Path


ALIASES = {
    "lighhning": "lightning",
    "royale_giant": "royal_giant",
    "minipekka": "mini_pekka",
    "megaminion": "mega_minion",
    "infernodragon": "inferno_dragon",
    "infernotower": "inferno_tower",
    "goblinbarrel": "goblin_barrel",
    "goblindrill": "goblin_drill",
    "royalghost": "royal_ghost",
    "motherwitch": "mother_witch",
    "electrogiant": "electro_giant",
    "electrodragon": "electro_dragon",
    "electrospirit": "electro_spirit",
    "firecracker": "firecracker",
    "magicarcher": "magic_archer",
    "archerqueen": "archer_queen",
    "skeletonking": "skeleton_king",
    "mightyminer": "mighty_miner",
    "littleprince": "little_prince",
    "icewizard": "ice_wizard",
    "icegolem": "ice_golem",
    "darkprince": "dark_prince",
    "nightwitch": "night_witch",
    "flyingmachine": "flying_machine",
    "wallbreakers": "wall_breakers",
    "royalhogs": "royal_hogs",
    "skeletonarmy": "skeleton_army",
    "goblingang": "goblin_gang",
    "minionhorde": "minion_horde",
    "elitebarbarians": "elite_barbarians",
    "three_musketeers": "three_musketeers",
    "cannoncart": "cannon_cart",
    "barbarianbarrel": "barbarian_barrel",
}


def canonical_key(value):
    # Split CamelCase before lowercasing: e.g. MiniPekka -> mini_pekka.
    value = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", value.strip())
    key = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return ALIASES.get(key, key)


def normalize_dataset(source, destination, max_train_per_class=160, max_eval_per_class=40):
    source = Path(source).resolve()
    destination = Path(destination).resolve()
    train_name = "train"
    val_name = "valid" if (source / "valid").is_dir() else "val"
    test_name = "test" if (source / "test").is_dir() else None
    if not (source / train_name).is_dir() or not (source / val_name).is_dir():
        raise SystemExit(
            "Expected Roboflow classification folders train/ and valid/ (or val/)."
        )

    original_classes = sorted(p.name for p in (source / train_name).iterdir() if p.is_dir())
    val_classes = sorted(p.name for p in (source / val_name).iterdir() if p.is_dir())
    if len(original_classes) < 100:
        raise SystemExit(f"Only {len(original_classes)} classes found; expected at least 100.")
    # Roboflow folder exports may omit a rare class from validation/test when
    # that split has no examples for it. Keep the training split as the single
    # source of class-index truth and create empty folders for absent eval
    # classes. A class present only in eval cannot be learned, so fail clearly.
    extra_val = sorted(set(val_classes) - set(original_classes))
    if extra_val:
        raise SystemExit(
            "Validation contains classes absent from training: " + ", ".join(extra_val)
        )
    test_classes = []
    if test_name:
        test_classes = sorted(p.name for p in (source / test_name).iterdir() if p.is_dir())
        extra_test = sorted(set(test_classes) - set(original_classes))
        if extra_test:
            raise SystemExit(
                "Test contains classes absent from training: " + ", ".join(extra_test)
            )

    catalog_path = Path(__file__).resolve().parents[1] / "assets" / "card_catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    # The catalogue stores keys in kebab-case ("archer-queen") while the engine,
    # the embedded Android package and the exported class list all use
    # snake_case ("archer_queen"). Normalise both sides, otherwise every
    # multi-word card is rejected as "not a playable card key".
    playable_raw = [
        str(card["key"]) for card in catalog["cards"] if card.get("playable_from_hand")
    ]
    playable_keys = {canonical_key(key) for key in playable_raw}
    if len(playable_keys) != len(playable_raw):
        raise SystemExit("Catalogue playable keys collide after normalisation.")
    normalized = {}
    for original in original_classes:
        key = canonical_key(original)
        if key not in playable_keys:
            raise SystemExit(
                f"Dataset class '{original}' maps to '{key}', which is not a playable "
                "ROYAL AI card key. Add an explicit alias before training."
            )
        if key in normalized.values():
            raise SystemExit(f"Class normalization collision for '{original}' -> '{key}'.")
        normalized[original] = key

    if destination.exists():
        shutil.rmtree(destination)
    split_pairs = [("train", train_name), ("val", val_name)]
    if test_name:
        split_pairs.append(("test", test_name))
    for split, source_split in split_pairs:
        present = set(
            p.name for p in (source / source_split).iterdir() if p.is_dir()
        )
        for original, key in normalized.items():
            target = destination / split / key
            target.mkdir(parents=True, exist_ok=True)
            if original not in present:
                if split == "train":
                    raise SystemExit(f"Missing training class: {original}")
                continue
            files = sorted(
                p for p in (source / source_split / original).iterdir()
                if p.is_file()
            )
            if not files and split == "train":
                raise SystemExit(f"Empty training class: {original}")
            # Keep training balanced and CPU-bounded with deterministic sampling.
            limit = max_train_per_class if split == "train" else max_eval_per_class
            if limit > 0:
                files = files[:limit]
            for item in files:
                shutil.copy2(item, target / item.name)

    return sorted(normalized.values()), {
        "source_classes": original_classes,
        "canonical_classes": sorted(normalized.values()),
        "train_images": sum(1 for p in (destination / "train").rglob("*") if p.is_file()),
        "val_images": sum(1 for p in (destination / "val").rglob("*") if p.is_file()),
        "test_images": sum(1 for p in (destination / "test").rglob("*") if p.is_file()) if test_name else 0,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--output", default="models/royal_ai_hand_candidate")
    parser.add_argument("--epochs", type=int, default=25)
    parser.add_argument("--imgsz", type=int, default=192)
    parser.add_argument("--batch", type=int, default=32)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--max-train-per-class", type=int, default=160)
    parser.add_argument("--max-eval-per-class", type=int, default=40)
    args = parser.parse_args()
    if args.max_train_per_class < 0 or args.max_eval_per_class < 0:
        raise SystemExit("Per-class limits must be zero (unlimited) or positive.")

    output = Path(args.output).resolve()
    normalized_root = output / "normalized_dataset"
    classes, dataset_info = normalize_dataset(
        args.data, normalized_root,
        max_train_per_class=args.max_train_per_class,
        max_eval_per_class=args.max_eval_per_class,
    )

    from ultralytics import YOLO
    model = YOLO("yolo11n-cls.pt")
    result = model.train(
        data=str(normalized_root),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        project=str(output / "runs"),
        name="hand_classifier",
        patience=20,
        workers=4,
        cache=False,
        fliplr=0.0,
        flipud=0.0,
        degrees=8.0,
        translate=0.08,
        scale=0.18,
        hsv_h=0.015,
        hsv_s=0.35,
        hsv_v=0.25,
        seed=42,
        deterministic=True,
    )
    best = Path(result.save_dir) / "weights" / "best.pt"
    if not best.is_file():
        raise SystemExit("Training finished without best.pt")

    trained = YOLO(str(best))
    metrics = trained.val(data=str(normalized_root), split="val", imgsz=args.imgsz, device=args.device)
    test_metrics = trained.val(data=str(normalized_root), split="test", imgsz=args.imgsz, device=args.device) if (normalized_root / "test").is_dir() else metrics
    export_path = trained.export(format="tflite", imgsz=args.imgsz)

    output.mkdir(parents=True, exist_ok=True)
    shutil.copy2(export_path, output / "royal_ai_hand_classifier.tflite")
    (output / "royal_ai_hand_classes.json").write_text(
        json.dumps(classes, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    report = {
        "dataset": dataset_info,
        "class_count": len(classes),
        "validation": metrics.results_dict,
        "test": test_metrics.results_dict,
        "model": "YOLO11n-cls",
        "image_size": args.imgsz,
        "epochs_requested": args.epochs,
        "max_train_per_class": args.max_train_per_class,
        "max_eval_per_class": args.max_eval_per_class,
        "note": "Candidate only. Validate on unseen in-game hand crops before enabling live gestures.",
    }
    (output / "validation.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    shutil.rmtree(normalized_root)
    print(f"Exported {output / 'royal_ai_hand_classifier.tflite'}")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
