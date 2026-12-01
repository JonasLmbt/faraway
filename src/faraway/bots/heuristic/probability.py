"""Part 2 – HOW MANY, AND HOW LIKELY?

Two questions for every card the bot looks at:

1. "How many nights (stones, red cards, …) will this card see at the END?"
       expected_count = what it sees now + what will probably still come

2. "How likely is its requirement fulfilled at the end?"
       requirement_chance = a probability between 0.0 and 1.0

Why a probability (and not just yes/no)?
----------------------------------------
Take "24 points, needs 5 stones". With a simple yes/no rule, the 2nd, 3rd and
4th stone you collect would change nothing – only the 5th would. With a
probability, every stone raises the chance, and with it the card's expected
value: collecting pays off step by step. And a requirement that can hardly
be reached gets a tiny chance, so the bot doesn't chase hopeless missions.

The Poisson distribution
------------------------
"How many stones will still turn up?" is a count of rare events. The
standard model for such counts is the Poisson distribution: if on average
λ (lambda) stones are expected, the chance of exactly i stones is

    P(X = i) = e^(−λ) · λ^i / i!

and the chance of AT LEAST k stones is 1 − P(X=0) − P(X=1) − … − P(X=k−1).

    λ = 1.9 expected, need 1 more   -> P(at least 1) ≈ 0.85
    λ = 1.9 expected, need 5 more   -> P(at least 5) ≈ 0.04
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from faraway.bots.heuristic.outlook import Outlook, default_outlook
from faraway.cards import WONDER_NAMES, Card, Icons
from faraway.scoring import count


def future_count(target: str, rounds_left: int, outlook: Outlook | None = None) -> float:
    """How many `target`s will probably still appear (from regions AND sanctuaries)?

    from regions:      rounds_left × average per region
    from sanctuaries:  expected sanctuaries × average per sanctuary
    Each part is capped by how many of that target exist at all among the
    unseen cards – you can't expect 3 thistles if only 1 is left.
    """
    o = outlook or default_outlook()
    from_regions = min(rounds_left * o.region_avg[target], o.region_left[target])
    from_sanctuaries = min(o.sanctuaries_expected * o.sanctuary_avg[target], o.sanctuary_left[target])
    return from_regions + from_sanctuaries


def max_future_count(target: str, rounds_left: int, outlook: Outlook | None = None) -> int:
    """The MOST `target`s that could possibly still come – a hard upper limit.

    A region carries at most 2 of an icon, a sanctuary at most 1, and you get
    at most one sanctuary per round (plus maybe one this round). If more
    than this is missing, a requirement is impossible.
    """
    o = outlook or default_outlook()
    from_regions = min(o.region_left[target], 2 * rounds_left)
    from_sanctuaries = min(o.sanctuary_left[target], rounds_left + 1) if o.sanctuaries_expected > 0 else 0
    return from_regions + from_sanctuaries


def expected_count(target: str, visible: Sequence[Card], rounds_left: int, outlook: Outlook | None = None) -> float:
    """How many `target`s will a card probably see at the end?

        what it sees now  +  what will probably still come

    Example (default outlook): 2 nights visible, 3 rounds left, 0.294 nights
    per region  ->  2 + 3 × 0.294 = 2.88
    """
    return count(target, visible) + future_count(target, rounds_left, outlook)


def poisson_at_least(k: int, mean: float) -> float:
    """P(X ≥ k) for a Poisson-distributed X with the given mean (see the top of this file).

    Instead of computing every λ^i / i! from scratch, each term is made from
    the previous one: P(X = i) = P(X = i−1) × λ / i.
    """
    if k <= 0:
        return 1.0
    term = math.exp(-mean)  # P(X = 0)
    below = term  # running sum P(X = 0) + … + P(X = i)
    for i in range(1, k):
        term *= mean / i
        below += term
    return max(0.0, 1.0 - below)  # max(0, …) guards against tiny rounding errors


def requirement_chance(requirement: Icons, visible: Sequence[Card], rounds_left: int,
                       outlook: Outlook | None = None) -> float:
    """The probability (0.0 … 1.0) that `requirement` is fulfilled at the end.

    For each wonder (stone, chimera, thistle) that is still MISSING:
      - more missing than could possibly come      -> 0.0 (impossible)
      - otherwise: P(at least `missing` more come)   (Poisson, mean = future_count)
    All missing wonders must arrive, so their chances are multiplied.
    Nothing missing (or no requirement at all)      -> 1.0
    """
    chance = 1.0
    for wonder in WONDER_NAMES:
        missing = getattr(requirement, wonder) - count(wonder, visible)
        if missing <= 0:
            continue  # this wonder is already fulfilled
        if missing > max_future_count(wonder, rounds_left, outlook):
            return 0.0  # not enough of it left in the whole game
        chance *= poisson_at_least(missing, future_count(wonder, rounds_left, outlook))
    return chance

    # IDEA: the wonders are not really independent – one card can bring a
    # stone AND a chimera. Multiplying is a simplification.


def progress(requirement: Icons, visible: Sequence[Card]) -> float:
    """Which share of the requirement is already visible? (0.0 … 1.0)

    Example: needs 5 stones, 2 visible -> 0.4. Used for the optional
    "progress" credit (see estimate.estimate_card).
    """
    needed = sum(getattr(requirement, w) for w in WONDER_NAMES)
    if needed == 0:
        return 1.0
    have = sum(min(getattr(requirement, w), count(w, visible)) for w in WONDER_NAMES)
    return have / needed
