"""Interface every bot implements – from the random bot up to ISMCTS.

You decide the exact shape of the observation once game.py exists.
The only important thing: a bot NEVER gets the full GameState, only what
that particular player is allowed to see.
"""

from __future__ import annotations

from typing import Any, Protocol

from faraway.cards import Region, Sanctuary


class Bot(Protocol):
    name: str

    def choose_region_to_play(self, obs: Any) -> Region:
        """Which card from my hand do I play this round?"""
        ...

    def choose_sanctuary(self, obs: Any, options: list[Sanctuary]) -> Sanctuary:
        """Which of the drawn sanctuaries do I keep?"""
        ...

    def choose_from_market(self, obs: Any, market: list[Region]) -> Region:
        """Which card do I take from the market?"""
        ...
