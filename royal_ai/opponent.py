"""Tracks publicly observed opponent plays and estimates card rotation."""
from collections import deque


class OpponentCycle:
    def __init__(self, deck_size=8):
        self.deck_size = deck_size
        self.observed = deque(maxlen=deck_size)
        self.counts = {}

    def record_play(self, card_name):
        name = str(card_name).strip().lower()
        if not name:
            return
        self.observed.append(name)
        self.counts[name] = self.counts.get(name, 0) + 1

    def estimate(self):
        # The exact hand is not observable. Return recent plays and counts as
        # evidence, never as a claim that a hidden card is currently in hand.
        return {
            "recently_played": list(self.observed),
            "play_counts": dict(self.counts),
            "confidence": "observed-history-only",
        }
