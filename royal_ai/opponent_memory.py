"""Persistent, evidence-based opponent memory and elixir/cycle estimator."""
import json
from pathlib import Path

class OpponentMemory:
    def __init__(self, path="data/opponent_memory.json", deck_size=8):
        self.path = Path(path)
        self.deck_size = deck_size
        self.plays = []
        self.last_time_remaining = None
        self.elixir_estimate = None
        self.elixir_uncertainty = 2.0
        self.match_id = None
        self.next_index = 0
        self.load()

    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.plays = data.get("plays", [])[-100:]
            self.last_time_remaining = data.get("last_time_remaining")
            self.elixir_estimate = data.get("elixir_estimate")
            self.elixir_uncertainty = float(data.get("elixir_uncertainty", 2.0))
            self.match_id = data.get("match_id")
            self.next_index = int(data.get("next_index", max((p.get("index", -1) for p in self.plays), default=-1) + 1))
        except (OSError, ValueError, TypeError):
            pass

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "plays": self.plays[-100:],
                "last_time_remaining": self.last_time_remaining,
                "elixir_estimate": self.elixir_estimate,
                "elixir_uncertainty": self.elixir_uncertainty,
                "match_id": self.match_id,
                "next_index": self.next_index,
            }
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            temp.replace(self.path)
        except OSError:
            # Read-only/mobile environments can still use in-memory tracking.
            pass

    def start_match(self, match_id=None):
        self.plays = []
        self.last_time_remaining = None
        self.elixir_estimate = 5.0
        self.elixir_uncertainty = 2.0
        self.match_id = match_id
        self.next_index = 0
        self.save()

    @staticmethod
    def _regen_rate(time_remaining):
        if time_remaining is None:
            return 1.0 / 2.8
        if time_remaining > 60:
            return 1.0 / 2.8
        if time_remaining > 0:
            return 1.0 / 1.4
        return 1.0 / 0.9

    def update_clock(self, time_remaining):
        if time_remaining is None:
            return
        now = max(0, int(time_remaining))
        if self.last_time_remaining is None:
            self.last_time_remaining = now
            self.save()
            return
        elapsed = max(0, self.last_time_remaining - now)
        if self.elixir_estimate is not None and elapsed:
            # Split the interval at the double/triple-elixir boundaries.
            old = self.last_time_remaining
            gained = 0.0
            cursor = old
            while cursor > now:
                # Split the interval at the 60s double-elixir boundary and at
                # zero, where overtime elixir is faster again.
                if cursor > 60:
                    step = min(cursor - now, cursor - 60)
                elif cursor > 0:
                    step = min(cursor - now, cursor)
                else:
                    step = cursor - now
                if step <= 0:
                    break
                gained += step * self._regen_rate(cursor - 1)
                cursor -= step
            self.elixir_estimate = min(10.0, self.elixir_estimate + gained)
            self.elixir_uncertainty = min(3.0, self.elixir_uncertainty + elapsed * 0.003)
        self.last_time_remaining = now
        self.save()

    def record_play(self, card_name, time_remaining=None, cost=None, confidence=1.0):
        self.update_clock(time_remaining)
        name = str(card_name or "").strip().lower().replace(" ", "_")
        if not name:
            return
        if self.elixir_estimate is not None and cost is not None:
            self.elixir_estimate = max(0.0, self.elixir_estimate - float(cost))
            self.elixir_uncertainty = min(3.0, self.elixir_uncertainty + (1.0-confidence)*0.4)
        self.plays.append({
            "card": name,
            "time_remaining": time_remaining,
            "cost": cost,
            "confidence": round(float(confidence), 3),
            "index": self.next_index,
        })
        self.next_index += 1
        self.plays = self.plays[-100:]
        self.save()

    def recently_played(self):
        return [p["card"] for p in self.plays[-self.deck_size:]]

    def unavailable_cards(self):
        # A played card normally returns after four other cards are played.
        result = []
        for play in self.plays:
            later = sum(1 for p in self.plays if p["index"] > play["index"])
            if later < 4:
                result.append(play["card"])
        return result

    def estimate(self):
        return {
            "recently_played": self.recently_played(),
            "play_counts": {name: sum(p["card"] == name for p in self.plays) for name in sorted({p["card"] for p in self.plays})},
            "cards_not_yet_cycled_back": self.unavailable_cards(),
            "opponent_elixir_estimate": None if self.elixir_estimate is None else round(self.elixir_estimate, 1),
            "elixir_uncertainty": round(self.elixir_uncertainty, 1),
            "low_elixir_opportunity": self.elixir_estimate is not None and self.elixir_estimate + self.elixir_uncertainty < 3.0,
            "confidence": "observed-plays-plus-elixir-model",
        }
