#!/usr/bin/env python3
"""Download pinned public YOLO weights and export float32 TFLite assets.

This is a build-time conversion only. It does not train models and does not
download or redistribute extracted game audio.
"""
from __future__ import annotations

import json
import shutil
import urllib.request
from pathlib import Path

from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "android" / "app" / "src" / "main" / "assets"
CACHE = ROOT / ".model-cache"

# Pin the exact upstream repository revision to keep builds reproducible.
UPSTREAM = "https://raw.githubusercontent.com/AndreNijman/CRBot/a01f654b915db65015ab9000b324a22bb93a3b99"
MODELS = {
    "troops": {
        "source": f"{UPSTREAM}/yolo_models/troops.pt",
        "target": "royal_ai_detector.tflite",
        "classes": "royal_ai_detector_classes.json",
    },
    "cards": {
        "source": f"{UPSTREAM}/yolo_models/cards.pt",
        "target": "royal_ai_hand_detector.tflite",
        "classes": "royal_ai_hand_classes.json",
    },
}


def download(url: str, target: Path, minimum_size: int = 1_000_000) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "ROYAL-AI-build/1.0"})
    with urllib.request.urlopen(request, timeout=180) as response, target.open("wb") as out:
        shutil.copyfileobj(response, out)
    if target.stat().st_size < minimum_size:
        raise RuntimeError(f"Downloaded file is unexpectedly small: {target}")


def export_one(key: str, config: dict) -> None:
    source = CACHE / f"{key}.pt"
    download(config["source"], source)
    model = YOLO(str(source))
    names = model.names
    if isinstance(names, dict):
        class_names = [str(names[index]) for index in sorted(names)]
    else:
        class_names = [str(value) for value in names]
    if any(not name.strip() for name in class_names):
        raise RuntimeError(f"{key} model contains an empty class label")
    if len({name.strip().casefold() for name in class_names}) != len(class_names):
        raise RuntimeError(f"{key} model contains duplicate class labels")
    minimum_classes = 50 if key == "troops" else 100
    if len(class_names) < minimum_classes:
        raise RuntimeError(
            f"{key} model has {len(class_names)} classes; at least "
            f"{minimum_classes} are required by the Android readiness gate"
        )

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

    ASSETS.mkdir(parents=True, exist_ok=True)
    destination = ASSETS / config["target"]
    shutil.copy2(tflite_path, destination)
    (ASSETS / config["classes"]).write_text(
        json.dumps(class_names, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    import numpy as np
    import tensorflow as tf

    interpreter = tf.lite.Interpreter(model_path=str(destination), num_threads=2)
    interpreter.allocate_tensors()
    inputs = interpreter.get_input_details()
    outputs = interpreter.get_output_details()
    if len(inputs) != 1 or len(outputs) != 1:
        raise RuntimeError(f"{key} export must have exactly one input and one output")
    input_shape = inputs[0]["shape"].tolist()
    output_shape = outputs[0]["shape"].tolist()
    input_dtype = np.dtype(inputs[0]["dtype"]).name
    output_dtype = np.dtype(outputs[0]["dtype"]).name
    if input_dtype != "float32" or output_dtype != "float32":
        raise RuntimeError(
            f"{key} export must use float32 tensors; "
            f"got input={input_dtype}, output={output_dtype}"
        )
    if len(input_shape) != 4 or input_shape[0] != 1:
        raise RuntimeError(f"{key} input tensor shape is not rank 4: {input_shape}")
    channels_first = input_shape[1] == 3 and input_shape[2] > 0 and input_shape[3] > 0
    channels_last = input_shape[3] == 3 and input_shape[1] > 0 and input_shape[2] > 0
    if not (channels_first or channels_last):
        raise RuntimeError(f"{key} input tensor must be NCHW or NHWC RGB: {input_shape}")
    if len(output_shape) != 3 or output_shape[0] != 1:
        raise RuntimeError(f"{key} output tensor shape is not YOLO rank 3: {output_shape}")
    class_count = len(class_names)
    if not any(dim in (4 + class_count, 5 + class_count) for dim in output_shape[1:]):
        raise RuntimeError(
            f"{key} output classes do not match label map ({class_count}): {output_shape}"
        )
    print(
        f"{key}: {len(class_names)} classes; input={input_shape}; "
        f"output={output_shape}; tflite={destination.stat().st_size} bytes"
    )


def main() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    license_path = ASSETS / "THIRD_PARTY_CRBOT_LICENSE.txt"
    download(f"{UPSTREAM}/LICENSE", license_path, minimum_size=500)
    for key, config in MODELS.items():
        export_one(key, config)
    print("Both TFLite models and class maps validated. No training was run.")


if __name__ == "__main__":
    main()
