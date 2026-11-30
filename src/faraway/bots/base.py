"""Interface every player implements – from the random bot up to ISMCTS.

The human in the terminal (faraway.cli.HumanPlayer) implements the same
interface, so the game loop (faraway.runner.play_game) does not care who
is deciding.

A player NEVER gets the full GameState, only an Observation: what that
particular player is allowed to see (see faraway.game.Observation).
"""

from __future__ import annotations

from typing import Protocol

from faraway.cards import Region, Sanctuary
from faraway.game import Observation


class Bot(Protocol):
    """Anything with a `name` and these three methods can play.

    Protocol means "duck typing with type hints": a class does not need to
    inherit from Bot, it just has to provide the same attributes/methods.
    """

    name: str

    def choose_region_to_play(self, obs: Observation) -> Region:
        """Which card from my hand (obs.hand) do I play this round?"""
        ...

    def choose_sanctuary(self, obs: Observation, options: list[Sanctuary]) -> Sanctuary:
        """Which of the drawn sanctuaries do I keep? Must return one of `options`."""
        ...

    def choose_from_market(self, obs: Observation, market: list[Region]) -> Region:
        """Which card do I take from the market? Must return one of `market`."""
        ...
