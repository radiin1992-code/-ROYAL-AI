"""Temporal association for consecutive live screenshot detections.

Coordinates are normalized to the screenshot. Unknown/missing coordinates are
never replaced with guessed positions; such observations remain untracked.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Any


@dataclass
class _Track:
    track_id: int
    name: str
    side: str
    lane: str
    x: float
    y: float
    first_seen: float
    last_seen: float
    confidence: float
    velocity_x: float = 0.0
    velocity_y: float = 0.0
    velocity_initialized: bool = False


class ObjectTracker:
    """Greedy one-to-one nearest-neighbour tracker for short frame intervals."""

    def __init__(self, *, max_distance: float = 0.16, max_age: float = 1.8):
        if not 0.0 < max_distance <= 1.0 or max_age <= 0.0:
            raise ValueError("max_distance and max_age must be positive normalized limits")
        self.max_distance = float(max_distance)
        self.max_age = float(max_age)
        self._tracks: dict[int, _Track] = {}
        self._next_id = 1

    def reset(self) -> None:
        self._tracks.clear()
        self._next_id = 1

    @staticmethod
    def _position(item: dict[str, Any]) -> tuple[float, float] | None:
        try:
            x, y = float(item["screen_x"]), float(item["screen_y"])
        except (KeyError, TypeError, ValueError):
            return None
        if not math.isfinite(x) or not math.isfinite(y) or not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
            return None
        return x, y

    def update(self, detections: list[dict[str, Any]], now: float | None = None) -> list[dict[str, Any]]:
        timestamp = time.monotonic() if now is None else float(now)
        if not math.isfinite(timestamp):
            raise ValueError("tracker timestamp must be finite")
        self._tracks = {
            key: track for key, track in self._tracks.items()
            if 0.0 <= timestamp - track.last_seen <= self.max_age
        }
        candidates = []
        normalized: list[tuple[dict[str, Any], tuple[float, float] | None]] = []
        for raw in detections or []:
            item = dict(raw)
            pos = self._position(item)
            normalized.append((item, pos))
            if pos is None:
                continue
            name = str(item.get("name") or "UNKNOWN").strip().lower()
            side = str(item.get("side") or "UNKNOWN").strip().lower()
            lane = str(item.get("lane") or "UNKNOWN").strip().lower()
            for track in self._tracks.values():
                if (track.name, track.side, track.lane) != (name, side, lane):
                    continue
                distance = math.hypot(pos[0] - track.x, pos[1] - track.y)
                if distance <= self.max_distance:
                    candidates.append((distance, track.track_id, id(item), item, pos, track))
        candidates.sort(key=lambda row: row[0])
        used_tracks: set[int] = set()
        used_items: set[int] = set()
        matches: dict[int, tuple[_Track, tuple[float, float]]] = {}
        for _, track_id, item_id, item, pos, track in candidates:
            if track_id in used_tracks or item_id in used_items:
                continue
            used_tracks.add(track_id)
            used_items.add(item_id)
            matches[item_id] = (track, pos)

        output = []
        seen_ids = set()
        for item, pos in normalized:
            item_id = id(item)
            if pos is None:
                item.update({"track_id": None, "tracking_status": "unknown",
                             "velocity_x": None, "velocity_y": None,
                             "direction": "unknown"})
                output.append(item)
                continue
            x, y = pos
            confidence = item.get("confidence")
            try:
                confidence = float(confidence)
            except (TypeError, ValueError):
                confidence = 0.0
            confidence = max(0.0, min(1.0, confidence)) if math.isfinite(confidence) else 0.0
            if item_id in matches:
                track, _ = matches[item_id]
                elapsed = timestamp - track.last_seen
                previous_x, previous_y = track.x, track.y
                if elapsed <= 0:
                    vx, vy = track.velocity_x, track.velocity_y
                else:
                    instant_vx = (x - previous_x) / elapsed
                    instant_vy = (y - previous_y) / elapsed
                    if track.velocity_initialized:
                        # Smooth detector jitter without delaying the first
                        # measured movement vector.
                        vx = 0.35 * instant_vx + 0.65 * track.velocity_x
                        vy = 0.35 * instant_vy + 0.65 * track.velocity_y
                    else:
                        vx, vy = instant_vx, instant_vy
                    track.velocity_x = vx
                    track.velocity_y = vy
                    track.velocity_initialized = True
                distance = math.hypot(x - previous_x, y - previous_y)
                status = "tracked"
                direction = "stationary" if distance < 0.004 else (
                    "left" if abs(vx) > abs(vy) and vx < 0 else
                    "right" if abs(vx) > abs(vy) else
                    "up" if vy < 0 else "down"
                )
                track.x, track.y = x, y
                track.last_seen = timestamp
                track.confidence = confidence
            else:
                track = _Track(self._next_id, str(item.get("name") or "UNKNOWN").lower(),
                               str(item.get("side") or "UNKNOWN").lower(),
                               str(item.get("lane") or "UNKNOWN").lower(),
                               x, y, timestamp, timestamp, confidence)
                self._tracks[track.track_id] = track
                self._next_id += 1
                vx = vy = 0.0
                status = "new"
                direction = "unknown"
            seen_ids.add(track.track_id)
            item.update({
                "track_id": track.track_id,
                "tracking_status": status,
                "previous_x": previous_x if status == "tracked" else None,
                "previous_y": previous_y if status == "tracked" else None,
                "velocity_x": round(vx, 4),
                "velocity_y": round(vy, 4),
                "direction": direction,
                "first_seen": round(track.first_seen, 3),
                "last_seen": round(timestamp, 3),
            })
            output.append(item)
        return output

    def active_tracks(self, now: float | None = None) -> list[dict[str, Any]]:
        timestamp = time.monotonic() if now is None else float(now)
        return [{
            "track_id": track.track_id, "name": track.name, "side": track.side,
            "lane": track.lane, "screen_x": track.x, "screen_y": track.y,
            "first_seen": track.first_seen, "last_seen": track.last_seen,
            "confidence": track.confidence,
            "tracking_status": "visible" if timestamp - track.last_seen <= 0.5 else "temporarily_missing",
        } for track in self._tracks.values()]
