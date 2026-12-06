"""On-device strategy entry point; all state is kept locally in this process."""
import json

from .agent import StrategyAgent
from .cards import CARDS
from .models import BattleState, PlayerState, Unit
from .opponent import OpponentCycle

_AGENT = StrategyAgent()
_OPPONENT = OpponentCycle()


def health_check():
    return {"ok": True, "engine": "royal-ai-python", "cards": len(CARDS)}


def reset_match():
    _OPPONENT.reset()
    return {"ok": True}


def analyze_state(payload):
    data = json.loads(payload) if isinstance(payload, str) else dict(payload or {})
    slots = list(data.get("hand_slots") or [None, None, None, None])[:4]
    slots += [None] * (4 - len(slots))
    hand = [str(name) for name in slots if name and str(name) in CARDS]
    if data.get("elixir") is None or data.get("timer_seconds") is None or not hand:
        return json.dumps({"ready": False, "reason": "vision_not_confident", "command": None})

    side = str(data.get("player_side") or "blue")
    opponent = "red" if side == "blue" else "blue"
    visible_units = data.get("units") or []
    opponent_state = _OPPONENT.update_frame(visible_units, int(data["timer_seconds"]))
    player = PlayerState(elixir=float(data["elixir"]), hand=hand, draw_pile=[])
    enemy = PlayerState(elixir=opponent_state["elixir"], hand=opponent_state["probable_hand"], draw_pile=[])
    state = BattleState(time_left=int(data["timer_seconds"]),
                        players={side: player, opponent: enemy})

    for item in visible_units:
        name = str(item.get("name") or "")
        profile = CARDS.get(name)
        if profile is None or profile.role in ("spell", "unsupported_spell"):
            # Spells remain visible to OpponentCycle above, but are effects,
            # not persistent arena units for tactical simulation.
            continue
        lane = str(item.get("lane") or "")
        if lane not in ("left", "right"):
            # An unlabelled lane would silently distort both defence and
            # attack scoring, so drop the detection instead of guessing.
            continue
        side_of_unit = str(item.get("side") or opponent)
        if side_of_unit not in ("blue", "red"):
            side_of_unit = opponent
        state.units.append(Unit(
            name=name,
            side=side_of_unit,
            lane=lane,
            hp=float(item.get("hp", profile.hp)),
            max_hp=float(item.get("max_hp", profile.hp)),
            damage=float(item.get("damage", profile.damage)),
            speed=float(profile.speed),
            attack_range=float(profile.range),
            role=str(profile.role),
            splash=bool(profile.splash),
            air=bool(profile.air),
            progress=float(item.get("progress", 0.5)),
        ))

    action = _AGENT.choose(
        state, side,
        opponent_elixir=opponent_state["elixir"],
        opponent_uncertainty=opponent_state["uncertainty"],
        # Cards the opponent just played are the ones that cannot answer us
        # right now. The probable hand is the opposite set.
        opponent_unavailable_cards=opponent_state["cards_not_yet_cycled_back"],
        opponent_probable_hand=opponent_state["probable_hand"],
    )
    if action.kind != "play" or action.card not in slots:
        return json.dumps({
            "ready": True, "reason": "wait", "command": None,
            "action": {"card": action.card, "lane": action.lane,
                       "placement": action.placement},
            "opponent": opponent_state,
        })
    slot = slots.index(action.card)
    x = 0.25 if action.lane == "left" else 0.75
    if action.placement == "back":
        y = 0.72 if side == "blue" else 0.28
    elif action.placement == "bridge":
        y = 0.52
    else:
        y = 0.62 if side == "blue" else 0.38
    return json.dumps({
        "ready": True,
        "reason": "strategy_decision",
        "action": {"card": action.card, "lane": action.lane, "placement": action.placement},
        "opponent": opponent_state,
        "command": {"slot": slot, "x": x, "y": y},
    })
