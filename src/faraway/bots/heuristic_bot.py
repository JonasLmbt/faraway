"""HeuristicBot – a bot that estimates the FINAL score instead of the current one.

The idea in one sentence
------------------------
GreedyBot asks "what is my tableau worth NOW?". HeuristicBot asks "what will
it be worth at the END?" – and adds a few rules of thumb on top.

Why that matters: a card at position i sees, at the end, every card to its
right – including the cards of the rounds that are still to come – and all
sanctuaries, including the ones I will still get. We don't know those cards,
but we can ESTIMATE them:

    5 rounds left, the regions I haven't seen yet have 0.21 stones on average
    -> about 5 × 0.21 ≈ 1.05 more stones from regions
    + I will probably get 2.5 more sanctuaries, 0.18 stones each on average
    -> about 0.45 more stones from sanctuaries

How the file is built (each step uses the previous ones)
--------------------------------------------------------
    1. Outlook / make_outlook()   what can still come? (unseen cards + expected sanctuaries)
    2. expected_count()           visible count + what will probably still come
    3. requirement_chance()       will a requirement be fulfilled? 1.0 / 0.5 / 0.0
    4. estimate_card()            expected points of ONE card
    5. estimate_final()           expected points of a whole tableau
    6. Opening book               measured value of every card as first card
    7. HeuristicBot               uses estimate_final + rules of thumb (weights)

Places marked "IDEA:" are good starting points for your own improvements.
Measure every change, e.g. with a fixed seed:
    python -m faraway.arena --bots greedy,heuristic --games 1000 --seed 1
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from faraway.cards import (
    ICON_NAMES,
    WONDER_NAMES,
    Card,
    Color,
    ColorSet,
    Flat,
    Icons,
    Per,
    Region,
    Sanctuary,
    all_regions,
)
from faraway.game import ROUNDS, Observation
from faraway.scoring import count

# Weights of the rules of thumb. Change them and measure in the arena!
DEFAULT_WEIGHTS = {
    "sanctuary": 3.0,  # bonus for playing a higher number than last round (the sanctuary's own points)
    "market": 2.0,  # bonus for a low number (you pick earlier from the market)
    "opening": 1.0,  # how much the opening book counts in round 1 (1.0 = its value in points)
}

# All things a scoring rule can count: the five icons and the four colors.
TARGETS = (*ICON_NAMES, *(color.value for color in Color))


# --------------------------------------------------------------------------
# 1. Outlook: what can still come?
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Outlook:
    """Everything the estimate needs to know about the FUTURE of the game.

    region_avg[t]         average count of target t on one future region card
    region_left[t]        how many t exist at all among the unseen regions (an upper limit)
    sanctuary_avg[t]      the same for one future sanctuary
    sanctuary_left[t]     how many t exist at all among the unseen sanctuaries
    sanctuaries_expected  how many more sanctuaries I will probably get
    """

    region_avg: dict[str, float]
    region_left: dict[str, int]
    sanctuary_avg: dict[str, float]
    sanctuary_left: dict[str, int]
    sanctuaries_expected: float = 0.0

    def __hash__(self) -> int:  # dicts aren't hashable; identity is good enough here
        return id(self)


def _averages(cards: Sequence[Card]) -> tuple[dict[str, float], dict[str, int]]:
    """(average count per card, total count) for every target over `cards`."""
    totals = {t: count(t, cards) for t in TARGETS}
    n = max(1, len(cards))
    return {t: totals[t] / n for t in TARGETS}, totals


@cache
def default_outlook() -> Outlook:
    """Outlook WITHOUT knowing anything about the game: all 68 regions, no sanctuaries.

    Used when no Observation is available (e.g. in simple tests).
    """
    region_avg, region_left = _averages(list(all_regions().values()))
    empty = {t: 0 for t in TARGETS}
    return Outlook(region_avg, region_left, {t: 0.0 for t in TARGETS}, empty, 0.0)


def average_per_region() -> dict[str, float]:
    """Average count of every target over all 68 regions (e.g. red: 0.25)."""
    return default_outlook().region_avg


def expected_sanctuaries(obs: Observation, last_card: Region | None, rounds_left: int) -> float:
    """How many more sanctuaries will I probably get after `last_card`?

    Rule: you get a sanctuary when your card is HIGHER than the one before.

    next round:   1.0 if a card left in my hand is higher than last_card
                  (I can simply play it), otherwise the chance that a card
                  I take from the market is higher – estimated by the share
                  of unseen regions above last_card
    later rounds: 0.5 each (a random next card is higher about half the time)

    Never more than sanctuaries still exist.
    """
    if rounds_left <= 0:
        return 0.0
    if last_card is None:  # nothing played yet: the next card can't give a sanctuary
        return min(0.5 * (rounds_left - 1), len(obs.unseen_sanctuaries()))
    hand_left = [c for c in obs.hand if c.id != last_card.id]
    if any(c.id > last_card.id for c in hand_left):
        next_round = 1.0
    else:
        unseen = obs.unseen_regions()
        next_round = sum(c.id > last_card.id for c in unseen) / max(1, len(unseen))
    expected = next_round + 0.5 * (rounds_left - 1)
    return min(expected, len(obs.unseen_sanctuaries()))

    # IDEA: 0.5 for later rounds ignores how high your cards are. If you
    # play 60, 65, 68 in a row you won't get much after that.
    # IDEA: more clue icons = more sanctuaries to choose from = BETTER ones.


def make_outlook(obs: Observation, last_card: Region | None, rounds_left: int, sanctuary_now: bool = False) -> Outlook:
    """The outlook of one player, using everything the Observation shows.

    - Future regions are averaged over the UNSEEN regions only: what lies in
      any row, in the market or was discarded can't come any more.
    - Future sanctuaries are averaged over the unseen sanctuaries: if all
      5 thistle sanctuaries already lie on the table, no thistle can come.
    - sanctuary_now: does the card I'm about to play give me a sanctuary in
      THIS round? (Then one more sanctuary is certain.)
    """
    region_avg, region_left = _averages(obs.unseen_regions())
    sanctuary_avg, sanctuary_left = _averages(obs.unseen_sanctuaries())
    expected = expected_sanctuaries(obs, last_card, rounds_left) + (1.0 if sanctuary_now else 0.0)
    return Outlook(region_avg, region_left, sanctuary_avg, sanctuary_left, expected)

    # IDEA: your own HAND is known and will (mostly) be played. Its icons are
    # a better guess for the next one or two cards than the unseen average.


# --------------------------------------------------------------------------
# 2.–5. Estimating the final score
# --------------------------------------------------------------------------


def future_count(target: str, rounds_left: int, outlook: Outlook | None = None) -> float:
    """How many `target`s will probably still appear (regions + sanctuaries)?"""
    o = outlook or default_outlook()
    # Never more than exist at all among the unseen cards:
    from_regions = min(rounds_left * o.region_avg[target], o.region_left[target])
    from_sanctuaries = min(o.sanctuaries_expected * o.sanctuary_avg[target], o.sanctuary_left[target])
    return from_regions + from_sanctuaries


def expected_count(target: str, visible: Sequence[Card], rounds_left: int, outlook: Outlook | None = None) -> float:
    """How many `target`s will a card probably see at the end?

        what it sees now  +  what will probably still come

    Example (default outlook): 2 nights visible, 3 rounds left, average night
    0.294  ->  2 + 3 × 0.294 = 2.88
    """
    return count(target, visible) + future_count(target, rounds_left, outlook)


def requirement_chance(requirement: Icons, visible: Sequence[Card], rounds_left: int,
                       outlook: Outlook | None = None) -> float:
    """A rough chance that `requirement` will be fulfilled at the end.

        nothing missing                                   -> 1.0  (already safe)
        every missing amount ≤ what will probably come    -> 0.5  (possible)
        otherwise                                         -> 0.0  (hopeless)
    """
    missing = {}
    for wonder in WONDER_NAMES:
        still_needed = getattr(requirement, wonder) - count(wonder, visible)
        if still_needed > 0:
            missing[wonder] = still_needed

    if not missing:
        return 1.0  # already fulfilled (or no requirement at all)

    if all(amount <= future_count(wonder, rounds_left, outlook) for wonder, amount in missing.items()):
        return 0.5

    return 0.0

    # IDEA: 0.5 is a crude constant. A smoother chance would be better, e.g.
    #   expected / needed  (capped at 1), or a real probability (binomial).


def _points(scoring, visible: Sequence[Card], rounds_left: int, outlook: Outlook | None) -> float:
    """Like points_for() in scoring.py, but with EXPECTED counts."""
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


def estimate_card(card: Card, visible: Sequence[Card], rounds_left: int, outlook: Outlook | None = None) -> float:
    """Expected points of one card that sees `visible` now.

        chance × points      (sanctuaries have no requirement -> chance 1)

    With rounds_left = 0 and no outlook this gives exactly the real score.
    """
    if isinstance(card, Region):
        chance = requirement_chance(card.requirement, visible, rounds_left, outlook)
        if chance == 0:
            return 0.0  # no need to compute points that will never count
    else:
        chance = 1.0
    return chance * _points(card.scoring, visible, rounds_left, outlook)


def estimate_final(played: Sequence[Region], sanctuaries: Sequence[Sanctuary], rounds_left: int,
                   outlook: Outlook | None = None) -> float:
    """Expected final score of a tableau – score_player(), but estimated.

    Same structure as score_player():
        region at position i sees  played[i:] + sanctuaries
        every sanctuary sees       played + sanctuaries

    Future regions are placed to the RIGHT of all current cards and future
    sanctuaries are visible to everybody, so every current card sees the
    same future – that's why one outlook fits all positions.
    """
    played = list(played)
    sanctuaries = list(sanctuaries)
    total = 0.0

    for i, region in enumerate(played):
        total += estimate_card(region, played[i:] + sanctuaries, rounds_left, outlook)

    everything = played + sanctuaries
    for sanctuary in sanctuaries:
        total += estimate_card(sanctuary, everything, rounds_left, outlook)

    return total


# --------------------------------------------------------------------------
# 6. Opening book
# --------------------------------------------------------------------------
#
# The opening book stores, for every card, how many points better or worse it
# is as FIRST card than an average opening – measured by simulation with THIS
# version of the bot (see faraway/opening.py).
#
# The values depend on how the bot plays the rest of the game. So the book
# remembers a fingerprint (hash) of this file. As soon as you change this
# file, the book counts as outdated and is ignored until you rebuild it:
#
#     python -m faraway.opening --save-book --jobs 8

BOOK_PATH = Path(__file__).with_name("opening_book.json")


def bot_fingerprint() -> str:
    """A short hash of this source file – changes whenever the bot changes."""
    source = Path(__file__).read_text(encoding="utf-8").replace("\r\n", "\n")
    return hashlib.sha1(source.encode()).hexdigest()[:12]


def opening_book_status() -> str:
    """'ok', 'missing' or 'outdated'."""
    if not BOOK_PATH.exists():
        return "missing"
    data = json.loads(BOOK_PATH.read_text(encoding="utf-8"))
    return "ok" if data.get("fingerprint") == bot_fingerprint() else "outdated"


@cache
def load_opening_book() -> dict[int, float] | None:
    """{card id: value in points vs. an average opening}, or None if missing/outdated."""
    if opening_book_status() != "ok":
        return None
    data = json.loads(BOOK_PATH.read_text(encoding="utf-8"))
    return {int(card_id): value for card_id, value in data["values"].items()}


def save_opening_book(values: dict[int, float], **info) -> None:
    """Write the book for the CURRENT version of this file."""
    data = {"fingerprint": bot_fingerprint(), **info, "values": {str(k): round(v, 3) for k, v in sorted(values.items())}}
    BOOK_PATH.write_text(json.dumps(data, indent=1), encoding="utf-8")
    load_opening_book.cache_clear()


# --------------------------------------------------------------------------
# 7. The bot
# --------------------------------------------------------------------------


def describe(parts: dict[str, float]) -> str:
    """Readable explanation of an evaluation, e.g. 'final_estimate 12.5 + sanctuary 3.0 = 15.5'."""
    terms = " + ".join(f"{name} {value:.1f}" for name, value in parts.items())
    return f"{terms} = {sum(parts.values()):.1f}"


def _last(obs: Observation) -> Region | None:
    """My most recently played card (None before the first one)."""
    return obs.my_played[-1] if obs.my_played else None


def _best(options, value):
    """The option with the highest value; ties go to the lowest card id."""
    return max(options, key=lambda card: (value(card), -card.id))


class HeuristicBot:
    """Values every option by its estimated final score plus rules of thumb."""

    def __init__(self, name: str = "HeuristicBot", weights: dict[str, float] | None = None):
        self.name = name
        self.weights = {**DEFAULT_WEIGHTS, **(weights or {})}

    def evaluate_play(self, obs: Observation, card: Region) -> dict[str, float]:
        """All parts of the value of playing `card` now (their sum is the total).

        Keeping the parts separate makes the bot explainable:
            describe(bot.evaluate_play(obs, card))
            -> 'final_estimate 12.5 + sanctuary 3.0 + market -1.0 + opening 0.0 = 14.5'
        """
        played = list(obs.my_played)
        # After playing this round's card, ROUNDS − round more regions will follow.
        rounds_left = ROUNDS - obs.round
        gives_sanctuary = bool(played) and card.id > played[-1].id

        outlook = make_outlook(obs, card, rounds_left, sanctuary_now=gives_sanctuary)

        parts = {}
        parts["final_estimate"] = estimate_final(played + [card], obs.my_sanctuaries, rounds_left, outlook)

        # Rule of thumb 1: a higher number than last round gives a sanctuary –
        # its icons are already in the outlook, this is for its own points.
        parts["sanctuary"] = self.weights["sanctuary"] if gives_sanctuary else 0.0

        # Rule of thumb 2: low numbers pick first from the market.
        # (In the last round there is no market, so the number doesn't matter.)
        parts["market"] = -self.weights["market"] * card.id / 68 if obs.round < ROUNDS else 0.0

        # Rule of thumb 3: in round 1, what did the simulations say about this card?
        book = load_opening_book()
        parts["opening"] = self.weights["opening"] * book.get(card.id, 0.0) if obs.round == 1 and book else 0.0

        # IDEA: look at the OTHER players' last cards: if they are all low,
        # your own low card doesn't win you the first pick anyway.
        return parts

    def choose_region_to_play(self, obs: Observation) -> Region:
        return _best(obs.hand, lambda card: sum(self.evaluate_play(obs, card).values()))

        # IDEA: think two cards ahead – which card would you play NEXT round
        # with the rest of your hand? A strong pair beats a strong single card.

    def choose_sanctuary(self, obs: Observation, options: list[Sanctuary]) -> Sanctuary:
        rounds_left = ROUNDS - obs.round
        outlook = make_outlook(obs, _last(obs), rounds_left)
        return _best(
            options,
            lambda s: estimate_final(obs.my_played, list(obs.my_sanctuaries) + [s], rounds_left, outlook),
        )

    def choose_from_market(self, obs: Observation, market: list[Region]) -> Region:
        # A market card can be played next round at the earliest, so one
        # round fewer will follow it.
        rounds_left = ROUNDS - obs.round - 1
        outlook = make_outlook(obs, _last(obs), rounds_left + 1)
        return _best(
            market,
            lambda card: estimate_final(list(obs.my_played) + [card], obs.my_sanctuaries, rounds_left, outlook),
        )

        # IDEA: combine with your MeanBot – add a share of what the card would
        # bring the opponents who pick after you.
