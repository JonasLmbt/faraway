"""The simplest possible bot: every decision is a random legal choice.

Useful as a baseline – every real bot should beat it clearly – and as a
template for writing your own bot.
"""

from __future__ import annotations

import random

from faraway.cards import Region, Sanctuary
from faraway.game import Observation


class RandomBot:
    def __init__(self, name: str = "RandomBot", seed: int | None = None):
        self.name = name
        self.rng = random.Random(seed)  # own rng: the bot's choices are reproducible too

    def choose_region_to_play(self, obs: Observation) -> Region:
        return self.rng.choice(obs.hand)

    def choose_sanctuary(self, obs: Observation, options: list[Sanctuary]) -> Sanctuary:
        return self.rng.choice(options)

    def choose_from_market(self, obs: Observation, market: list[Region]) -> Region:
        return self.rng.choice(market)
