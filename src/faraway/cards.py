"""Card data: types, parsers for the Excel encoding, and the loader.

This module turns the rows of cards.xlsx into Python objects that the rest
of the engine can work with. It serves as a style template: immutable (frozen)
dataclasses, explicit types, no hidden logic.

The module has four parts:

1. Icons        – a small value type for "how many of each symbol".
2. Scoring      – three classes (Flat, Per, ColorSet) describing how a card
                  scores points. They only DESCRIBE the rule; computing the
                  points is done in scoring.py.
3. Cards        – Region and Sanctuary, the actual card types.
4. Parsers and loader – translate the short text codes from the spreadsheet
                  into the types above and read the whole file.

Encoding in cards.xlsx
----------------------
requirement:  "stone=2;chimera=1"     -> Icons(stone=2, chimera=1)
scoring:      "flat:12"               -> Flat(12)
              "per:night:4"           -> Per(("night",), 4)
              "per:yellow|blue:2"     -> Per(("yellow", "blue"), 2)
              "set:4colors:10"        -> ColorSet(10)
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from functools import cache
from pathlib import Path

# cards.xlsx lives in the project root: src/faraway/cards.py -> parents[2]
DEFAULT_PATH = Path(__file__).resolve().parents[2] / "cards.xlsx"


class Color(StrEnum):
    """The four region colors.

    StrEnum members are also plain strings, so Color.RED == "red" is True.
    That lets scoring rules compare colors with target strings directly.
    """

    RED = "red"
    GREEN = "green"
    BLUE = "blue"
    YELLOW = "yellow"


# --------------------------------------------------------------------------
# Icons: everything on a card that can be counted (except color)
# --------------------------------------------------------------------------

ICON_NAMES = ("stone", "chimera", "thistle", "clue", "night")
"""All countable icon names, in the order of the Icons fields."""

WONDER_NAMES = ("stone", "chimera", "thistle")
"""The three wonders – the only icons that can appear in a requirement."""


@dataclass(frozen=True)
class Icons:
    """Countable symbols of a card – or the sum over several cards.

    The same type serves three purposes:
      - the icons printed on ONE card          (card.icons)
      - the sum of icons over MANY cards       (Icons.total(...))
      - a requirement a region needs to score  (card.requirement)

    A requirement is fulfilled when the visible icons "cover" it:

    >>> visible = Icons(stone=2, chimera=1, night=3)
    >>> visible.covers(Icons(stone=2))
    True
    >>> visible.covers(Icons(thistle=1))
    False

    frozen=True makes instances immutable and hashable, so they can be
    compared with == and used in sets or as dict keys.
    """

    stone: int = 0
    chimera: int = 0
    thistle: int = 0
    clue: int = 0
    night: int = 0

    def __add__(self, other: Icons) -> Icons:
        """Element-wise sum, so you can write icons_a + icons_b."""
        return Icons(*(getattr(self, n) + getattr(other, n) for n in ICON_NAMES))

    def covers(self, requirement: Icons) -> bool:
        """True if self has at least as many of every icon as requirement.

        An empty requirement (Icons()) is always covered.
        """
        return all(getattr(self, n) >= getattr(requirement, n) for n in ICON_NAMES)

    @staticmethod
    def total(items: Iterable[Icons]) -> Icons:
        """Sum of many Icons, e.g. Icons.total(card.icons for card in cards)."""
        result = Icons()
        for item in items:
            result = result + item
        return result


# --------------------------------------------------------------------------
# Scoring rules (a small algebraic data type)
#
# Every card has at most one scoring rule, which is one of the three classes
# below. Together they form the union type `Scoring`. Code that evaluates a
# rule can tell them apart with `match`:
#
#     match scoring:
#         case Flat(points): ...
#         case Per(targets, points): ...
#         case ColorSet(points): ...
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Flat:
    """A fixed number of points, e.g. "flat:12" -> Flat(12)."""

    points: int


@dataclass(frozen=True)
class Per:
    """`points` per counted thing. A target is a color or an icon name.

    Multiple targets are added up: Per(("yellow", "blue"), 2) gives
    2 points for every yellow AND every blue card.

    Examples:
        "per:night:4"        -> Per(("night",), 4)
        "per:yellow|blue:2"  -> Per(("yellow", "blue"), 2)
    """

    targets: tuple[str, ...]
    points: int


@dataclass(frozen=True)
class ColorSet:
    """`points` per complete set of all four colors, e.g. "set:4colors:10"."""

    points: int


Scoring = Flat | Per | ColorSet
"""Any one of the three scoring rules."""


# --------------------------------------------------------------------------
# Cards
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Region:
    """A region card – the cards players play into their row of 8.

    Attributes:
        id:          1..68. Lower numbers act first when taking from the
                     market; playing a higher number than last round lets
                     you draw sanctuaries.
        color:       one of the four colors (every region has one).
        icons:       symbols printed on the card (wonders, clue, night).
        requirement: wonder icons that must be visible for the card to
                     score. Icons() means "no requirement".
        scoring:     how the card scores, or None if it scores nothing.
    """

    id: int
    color: Color
    icons: Icons
    requirement: Icons
    scoring: Scoring | None


@dataclass(frozen=True)
class Sanctuary:
    """A sanctuary card – drawn as a bonus, always visible during scoring.

    Same as Region, but sanctuaries never have a requirement and some have
    no color (color=None). A colorless sanctuary does not count towards
    any color.
    """

    id: int
    color: Color | None
    icons: Icons
    scoring: Scoring | None


Card = Region | Sanctuary
"""Either kind of card. Useful for functions that treat both the same way."""


# --------------------------------------------------------------------------
# Parsers
#
# A parser turns text into structured data. The spreadsheet stores rules as
# short strings like "per:yellow|blue:2"; the parsers below check them and
# convert them into the dataclasses above. Invalid text raises ValueError,
# so typos in the spreadsheet are caught immediately when loading instead
# of producing wrong scores later.
# --------------------------------------------------------------------------

_VALID_TARGETS = set(ICON_NAMES) | {c.value for c in Color}


def parse_scoring(text: str | None) -> Scoring | None:
    """Translate a scoring code from the spreadsheet into a Scoring object.

    The text is split at ":" and matched against the three known shapes:

        "flat:12"            -> ["flat", "12"]               -> Flat(12)
        "per:yellow|blue:2"  -> ["per", "yellow|blue", "2"]  -> Per(("yellow", "blue"), 2)
        "set:4colors:10"     -> ["set", "4colors", "10"]     -> ColorSet(10)

    Empty cells (None or "") mean the card scores nothing and return None.
    Surrounding whitespace is ignored ("flat:2 " -> Flat(2)).

    Raises:
        ValueError: unknown format, or a "per" target that is neither an
            icon name nor a color.
    """
    if text is None or not str(text).strip():
        return None
    parts = str(text).strip().split(":")
    match parts:
        case ["flat", points]:
            return Flat(int(points))
        case ["per", targets, points]:
            names = tuple(t.strip() for t in targets.split("|"))
            unknown = set(names) - _VALID_TARGETS
            if unknown:
                raise ValueError(f"Unknown target {unknown} in {text!r}")
            return Per(names, int(points))
        case ["set", "4colors", points]:
            return ColorSet(int(points))
    raise ValueError(f"Unknown scoring format: {text!r}")


def parse_requirement(text: str | None) -> Icons:
    """Translate a requirement code into Icons.

    The text is a ";"-separated list of "wonder=count" pairs:

        "stone=2;chimera=1"  -> Icons(stone=2, chimera=1)
        None or ""           -> Icons()   (no requirement)

    Raises:
        ValueError: a name that is not one of the three wonders.
    """
    if text is None or not str(text).strip():
        return Icons()
    values: dict[str, int] = {}
    for part in str(text).strip().split(";"):
        name, _, count = part.partition("=")  # "stone=2" -> ("stone", "=", "2")
        name = name.strip()
        if name not in WONDER_NAMES:
            raise ValueError(f"Unknown icon {name!r} in {text!r}")
        values[name] = int(count)
    return Icons(**values)  # Icons(**{"stone": 2}) == Icons(stone=2)


# --------------------------------------------------------------------------
# Loader
# --------------------------------------------------------------------------


def _rows(sheet) -> list[dict]:
    """All data rows of a worksheet as dicts keyed by the header row.

    Example: {"id": 41, "color": "green", "night": 0, ..., "scoring": "per:night:4"}
    Rows with an empty first cell are skipped.
    """
    rows = sheet.iter_rows(values_only=True)
    header = [str(h).strip() for h in next(rows)]
    return [dict(zip(header, row)) for row in rows if row[0] is not None]


def _icons(row: dict) -> Icons:
    """Build Icons from the icon columns of a row (empty cells count as 0)."""
    return Icons(**{name: int(row.get(name) or 0) for name in ICON_NAMES})


def load_cards(path: Path | str = DEFAULT_PATH) -> tuple[dict[int, Region], dict[int, Sanctuary]]:
    """Read both sheets and return ({id: Region}, {id: Sanctuary}), sorted by id.

    Expects the sheets "regions" and "sanctuaries" with a header row.
    Usually you don't call this directly but use all_regions() and
    all_sanctuaries(), which load the file only once.
    """
    from openpyxl import load_workbook  # local import so the rest works without openpyxl

    wb = load_workbook(path, read_only=True, data_only=True)

    regions = {}
    for row in _rows(wb["regions"]):
        card = Region(
            id=int(row["id"]),
            color=Color(row["color"].strip()),
            icons=_icons(row),
            requirement=parse_requirement(row.get("requirement")),
            scoring=parse_scoring(row.get("scoring")),
        )
        regions[card.id] = card

    sanctuaries = {}
    for row in _rows(wb["sanctuaries"]):
        color = row.get("color")
        card = Sanctuary(
            id=int(row["id"]),
            color=Color(color.strip()) if color else None,
            icons=_icons(row),
            scoring=parse_scoring(row.get("scoring")),
        )
        sanctuaries[card.id] = card

    return dict(sorted(regions.items())), dict(sorted(sanctuaries.items()))


@cache
def all_regions() -> dict[int, Region]:
    """All 68 regions by id. Loaded on the first call, then cached."""
    return load_cards()[0]


@cache
def all_sanctuaries() -> dict[int, Sanctuary]:
    """All 45 sanctuaries by id. Loaded on the first call, then cached."""
    return load_cards()[1]
