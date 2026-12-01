"""Part 1 – WHAT CAN STILL COME?

To estimate the final score, the bot needs a picture of the rest of the
game. That picture is an `Outlook`:

    "One future region card carries 0.21 stones on average, but there are
     only 4 stones left in all unseen regions. One future sanctuary carries
     0.18 stones on average. I will probably get 2.5 more sanctuaries."

Where the numbers come from
---------------------------
- Future regions can only be regions you haven't SEEN yet. Everything in
  any player's row, in the visible market or among the discarded market
  cards can't turn up again: obs.unseen_regions().
- Future sanctuaries can only be sanctuaries nobody keeps on the table:
  obs.unseen_sanctuaries(). If all thistle sanctuaries are already taken,
  no thistle can come from sanctuaries any more.
- How many sanctuaries you will still get depends on the card numbers:
  you get one whenever you play a HIGHER number than in the round before
  (expected_sanctuaries below).

"Target" is anything a scoring rule can count: the five icons (stone,
chimera, thistle, clue, night) and the four colors.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache

from faraway.cards import ICON_NAMES, Card, Color, Region, all_regions
from faraway.game import Observation
from faraway.scoring import count

# All things a scoring rule can count: the five icons and the four colors.
TARGETS = (*ICON_NAMES, *(color.value for color in Color))


@dataclass(frozen=True)
class Outlook:
    """Everything the estimate needs to know about the FUTURE of the game.

    region_avg[t]         average count of target t on ONE future region card
    region_left[t]        how many t exist in ALL unseen regions together –
                          a hard upper limit (you can't get more than exist)
    sanctuary_avg[t]      the same for one future sanctuary
    sanctuary_left[t]     ... and for all unseen sanctuaries together
    sanctuaries_expected  how many more sanctuaries I will probably get

    Example: region_avg["stone"] = 0.21, region_left["stone"] = 4
    """

    region_avg: dict[str, float]
    region_left: dict[str, int]
    sanctuary_avg: dict[str, float]
    sanctuary_left: dict[str, int]
    sanctuaries_expected: float = 0.0

    def __hash__(self) -> int:  # dicts aren't hashable; identity is good enough here
        return id(self)


def _averages(cards: Sequence[Card]) -> tuple[dict[str, float], dict[str, int]]:
    """For every target: (average count per card, total count) over `cards`.

    Example: 3 cards with 1, 0 and 2 stones -> average 1.0, total 3
    """
    totals = {t: count(t, cards) for t in TARGETS}
    n = max(1, len(cards))  # max(1, …) avoids dividing by zero for an empty list
    return {t: totals[t] / n for t in TARGETS}, totals


@cache
def default_outlook() -> Outlook:
    """The outlook if you know NOTHING about the game: all 68 regions, no sanctuaries.

    Used whenever no Observation is at hand (e.g. in small tests). Computed
    once and remembered (@cache), because the cards never change.
    """
    region_avg, region_left = _averages(list(all_regions().values()))
    nothing = {t: 0 for t in TARGETS}
    return Outlook(region_avg, region_left, {t: 0.0 for t in TARGETS}, nothing, 0.0)


def average_per_region() -> dict[str, float]:
    """Average count of every target over all 68 regions (e.g. red: 0.25, stone: 0.265)."""
    return default_outlook().region_avg


def expected_sanctuaries(obs: Observation, last_card: Region | None, rounds_left: int) -> float:
    """How many more sanctuaries will I probably get after playing `last_card`?

    Rule of the game: you get a sanctuary when your card is HIGHER than your
    card of the round before.

    next round    1.0 if a card left in my hand is higher than last_card –
                  I can simply play it then.
                  Otherwise: the chance that a card I take from the market is
                  higher, estimated by the share of unseen regions above it.
    later rounds  0.5 each (a random next card is higher about half the time)

    Never more than there are sanctuaries left.

    Example: last card 20, hand still holds a 45, 4 rounds left
             -> 1.0 + 0.5 × 3 = 2.5
    """
    if rounds_left <= 0:
        return 0.0
    if last_card is None:  # nothing played yet: the next card can't give a sanctuary
        return min(0.5 * (rounds_left - 1), len(obs.unseen_sanctuaries()))

    hand_left = [c for c in obs.hand if c.id != last_card.id]
    if any(c.id > last_card.id for c in hand_left):
        next_round = 1.0
    else:
        unseen = obs.unseen_regions()
        next_round = sum(c.id > last_card.id for c in unseen) / max(1, len(unseen))

    expected = next_round + 0.5 * (rounds_left - 1)
    return min(expected, len(obs.unseen_sanctuaries()))

    # IDEA: 0.5 for later rounds ignores how high your cards are. If you
    # play 60, 65, 68 in a row you won't get much after that.
    # IDEA: more clue icons = more sanctuaries to choose from = BETTER ones.


def make_outlook(obs: Observation, last_card: Region | None, rounds_left: int,
                 sanctuary_now: bool = False) -> Outlook:
    """The outlook of one player, using everything the Observation shows.

    obs            what the player knows
    last_card      the card the player is about to play (or played last)
    rounds_left    how many more region cards will follow it
    sanctuary_now  does last_card give a sanctuary in THIS round already?
                   (Then one more sanctuary is certain.)
    """
    region_avg, region_left = _averages(obs.unseen_regions())
    sanctuary_avg, sanctuary_left = _averages(obs.unseen_sanctuaries())
    expected = expected_sanctuaries(obs, last_card, rounds_left) + (1.0 if sanctuary_now else 0.0)
    return Outlook(region_avg, region_left, sanctuary_avg, sanctuary_left, expected)

    # IDEA: your own HAND is known and will (mostly) be played. Its icons are
    # a better guess for the next one or two cards than the unseen average.
