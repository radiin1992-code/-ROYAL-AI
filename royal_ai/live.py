"""Guarded real-time decision loop.

The runner is independent of the screen-capture/input transport. A platform
adapter must supply frames and implement place_card(slot, x, y). The repository
does not yet ship an Android AccessibilityService adapter, so this module alone
cannot control the official app.
"""
from dataclasses import dataclass
from typing import Optional


@dataclass
class LiveResult:
    executed: bool
    reason: str
    advice: object = None


class LiveRunner:
    def __init__(self, advisor, controller=None, min_confidence=0.82):
        self.advisor = advisor
        self.controller = controller
        self.min_confidence = min_confidence
        self.enabled = False
        self._last_action = None
        self._last_timer = None

    def arm(self):
        if self.controller is None:
            raise RuntimeError("No Android input controller is connected.")
        self.enabled = True
        self._last_action = None

    def disarm(self):
        self.enabled = False

    def process_frame(self, frame):
        advice = self.advisor.analyze(frame)
        observation = advice.observation
        action = advice.action
        if action.kind != "play":
            return LiveResult(False, "strategy chose to wait", advice)
        if not self.enabled:
            return LiveResult(False, "automation is disarmed", advice)
        if self.controller is None:
            return LiveResult(False, "no Android input controller is connected", advice)
        if observation.elixir is None or observation.timer_seconds is None:
            return LiveResult(False, "elixir or match timer is not reliable", advice)
        if getattr(observation, "warnings", None):
            critical = any("templates missing" in warning.lower() for warning in observation.warnings)
            if critical:
                return LiveResult(False, "required visual templates are missing", advice)
        slots = getattr(observation, "hand_slots", [])
        if len(slots) != 4 or action.card not in slots:
            return LiveResult(False, "card identity or hand slot is not confirmed", advice)
        # A fresh timer value prevents repeatedly issuing the same command for
        # a frozen frame. The adapter should also verify the hand changed.
        slot = slots.index(action.card)
        signature = (action.card, action.lane, action.placement, observation.timer_seconds)
        if signature == self._last_action:
            return LiveResult(False, "duplicate decision for the same frame", advice)
        if advice.target is None:
            return LiveResult(False, "no legal placement target", advice)
        # Controller contract: drag from the center of the selected hand slot
        # to normalized target coordinates. Adapter owns actual screen mapping.
        self.controller.place_card(slot, advice.target.x, advice.target.y)
        self._last_action = signature
        self._last_timer = observation.timer_seconds
        return LiveResult(True, "placement command sent; verify next frame", advice)
