"""Tactical policy for the local sandbox.

The policy evaluates the complete visible board, protects endangered towers,
uses efficient counters, and avoids spending spells on low-value targets.
"""
from .cards import CARDS
from .models import Action
from .knowledge import counter_value
import math

LANES = ("left", "right")

# Flying troops must not be answered with ground-only units/buildings.
AIR_UNITS = {
    "balloon", "lava_hound", "baby_dragon", "minions", "bats",
    "minion_horde", "mega_minion", "inferno_dragon", "electro_dragon",
    "phoenix", "skeleton_dragons", "skeleton_barrel", "flying_machine",
}


def _is_air_threat(unit):
    name = str(getattr(unit, "name", "") or "").strip().lower()
    name = name.replace(" ", "_").replace("-", "_")
    for prefix in ("enemy_", "red_", "ally_", "blue_"):
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    return name in AIR_UNITS


def _approach_multiplier(unit, side):
    """Bounded urgency bonus for a tracked enemy moving toward our tower."""
    try:
        velocity_y = float(unit.velocity_y)
    except (AttributeError, TypeError, ValueError):
        return 1.0
    if not math.isfinite(velocity_y):
        return 1.0
    moving_toward = (side == "blue" and velocity_y > 0) or (side == "red" and velocity_y < 0)
    return 1.0 + min(0.25, abs(velocity_y) * 0.45) if moving_toward else 1.0


def _best_spell_cluster(units, radius=0.13):
    """Return the largest observed screen-space cluster; never group by lane alone."""
    points = []
    for unit in units:
        try:
            x, y = float(unit.screen_x), float(unit.screen_y)
        except (AttributeError, TypeError, ValueError):
            continue
        if math.isfinite(x) and math.isfinite(y) and 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0:
            points.append((unit, x, y))
    best = []
    best_damage = -1.0
    for _, x, y in points:
        cluster = [
            unit for unit, px, py in points
            if math.hypot(px - x, py - y) <= radius
        ]
        damage = sum(max(0.0, float(unit.damage)) for unit in cluster)
        if len(cluster) > len(best) or (len(cluster) == len(best) and damage > best_damage):
            best, best_damage = cluster, damage
    return best


class StrategyAgent:
    def choose(self, state, side="blue", opponent_elixir=None, opponent_uncertainty=3.0,
               opponent_unavailable_cards=(), opponent_probable_hand=()):
        player = state.players[side]
        enemies = [u for u in state.units if u.side != side]
        allies = [u for u in state.units if u.side == side]
        towers = {lane: state.towers[(side, lane)] for lane in LANES}

        # Estimate incoming danger separately for each lane.
        danger = {}
        for lane in LANES:
            incoming = [u for u in enemies if u.lane == lane]
            tower = towers[lane]
            danger[lane] = sum(
                (u.damage * 2.4 + u.hp * 0.035) *
                (1.0 + max(0.0, u.progress - 0.35)) *
                _approach_multiplier(u, side)
                for u in incoming
            )
            if tower.hp < 650:
                danger[lane] *= 1.35
        defend_lane = max(LANES, key=lambda lane: danger[lane])

        # Prefer building a push behind surviving friendly troops.
        lane_pressure = {
            lane: sum(u.hp * 0.025 + u.damage * 1.3 for u in allies if u.lane == lane)
            for lane in LANES
        }
        attack_scores = {
            lane: (
                state.towers[("red" if side == "blue" else "blue", lane)].hp
                - lane_pressure[lane] * 5
            )
            for lane in LANES
        }
        if abs(attack_scores["left"] - attack_scores["right"]) < 1e-6:
            # Alternate equal-value pushes instead of always choosing left.
            attack_lane = LANES[player.played % 2]
        else:
            attack_lane = min(LANES, key=lambda lane: attack_scores[lane])

        affordable = [
            (name, CARDS[name]) for name in player.hand
            if name in CARDS and CARDS[name].role != "unsupported_spell"
            and CARDS[name].cost <= player.elixir
        ]
        if not affordable:
            return Action("wait")

        # Do not abandon an unanswered air-only push to place a ground card
        # in the opposite lane. Wait unless an affordable air-targeting card
        # or an allied air-targeting unit can actually address the threat.
        air_threats_all = [u for u in enemies if _is_air_threat(u)]
        ground_threats_all = [u for u in enemies if not _is_air_threat(u)]
        allied_air_cover = any(u.air and u.hp > 0 for u in allies)
        affordable_air_answer = any(card.air for _, card in affordable)
        if air_threats_all and not ground_threats_all and not allied_air_cover and not affordable_air_answer:
            return Action("wait")

        # A spell is only worthwhile when it hits a meaningful cluster or
        # prevents an imminent high-damage connection.
        enemy_by_lane = {
            lane: [u for u in enemies if u.lane == lane]
            for lane in LANES
        }
        best = None
        best_score = -1e9
        opponent_low = (opponent_elixir is not None and
                        opponent_elixir + max(0.0, opponent_uncertainty) <= 2.5)
        for name, card in affordable:
            for lane in LANES:
                foes = enemy_by_lane[lane]
                # Never deploy a ground-only answer against an air-only push.
                # Card.air describes whether the card can target flying troops.
                air_threats = [u for u in foes if _is_air_threat(u)]
                has_air_support = any(
                    u.air and u.hp > 0 for u in allies if u.lane == lane
                )
                if air_threats and not card.air and not has_air_support:
                    continue
                urgent = danger[lane] > 0 and lane == defend_lane
                support = [u for u in allies if u.lane == lane]
                score = 0.0
                placement = "middle"

                if card.role == "win_condition" and opponent_probable_hand:
                    likely_counters = {
                        "hog_rider": {"cannon", "tesla", "bomb_tower", "inferno_tower", "tombstone"},
                        "giant": {"inferno_tower", "inferno_dragon", "pekka", "mini_pekka"},
                        "golem": {"inferno_tower", "inferno_dragon", "pekka", "mini_pekka"},
                        "balloon": {"musketeer", "archers", "tesla", "hunter", "electro_wizard"},
                        "mega_knight": {"pekka", "mini_pekka", "inferno_tower", "inferno_dragon"},
                    }
                    if likely_counters.get(name, set()).intersection(opponent_probable_hand):
                        score -= 9.0
                if card.role == "spell":
                    cluster = _best_spell_cluster(foes)
                    if len(cluster) >= 2:
                        score += sum(min(card.damage, u.hp) for u in cluster) * 0.075
                        score += 12 * (len(cluster) - 1)
                        placement = "spell_cluster"
                    elif len(foes) == 1 and urgent:
                        foe = foes[0]
                        if foe.damage >= 100 or foe.progress >= 0.78:
                            score += min(card.damage, foe.hp) * 0.065 + 15
                            placement = "spell_cluster"
                    else:
                        # Two detections in one lane are not necessarily close
                        # enough for a spell; missing coordinates are not a cluster.
                        continue
                elif lane == defend_lane and foes:
                    score += min(danger[lane], 100) * 0.48
                    # Explicit matchup knowledge rewards a real counter for the
                    # exact observed threat (e.g. Mini P.E.K.K.A vs Mega Knight).
                    score += sum(counter_value(u.name, name) for u in foes)
                    if card.role == "generic":
                        score += min(danger[lane], 60) * 0.18 - 8
                    if card.role == "tank_killer" and any(u.hp > 450 for u in foes):
                        score += 28
                    if card.role in ("splash", "air_splash") and len(foes) >= 2:
                        score += 24
                    if card.role == "building":
                        score += 18 if any(u.role == "win_condition" for u in foes) else 5
                    placement = "defensive"
                else:
                    if lane != attack_lane:
                        score -= 8
                    score += 18 + min(lane_pressure[lane], 35) * 0.35
                    if card.role == "win_condition":
                        score += 28
                        placement = "back"
                    elif card.role in ("ranged", "splash", "air_splash"):
                        score += 12 if support else 4
                        placement = "back" if support else "middle"
                    elif card.role == "tank_killer":
                        score -= 4
                        placement = "middle"
                    elif card.role == "generic":
                        score += max(-4, 7 - card.cost * 1.4)
                        placement = "back" if card.cost >= 4 else "middle"
                    else:
                        placement = "bridge" if card.cost <= 2 else "middle"

                # Exploit a confirmed low-elixir window only when our own tower
                # is safe. Unknown opponent elixir is never treated as zero.
                if opponent_low and not urgent and lane != defend_lane:
                    score += 12 if card.role == "win_condition" else 6

                # Preserve enough elixir to answer an active dangerous push.
                reserve = 2.0 if max(danger.values()) > 35 else 0.0
                if card.cost > player.elixir - reserve and not (
                    lane == defend_lane and urgent
                ):
                    continue

                # Avoid spending a costly card when a cheaper available
                # counter has nearly the same tactical value.
                score -= card.cost * 2.1
                if card.cost <= 2:
                    score += 2
                if score > best_score:
                    best_score = score
                    best = Action("play", name, lane, placement)

        if best is not None and best_score > 1:
            return best

        # Do not idle merely because every affordable card scored below the
        # tactical threshold. This commonly happens with expensive counters
        # (for example P.E.K.K.A) when no enemy unit is currently visible.
        # Fall back to the cheapest safe troop so the live agent keeps cycling
        # and applying pressure instead of silently issuing no command.
        fallback_lane = defend_lane if danger[defend_lane] > 0 else attack_lane
        fallback_foes = enemy_by_lane[fallback_lane]
        reserve = 2.0 if max(danger.values()) > 35 else 0.0
        has_air_support = any(
            u.air and u.hp > 0 for u in allies if u.lane == fallback_lane
        )
        fallback_cards = []
        for hand_index, name in enumerate(player.hand):
            card = CARDS.get(name)
            if card is None or card.role in ("spell", "unsupported_spell"):
                continue
            if card.cost > player.elixir:
                continue
            urgent_defence = fallback_lane == defend_lane and danger[fallback_lane] > 0
            if card.cost > player.elixir - reserve and not urgent_defence:
                continue
            if any(_is_air_threat(u) for u in fallback_foes) and not card.air and not has_air_support:
                continue
            fallback_cards.append((card.cost, hand_index, name, card))

        if fallback_cards:
            _, _, name, card = min(fallback_cards, key=lambda item: (item[0], item[1]))
            placement = "defensive" if fallback_foes else (
                "back" if card.role == "win_condition" or card.cost >= 4 else "middle"
            )
            return Action("play", name, fallback_lane, placement)

        return Action("wait")
