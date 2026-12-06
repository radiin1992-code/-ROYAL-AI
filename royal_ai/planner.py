"""Converts a tactical choice into normalized screen placement guidance.

This module deliberately returns a proposed target; it does not inject taps
or operate the official game client.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class ScreenTarget:
    x: float
    y: float
    lane: str
    placement: str


def target_for_action(action):
    if action.kind != "play" or action.lane not in ("left", "right"):
        return None
    x = 0.27 if action.lane == "left" else 0.73
    y_by_placement = {
        "back": 0.82,
        "middle": 0.72,
        "bridge": 0.57,
        "defensive": 0.66,
        "spell_cluster": 0.42,
    }
    return ScreenTarget(
        x=x,
        y=y_by_placement.get(action.placement, 0.72),
        lane=action.lane,
        placement=action.placement,
    )
