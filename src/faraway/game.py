"""Game flow – NEXT STEP after scoring.py.

Flow (2–6 players)
--------------------------------------------------------------------
Setup:   Every player gets 3 regions in hand. Player count + 1 regions
         are placed face up in the middle (the market).

8 rounds, each consisting of:
  1. Play: all players SIMULTANEOUSLY choose one card from their hand and
     add it to the right end of their row.
  2. Sanctuaries (from round 2 on): whoever played a HIGHER number than in
     the previous round draws 1 + (clue icons in their tableau) sanctuaries,
     keeps one and discards the rest.
  3. Draw (not in round 8): in ascending order of the numbers just played,
     each player takes one card from the market. The leftover card is
     discarded and the market is refilled.

End: scoring.score_player() for every player. Most points wins.

Design notes for later (bots / server):
  - The state should be cheap to copy (MCTS plays out thousands of games)
    -> plain lists/tuples, no file or network access.
  - Randomness only through a passed-in random.Random(seed) -> reproducible.
  - For bots, build an observation that only contains what that player
    actually knows (own hand yes, other hands and the decks no).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from faraway.cards import Region, Sanctuary

ROUNDS = 8
HAND_SIZE = 3


@dataclass
class PlayerState:
    hand: list[Region] = field(default_factory=list)
    played: list[Region] = field(default_factory=list)
    sanctuaries: list[Sanctuary] = field(default_factory=list)


@dataclass
class GameState:
    players: list[PlayerState]
    region_deck: list[Region]
    sanctuary_deck: list[Sanctuary]
    market: list[Region] = field(default_factory=list)
    round: int = 1  # 1..8
    rng: random.Random = field(default_factory=random.Random)


def new_game(num_players: int, seed: int | None = None) -> GameState:
    """Shuffle, deal hands, lay out the market."""
    raise NotImplementedError


def needs_sanctuary(player: PlayerState) -> bool:
    """May the player draw sanctuaries after their most recent play?"""
    raise NotImplementedError


def turn_order(state: GameState) -> list[int]:
    """Player indices, sorted by the number of their most recently played card (ascending)."""
    raise NotImplementedError
