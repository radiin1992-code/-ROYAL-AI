#!/usr/bin/env python3
"""Reproducibly export pinned CRBot checkpoints to validated Android TFLite assets.

This is checkpoint conversion, not training. Every exported artifact receives
a provenance record, SHA-256 digest, tensor contract, and smoke-inference check.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "android" / "app" / "src" / "main" / "assets"
CACHE = ROOT / ".model-cache"
UPSTREAM_REVISION = "a01f654b915db65015ab9000b324a22bb93a3b99"
UPSTREAM = f"https://raw.githubusercontent.com/AndreNijman/CRBot/{UPSTREAM_REVISION}"
LICENSE_URL = f"{UPSTREAM}/LICENSE"
MANIFEST_PATH = ASSETS / "royal_ai_model_manifest.json"

MODELS = {
    "troops": {
        "source": f"{UPSTREAM}/yolo_models/troops.pt",
        "target": "royal_ai_detector.tflite",
        "classes": "royal_ai_detector_classes.json",
        "minimum_classes": 50,
        "task": "battlefield troop detection; not a tower-HP model",
    },
    "towers": {
        "source": f"{UPSTREAM}/yolo_models/towers.pt",
        "target": "royal_ai_tower_detector.tflite",
        "classes": "royal_ai_tower_classes.json",
        "minimum_classes": 1,
        "task": "tower-object detection; no tower HP estimation",
    },
    "cards": {
        "source": f"{UPSTREAM}/yolo_models/cards.pt",
        "target": "royal_ai_hand_detector.tflite",
        "classes": "royal_ai_hand_classes.json",
        "minimum_classes": 100,
        "task": "four-card hand detection",
    },
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url: str, target: Path, minimum_size: int = 1_000_000) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_file() and target.stat().st_size >= minimum_size:
        return
    request = urllib.request.Request(url, headers={"User-Agent": "ROYAL-AI-build/2.0"})
    with urllib.request.urlopen(request, timeout=180) as response, target.open("wb") as out:
        shutil.copyfileobj(response, out)
    if target.stat().st_size < minimum_size:
        raise RuntimeError(f"Downloaded file is unexpectedly small: {target}")


def load_manifest() -> dict:
    try:
        value = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        return value if value.get("schema_version") == 1 else {}
    except (OSError, ValueError, TypeError):
        return {}


def runtime_labels(key: str, raw_labels: list[str]) -> list[str]:
    if key != "cards":
        return raw_labels

    # Hand labels are canonicalized at build time so Android never has to guess
    # whether an upstream label such as "hog rider" or "hog_rider" is playable.
    sys.path.insert(0, str(ROOT))
    from royal_ai.cards import CARDS
    from royal_ai.opponent import canonical_card_for_unit

    mapped = [canonical_card_for_unit(label) for label in raw_labels]
    # The upstream detector includes one explicit "mystery-card" placeholder
    # class. Preserve its class index with a non-playable sentinel; the runtime
    # policy will not find it in CARDS and therefore cannot issue a placement.
    mapped = [
        canonical if canonical is not None else (
            "unknown_card" if str(raw).strip().lower().replace("-", "_") == "mystery_card"
            else None
        )
        for raw, canonical in zip(raw_labels, mapped)
    ]
    unknown = [raw for raw, canonical in zip(raw_labels, mapped) if canonical is None]
    if unknown:
        raise RuntimeError(
            "Hand model has labels that do not map to the card catalogue: "
            + ", ".join(unknown[:20])
        )
    from royal_ai.knowledge import CARD_CATALOG
    invalid = [
        raw for raw, canonical in zip(raw_labels, mapped)
        if canonical != "unknown_card" and canonical not in CARD_CATALOG and canonical not in CARDS
    ]
    if invalid:
        raise RuntimeError(
            "Hand model labels map outside the canonical card catalogue: "
            + ", ".join(invalid[:20])
        )
    # A detector can contain multiple visual classes for one playable card
    # (for example alternate/evolution artwork). Android requires unique label
    # strings, while the duplicate class must never become a second playable
    # hand card. Keep the first canonical mapping and preserve later class
    # indices with unique, deliberately non-playable sentinels.
    seen = {}
    for index, (raw, canonical) in enumerate(zip(raw_labels, mapped)):
        if canonical in seen:
            mapped[index] = f"unknown_card_duplicate_{index}"
            print(
                f"Hand model label {raw!r} duplicates canonical card "
                f"{canonical!r} from {seen[canonical]!r}; "
                "preserving this class as a non-playable sentinel"
            )
        else:
            seen[canonical] = raw
    return mapped


def validate_tflite(path: Path, class_count: int) -> dict:
    import numpy as np
    import tensorflow as tf

    interpreter = tf.lite.Interpreter(model_path=str(path), num_threads=2)
    interpreter.allocate_tensors()
    inputs = interpreter.get_input_details()
    outputs = interpreter.get_output_details()
    if len(inputs) != 1 or len(outputs) != 1:
        raise RuntimeError("TFLite model must have exactly one input and one output")

    input_shape = [int(value) for value in inputs[0]["shape"].tolist()]
    output_shape = [int(value) for value in outputs[0]["shape"].tolist()]
    input_dtype = np.dtype(inputs[0]["dtype"]).name
    output_dtype = np.dtype(outputs[0]["dtype"]).name
    if input_dtype != "float32" or output_dtype != "float32":
        raise RuntimeError(
            f"TFLite model must use float32 tensors; got {input_dtype} -> {output_dtype}"
        )
    if len(input_shape) != 4 or input_shape[0] != 1:
        raise RuntimeError(f"Input tensor must be batch-one rank 4: {input_shape}")
    channels_first = input_shape[1] == 3 and input_shape[2] > 0 and input_shape[3] > 0
    channels_last = input_shape[3] == 3 and input_shape[1] > 0 and input_shape[2] > 0
    if not (channels_first or channels_last):
        raise RuntimeError(f"Input tensor must be NCHW or NHWC RGB: {input_shape}")
    if len(output_shape) != 3 or output_shape[0] != 1:
        raise RuntimeError(f"YOLO output tensor must be rank 3: {output_shape}")
    if not any(dim in (4 + class_count, 5 + class_count) for dim in output_shape[1:]):
        raise RuntimeError(
            f"Output dimensions do not match {class_count} labels: {output_shape}"
        )

    # Execute one real interpreter invocation to catch malformed/unsupported
    # TFLite graphs before the APK is assembled.
    sample = np.zeros(input_shape, dtype=np.float32)
    interpreter.set_tensor(inputs[0]["index"], sample)
    interpreter.invoke()
    output = interpreter.get_tensor(outputs[0]["index"])
    if list(output.shape) != output_shape or not np.isfinite(output).all():
        raise RuntimeError("TFLite smoke inference returned invalid shape or non-finite values")

    return {
        "input_shape": input_shape,
        "output_shape": output_shape,
        "input_dtype": input_dtype,
        "output_dtype": output_dtype,
        "layout": "NCHW" if channels_first else "NHWC",
        "smoke_inference": "passed",
    }


def export_one(key: str, config: dict, manifest: dict, license_sha256: str) -> dict:
    from ultralytics import YOLO

    source = CACHE / f"{key}.pt"
    download(config["source"], source)
    source_sha = sha256_file(source)
    model = YOLO(str(source))
    names = model.names
    if isinstance(names, dict):
        raw_labels = [str(names[index]).strip() for index in sorted(names)]
    else:
        raw_labels = [str(value).strip() for value in names]
    if not raw_labels or any(not name for name in raw_labels):
        raise RuntimeError(f"{key} model contains empty or missing class labels")
    if len({name.casefold() for name in raw_labels}) != len(raw_labels):
        raise RuntimeError(f"{key} model contains duplicate raw class labels")
    if len(raw_labels) < config["minimum_classes"]:
        raise RuntimeError(
            f"{key} model has {len(raw_labels)} classes; "
            f"{config['minimum_classes']} are required"
        )

    labels = runtime_labels(key, raw_labels)
    ASSETS.mkdir(parents=True, exist_ok=True)
    destination = ASSETS / config["target"]
    labels_path = ASSETS / config["classes"]

    previous = load_manifest().get("models", {}).get(key, {})
    if (
        destination.is_file()
        and labels_path.is_file()
        and previous.get("checkpoint_sha256") == source_sha
        and previous.get("model_sha256") == sha256_file(destination)
        and previous.get("labels_sha256") == sha256_file(labels_path)
    ):
        tensor_info = validate_tflite(destination, len(labels))
        print(f"{key}: cached export validated ({destination.stat().st_size} bytes)")
    else:
        exported = model.export(
            format="tflite",
            imgsz=640,
            half=False,
            int8=False,
            nms=False,
            batch=1,
            device="cpu",
        )
        exported_path = Path(str(exported))
        candidates = [exported_path] if exported_path.is_file() else list(exported_path.rglob("*.tflite"))
        if not candidates:
            candidates = list(source.parent.rglob("*.tflite"))
        if not candidates:
            raise RuntimeError(f"Ultralytics did not produce a TFLite file for {key}")
        tflite_path = max(candidates, key=lambda item: item.stat().st_size)
        if tflite_path.stat().st_size < 500_000:
            raise RuntimeError(f"Exported {key} model is unexpectedly small")
        shutil.copy2(tflite_path, destination)
        labels_path.write_text(
            json.dumps(labels, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        tensor_info = validate_tflite(destination, len(labels))

    entry = {
        "source_url": config["source"],
        "source_revision": UPSTREAM_REVISION,
        "source_license": "MIT",
        "source_license_sha256": license_sha256,
        "checkpoint_sha256": source_sha,
        "model_file": config["target"],
        "model_sha256": sha256_file(destination),
        "labels_file": config["classes"],
        "labels_sha256": sha256_file(labels_path),
        "raw_class_count": len(raw_labels),
        "runtime_class_count": len(labels),
        "raw_labels": raw_labels,
        "task": config["task"],
        "preprocessing": "RGB float32 / 255, 640px letterbox",
        "decoder": "YOLOv5 objectness or YOLOv8/11 class-score layout",
        **tensor_info,
    }
    manifest.setdefault("models", {})[key] = entry
    manifest["schema_version"] = 1
    manifest["upstream_revision"] = UPSTREAM_REVISION
    manifest["license_file"] = "THIRD_PARTY_CRBOT_LICENSE.txt"
    manifest["license_sha256"] = license_sha256
    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"{key}: {len(labels)} runtime classes; input={tensor_info['input_shape']}; "
        f"output={tensor_info['output_shape']}; smoke inference passed"
    )
    return entry


def main() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    license_path = ASSETS / "THIRD_PARTY_CRBOT_LICENSE.txt"
    download(LICENSE_URL, license_path, minimum_size=500)
    license_sha = sha256_file(license_path)
    license_text = license_path.read_text(encoding="utf-8")
    if "MIT License" not in license_text or "Copyright (c) 2025 Brody" not in license_text:
        raise RuntimeError("Pinned CRBot license text did not match the reviewed MIT license")

    manifest = load_manifest()
    for key, config in MODELS.items():
        export_one(key, config, manifest, license_sha)
    print("All three TFLite models, class maps, provenance hashes and smoke inferences validated.")
    print("This workflow converts upstream checkpoints; it does not train or certify game accuracy.")


if __name__ == "__main__":
    main()
