"""Prepare Clash Royale screen recordings for ROYAL AI dataset annotation.

This tool does NOT invent card labels. It extracts battle frames and the four
visible hand slots into a reviewable folder so each crop can be labeled before
training. It accepts portrait recordings and normalizes coordinates.
"""
import argparse
import csv
import json
from pathlib import Path

import cv2


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", required=True, help="Input screen recording")
    parser.add_argument("--out", default="datasets/from_video")
    parser.add_argument("--battle-start", type=float, default=0.0,
                        help="Seconds before which lobby/deck screens are ignored")
    parser.add_argument("--interval", type=float, default=1.0,
                        help="Seconds between sampled battle frames")
    parser.add_argument("--hand-top", type=float, default=0.865,
                        help="Top of hand ROI as fraction of frame height")
    parser.add_argument("--hand-bottom", type=float, default=0.955,
                        help="Bottom of hand ROI as fraction of frame height")
    args = parser.parse_args()

    source = Path(args.video)
    if not source.is_file():
        raise SystemExit(f"Video not found: {source}")
    if args.interval <= 0 or not (0 <= args.hand_top < args.hand_bottom <= 1):
        raise SystemExit("Invalid interval or hand ROI fractions")

    cap = cv2.VideoCapture(str(source))
    if not cap.isOpened():
        raise SystemExit("Could not open video")
    fps = cap.get(cv2.CAP_PROP_FPS)
    count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    duration = count / fps if fps else 0
    if not fps or width < 200 or height < 300:
        raise SystemExit("Video metadata is invalid or resolution is too small")

    root = Path(args.out)
    battle_dir = root / "battle_frames"
    hand_dir = root / "hand_crops"
    battle_dir.mkdir(parents=True, exist_ok=True)
    hand_dir.mkdir(parents=True, exist_ok=True)

    # Match the exact calibrated card centers and width used by OnDeviceVision.
    # This keeps training crops aligned with the four runtime hand slots.
    centers = [0.311, 0.498, 0.687, 0.875]
    half_width = 0.080
    y1, y2 = int(height * args.hand_top), int(height * args.hand_bottom)
    records = []
    sample_times = []
    t = max(0.0, args.battle_start)
    while t < duration:
        sample_times.append(t)
        t += args.interval

    for index, seconds in enumerate(sample_times):
        cap.set(cv2.CAP_PROP_POS_MSEC, seconds * 1000)
        ok, frame = cap.read()
        if not ok:
            continue
        stamp = f"{seconds:08.2f}".replace(".", "_")
        frame_name = f"battle_{stamp}.jpg"
        cv2.imwrite(str(battle_dir / frame_name), frame,
                    [cv2.IMWRITE_JPEG_QUALITY, 92])
        records.append({
            "seconds": round(seconds, 3),
            "battle_frame": f"battle_frames/{frame_name}",
            "hand_crops": [],
            "labels_verified": False,
        })
        for slot in range(4):
            x1 = int(width * (centers[slot] - half_width))
            x2 = int(width * (centers[slot] + half_width))
            crop = frame[y1:y2, x1:x2]
            crop_name = f"t{stamp}_slot{slot + 1}.jpg"
            cv2.imwrite(str(hand_dir / crop_name), crop,
                        [cv2.IMWRITE_JPEG_QUALITY, 95])
            records[-1]["hand_crops"].append(f"hand_crops/{crop_name}")

    cap.release()
    manifest = {
        "source_file": source.name,
        "duration_seconds": round(duration, 3),
        "fps": fps,
        "resolution": [width, height],
        "battle_start_seconds": args.battle_start,
        "sample_interval_seconds": args.interval,
        "hand_roi_y_fraction": [args.hand_top, args.hand_bottom],
        "note": "No class labels are inferred. Review every crop and add verified labels before training.",
        "samples": records,
    }
    (root / "video_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8")
    with (root / "hand_labels.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["image", "slot", "card_key", "verified"])
        for record in records:
            for slot, crop in enumerate(record["hand_crops"], 1):
                writer.writerow([crop, slot, "", "no"])
    print(f"Extracted {len(records)} battle frames and {len(records) * 4} hand crops")
    print(f"Review labels in {root / 'hand_labels.csv'}")


if __name__ == "__main__":
    main()
