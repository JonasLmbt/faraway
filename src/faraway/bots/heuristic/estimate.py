"""Part 3 – WHAT IS IT WORTH?

Expected points of one card, and of a whole tableau. It mirrors scoring.py,
just with expectations instead of exact counts:

    scoring.py                            estimate.py
    ----------                            -----------
    count(target, visible)            ->  expected_count(target, visible, …)
    requirement fulfilled? yes / no   ->  requirement_chance(…)  0.0 … 1.0
    points_for(scoring, visible)      ->  _points(scoring, visible, …)
    score_player(regions, sanctuaries) -> estimate_final(regions, sanctuaries, …)

With rounds_left = 0 (nothing can come any more) and no outlook, both give
exactly the same result – a test checks this with real games.
"""

from __future__ import annotations

from collections.abc import Sequence

from faraway.bots.heuristic.outlook import Outlook
from faraway.bots.heuristic.probability import expected_count, progress, requirement_chance
from faraway.cards import Card, Color, ColorSet, Flat, Per, Region, Sanctuary


def _points(scoring, visible: Sequence[Card], rounds_left: int, outlook: Outlook | None) -> float:
    """Like points_for() in scoring.py, but with EXPECTED counts.

        Flat(12)                 -> 12
        Per(("night",), 3)       -> 3 × expected nights
        Per(("yellow","blue"), 2)-> 2 × (expected yellow + expected blue)
        ColorSet(10)             -> 10 × the smallest expected count of the four colors
    """
    match scoring:
        case None:
            return 0.0
        case Flat(points):
            return points
        case Per(targets, points):
            return points * sum(expected_count(t, visible, rounds_left, outlook) for t in targets)
        case ColorSet(points):
            return points * min(expected_count(c.value, visible, rounds_left, outlook) for c in Color)
    raise ValueError(f"Unknown scoring {scoring!r}")


def estimate_card(card: Card, visible: Sequence[Card], rounds_left: int, outlook: Outlook | None = None,
                  progress_weight: float = 0.0) -> float:
    """Expected points of ONE card that currently sees `visible`.

        chance × points      (sanctuaries have no requirement -> chance 1)

    progress_weight (0 … 1) mixes in a simpler idea: every wonder already
    collected earns its share of the points right away, e.g. "24 points,
    needs 5 stones" credits 24/5 points per visible stone:

        value = points × ((1 − w) × chance + w × progress)

    Measured: w = 0 (only the probability) plays clearly better – the share
    also rewards missions that can't be finished any more. At the very end
    (rounds_left = 0) only the real result counts, so the share is ignored.
    """
    if isinstance(card, Region):
        chance = requirement_chance(card.requirement, visible, rounds_left, outlook)
        if progress_weight and rounds_left > 0 and chance < 1:
            share = progress(card.requirement, visible)
            chance = (1 - progress_weight) * chance + progress_weight * share
        if chance == 0:
            return 0.0  # no need to compute points that will never count
    else:
        chance = 1.0
    return chance * _points(card.scoring, visible, rounds_left, outlook)


def estimate_cards(played: Sequence[Region], sanctuaries: Sequence[Sanctuary], rounds_left: int,
                   outlook: Outlook | None = None, progress_weight: float = 0.0) -> list[tuple[Card, float]]:
    """Expected points of EVERY card of a tableau: [(card, points), …].

    Same structure as score_player():
        region at position i sees  played[i:] + sanctuaries
        every sanctuary sees       played + sanctuaries

    Why one outlook fits every position: future regions are always placed to
    the RIGHT of all current cards, and future sanctuaries are visible to
    every card – so every current card sees the same future.

    Having the points per card (not just the sum) lets the bot explain itself:
    "taking 27 adds 3.0 points to my card 20 (2 per night)".
    """
    played = list(played)
    sanctuaries = list(sanctuaries)
    values = [(region, estimate_card(region, played[i:] + sanctuaries, rounds_left, outlook, progress_weight))
              for i, region in enumerate(played)]
    everything = played + sanctuaries
    values += [(sanctuary, estimate_card(sanctuary, everything, rounds_left, outlook)) for sanctuary in sanctuaries]
    return values


def estimate_final(played: Sequence[Region], sanctuaries: Sequence[Sanctuary], rounds_left: int,
                   outlook: Outlook | None = None, progress_weight: float = 0.0) -> float:
    """Expected final score of a tableau – score_player(), but estimated (the sum of estimate_cards)."""
    return sum(points for _, points in estimate_cards(played, sanctuaries, rounds_left, outlook, progress_weight))


def card_effects(before: list[tuple[Card, float]], after: list[tuple[Card, float]],
                 min_change: float = 0.05) -> list[tuple[Card, float]]:
    """Which cards gain or lose how much between two estimate_cards() results?

    A new card (only in `after`) counts with its full value. Sorted by the
    size of the change, tiny changes left out:

        before: [(20, 4.0)]             after: [(20, 7.0), (27, 2.5)]
        ->  [(20, +3.0), (27, +2.5)]
    """
    old = {(type(card), card.id): points for card, points in before}
    changes = [(card, points - old.get((type(card), card.id), 0.0)) for card, points in after]
    changes = [(card, delta) for card, delta in changes if abs(delta) >= min_change]
    return sorted(changes, key=lambda change: -abs(change[1]))
