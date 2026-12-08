"""On-device strategy entry point; all state is kept locally in this process."""
import json
import math
import time

from .agent import StrategyAgent
from .cards import CARDS
from .models import BattleState, PlayerState, Unit
from .opponent import OpponentCycle
from .tracking import ObjectTracker

_AGENT = StrategyAgent()
_OPPONENT = OpponentCycle()
_TRACKER = ObjectTracker()

# Track confirmed one-slot hand transitions so the policy can alternate
# equal-value lanes. A card is counted only after the new hand is stable across
# two screenshots; incomplete/noisy recognition never advances the counter.
_PLAYER_PLAYS = 0
_LAST_HAND_SLOTS = None
_PENDING_HAND_SLOTS = None
_PENDING_HAND_STREAK = 0
_LAST_TIMER_SECONDS = None


def _observe_hand_transition(slots):
    """Count a play only after one known slot change is stable across frames.

    Unknown slots are allowed in the baseline and in unchanged positions. A
    transition involving an unknown slot is never counted, because it may be
    a classifier dropout rather than the game's card-cycle animation.
    """
    global _PLAYER_PLAYS, _LAST_HAND_SLOTS
    global _PENDING_HAND_SLOTS, _PENDING_HAND_STREAK
    current = tuple(
        str(card) if card and str(card) in CARDS else None
        for card in slots[:4]
    )
    if len(current) != 4:
        _PENDING_HAND_SLOTS = None
        _PENDING_HAND_STREAK = 0
        return _PLAYER_PLAYS
    if _LAST_HAND_SLOTS is None:
        _LAST_HAND_SLOTS = current
        return _PLAYER_PLAYS
    if current == _LAST_HAND_SLOTS:
        _PENDING_HAND_SLOTS = None
        _PENDING_HAND_STREAK = 0
        return _PLAYER_PLAYS

    changed_slots = [
        index for index, (previous, observed) in
        enumerate(zip(_LAST_HAND_SLOTS, current))
        if previous != observed
    ]
    if len(changed_slots) != 1:
        # Multiple changes or a known/unknown boundary are recognition noise.
        _PENDING_HAND_SLOTS = None
        _PENDING_HAND_STREAK = 0
        return _PLAYER_PLAYS
    changed_index = changed_slots[0]
    known_transition = (
        _LAST_HAND_SLOTS[changed_index] is not None and
        current[changed_index] is not None
    )
    if current == _PENDING_HAND_SLOTS:
        _PENDING_HAND_STREAK += 1
    else:
        _PENDING_HAND_SLOTS = current
        _PENDING_HAND_STREAK = 1
    if _PENDING_HAND_STREAK >= 2:
        # Stable unknown/known transitions refresh the baseline but are not
        # counted as plays. This prevents one temporary detector dropout from
        # permanently disabling subsequent card-cycle tracking.
        if known_transition:
            _PLAYER_PLAYS += 1
        _LAST_HAND_SLOTS = current
        _PENDING_HAND_SLOTS = None
        _PENDING_HAND_STREAK = 0
    return _PLAYER_PLAYS


def health_check():
    return {"ok": True, "engine": "royal-ai-python", "cards": len(CARDS)}


def reset_match():
    global _PLAYER_PLAYS, _LAST_HAND_SLOTS
    global _PENDING_HAND_SLOTS, _PENDING_HAND_STREAK, _LAST_TIMER_SECONDS
    _OPPONENT.reset()
    _TRACKER.reset()
    _PLAYER_PLAYS = 0
    _LAST_HAND_SLOTS = None
    _PENDING_HAND_SLOTS = None
    _PENDING_HAND_STREAK = 0
    _LAST_TIMER_SECONDS = None
    return {"ok": True}


def _placement_coordinates(action, side, visible_units):
    """Choose a target from the live troop positions, not only fixed lane presets."""
    opponent = "red" if side == "blue" else "blue"
    lane = action.lane if action.lane in ("left", "right") else "left"
    enemies = [
        item for item in visible_units
        if str(item.get("side") or "") == opponent
        and str(item.get("lane") or "") == lane
    ]

    # Center an area spell on the actual detected cluster whenever coordinates
    # are available. If not, fall back to a safe lane-centered target.
    if action.placement == "spell_cluster":
        points = []
        for item in enemies:
            try:
                px, py = float(item["screen_x"]), float(item["screen_y"])
            except (KeyError, TypeError, ValueError):
                continue
            if math.isfinite(px) and math.isfinite(py) and 0.0 <= px <= 1.0 and 0.0 <= py <= 1.0:
                points.append((px, py))
        # Select the densest local group, not the average of every troop in
        # the lane. A distant outlier must not pull the spell off its targets.
        best = []
        for px, py in points:
            cluster = [
                point for point in points
                if math.hypot(point[0] - px, point[1] - py) <= 0.15
            ]
            if len(cluster) > len(best):
                best = cluster
        if best:
            x = sum(point[0] for point in best) / len(best)
            y = sum(point[1] for point in best) / len(best)
            return max(0.05, min(0.95, x)), max(0.14, min(0.82, y))

    # Defensive buildings are centered to pull building-targeting troops.
    profile = CARDS.get(action.card)
    x = 0.50 if action.placement == "defensive" and profile and profile.role == "building" else (
        0.25 if lane == "left" else 0.75
    )

    if action.placement == "back":
        y = 0.80 if side == "blue" else 0.20
    elif action.placement == "bridge":
        y = 0.55 if side == "blue" else 0.45
    elif action.placement == "defensive":
        # Place between the most advanced enemy and our tower. Screen Y grows
        # downward: blue defends toward the bottom; red defends toward the top.
        positions = [
            float(item["screen_y"]) for item in enemies
            if item.get("screen_y") is not None
        ]
        # Lead a defensive placement slightly into the path of a tracked
        # approaching troop. The lead is deliberately small and bounded.
        approaching = []
        for item in enemies:
            try:
                velocity_y = float(item.get("velocity_y"))
            except (TypeError, ValueError):
                continue
            if math.isfinite(velocity_y):
                if side == "blue" and velocity_y > 0:
                    approaching.append(velocity_y)
                elif side == "red" and velocity_y < 0:
                    approaching.append(abs(velocity_y))
        lead = min(0.035, max(approaching, default=0.0) * 0.08)
        if side == "blue":
            y = max(0.56, min(0.82, max(positions, default=0.50) + 0.07 + lead))
        else:
            y = min(0.44, max(0.18, min(positions, default=0.50) - 0.07 - lead))
    else:
        y = 0.68 if side == "blue" else 0.32
    return x, y


def _build_recommendation(action, side, visible_units, hand_slots,
                         hand_slot_confidences, command, opponent_state,
                         observed_at_ms):
    now_ms = int(observed_at_ms) if observed_at_ms is not None else int(time.time() * 1000)
    expires_at_ms = now_ms + 4500
    lane = action.lane if action.lane in ("left", "right") else None
    opponent = "red" if side == "blue" else "blue"
    threats = [
        item for item in visible_units
        if item.get("side") == opponent and (lane is None or item.get("lane") == lane)
    ]
    threat = max(threats, key=lambda item: float(item.get("progress", 0.0)), default=None)

    if action.kind != "play":
        return {
            "status": "wait",
            "card": None,
            "purpose": "observe",
            "threat": None if threat is None else {
                "name": threat.get("name"),
                "lane": threat.get("lane"),
                "progress": threat.get("progress"),
                "confidence": threat.get("confidence"),
                "track_id": threat.get("track_id"),
            },
            "suggested_region": None,
            "confidence_score": 0.0,
            "confidence_basis": "No playable action was selected.",
            "reason": "No safe, affordable action was selected from the recognized hand.",
            "expires_at_ms": expires_at_ms,
        }

    if action.card not in hand_slots:
        return {
            "status": "blocked",
            "card": None,
            "purpose": "none",
            "threat": None,
            "suggested_region": None,
            "confidence_score": 0.0,
            "confidence_basis": "The strategy card did not match a recognized hand slot.",
            "reason": "Action blocked because the proposed card is not confirmed in the current hand.",
            "expires_at_ms": expires_at_ms,
        }

    slot = hand_slots.index(action.card)
    hand_confidence = hand_slot_confidences[slot]
    if hand_confidence is None:
        hand_confidence = 0.5
    threat_confidence = 0.5 if threat is None else float(threat.get("confidence", 0.5))
    evidence_score = min(hand_confidence, threat_confidence) if threat is not None else hand_confidence
    try:
        uncertainty = float(opponent_state.get("uncertainty", 3.0))
    except (TypeError, ValueError):
        uncertainty = 3.0
    uncertainty_factor = max(0.5, 1.0 - min(4.0, max(0.0, uncertainty)) * 0.08)
    confidence_score = round(max(0.0, min(1.0, evidence_score * uncertainty_factor)), 3)

    if threat is not None:
        purpose = "defend" if action.placement in ("defensive", "spell_cluster", "middle") else "support"
        reason = (
            "Selected " + str(action.card) + " for the observed " +
            str(threat.get("name")) + " in the " + str(lane) +
            " lane; the policy chose " + str(action.placement) + " placement."
        )
        threat_payload = {
            "name": threat.get("name"),
            "lane": threat.get("lane"),
            "progress": threat.get("progress"),
            "confidence": threat.get("confidence"),
            "track_id": threat.get("track_id"),
        }
    else:
        purpose = "pressure" if action.placement in ("back", "bridge") else "support"
        reason = (
            "No confirmed enemy troop was detected in the " + str(lane) +
            " lane; selected " + str(action.card) + " for " +
            str(action.placement) + " pressure/support."
        )
        threat_payload = None

    region = None if command is None else {
        "lane": lane,
        "placement": action.placement,
        "x": command["x"],
        "y": command["y"],
    }
    return {
        "status": "recommended",
        "card": action.card,
        "purpose": purpose,
        "threat": threat_payload,
        "suggested_region": region,
        "confidence_score": confidence_score,
        "confidence_basis": (
            "Uncalibrated evidence score from selected hand-slot detector, " 
            "relevant threat detector, and opponent-state uncertainty; not a probability."
        ),
        "reason": reason,
        "expires_at_ms": expires_at_ms,
    }


def analyze_state(payload):
    try:
        data = json.loads(payload) if isinstance(payload, str) else dict(payload or {})
    except (TypeError, ValueError, json.JSONDecodeError):
        return json.dumps({"ready": False, "reason": "malformed_json", "command": None})
    if not isinstance(data, dict):
        return json.dumps({"ready": False, "reason": "invalid_state_object", "command": None})
    schema_version = data.get("schema_version", 1)
    if isinstance(schema_version, bool) or not isinstance(schema_version, int) or schema_version != 1:
        return json.dumps({"ready": False, "reason": "unsupported_schema_version", "command": None})
    observed_at = data.get("observed_at_ms")
    if observed_at is not None:
        if isinstance(observed_at, bool):
            return json.dumps({"ready": False, "reason": "invalid_observation_timestamp", "command": None})
        try:
            age_ms = time.time() * 1000.0 - float(observed_at)
        except (TypeError, ValueError):
            return json.dumps({"ready": False, "reason": "invalid_observation_timestamp", "command": None})
        if not math.isfinite(age_ms) or age_ms < -1500 or age_ms > 5000:
            return json.dumps({"ready": False, "reason": "stale_observation", "command": None})
    elixir_value = data.get("elixir")
    timer_value = data.get("timer_seconds")
    if (isinstance(elixir_value, bool) or not isinstance(elixir_value, (int, float))
            or not math.isfinite(float(elixir_value)) or not 0 <= float(elixir_value) <= 10):
        # Preserve visual observations for diagnostics, but never produce a
        # playable command without a verified elixir reading.
        return json.dumps({
            "ready": False, "reason": "invalid_elixir", "command": None,
            "action": None,
            "tracked_units": data.get("units", []) if isinstance(data.get("units", []), list) else [],
            "visible_towers": data.get("towers", []) if isinstance(data.get("towers", []), list) else [],
            "hand_slots": data.get("hand_slots", []) if isinstance(data.get("hand_slots", []), list) else [],
            "hand_slot_confidences": data.get("hand_slot_confidences", []) if isinstance(data.get("hand_slot_confidences", []), list) else [],
            "timer_seconds": timer_value if isinstance(timer_value, int) and not isinstance(timer_value, bool) else None,
            "placement_blocked": True
        })
    if (isinstance(timer_value, bool) or not isinstance(timer_value, int)
            or not 0 <= timer_value <= 600):
        return json.dumps({"ready": False, "reason": "invalid_match_timer", "command": None})
    raw_slots = data.get("hand_slots")
    if not isinstance(raw_slots, list) or len(raw_slots) != 4:
        return json.dumps({"ready": False, "reason": "invalid_hand_slots", "command": None})
    if not all(card is None or isinstance(card, str) for card in raw_slots):
        return json.dumps({"ready": False, "reason": "invalid_hand_slot_type", "command": None})
    raw_hand_confidence = data.get("hand_slot_confidences")
    if raw_hand_confidence is None:
        hand_slot_confidences = [None, None, None, None]
    else:
        if not isinstance(raw_hand_confidence, list) or len(raw_hand_confidence) != 4:
            return json.dumps({"ready": False, "reason": "invalid_hand_confidences", "command": None})
        hand_slot_confidences = []
        for value in raw_hand_confidence:
            if isinstance(value, bool):
                return json.dumps({"ready": False, "reason": "invalid_hand_confidences", "command": None})
            try:
                score = float(value)
            except (TypeError, ValueError):
                return json.dumps({"ready": False, "reason": "invalid_hand_confidences", "command": None})
            if not math.isfinite(score) or not 0.0 <= score <= 1.0:
                return json.dumps({"ready": False, "reason": "invalid_hand_confidences", "command": None})
            hand_slot_confidences.append(score)
    if data.get("player_side", "blue") not in ("blue", "red"):
        return json.dumps({"ready": False, "reason": "invalid_player_side", "command": None})
    width, height = data.get("screen_width"), data.get("screen_height")
    if width is not None or height is not None:
        if (isinstance(width, bool) or not isinstance(width, int) or width < 500
                or isinstance(height, bool) or not isinstance(height, int) or height < 250):
            return json.dumps({"ready": False, "reason": "invalid_screen_geometry", "command": None})
        # The calibrated Clash Royale match HUD, hand slots, elixir bar and
        # arena coordinates are landscape-specific. Portrait frames are not
        # transformed, so reject them instead of generating wrong touch points.
        if width <= height:
            return json.dumps({"ready": False, "reason": "unsupported_portrait_match_frame", "command": None})
        if data.get("orientation", "landscape") != "landscape":
            return json.dumps({"ready": False, "reason": "orientation_geometry_mismatch", "command": None})
    phase = data.get("match_phase")
    if phase is not None and phase not in ("opening", "normal", "double_elixir", "overtime_or_finished"):
        return json.dumps({"ready": False, "reason": "invalid_match_phase", "command": None})
    confidence = data.get("vision_confidence")
    if confidence is not None:
        if isinstance(confidence, bool):
            return json.dumps({"ready": False, "reason": "invalid_vision_confidence", "command": None})
        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            return json.dumps({"ready": False, "reason": "invalid_vision_confidence", "command": None})
        if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
            return json.dumps({"ready": False, "reason": "invalid_vision_confidence", "command": None})
    raw_units = data.get("units", [])
    if not isinstance(raw_units, list) or any(not isinstance(item, dict) for item in raw_units):
        return json.dumps({"ready": False, "reason": "invalid_units_payload", "command": None})
    raw_towers = data.get("towers", [])
    if raw_towers is None:
        raw_towers = []
    if not isinstance(raw_towers, list) or any(not isinstance(item, dict) for item in raw_towers):
        return json.dumps({"ready": False, "reason": "invalid_towers_payload", "command": None})
    valid_towers = []
    for item in raw_towers:
        name = item.get("name")
        side_value = item.get("side")
        type_value = item.get("type", "unknown")
        if not isinstance(name, str) or not name.strip():
            continue
        if side_value not in (None, "blue", "red") or type_value not in ("king", "princess", "unknown"):
            continue
        if any(isinstance(item.get(field), bool) for field in ("screen_x", "screen_y", "confidence")):
            continue
        try:
            x_value = float(item.get("screen_x"))
            y_value = float(item.get("screen_y"))
            confidence_value = float(item.get("confidence"))
        except (TypeError, ValueError):
            continue
        if (not all(math.isfinite(v) for v in (x_value, y_value, confidence_value))
                or not 0.0 <= x_value <= 1.0 or not 0.0 <= y_value <= 1.0
                or not 0.30 <= confidence_value <= 1.0):
            continue
        hp_value = item.get("hp")
        if hp_value is not None:
            if isinstance(hp_value, bool):
                continue
            try:
                hp_value = float(hp_value)
            except (TypeError, ValueError):
                continue
            if not math.isfinite(hp_value) or hp_value < 0.0:
                continue
        tower = dict(item)
        tower["hp"] = hp_value
        tower["screen_x"] = x_value
        tower["screen_y"] = y_value
        tower["confidence"] = confidence_value
        valid_towers.append(tower)
    data["towers"] = valid_towers
    audio_value = data.get("audio_observation", {})
    if not isinstance(audio_value, dict):
        return json.dumps({"ready": False, "reason": "invalid_audio_observation", "command": None})
    # Unknown hand labels are kept unknown, never coerced into a playable card.
    data["hand_slots"] = [
        card if card in CARDS and (
            hand_slot_confidences[index] is None or hand_slot_confidences[index] >= 0.30
        ) else None
        for index, card in enumerate(raw_slots)
    ]
    data["hand_slot_confidences"] = hand_slot_confidences
    valid_units = []
    for item in raw_units:
        name = item.get("name")
        side_value = item.get("side")
        lane_value = item.get("lane")
        progress = item.get("progress")
        if isinstance(progress, bool):
            continue
        try:
            progress_value = float(progress)
        except (TypeError, ValueError):
            continue
        if (not isinstance(name, str) or not name.strip()
                or side_value not in ("blue", "red")
                or lane_value not in ("left", "right")
                or not math.isfinite(progress_value) or not 0.0 <= progress_value <= 1.0):
            continue
        item = dict(item)
        item["progress"] = progress_value
        raw_confidence = item.get("confidence")
        if raw_confidence is not None:
            if isinstance(raw_confidence, bool):
                continue
            try:
                confidence_value = float(raw_confidence)
            except (TypeError, ValueError):
                continue
            if not math.isfinite(confidence_value) or not 0.28 <= confidence_value <= 1.0:
                continue
            item["confidence"] = confidence_value
        numeric_valid = True
        for field in ("hp", "max_hp", "damage"):
            if field not in item:
                continue
            value = item[field]
            if isinstance(value, bool):
                numeric_valid = False
                break
            try:
                numeric_value = float(value)
            except (TypeError, ValueError):
                numeric_valid = False
                break
            if not math.isfinite(numeric_value) or numeric_value < 0.0:
                numeric_valid = False
                break
            if field == "max_hp" and numeric_value <= 0.0:
                numeric_valid = False
                break
            item[field] = numeric_value
        if not numeric_valid:
            continue
        for field in ("velocity_x", "velocity_y"):
            if field not in item or item[field] is None:
                continue
            if isinstance(item[field], bool):
                numeric_valid = False
                break
            try:
                velocity = float(item[field])
            except (TypeError, ValueError):
                numeric_valid = False
                break
            if not math.isfinite(velocity) or abs(velocity) > 5.0:
                numeric_valid = False
                break
            item[field] = velocity
        if not numeric_valid:
            continue
        has_x, has_y = "screen_x" in item, "screen_y" in item
        if has_x != has_y:
            continue
        if has_x:
            if isinstance(item["screen_x"], bool) or isinstance(item["screen_y"], bool):
                continue
            try:
                x_value, y_value = float(item["screen_x"]), float(item["screen_y"])
            except (TypeError, ValueError):
                continue
            if (not math.isfinite(x_value) or not math.isfinite(y_value)
                    or not 0.0 <= x_value <= 1.0 or not 0.0 <= y_value <= 1.0):
                continue
            item["screen_x"], item["screen_y"] = x_value, y_value
        valid_units.append(item)
    data["units"] = valid_units
    global _LAST_TIMER_SECONDS
    timer_seconds = data.get("timer_seconds")
    if timer_seconds is not None:
        current_timer = int(timer_seconds)
        # A countdown jump upward indicates a fresh match. Clear player hand
        # history together with opponent cycle state so old match data cannot
        # bias lane selection or card-cycle decisions in the next battle.
        if _LAST_TIMER_SECONDS is not None and current_timer - _LAST_TIMER_SECONDS > 12:
            reset_match()
        _LAST_TIMER_SECONDS = current_timer
    slots = list(data["hand_slots"])
    played_count = _observe_hand_transition(slots)
    hand = [str(name) for name in slots if name and str(name) in CARDS]
    if not hand:
        return json.dumps({"ready": False, "reason": "vision_not_confident", "command": None})

    side = str(data.get("player_side") or "blue")
    opponent = "red" if side == "blue" else "blue"
    visible_units = data.get("units") or []
    if not isinstance(visible_units, list) or any(not isinstance(item, dict) for item in visible_units):
        return json.dumps({"ready": False, "reason": "invalid_units_payload", "command": None})
    tracked_units = _TRACKER.update(visible_units)
    audio_observation = data.get("audio_observation") or {}
    # Only a recent sound event is passed as weak timing corroboration.
    # It never creates or names a card; a visible enemy deployment is required.
    audio_event_recent = audio_observation.get("sound_event_recent", False)
    if not isinstance(audio_event_recent, bool):
        audio_event_recent = False
    opponent_state = _OPPONENT.update_frame(
        tracked_units, int(data["timer_seconds"]),
        audio_event_recent=audio_event_recent,
        opponent_side=opponent,
    )
    capture_active = audio_observation.get("capture_active", False)
    opponent_state["audio_capture_active"] = capture_active if isinstance(capture_active, bool) else False
    opponent_state["audio_event_recent"] = audio_event_recent
    player = PlayerState(elixir=float(data["elixir"]), hand=hand, draw_pile=[], played=played_count)
    enemy = PlayerState(elixir=opponent_state["elixir"], hand=opponent_state["probable_hand"], draw_pile=[])
    state = BattleState(time_left=int(data["timer_seconds"]),
                        players={side: player, opponent: enemy})

    for item in tracked_units:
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
            screen_x=item.get("screen_x"),
            screen_y=item.get("screen_y"),
            velocity_x=item.get("velocity_x"),
            velocity_y=item.get("velocity_y"),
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
    action_payload = {"card": action.card, "lane": action.lane, "placement": action.placement}
    if action.kind != "play" or action.card not in slots:
        recommendation = _build_recommendation(
            action, side, visible_units, slots, data["hand_slot_confidences"],
            None, opponent_state, observed_at,
        )
        return json.dumps({
            "ready": True, "reason": "wait", "command": None,
            "action": action_payload,
            "recommendation": recommendation,
            "opponent": opponent_state,
            "visible_towers": data["towers"],
            "hand_slots": list(slots),
            "hand_slot_confidences": list(data["hand_slot_confidences"]),
            "tracked_units": tracked_units,
            "active_tracks": _TRACKER.active_tracks(),
        })
    slot = slots.index(action.card)
    x, y = _placement_coordinates(action, side, tracked_units)
    command = {"card": action.card, "slot": slot, "x": x, "y": y}
    recommendation = _build_recommendation(
        action, side, visible_units, slots, data["hand_slot_confidences"],
        command, opponent_state, observed_at,
    )
    command["expires_at_ms"] = recommendation["expires_at_ms"]
    return json.dumps({
        "ready": True,
        "reason": "strategy_decision",
        "action": action_payload,
        "recommendation": recommendation,
        "opponent": opponent_state,
        "visible_towers": data["towers"],
        "hand_slots": list(slots),
        "hand_slot_confidences": list(data["hand_slot_confidences"]),
        "tracked_units": tracked_units,
        "active_tracks": _TRACKER.active_tracks(),
        "command": command,
    })
