"""Simplified deterministic combat engine for local policy evaluation only."""
import math
from .cards import CARDS
from .models import Action, Unit

PLACEMENT_PROGRESS = {
    "back": 0.05,
    "middle": 0.28,
    "bridge": 0.58,
    "defensive": 0.18,
    "spell_cluster": 0.0,
}
ARENA_LENGTH_TILES = 32.0
NORMAL_ELIXIR_SECONDS = 2.8
DOUBLE_ELIXIR_SECONDS = 1.4
UNIT_SPEED_SCALE = 0.012


def _world_position(unit):
    """Convert side-relative progress into a shared left-to-right arena axis."""
    return unit.progress if unit.side == "blue" else 1.0 - unit.progress


def _spell_cluster_targets(units, radius=0.13):
    """Return only the densest observed cluster; missing positions are not guessed."""
    points = []
    for unit in units:
        try:
            x, y = float(unit.screen_x), float(unit.screen_y)
        except (AttributeError, TypeError, ValueError):
            continue
        if math.isfinite(x) and math.isfinite(y) and 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0:
            points.append((unit, x, y))
    best = []
    for _, x, y in points:
        cluster = [
            unit for unit, px, py in points
            if math.hypot(px - x, py - y) <= radius
        ]
        if len(cluster) > len(best):
            best = cluster
    if best:
        return best
    # If screen coordinates exist, they are authoritative. Do not fall back
    # to lane progress after proving that the visible troops are far apart.
    if points:
        return []

    # Sandbox troops always have side-relative progress, even when they do not
    # originate from screenshots. Use that one-dimensional lane coordinate as
    # the simulation's spell geometry; never invent screen coordinates.
    progress_points = []
    for unit in units:
        try:
            progress = float(unit.progress)
        except (AttributeError, TypeError, ValueError):
            continue
        if math.isfinite(progress) and 0.0 <= progress <= 1.0:
            progress_points.append((unit, progress))
    progress_best = []
    for _, progress in progress_points:
        cluster = [
            unit for unit, other_progress in progress_points
            if abs(other_progress - progress) <= radius
        ]
        if len(cluster) > len(progress_best):
            progress_best = cluster
    if progress_best:
        return progress_best
    return units if len(units) == 1 else []


class BattleEngine:
    """Sandbox only; never connects to or controls the official game."""

    def apply(self, state, side, action):
        if state.winner or side not in state.players:
            return False
        player = state.players[side]
        if action.kind == "wait":
            return True
        if (action.kind != "play" or action.card not in player.hand
                or action.card not in CARDS or action.lane not in ("left", "right")
                or action.placement not in PLACEMENT_PROGRESS):
            return False
        card = CARDS[action.card]
        if card.role == "unsupported_spell" or player.elixir < card.cost:
            return False
        player.elixir -= card.cost
        player.hand.remove(action.card)
        # Clash Royale keeps a four-card hand: draw the next card, then put
        # the played card at the back of the cycle.
        if not player.draw_pile:
            player.draw_pile.append(action.card)
        else:
            player.hand.append(player.draw_pile.pop(0))
            player.draw_pile.append(action.card)
        player.played += 1

        if card.role == "spell":
            lane_targets = [
                unit for unit in state.units
                if unit.side != side and unit.lane == action.lane
            ]
            targets = _spell_cluster_targets(lane_targets)
            for unit in targets:
                unit.hp -= card.damage
            state.log.append(f"{side}: {card.name} hit {len(targets)} target(s) in {action.lane}")
        else:
            progress = PLACEMENT_PROGRESS[action.placement]
            state.units.append(Unit(
                card.name, side, action.lane, card.hp, card.hp, card.damage,
                card.speed, card.range, card.role, card.splash, card.air, progress, 0,
            ))
            state.log.append(f"{side}: {card.name} deployed {action.placement} in {action.lane}")
        state.units = [unit for unit in state.units if unit.hp > 0]
        return True

    def tick(self, state, seconds=1):
        for _ in range(max(0, int(seconds))):
            if state.winner:
                return
            state.time_left = max(0, state.time_left - 1)
            regen = (1.0 / DOUBLE_ELIXIR_SECONDS if state.time_left <= 60
                     else 1.0 / NORMAL_ELIXIR_SECONDS)
            for player in state.players.values():
                player.elixir = min(10.0, player.elixir + regen)

            # Troops engage only enemies in the same lane and within a
            # simplified normalized attack range. Otherwise they advance.
            for side in ("blue", "red"):
                enemy = "red" if side == "blue" else "blue"
                for lane in ("left", "right"):
                    own = [u for u in state.units if u.side == side and u.lane == lane and u.hp > 0]
                    foes = [u for u in state.units if u.side == enemy and u.lane == lane and u.hp > 0]
                    for unit in own:
                        unit.cooldown = max(0, unit.cooldown - 1)
                        world = _world_position(unit)
                        reach = max(0.035, unit.attack_range / ARENA_LENGTH_TILES)
                        targets = [
                            foe for foe in foes
                            if foe.hp > 0 and abs(world - _world_position(foe)) <= reach
                        ]
                        if targets and unit.cooldown <= 0:
                            ordered_targets = sorted(
                                targets,
                                key=lambda foe: abs(world - _world_position(foe)),
                            )
                            if unit.splash:
                                # Splash applies one hit to each nearby target;
                                # it does not multiply all damage onto one troop.
                                for target in ordered_targets[:3]:
                                    target.hp -= unit.damage
                            else:
                                ordered_targets[0].hp -= unit.damage
                            unit.cooldown = 1
                        elif not targets:
                            enemy_tower_world = 1.0 if side == "blue" else 0.0
                            tower = state.towers[(enemy, lane)]
                            tower_reach = max(0.035, unit.attack_range / ARENA_LENGTH_TILES)
                            if (abs(enemy_tower_world - world) <= tower_reach
                                    and unit.cooldown <= 0):
                                tower.hp = max(0.0, tower.hp - unit.damage)
                                unit.cooldown = 1
                            elif unit.speed > 0 and unit.progress < 1:
                                unit.progress = min(1.0, unit.progress + unit.speed * UNIT_SPEED_SCALE)

            # Princess towers defend their own side and can hit either air or
            # ground in this abstract engine.
            for side in ("blue", "red"):
                enemy = "red" if side == "blue" else "blue"
                tower_world = 0.0 if side == "blue" else 1.0
                for lane in ("left", "right"):
                    tower = state.towers[(side, lane)]
                    tower.cooldown = max(0, tower.cooldown - 1)
                    threats = [
                        unit for unit in state.units
                        if unit.side == enemy and unit.hp > 0 and unit.lane == lane
                        and abs(tower_world - _world_position(unit))
                        <= tower.attack_range / ARENA_LENGTH_TILES
                    ]
                    if threats and tower.cooldown <= 0:
                        target = max(threats, key=lambda unit: unit.damage)
                        target.hp -= tower.damage
                        tower.cooldown = 1

            state.units = [unit for unit in state.units if unit.hp > 0]
            blue_hp = sum(t.hp for (side, _), t in state.towers.items() if side == "blue")
            red_hp = sum(t.hp for (side, _), t in state.towers.items() if side == "red")
            if blue_hp <= 0 or red_hp <= 0:
                state.winner = "red" if blue_hp <= 0 else "blue"
            elif state.time_left == 0:
                state.winner = "blue" if blue_hp > red_hp else "red" if red_hp > blue_hp else "draw"
