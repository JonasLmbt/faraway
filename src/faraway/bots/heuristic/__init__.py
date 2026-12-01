"""HeuristicBot – a bot that estimates the FINAL score instead of the current one.

The idea in one sentence
------------------------
GreedyBot asks "what is my tableau worth NOW?". HeuristicBot asks "what will
it be worth at the END?" – and adds a few rules of thumb on top.

Why that matters: a card at position i of your row sees, at the end of the
game, every card to its right – including the cards of the rounds that are
still to come – and all sanctuaries, including the ones you will still get.
Nobody knows those future cards, but you can ESTIMATE them.

A small example
---------------
You play "24 points, needs 5 stones" in round 2. Right now it sees no stone,
so GreedyBot would value it at 0. HeuristicBot thinks:

    6 more regions will follow it, the unseen regions carry 0.21 stones each
      -> ~1.3 stones expected from regions
    I will probably get ~3 more sanctuaries, 0.18 stones each
      -> ~0.5 stones expected from sanctuaries
    5 stones needed, ~1.8 expected -> probability ≈ 4 %
      -> expected value ≈ 0.04 × 24 ≈ 1 point   (so: better not play it now)

The parts – read them in this order
-----------------------------------
    outlook.py       WHAT CAN STILL COME?
                     Averages over the cards you haven't seen yet, and how
                     many sanctuaries you can still expect.

    probability.py   HOW MANY / HOW LIKELY?
                     Expected icon counts, and the probability that a
                     requirement will be fulfilled (Poisson distribution).

    estimate.py      WHAT IS IT WORTH?
                     Expected points of one card and of a whole tableau –
                     like scoring.py, but with expectations instead of counts.

    opening_book.py  WHICH FIRST CARD?
                     Simulation results for every card as first card, stored
                     per version of this package.

    bot.py           THE DECISIONS
                     HeuristicBot: combines the estimate with rules of thumb
                     (weights) to choose cards, sanctuaries and market cards.

Each file only uses the ones above it, so you can read top to bottom.

Places marked "IDEA:" are good starting points for your own improvements.
Measure every change, e.g. with a fixed seed:

    python -m faraway.arena --bots greedy,heuristic --games 1000 --seed 1

After a change, rebuild the opening book (it belongs to one exact version):

    python -m faraway.opening --save-book --jobs 8
"""

from faraway.bots.heuristic.bot import DEFAULT_WEIGHTS, HeuristicBot, describe
from faraway.bots.heuristic.estimate import estimate_card, estimate_final
from faraway.bots.heuristic.opening_book import load_opening_book, opening_book_status, save_opening_book
from faraway.bots.heuristic.outlook import (
    TARGETS,
    Outlook,
    average_per_region,
    default_outlook,
    expected_sanctuaries,
    make_outlook,
)
from faraway.bots.heuristic.probability import (
    expected_count,
    future_count,
    max_future_count,
    poisson_at_least,
    progress,
    requirement_chance,
)

__all__ = [
    "DEFAULT_WEIGHTS",
    "TARGETS",
    "HeuristicBot",
    "Outlook",
    "average_per_region",
    "default_outlook",
    "describe",
    "estimate_card",
    "estimate_final",
    "expected_count",
    "expected_sanctuaries",
    "future_count",
    "load_opening_book",
    "make_outlook",
    "max_future_count",
    "opening_book_status",
    "poisson_at_least",
    "progress",
    "requirement_chance",
    "save_opening_book",
]
