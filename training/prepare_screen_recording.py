"""Prepare a phone screen recording for annotation.

Samples battlefield frames and the four hand-card crops from a portrait match
recording. Card names are never guessed: ``hand_labels.csv`` ships with an
empty ``card_key`` column for a human to fill in.

Example:
    python training/prepare_screen_recording.py \
        --video match.mp4 --out datasets/match_01 --battle-start 60 \
        --interval 1
"""
import argparse
import csv
from pathlib import Path

import cv2

from royal_ai.observer import Layout


def _crop(image, region):
    h, w = image.shape[:2]
    x1, y1, x2, y2 = region
    return image[max(0, int(y1 * h)):min(h, int(y2 * h)),
                 max(0, int(x1 * w)):min(w, int(x2 * w))]


def hand_slot_crops(image, layout):
    h, w = image.shape[:2]
    top = max(0, int(layout.hand_rows[0] * h))
    bottom = min(h, int(layout.hand_rows[1] * h))
    crops = []
    for center in layout.hand_centers:
        left = max(0, int((center - layout.hand_half_width) * w))
        right = min(w, int((center + layout.hand_half_width) * w))
        crops.append(image[top:bottom, left:right])
    return crops


def prepare(video_path, out_dir, battle_start=0.0, interval=1.0, layout=None):
    out = Path(out_dir)
    frames_dir = out / "frames"
    hand_dir = out / "hand"
    frames_dir.mkdir(parents=True, exist_ok=True)
    hand_dir.mkdir(parents=True, exist_ok=True)
    layout = layout or Layout()

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise SystemExit(f"Could not open video: {video_path}")
    fps = capture.get(cv2.CAP_PROP_FPS) or 30.0
    if fps <= 0:
        raise SystemExit("Video reports no frame rate; re-encode it first.")
    step = max(1, int(round(fps * interval)))

    frame_rows = []
    hand_rows = []
    index = 0
    sampled = 0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        seconds = index / fps
        index += 1
        if seconds < battle_start:
            continue
        if (index - int(battle_start * fps)) % step:
            continue
        if frame.shape[0] < frame.shape[1]:
            capture.release()
            raise SystemExit("Expected a portrait recording (height > width).")
        stamp = f"{int(round(seconds * 1000)):08d}"
        arena = _crop(frame, layout.arena)
        if arena.size:
            name = f"frame_{stamp}.png"
            cv2.imwrite(str(frames_dir / name), arena)
            frame_rows.append((stamp, name))
        for slot, crop in enumerate(hand_slot_crops(frame, layout)):
            if not crop.size:
                continue
            name = f"hand_{stamp}_slot{slot}.png"
            cv2.imwrite(str(hand_dir / name), crop)
            hand_rows.append((stamp, slot, str(Path("hand") / name), ""))
        sampled += 1
    capture.release()

    with (out / "frames.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["timestamp_ms", "image"])
        writer.writerows(frame_rows)
    with (out / "hand_labels.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["timestamp_ms", "slot", "image", "card_key"])
        writer.writerows(hand_rows)
    return {"sampled_frames": sampled, "arena_frames": len(frame_rows),
            "hand_crops": len(hand_rows), "output": str(out)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--battle-start", type=float, default=0.0,
                        help="Seconds to skip before sampling battle frames.")
    parser.add_argument("--interval", type=float, default=1.0,
                        help="Seconds between sampled frames.")
    args = parser.parse_args()
    report = prepare(args.video, args.out, args.battle_start, args.interval)
    print(report)


if __name__ == "__main__":
    main()
