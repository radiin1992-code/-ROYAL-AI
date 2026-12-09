"""End-to-end screenshot-to-advice pipeline for a single landscape match frame.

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
from .knowledge import CARD_CATALOG, normalize_card
from .opponent import canonical_card_for_unit
from .opponent_memory import OpponentMemory


@dataclass
class Advice:
    action: object
    target: Optional[ScreenTarget]
    observation: object
    explanation: str


class ScreenshotAdvisor:
    def __init__(self, observer=None, agent=None, player_side="blue", opponent_memory=None):
        self.observer = observer or ScreenshotObserver()
        self.agent = agent or StrategyAgent()
        self.player_side = player_side
        self.opponent_memory = opponent_memory or OpponentMemory()
        self._opponent_unit_tracks = []
        self._last_timer = None

    def start_match(self, match_id=None):
        """Reset opponent history at the beginning of a new match."""
        self._opponent_unit_tracks = []
        self._last_timer = None
        self.opponent_memory.start_match(match_id)

    def record_opponent_play(self, card_name, time_remaining=None, confidence=1.0):
        """Record a positively identified opponent card play."""
        key = normalize_card(card_name)
        ref = CARD_CATALOG.get(key)
        cost = ref.elixir if ref else None
        self.opponent_memory.record_play(key, time_remaining, cost, confidence)

    def analyze(self, screenshot):
        observation = self.observer.observe(screenshot)
        # A fresh countdown indicates a new match; reset before interpreting
        # this frame so new opponent deployments are not compared to old tracks.
        if observation.timer_seconds is not None:
            current_timer = int(observation.timer_seconds)
            if self._last_timer is not None and current_timer - self._last_timer > 12:
                self.start_match()
            self._last_timer = current_timer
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
            # Unit templates and detector classes are named after the troop
            # (e.g. "hog"), while the strategy profiles use card keys
            # ("hog_rider"). Translate instead of silently skipping the unit.
            key = canonical_card_for_unit(detection.label)
            card = CARDS.get(key) if key else None
            x1, y1, x2, y2 = detection.box
            cx, cy = (x1+x2)/2, (y1+y2)/2
            lane = "left" if cx < mid_x else "right"
            is_opponent = cy < (arena_top+arena_bottom)/2 if self.player_side == "blue" else cy > (arena_top+arena_bottom)/2
            side = opponent_side if is_opponent else self.player_side
            if side == "blue":
                progress = max(0.0, min(1.0, (arena_bottom-cy)/max(1, arena_bottom-arena_top)))
            else:
                progress = max(0.0, min(1.0, (cy-arena_top)/max(1, arena_bottom-arena_top)))
            if side == opponent_side and key and observation.timer_seconds is not None:
                # Match the same visible troop across adjacent screenshots by
                # card, lane and side-relative progress. A persistent troop is
                # not a new card play merely because five seconds elapsed.
                now = int(observation.timer_seconds)
                matched = next((
                    track for track in self._opponent_unit_tracks
                    if track["card"] == key and track["lane"] == lane
                    and 0 <= track["time_remaining"] - now <= 18
                    and abs(track["progress"] - progress) <= 0.22
                ), None)
                if matched is not None:
                    matched["progress"] = progress
                    matched["time_remaining"] = now
                else:
                    # A newly appearing, positively identified opponent
                    # troop is a play regardless of how far it has advanced.
                    # The track match below prevents counting it again later.
                    self.record_opponent_play(key, now, detection.confidence)
                    self._opponent_unit_tracks.append({
                        "card": key, "lane": lane, "progress": progress,
                        "time_remaining": now,
                    })
                self._opponent_unit_tracks = [
                    track for track in self._opponent_unit_tracks
                    if 0 <= track["time_remaining"] - now <= 18
                ]
            # A catalogued card can be remembered even when its full combat
            # profile has not yet been implemented in the sandbox.
            if card is None:
                continue
            state.units.append(Unit(
                name=card.name, side=side, lane=lane,
                hp=card.hp, max_hp=card.hp, damage=card.damage,
                speed=card.speed, attack_range=card.range, role=card.role,
                splash=card.splash, air=card.air, progress=progress,
                screen_x=max(0.0, min(1.0, cx / max(1, observation.width))),
                screen_y=max(0.0, min(1.0, cy / max(1, observation.height))),
            ))

        # Advance opponent elixir on every readable timer frame, not only
        # when a new card is recorded.
        self.opponent_memory.update_clock(observation.timer_seconds)
        memory = self.opponent_memory.estimate()
        action = self.agent.choose(
            state, self.player_side,
            opponent_elixir=memory["opponent_elixir_estimate"],
            opponent_uncertainty=memory["elixir_uncertainty"],
            opponent_unavailable_cards=memory["cards_not_yet_cycled_back"],
        )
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
