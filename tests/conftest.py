"""Small factories for building test cards concisely.

Example:  region(5, "red", stone=1, req="chimera=1", scoring="flat:10")
"""

import pytest

from faraway.cards import Color, Icons, Region, Sanctuary, parse_requirement, parse_scoring


def _icons(**kw) -> Icons:
    return Icons(**kw)


def make_region(id=1, color="red", req=None, scoring=None, **icons) -> Region:
    return Region(id, Color(color), _icons(**icons), parse_requirement(req), parse_scoring(scoring))


def make_sanctuary(id=1, color=None, scoring=None, **icons) -> Sanctuary:
    return Sanctuary(id, Color(color) if color else None, _icons(**icons), parse_scoring(scoring))


@pytest.fixture
def region():
    return make_region


@pytest.fixture
def sanctuary():
    return make_sanctuary
