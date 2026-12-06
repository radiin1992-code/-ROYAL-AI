"""On-device ROYAL AI strategy entry point.

This pure-Python module is packaged into Android with Chaquopy. Android vision
passes structured battle-state JSON; the strategy does not need a local server.
"""
import json

from .agent import StrategyAgent
from .cards import CARDS
from .models import BattleState, PlayerState, Unit

_AGENT = StrategyAgent()


def health_check():
    return {"ok": True, "engine": "royal-ai-python", "cards": len(CARDS)}


def analyze_state(payload):
    data = json.loads(payload) if isinstance(payload, str) else dict(payload or {})
    slots = list(data.get("hand_slots") or [None, None, None, None])[:4]
    slots += [None] * (4 - len(slots))
    hand = [str(name) for name in slots if name and str(name) in CARDS]
    if data.get("elixir") is None or data.get("timer_seconds") is None or not hand:
        return json.dumps({"ready": False, "reason": "vision_not_confident", "command": None})

    side = str(data.get("player_side") or "blue")
    opponent = "red" if side == "blue" else "blue"
    player = PlayerState(elixir=float(data["elixir"]), hand=hand, draw_pile=[])
    enemy = PlayerState(elixir=0, hand=[], draw_pile=[])
    state = BattleState(time_left=int(data["timer_seconds"]),
                        players={side: player, opponent: enemy})

    for item in data.get("units") or []:
        name = str(item.get("name") or "")
        profile = CARDS.get(name)
        if profile is None:
            continue
        state.units.append(Unit(
            name=name,
            side=str(item.get("side") or opponent),
            lane=str(item.get("lane") or "left"),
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
        opponent_elixir=data.get("opponent_elixir"),
        opponent_uncertainty=float(data.get("opponent_uncertainty", 3.0)),
        opponent_unavailable_cards=data.get("opponent_unavailable_cards") or (),
    )
    if action.kind != "play" or action.card not in slots:
        return json.dumps({"ready": True, "reason": "wait", "command": None})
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
        "command": {"slot": slot, "x": x, "y": y},
    })
