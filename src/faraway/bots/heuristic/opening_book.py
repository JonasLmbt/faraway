"""Part 4 – WHICH FIRST CARD?

The opening book stores, for each of the 68 regions, how many points better
or worse it is as FIRST card than an average opening. The numbers come from
simulations (faraway/opening.py): every card is forced as first card in
hundreds of games, and the bot plays the rest.

Why the book has a version
--------------------------
Those numbers depend on how the bot plays the rest of the game. A better
bot may turn a "bad" opening into a good one. So the book stores a
fingerprint of this whole package (all .py files in faraway/bots/heuristic).
As soon as any of them changes, the book counts as OUTDATED and is ignored
until you rebuild it:

    python -m faraway.opening --save-book --jobs 8

The bot never plays the book blindly: in round 1 the book value is just one
more part of the evaluation (see bot.py), so a hand that makes a "bad" card
great can still win.
"""

from __future__ import annotations

import hashlib
import json
from functools import cache
from pathlib import Path

PACKAGE_DIR = Path(__file__).parent
BOOK_PATH = PACKAGE_DIR / "opening_book.json"


def bot_fingerprint() -> str:
    """A short hash of all source files of this package – changes whenever the bot changes.

    Line endings are normalised, so Windows and Linux give the same hash.
    """
    digest = hashlib.sha1()
    for path in sorted(PACKAGE_DIR.glob("*.py")):
        digest.update(path.name.encode())
        digest.update(path.read_text(encoding="utf-8").replace("\r\n", "\n").encode())
    return digest.hexdigest()[:12]


def opening_book_status() -> str:
    """'ok', 'missing' or 'outdated'."""
    if not BOOK_PATH.exists():
        return "missing"
    data = json.loads(BOOK_PATH.read_text(encoding="utf-8"))
    return "ok" if data.get("fingerprint") == bot_fingerprint() else "outdated"


@cache
def load_opening_book() -> dict[int, float] | None:
    """{card id: points vs. an average opening}, or None if the book is missing/outdated.

    Read once and remembered (@cache).
    """
    if opening_book_status() != "ok":
        return None
    data = json.loads(BOOK_PATH.read_text(encoding="utf-8"))
    return {int(card_id): value for card_id, value in data["values"].items()}


def save_opening_book(values: dict[int, float], **info) -> None:
    """Write the book for the CURRENT version of the package.

    values  {card id: points vs. average}
    info    extra details to store, e.g. games=600, players=3
    """
    data = {"fingerprint": bot_fingerprint(), **info,
            "values": {str(k): round(v, 3) for k, v in sorted(values.items())}}
    BOOK_PATH.write_text(json.dumps(data, indent=1), encoding="utf-8")
    load_opening_book.cache_clear()  # forget the old book
