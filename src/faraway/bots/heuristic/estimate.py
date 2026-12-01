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


def estimate_final(played: Sequence[Region], sanctuaries: Sequence[Sanctuary], rounds_left: int,
                   outlook: Outlook | None = None, progress_weight: float = 0.0) -> float:
    """Expected final score of a tableau – score_player(), but estimated.

    Same structure as score_player():
        region at position i sees  played[i:] + sanctuaries
        every sanctuary sees       played + sanctuaries

    Why one outlook fits every position: future regions are always placed to
    the RIGHT of all current cards, and future sanctuaries are visible to
    every card – so every current card sees the same future.
    """
    played = list(played)
    sanctuaries = list(sanctuaries)
    total = 0.0

    for i, region in enumerate(played):
        total += estimate_card(region, played[i:] + sanctuaries, rounds_left, outlook, progress_weight)

    everything = played + sanctuaries
    for sanctuary in sanctuaries:
        total += estimate_card(sanctuary, everything, rounds_left, outlook)

    return total
