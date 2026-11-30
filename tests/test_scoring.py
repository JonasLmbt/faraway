"""Tests for scoring.py – make them pass one by one.

The rows are deliberately shorter than 8 cards so you can do the math
in your head. score_player() must handle rows of any length.
Start with:  pytest tests/test_scoring.py -x
"""

from faraway.cards import ColorSet, Flat, Per
from faraway.scoring import count, points_for, score_player

# ---------------------------------------------------------------- count


def test_count_icons(region, sanctuary):
    cards = [region(night=1, clue=1), region(night=1), sanctuary(night=1)]
    assert count("night", cards) == 3
    assert count("clue", cards) == 1
    assert count("stone", cards) == 0


def test_count_colors_ignores_colorless_sanctuaries(region, sanctuary):
    cards = [region(color="red"), region(color="blue"), sanctuary(color="red"), sanctuary(color=None)]
    assert count("red", cards) == 2
    assert count("blue", cards) == 1
    assert count("yellow", cards) == 0


# ---------------------------------------------------------------- points_for


def test_points_for_flat_and_none(region):
    assert points_for(Flat(7), []) == 7
    assert points_for(None, [region()]) == 0


def test_points_for_multiple_targets(region):
    cards = [region(color="yellow"), region(color="blue"), region(color="red")]
    assert points_for(Per(("yellow", "blue"), 2), cards) == 4


def test_points_for_color_sets(region):
    cards = [region(color=c) for c in ["red", "green", "blue", "yellow", "red", "green", "blue"]]
    assert points_for(ColorSet(10), cards) == 10  # yellow missing for the 2nd set


# ---------------------------------------------------------------- score_player


def test_single_flat_card(region):
    result = score_player([region(scoring="flat:5")], [])
    assert result.region_points == (5,)
    assert result.total == 5


def test_requirement_met_by_later_card(region):
    picky = region(1, req="stone=1", scoring="flat:10")
    stone = region(2, stone=1)
    assert score_player([picky, stone], []).region_points == (10, 0)


def test_requirement_not_met_by_earlier_card(region):
    stone = region(1, stone=1)
    picky = region(2, req="stone=1", scoring="flat:10")
    assert score_player([stone, picky], []).total == 0


def test_requirement_met_by_sanctuary(region, sanctuary):
    picky = region(req="stone=1", scoring="flat:10")
    assert score_player([picky], [sanctuary(stone=1)]).total == 10


def test_card_counts_itself_later_cards_and_sanctuaries(region, sanctuary):
    early = region(1, night=1)  # still face down -> does not count
    counter = region(2, night=1, scoring="per:night:2")
    late = region(3, night=1)
    result = score_player([early, counter, late], [sanctuary(night=1)])
    assert result.region_points == (0, 6, 0)  # 3 visible nights × 2


def test_color_set_position_matters(region):
    four_colors = [region(color=c) for c in ["red", "green", "blue"]]
    setter = region(color="yellow", scoring="set:4colors:10")
    assert score_player([*four_colors, setter], []).total == 0  # sees only itself
    assert score_player([setter, *four_colors], []).total == 10


def test_sanctuaries_see_everything(region, sanctuary):
    regions = [region(1, color="red"), region(2, color="red"), region(3, color="blue")]
    result = score_player(regions, [sanctuary(scoring="per:red:1"), sanctuary(color="red")])
    assert result.region_points == (0, 0, 0)
    assert result.sanctuary_points == (3, 0)
    assert result.total == 3
