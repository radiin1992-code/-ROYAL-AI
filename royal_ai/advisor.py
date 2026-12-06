"""End-to-end screenshot-to-advice pipeline for a single portrait match frame.

It produces a proposed card and normalized placement. It does not tap the
screen or operate the game client. Blue is the bottom/player side by default.
"""
from dataclasses import dataclass
from typing import Optional

from .agent import StrategyAgent
from .cards import CARDS
from .models import BattleState, PlayerState, Unit
from .observer import ScreenshotObserver
from .planner import ScreenTarget, target_for_action


@dataclass
class Advice:
    action: object
    target: Optional[ScreenTarget]
    observation: object
    explanation: str


class ScreenshotAdvisor:
    def __init__(self, observer=None, agent=None, player_side="blue"):
        self.observer = observer or ScreenshotObserver()
        self.agent = agent or StrategyAgent()
        self.player_side = player_side

    def analyze(self, screenshot):
        observation = self.observer.observe(screenshot)
        player = PlayerState(
            elixir=float(observation.elixir if observation.elixir is not None else 0),
            hand=[name for name in observation.own_hand if name in CARDS],
            draw_pile=[],
        )
        opponent = PlayerState(elixir=0, hand=[], draw_pile=[])
        state = BattleState(players={self.player_side: player,
                                     "red" if self.player_side == "blue" else "blue": opponent})
        arena_top = int(self.observer.layout.arena[1] * observation.height)
        arena_bottom = int(self.observer.layout.arena[3] * observation.height)
        arena_left = int(self.observer.layout.arena[0] * observation.width)
        arena_right = int(self.observer.layout.arena[2] * observation.width)
        mid_x = (arena_left + arena_right) / 2
        opponent_side = "red" if self.player_side == "blue" else "blue"

        for detection in observation.visible_units:
            card = CARDS.get(detection.label)
            if card is None:
                continue
            x1, y1, x2, y2 = detection.box
            cx, cy = (x1+x2)/2, (y1+y2)/2
            lane = "left" if cx < mid_x else "right"
            is_opponent = cy < (arena_top+arena_bottom)/2 if self.player_side == "blue" else cy > (arena_top+arena_bottom)/2
            side = opponent_side if is_opponent else self.player_side
            if side == "blue":
                progress = max(0.0, min(1.0, (arena_bottom-cy)/max(1, arena_bottom-arena_top)))
            else:
                progress = max(0.0, min(1.0, (cy-arena_top)/max(1, arena_bottom-arena_top)))
            state.units.append(Unit(
                name=card.name, side=side, lane=lane,
                hp=card.hp, max_hp=card.hp, damage=card.damage,
                speed=card.speed, attack_range=card.range, role=card.role,
                splash=card.splash, air=card.air, progress=progress
            ))

        action = self.agent.choose(state, self.player_side)
        target = target_for_action(action)
        if not player.hand:
            explanation = "No hand cards were confidently recognized; no card recommendation was made."
        elif action.kind == "wait":
            explanation = "Wait: no available card currently scores well enough for a safe recommendation."
        else:
            explanation = (
                f"Recommend {action.card} in the {action.lane} lane, "
                f"using the {action.placement} placement zone. "
                "This is a heuristic recommendation from one screenshot, not a live-state guarantee."
            )
        return Advice(action=action, target=target, observation=observation,
                      explanation=explanation)
