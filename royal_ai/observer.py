"""Configurable screenshot perception for landscape Clash Royale captures.

Card-face templates recognize the player's four visible hand slots.
Unit templates recognize troop appearances in the arena. Template detections
are visual matches only: team ownership is estimated later from screen position.
OCR is optional and requires a separately installed Tesseract executable.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple


@dataclass
class Detection:
    label: str
    confidence: float
    box: Tuple[int, int, int, int]


@dataclass
class Observation:
    width: int
    height: int
    elixir: Optional[int] = None
    own_hand: List[str] = field(default_factory=list)
    hand_slots: List[Optional[str]] = field(default_factory=list)
    visible_units: List[Detection] = field(default_factory=list)
    towers: Dict[str, Optional[int]] = field(default_factory=dict)
    timer_seconds: Optional[int] = None
    opponent_last_card: Optional[str] = None
    opponent_cycle_estimate: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


@dataclass
class Layout:
    hand: Tuple[float, float, float, float] = (0.06, 0.83, 0.94, 0.98)
    # The elixir meter spans most of the screen width; the crop must cover the
    # whole bar or the filled fraction is measured against the wrong width.
    elixir: Tuple[float, float, float, float] = (0.285, 0.972, 0.955, 0.992)
    arena: Tuple[float, float, float, float] = (0.04, 0.12, 0.96, 0.82)
    timer: Tuple[float, float, float, float] = (0.78, 0.055, 0.97, 0.12)
    # Calibrated hand-card centers and rows for the landscape match HUD. These
    # are the same values OnDeviceVision.kt uses, so a template captured from
    # the phone lines up with the crop the classifier sees.
    hand_centers: Tuple[float, float, float, float] = (0.311, 0.498, 0.687, 0.875)
    hand_half_width: float = 0.08
    hand_rows: Tuple[float, float] = (0.865, 0.955)
    # Subsample the elixir bar instead of scanning every column.
    elixir_column_step: int = 2


class ScreenshotObserver:
    def __init__(self, template_dir="assets/card_templates",
                 unit_template_dir="assets/unit_templates", layout=None,
                 confidence_threshold=0.72):
        self.template_dir = Path(template_dir)
        self.unit_template_dir = Path(unit_template_dir)
        self.layout = layout or Layout()
        self.confidence_threshold = confidence_threshold
        self.templates = self._load_templates(self.template_dir)
        self.unit_templates = self._load_templates(self.unit_template_dir)

    @staticmethod
    def _load_templates(folder):
        try:
            import cv2
        except ImportError:
            return {}
        templates = {}
        if folder.exists():
            for path in folder.glob("*.*"):
                image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
                if image is not None and image.size:
                    templates[path.stem.lower()] = image
        return templates

    @staticmethod
    def _crop(image, region):
        h, w = image.shape[:2]
        x1, y1, x2, y2 = region
        return image[max(0, int(y1*h)):min(h, int(y2*h)),
                     max(0, int(x1*w)):min(w, int(x2*w))]

    def _read_elixir(self, image):
        import cv2
        import numpy as np
        crop = self._crop(image, self.layout.elixir)
        if crop.size == 0:
            return None
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, np.array([125, 45, 55]), np.array([179, 255, 255]))
        columns = (mask > 0).mean(axis=0)
        step = max(1, int(getattr(self.layout, "elixir_column_step", 1)))
        if step > 1:
            columns = columns[::step]
        active = columns > 0.28
        # The bar is horizontal. Estimate the filled extent from the first
        # column, and stop at the first sustained gap to avoid counting UI glow.
        indices = np.flatnonzero(active)
        if not len(indices):
            return 0
        sample_width = max(1, int(columns.shape[0]))
        start = int(indices[0])
        end = start
        for idx in indices[1:]:
            if idx - end > max(1, int(sample_width * 0.025)):
                break
            end = int(idx)
        extent = max(0.0, min(1.0, (end - start + 1) / sample_width))
        return max(0, min(10, int(round(extent * 10))))

    def _slot_crops(self, image, slots=4):
        """Crop each hand slot at its calibrated center, not equal quarters."""
        h, w = image.shape[:2]
        centers = list(getattr(self.layout, "hand_centers", ()) or [])
        half = float(getattr(self.layout, "hand_half_width", 0.08))
        rows = getattr(self.layout, "hand_rows", None)
        if len(centers) < slots or rows is None:
            # Legacy fallback: split the declared hand region into equal parts.
            region = self.layout.hand
            x1, y1 = int(region[0] * w), int(region[1] * h)
            x2, y2 = int(region[2] * w), int(region[3] * h)
            width = max(1, (x2 - x1) // slots)
            return [image[y1:y2, x1 + index * width:x1 + (index + 1) * width]
                    for index in range(slots)]
        top = max(0, int(rows[0] * h))
        bottom = min(h, int(rows[1] * h))
        crops = []
        for index in range(slots):
            left = max(0, int((centers[index] - half) * w))
            right = min(w, int((centers[index] + half) * w))
            crops.append(image[top:bottom, left:right])
        return crops

    def _match_slots(self, image, region, templates, slots=4):
        import cv2
        import numpy as np
        if not templates:
            return []
        found = []
        used_names = set()
        for index, slot_crop in enumerate(self._slot_crops(image, slots)):
            if slot_crop.size == 0 or slot_crop.shape[0] < 8 or slot_crop.shape[1] < 8:
                found.append(None)
                continue
            slot = cv2.cvtColor(slot_crop, cv2.COLOR_BGR2GRAY)
            best_name, best_score, second_score = None, -1.0, -1.0
            # Compare card identities, not scale variants of the same card.
            # Otherwise a single correct template can appear as both the best
            # and runner-up match and be rejected as ambiguous.
            for name, template in templates.items():
                th, tw = template.shape[:2]
                template_best_score = -1.0
                for scale in (0.82, 0.90, 0.96, 1.0, 1.04, 1.10, 1.18):
                    rw, rh = int(tw * scale), int(th * scale)
                    if rw < 8 or rh < 8 or rw > slot.shape[1] or rh > slot.shape[0]:
                        continue
                    candidate = cv2.resize(template, (rw, rh), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)
                    score_map = cv2.matchTemplate(slot, candidate, cv2.TM_CCOEFF_NORMED)
                    score = float(cv2.minMaxLoc(score_map)[1])
                    if np.isfinite(score):
                        template_best_score = max(template_best_score, score)
                if template_best_score > best_score:
                    second_score = best_score
                    best_name, best_score = name, template_best_score
                elif template_best_score > second_score:
                    second_score = template_best_score
            # Reject close matches rather than guessing between similar card art.
            if (best_name is not None and best_name not in used_names
                    and best_score >= self.confidence_threshold
                    and (second_score < 0.0 or best_score - second_score >= 0.035)):
                found.append(best_name)
                used_names.add(best_name)
            else:
                found.append(None)
        return found

    def _detect_units(self, image):
        import cv2
        arena = self._crop(image, self.layout.arena)
        if arena.size == 0 or not self.unit_templates:
            return []
        gray = cv2.cvtColor(arena, cv2.COLOR_BGR2GRAY)
        ah, aw = arena.shape[:2]
        detections = []
        for name, template in self.unit_templates.items():
            th, tw = template.shape[:2]
            for scale in (0.80, 0.90, 1.0, 1.10, 1.20):
                rw, rh = int(tw * scale), int(th * scale)
                if rw < 8 or rh < 8 or rw > aw or rh > ah:
                    continue
                candidate = cv2.resize(template, (rw, rh), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)
                response = cv2.matchTemplate(gray, candidate, cv2.TM_CCOEFF_NORMED)
                for _ in range(5):
                    _, score, _, loc = cv2.minMaxLoc(response)
                    if score < self.confidence_threshold:
                        break
                    x, y = loc
                    detections.append(Detection(name, float(score), (x, y, x+rw, y+rh)))
                    x0, y0 = max(0, x-rw//2), max(0, y-rh//2)
                    x1, y1 = min(response.shape[1], x+rw//2+1), min(response.shape[0], y+rh//2+1)
                    response[y0:y1, x0:x1] = -1
        xoff = int(self.layout.arena[0]*image.shape[1])
        yoff = int(self.layout.arena[1]*image.shape[0])
        return [Detection(d.label, d.confidence,
                          (d.box[0]+xoff, d.box[1]+yoff, d.box[2]+xoff, d.box[3]+yoff))
                for d in detections]

    def _read_timer(self, image):
        crop = self._crop(image, self.layout.timer)
        if crop.size == 0:
            return None
        try:
            import cv2, pytesseract, re
            gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
            text = pytesseract.image_to_string(gray, config="--psm 7")
            match = re.search(r"(\d{1,2})\s*[:.]\s*(\d{2})", text)
            if match:
                return int(match.group(1))*60 + int(match.group(2))
        except Exception:
            return None
        return None

    def observe(self, source):
        try:
            import cv2
        except ImportError as exc:
            raise RuntimeError("Install opencv-python to enable screenshot observation") from exc
        image = cv2.imread(str(source)) if isinstance(source, (str, Path)) else source
        if image is None:
            raise ValueError("Screenshot could not be decoded")
        h, w = image.shape[:2]
        if w <= h:
            raise ValueError("Expected a landscape match screenshot")
        result = Observation(width=w, height=h)
        result.elixir = self._read_elixir(image)
        result.hand_slots = self._match_slots(image, self.layout.hand, self.templates)
        result.own_hand = [name for name in result.hand_slots if name is not None]
        result.visible_units = self._detect_units(image)
        result.timer_seconds = self._read_timer(image)
        if not self.templates:
            result.warnings.append("Card templates missing: add card-face crops to assets/card_templates/.")
        if len(result.own_hand) < 4:
            result.warnings.append(
                f"Only {len(result.own_hand)} hand card(s) recognized; verify templates and do not assume missing slots."
            )
        if not self.unit_templates:
            result.warnings.append("Unit templates missing: add troop appearance crops to assets/unit_templates/.")
        if result.timer_seconds is None:
            result.warnings.append("Timer OCR unavailable or unreadable; install Tesseract and verify the timer crop.")
        result.warnings.append(
            "Opponent card cycle is not inferred from raw unit detections because ownership is not yet verified."
        )
        result.warnings.append("Opponent hand is hidden by the game UI; only confirmed observed plays can be tracked.")
        result.warnings.append("Tower health is not calibrated; no tower HP values are guessed.")
        return result
