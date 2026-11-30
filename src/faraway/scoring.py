"""Final scoring – YOUR TASK. The tests in tests/test_scoring.py show what is expected.

Scoring rules
-------------
A player has 8 regions in the order they were played (index 0 = round 1)
and any number of sanctuaries.

1. Regions are revealed BACKWARDS: round 8 first, then 7, ... down to 1.
2. When a region is revealed, it "sees":
     - itself,
     - all regions revealed before it (i.e. the ones played LATER),
     - ALL sanctuaries.
   Regions played earlier are still face down and do NOT count.
3. If the region has a requirement, the visible wonder icons must cover
   it – otherwise the card scores 0 points.
4. Then its points are counted according to its scoring, again only over
   the visible cards.
5. Sanctuaries are scored last and see EVERYTHING
   (all 8 regions + all sanctuaries). They have no requirements.

Counting (same for regions and sanctuaries):
   Per(("night",), 3)        -> 3 × number of night icons
   Per(("yellow","blue"), 2) -> 2 × (number of yellow + blue cards)
   ColorSet(10)              -> 10 × min(count of red, green, blue, yellow)
   Flat(12)                  -> 12

Tip: write count(target, cards) and points_for(scoring, cards) first,
then score_player() almost writes itself.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from faraway.cards import ICON_NAMES, Color, ColorSet, Icons, Card, Flat, Per, Region, Sanctuary, Scoring


@dataclass(frozen=True)
class ScoreBreakdown:
    region_points: tuple[int, ...]  # same order as the played regions
    sanctuary_points: tuple[int, ...]

    @property
    def total(self) -> int:
        return sum(self.region_points) + sum(self.sanctuary_points)


def count(target: str, cards: Sequence[Card]) -> int:
    """How often does `target` (a color or an icon name) occur in `cards`?"""
    if target in ICON_NAMES:
        return sum(getattr(card.icons, target) for card in cards)   # sum the icon value per card
    return sum(card.color == target for card in cards)       # count cards with color == target


def points_for(scoring: Scoring | None, cards: Sequence[Card]) -> int:
    """Points of one scoring rule when exactly `cards` are visible."""
    match scoring:
        case None:
            return 0
        case Flat(points):
            return points
        case Per(targets, points):
            return sum(count(target, cards) for target in targets) * points
        case ColorSet(points):
            return min(count(c, cards) for c in Color) * points


def score_player(regions: Sequence[Region], sanctuaries: Sequence[Sanctuary]) -> ScoreBreakdown:
    """Complete final scoring for one player (see rules above)."""
    region_pts = []
    for i, region in enumerate(regions):
        visible = list(regions[i:]) + list(sanctuaries)
        n = Icons.total(card.icons for card in visible)
        if n.covers(region.requirement):
            region_pts.append(points_for(region.scoring, visible))
        else:
            region_pts.append(0)

    sanctuary_pts = []
    for sanctuary in sanctuaries:
        sanctuary_pts.append(points_for(sanctuary.scoring, list(regions) + list(sanctuaries)))

    return ScoreBreakdown(tuple(region_pts), tuple(sanctuary_pts))