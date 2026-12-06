"""Evidence-based opponent deck, cycle and elixir estimation.

Only newly observed opponent deployments are counted. The hidden hand is never
reported as certain: a probable hand is emitted only after eight distinct
cards have been observed.
"""
from collections import deque

from .cards import CARDS
from .knowledge import CARD_CATALOG

# Detected battlefield unit -> card key in royal_ai.cards.
UNIT_TO_CARD = {
    "archer": "archers", "archers": "archers",
    "barbarian": "barbarians", "barbarians": "barbarians",
    "knight": "knight", "giant": "giant", "hog": "hog_rider",
    "hog_rider": "hog_rider", "mini_pekka": "mini_pekka",
    "musketeer": "musketeer", "valkyrie": "valkyrie",
    "bomber": "bomber", "baby_dragon": "baby_dragon",
    "skeleton": "skeletons", "skeletons": "skeletons",
    "skeleton_dragon": "skeleton_dragons", "skeleton_dragons": "skeleton_dragons",
    "mega_minion": "mega_minion",
    "elixir_golem_big": "elixir_golem",
    "goblin": "goblins", "goblins": "goblins",
    "spear_goblin": "goblins", "minion": "minions",
    "minions": "minions", "bat": "bats", "bats": "bats",
    "pekka": "pekka", "mega_knight": "mega_knight",
    "inferno_tower": "inferno_tower", "inferno_dragon": "inferno_dragon",
    "hunter": "hunter", "tesla": "tesla", "cannon": "cannon",
    "bomb_tower": "bomb_tower", "tombstone": "tombstone",
    "wizard": "wizard", "balloon": "balloon", "golem": "golem",
    "sparky": "sparky", "electro_wizard": "electro_wizard",
    "electro_dragon": "electro_dragon", "electro_spirit": "electro_spirit",
    "ice_spirit": "ice_spirit", "fire_spirit": "fire_spirit",
    "ice_golem": "ice_golem", "dart_goblin": "dart_goblin",
    "princess": "princess", "miner": "miner", "lumberjack": "lumberjack",
    "giant_skeleton": "giant_skeleton", "royal_hogs": "royal_hogs",
    "royal_hog": "royal_hogs", "royal_giant": "royal_giant",
    "royal_recruit": "royal_recruits", "guard": "guards",
    "guards": "guards", "elite_barbarian": "elite_barbarians",
    "dark_prince": "dark_prince", "bandit": "bandit",
    "firecracker": "firecracker", "executioner": "executioner",
    "battle_ram": "battle_ram", "ram_rider": "ram_rider",
    "goblin_drill": "goblin_drill", "goblin_giant": "goblin_giant",
    "fisherman": "fisherman", "flying_machine": "flying_machine",
    "golden_knight": "golden_knight", "goblin_cage": "goblin_cage",
    "heal_spirit": "heal_spirit", "lava_hound": "lava_hound",
    "little_prince": "little_prince", "magic_archer": "magic_archer",
    "mighty_miner": "mighty_miner", "monk": "monk",
    "mother_witch": "mother_witch", "night_witch": "night_witch",
    "phoenix": "phoenix", "phoenix_big": "phoenix", "royal_ghost": "royal_ghost",
    "skeleton_dragons": "baby_dragon", "skeleton_barrel": "skeleton_barrel",
    "zappies": "zappies", "goblin_demolisher": "goblin_demolisher",
    "goblin_machine": "goblin_machine", "berserker": "berserker",
    "rune_giant": "rune_giant", "boss_bandit": "boss_bandit",
    "arrows": "arrows", "fireball": "fireball", "zap": "zap",
    "poison": "poison", "the_log": "the_log", "rocket": "rocket",
    "lightning": "lightning", "freeze": "freeze", "earthquake": "earthquake",
    "tornado": "tornado", "goblin_barrel": "goblin_barrel",
    "barbarian_barrel": "barbarian_barrel", "giant_snowball": "giant_snowball",
    "graveyard": "graveyard", "rage": "rage", "clone": "clone",
    "royal_delivery": "royal_delivery", "goblin_curse": "goblin_curse",
    "vines": "vines", "spear_goblins": "spear_goblins",
    "wall_breakers": "wall_breakers", "rascals": "rascals",
    "elixir_golem": "elixir_golem", "barbarians": "barbarians",
}


class OpponentCycle:
    """Track revealed opponent plays, estimated elixir and the 8-card cycle."""

    def __init__(self, deck_size=8):
        self.deck_size = deck_size
        self.observed = deque(maxlen=32)
        self.counts = {}
        self.elixir = 5.0
        self.uncertainty = 2.5
        self.last_time_left = None
        self._tracks = []
        self._last_play_at = {}

    def reset(self):
        self.__init__(self.deck_size)

    def record_play(self, card_name):
        name = str(card_name or "").strip().lower().replace(" ", "_").replace(".", "").replace("-", "_")
        if not name:
            return False
        profile = CARDS.get(name)
        reference = CARD_CATALOG.get(name)
        cost = profile.cost if profile is not None else (reference.elixir if reference else None)
        if cost is None:
            return False
        self.observed.append(name)
        self.counts[name] = self.counts.get(name, 0) + 1
        self.elixir = max(0.0, self.elixir - float(cost))
        return True

    def update_frame(self, units, time_left):
        """Update from visible units; positions are normalized 0..1 arena progress."""
        if time_left is not None:
            current = int(time_left)
            if self.last_time_left is None:
                elapsed = max(0, 180 - current)
                normal = min(elapsed, 120)
                fast = max(0, elapsed - normal)
                self.elixir = min(10.0, 5.0 + normal / 2.8 + fast / 1.4)
                self.uncertainty = min(4.0, 1.0 + elapsed * 0.035)
            else:
                delta = self.last_time_left - current
                if delta < -12:
                    self.reset()
                elif delta > 0:
                    # Clash Royale's standard 1x / 2x elixir phases.
                    normal = min(delta, max(0, self.last_time_left - 60))
                    fast = max(0, delta - normal)
                    self.elixir = min(10.0, self.elixir + normal / 2.8 + fast / 1.4)
                    if delta > 4:
                        self.uncertainty = min(4.0, self.uncertainty + 0.12 * (delta - 4))
                    else:
                        # Time alone must not create false confidence: an
                        # opponent card may have been missed between frames.
                        self.uncertainty = min(4.0, self.uncertainty + 0.01 * delta)
            self.last_time_left = current

        now = float(180 - int(time_left)) if time_left is not None else 0.0
        seen = set()
        frame_new = set()
        refreshed = []
        for unit in units or []:
            if str(unit.get("side", "")) != "red":
                continue
            raw = str(unit.get("name", "")).lower()
            card = UNIT_TO_CARD.get(raw)
            if not card or (card not in CARDS and card not in CARD_CATALOG):
                continue
            lane = str(unit.get("lane", "left"))
            progress = float(unit.get("progress", 0.5))
            matched = None
            for track in self._tracks:
                if track["card"] == card and track["lane"] == lane and abs(track["progress"] - progress) <= 0.22:
                    matched = track
                    break
            if matched is not None:
                matched["progress"] = progress
                matched["seen_at"] = now
                refreshed.append(matched)
            else:
                key = (card, lane)
                last = self._last_play_at.get(key, -9999.0)
                # Several members of a swarm or repeated boxes from one spell
                # in the same frame count as one card play.
                if key not in frame_new and now - last >= 1.6:
                    if self.record_play(card):
                        frame_new.add(key)
                        self._last_play_at[key] = now
                        self.uncertainty = max(1.2, self.uncertainty - 0.15)
                refreshed.append({"card": card, "lane": lane, "progress": progress, "seen_at": now})
        # Keep recently visible tracks; a continuous troop must not be re-counted.
        self._tracks = [t for t in (self._tracks + refreshed) if now - t["seen_at"] <= 7.0]
        # Remove duplicates created by multiple boxes for the same troop in one frame.
        unique = {}
        for track in self._tracks:
            k = (track["card"], track["lane"], round(track["progress"] / 0.08))
            if k not in unique or track["seen_at"] > unique[k]["seen_at"]:
                unique[k] = track
        self._tracks = list(unique.values())
        return self.estimate()

    def estimate(self):
        all_seen = list(dict.fromkeys(self.observed))
        deck = all_seen[:self.deck_size]
        probable_hand = []
        if len(all_seen) >= self.deck_size:
            recent = list(self.observed)[-4:]
            probable_hand = [c for c in deck if c not in recent]
        return {
            "elixir": round(max(0.0, min(10.0, self.elixir)), 1),
            "uncertainty": round(self.uncertainty, 2),
            "known_deck": deck[:self.deck_size],
            "probable_hand": probable_hand,
            "next_cycle_card": list(self.observed)[-4] if len(self.observed) >= 4 else None,
            "recently_played": [name.replace("_", " ") for name in list(self.observed)[-8:]],
            "play_counts": dict(self.counts),
            "confidence": "observed-history-only",
        }
