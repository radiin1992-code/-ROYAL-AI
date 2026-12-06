"""Optional screenshot observer for portrait Clash Royale captures.

Requires OpenCV (cv2). OCR is optional and used only when Tesseract is installed.
All coordinates are normalized so the parser works across screen resolutions.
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
    visible_units: List[Detection] = field(default_factory=list)
    towers: Dict[str, Optional[int]] = field(default_factory=dict)
    timer_seconds: Optional[int] = None
    opponent_last_card: Optional[str] = None
    opponent_cycle_estimate: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


@dataclass
class Layout:
    # Normalized regions for a portrait 9:16 match screenshot.
    hand: Tuple[float, float, float, float] = (0.06, 0.83, 0.94, 0.98)
    elixir: Tuple[float, float, float, float] = (0.28, 0.965, 0.72, 0.995)
    arena: Tuple[float, float, float, float] = (0.04, 0.12, 0.96, 0.82)
    timer: Tuple[float, float, float, float] = (0.78, 0.055, 0.97, 0.12)


class ScreenshotObserver:
    def __init__(self, template_dir="assets/card_templates", layout=None):
        self.template_dir = Path(template_dir)
        self.layout = layout or Layout()
        self.templates = {}
        self._load_templates()

    def _load_templates(self):
        try:
            import cv2
        except ImportError:
            return
        if not self.template_dir.exists():
            return
        for path in self.template_dir.glob("*.*"):
            image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
            if image is not None:
                self.templates[path.stem.lower()] = image

    @staticmethod
    def _crop(image, region):
        h, w = image.shape[:2]
        x1, y1, x2, y2 = region
        return image[int(y1*h):int(y2*h), int(x1*w):int(x2*w)]

    def _read_elixir(self, image):
        import cv2
        import numpy as np
        crop = self._crop(image, self.layout.elixir)
        if crop.size == 0:
            return None
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        # Elixir is represented by the filled purple/pink portion of the bar.
        mask = cv2.inRange(hsv, np.array([125, 45, 55]), np.array([179, 255, 255]))
        columns = (mask > 0).mean(axis=0)
        active = columns > 0.28
        if not active.any():
            return 0
        filled = int(active.sum() / max(1, len(active)) * 10 + 0.5)
        return max(0, min(10, filled))

    def _match_cards(self, image):
        import cv2
        hand = self._crop(image, self.layout.hand)
        if hand.size == 0 or not self.templates:
            return []
        h, w = hand.shape[:2]
        names = []
        # Four equally spaced card slots; templates should be cropped card faces.
        for index in range(4):
            x1, x2 = int(index*w/4), int((index+1)*w/4)
            slot = hand[:, x1:x2]
            gray = cv2.cvtColor(slot, cv2.COLOR_BGR2GRAY)
            best = (None, 0.0)
            for name, template in self.templates.items():
                th, tw = template.shape[:2]
                if th > gray.shape[0] or tw > gray.shape[1]:
                    continue
                score = cv2.matchTemplate(gray, template, cv2.TM_CCOEFF_NORMED).max()
                if float(score) > best[1]:
                    best = (name, float(score))
            if best[0] and best[1] >= 0.68:
                names.append(best[0])
        return names

    def observe(self, source):
        try:
            import cv2
        except ImportError as exc:
            raise RuntimeError("Install opencv-python to enable screenshot observation") from exc
        image = cv2.imread(str(source)) if isinstance(source, (str, Path)) else source
        if image is None:
            raise ValueError("Screenshot could not be decoded")
        h, w = image.shape[:2]
        if h < w:
            raise ValueError("Expected a portrait match screenshot")
        result = Observation(width=w, height=h)
        result.elixir = self._read_elixir(image)
        result.own_hand = self._match_cards(image)
        if not self.templates:
            result.warnings.append(
                "No card templates loaded; add one clean card-face image per card "
                "to assets/card_templates before relying on hand recognition."
            )
        result.warnings.append(
            "Opponent hand is hidden by the game UI; its cycle must be inferred "
            "from observed plays and remains uncertain."
        )
        return result
