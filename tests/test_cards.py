from collections import Counter

import pytest

from faraway.cards import (
    Color,
    ColorSet,
    Flat,
    Icons,
    Per,
    all_regions,
    all_sanctuaries,
    parse_requirement,
    parse_scoring,
)


def test_region_deck_is_complete():
    regions = all_regions()
    assert list(regions) == list(range(1, 69))
    assert Counter(r.color for r in regions.values()) == {c: 17 for c in Color}


def test_sanctuary_deck_is_complete():
    sanctuaries = all_sanctuaries()
    assert list(sanctuaries) == list(range(1, 46))
    assert sum(s.color is None for s in sanctuaries.values()) == 25


def test_known_card_41():
    card = all_regions()[41]
    assert card.color is Color.GREEN
    assert card.icons == Icons(thistle=1)
    assert card.requirement == Icons(stone=2, chimera=1)
    assert card.scoring == Per(("night",), 4)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("flat:12", Flat(12)),
        ("flat:2 ", Flat(2)),  # trailing space in the spreadsheet
        ("per:night:4", Per(("night",), 4)),
        ("per:yellow|blue:2", Per(("yellow", "blue"), 2)),
        ("set:4colors:10", ColorSet(10)),
        (None, None),
        ("", None),
    ],
)
def test_parse_scoring(text, expected):
    assert parse_scoring(text) == expected


@pytest.mark.parametrize("bad", ["flat", "per:purple:2", "set:3colors:4", "bonus:5"])
def test_parse_scoring_rejects_garbage(bad):
    with pytest.raises(ValueError):
        parse_scoring(bad)


def test_parse_requirement():
    assert parse_requirement("stone=2;chimera=1") == Icons(stone=2, chimera=1)
    assert parse_requirement(None) == Icons()


def test_icons_add_and_cover():
    total = Icons(stone=1, night=1) + Icons(stone=1, chimera=2)
    assert total == Icons(stone=2, chimera=2, night=1)
    assert total.covers(Icons(stone=2, chimera=1))
    assert not total.covers(Icons(thistle=1))
    assert total.covers(Icons())
