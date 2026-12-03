"""Part 1 – WHAT CAN STILL COME?

To estimate the final score, the bot needs a picture of the rest of the
game. That picture is an `Outlook`:

    "One future region card carries 0.21 stones on average, but there are
     only 4 stones left in all unseen regions. One future sanctuary carries
     0.18 stones on average. I will probably get 2.5 more sanctuaries."

Where the numbers come from
---------------------------
- Future regions can only be regions you haven't SEEN yet. Everything in
  any player's row, in the visible market or among the discarded market
  cards can't turn up again: obs.unseen_regions().
- Future sanctuaries can only be sanctuaries nobody keeps on the table:
  obs.unseen_sanctuaries(). If all thistle sanctuaries are already taken,
  no thistle can come from sanctuaries any more.
- How many sanctuaries you will still get depends on the card numbers:
  you get one whenever you play a HIGHER number than in the round before
  (expected_sanctuaries below).

"Target" is anything a scoring rule can count: the five icons (stone,
chimera, thistle, clue, night) and the four colors.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache, lru_cache

from faraway.cards import ICON_NAMES, Card, Color, Per, Region, all_regions
from faraway.game import Observation
from faraway.scoring import count

# All things a scoring rule can count: the five icons and the four colors.
TARGETS = (*ICON_NAMES, *(color.value for color in Color))


@dataclass(frozen=True)
class Outlook:
    """Everything the estimate needs to know about the FUTURE of the game.

    region_avg[t]         average count of target t on ONE future region card
    region_left[t]        how many t exist in ALL unseen regions together –
                          a hard upper limit (you can't get more than exist)
    sanctuary_avg[t]      the same for one future sanctuary
    sanctuary_left[t]     ... and for all unseen sanctuaries together
    sanctuaries_expected  how many more sanctuaries I will probably get
    sanctuary_choices     how many sanctuaries I draw each time (1 + clue icons)

    Example: region_avg["stone"] = 0.21, region_left["stone"] = 4
    """

    region_avg: dict[str, float]
    region_left: dict[str, int]
    sanctuary_avg: dict[str, float]
    sanctuary_left: dict[str, int]
    sanctuaries_expected: float = 0.0
    sanctuary_choices: int = 1

    def __hash__(self) -> int:  # dicts aren't hashable; identity is good enough here
        return id(self)


# ---------------------------------------------------------------- speed
# The bot asks the same questions very often (thousands of times per game),
# so a few answers are remembered. None of this changes a single result –
# it only avoids computing the same thing twice.

_VECTORS: dict[int, tuple[Card, tuple[int, ...]]] = {}


def _vector(card: Card) -> tuple[int, ...]:
    """How often each target (in TARGETS order) occurs on ONE card – remembered per card.

    Example: a red card with 2 stones -> (2, 0, 0, 0, 0, 1, 0, 0, 0)
    (keyed by the card object itself, so hand-made test cards work too)
    """
    entry = _VECTORS.get(id(card))
    if entry is None or entry[0] is not card:
        entry = (card, tuple(count(t, [card]) for t in TARGETS))
        _VECTORS[id(card)] = entry
    return entry[1]


def _averages(cards: Sequence[Card]) -> tuple[dict[str, float], dict[str, int]]:
    """For every target: (average count per card, total count) over `cards`.

    Example: 3 cards with 1, 0 and 2 stones -> average 1.0, total 3
    (Same result as counting with scoring.count() target by target, just
    faster: one table lookup per card, then column sums.)
    """
    sums = [0] * len(TARGETS)
    for card in cards:
        for i, n in enumerate(_vector(card)):
            sums[i] += n
    totals = dict(zip(TARGETS, sums))
    n = max(1, len(cards))  # max(1, …) avoids dividing by zero for an empty list
    return {t: totals[t] / n for t in TARGETS}, totals


_last_base: tuple = (None, None)


def _base(obs: Observation):
    """Everything about the unseen cards of one Observation – computed once per Observation.

    A decision looks at every option with the SAME Observation, so the
    averages over the unseen cards are the same for all of them. Only the
    last Observation is remembered (checked with `is`, so a new one is
    always computed fresh).

    Returns (unseen regions, region averages, region totals,
             sanctuary averages, sanctuary totals, number of unseen sanctuaries)
    """
    global _last_base
    cached = _last_base  # read once: another thread (website hints) may replace it
    if cached[0] is obs:
        return cached[1]
    unseen = obs.unseen_regions()
    sanctuaries = obs.unseen_sanctuaries()
    region_avg, region_left = _averages(unseen)
    sanctuary_avg, sanctuary_left = _averages(sanctuaries)
    result = (unseen, region_avg, region_left, sanctuary_avg, sanctuary_left, len(sanctuaries))
    _last_base = (obs, result)
    return result


@cache
def default_outlook() -> Outlook:
    """The outlook if you know NOTHING about the game: all 68 regions, no sanctuaries.

    Used whenever no Observation is at hand (e.g. in small tests). Computed
    once and remembered (@cache), because the cards never change.
    """
    region_avg, region_left = _averages(list(all_regions().values()))
    nothing = {t: 0 for t in TARGETS}
    return Outlook(region_avg, region_left, {t: 0.0 for t in TARGETS}, nothing, 0.0)


def average_per_region() -> dict[str, float]:
    """Average count of every target over all 68 regions (e.g. red: 0.25, stone: 0.265)."""
    return default_outlook().region_avg


SIMULATIONS = 64  # how many imagined futures expected_sanctuaries() plays through


def expected_sanctuaries(obs: Observation, last_card: Region | None, rounds_left: int,
                         futures: int = SIMULATIONS) -> float:
    """How many more sanctuaries will I probably get after playing `last_card`?

    Rule of the game: you get a sanctuary when your card is HIGHER than your
    card of the round before. Whether that happens depends on the NUMBERS of
    your coming cards – if you hold 60, 65 and 68, you'll rarely get one.

    So instead of a fixed guess, this plays the rest of the game through
    many times in fast-forward, looking at card NUMBERS only:

        my hand = the cards I still hold (known!)
        before each round I take one card from the market
              -> imagined as a random card from the unseen regions
        next round:   if a card in my hand is higher, I play the smallest
                      such card (a sanctuary I can be sure of, and the
                      threshold stays as low as possible)
        later rounds: I play a random card from my hand – the other parts
                      of the bot decide what I really play, this only
                      estimates how often "higher than before" happens
        count the rounds where the card was higher than the one before

    The average over all imagined futures (`futures`) is the estimate. It is
    never more than there are sanctuaries left.

    Examples (4 rounds left, measured with this function):
        play 20, still holding 45 and 66   -> 2.6
        play 60, still holding 65 and 68   -> 2.2   (high cards: less room upwards)
        play  5, still holding  8 and 12   -> 3.0   (low cards: plenty of room)
    """
    if rounds_left <= 0:
        return 0.0

    hand = tuple(c.id for c in obs.hand if last_card is None or c.id != last_card.id)
    unseen_regions, *_, sanctuaries_left = _base(obs)
    unseen = tuple(c.id for c in unseen_regions)
    start = last_card.id if last_card is not None else None
    return min(_simulate(start, hand, rounds_left, unseen, futures), sanctuaries_left)


@lru_cache(maxsize=512)
def _simulate(start: int | None, hand: tuple[int, ...], rounds_left: int, unseen: tuple[int, ...],
              futures: int) -> float:
    """The fast-forward games of expected_sanctuaries() – only card NUMBERS go in.

    It only depends on its arguments, so the answer is remembered
    (@lru_cache): the market and sanctuary decisions ask the same question
    for every option, and now it is answered once.

    Speed: this loop runs hundreds of thousands of times per game. Instead
    of rng.sample() and rng.choice() it draws the random numbers itself,
    following CPython's own algorithm (random.py, Python 3.14/3.15) step by
    step – so it draws EXACTLY the same numbers, just without the library's
    checks and extra function calls. The core of both is:

        "a random number below m":  take m.bit_length() random bits,
                                    try again until the number is < m

    (If a future Python changed its algorithm, the estimates would simply
    use other – still random – futures.)
    """
    # A fixed seed per situation: the same situation always gives the same
    # estimate (important for reproducible games and tests).
    rng = random.Random(hash((start, tuple(sorted(hand)), rounds_left, len(unseen))))
    getrandbits = rng.getrandbits
    n = len(unseen)
    picks = min(n, rounds_left)
    # rng.sample() keeps a copy of the list ("pool") for small lists and a
    # set of chosen positions for large ones – the same decision as CPython:
    setsize = 21
    if picks > 5:
        setsize += 4 ** math.ceil(math.log(picks * 3, 4))
    use_pool = n <= setsize
    n_bits = n.bit_length()

    total = 0
    for _ in range(futures):
        # The market picks of the coming rounds, in order (= rng.sample(unseen, picks)).
        deck = []
        if use_pool:
            pool = list(unseen)
            for i in range(picks):
                m = n - i
                bits = m.bit_length()
                r = getrandbits(bits)
                while r >= m:
                    r = getrandbits(bits)
                deck.append(pool[r])
                pool[r] = pool[m - 1]  # move a card that wasn't picked into the gap
        else:
            chosen = set()
            for _ in range(picks):
                r = getrandbits(n_bits)
                while r >= n or r in chosen:  # too big, or already picked: draw again
                    r = getrandbits(n_bits)
                chosen.add(r)
                deck.append(unseen[r])

        my_hand = list(hand)
        previous = start
        for round_index in range(rounds_left):
            if deck:
                my_hand.append(deck.pop())  # take a card from the market
            if not my_hand:
                break
            card = None
            if round_index == 0 and previous is not None:
                higher = [c for c in my_hand if c > previous]
                if higher:
                    card = min(higher)  # the sure sanctuary next round
            if card is None:
                # a random card from my hand (= rng.choice(my_hand))
                m = len(my_hand)
                bits = m.bit_length()
                r = getrandbits(bits)
                while r >= m:
                    r = getrandbits(bits)
                card = my_hand[r]
            if previous is not None and card > previous:
                total += 1
            my_hand.remove(card)
            previous = card
    return total / futures


def sanctuary_choices(obs: Observation, last_card: Region | None) -> int:
    """How many sanctuaries will I draw to choose from? 1 + my clue icons.

    Clue icons on my regions (including the card I'm about to play) and on
    my sanctuaries count.
    """
    cards = list(obs.my_played) + list(obs.my_sanctuaries)
    if last_card is not None and last_card not in obs.my_played:
        cards.append(last_card)
    return 1 + count("clue", cards)


def sanctuary_quality(choices: int) -> float:
    """How much better is the BEST of `choices` sanctuaries than a single random one?

    If sanctuary values were spread evenly, the best of n random draws is on
    average at the n/(n+1) point of the range, a single draw at 1/2. Their
    ratio is the quality factor:

        1 choice  -> 1.00      2 choices -> 1.33
        3 choices -> 1.50      4 choices -> 1.60   (approaches 2)

    A rough but reasonable model: each extra clue helps, but less and less.
    """
    n = max(1, choices)
    return 2 * n / (n + 1)


COLLECT_CANDIDATES = 2  # how many cards per round I can realistically pick between
COLLECT_HALF = 6.0  # stake (points per item) at which I chase a target half of the time


def stakes(cards: Sequence[Card], base: Outlook, rounds_left: int) -> dict[str, float]:
    """How many points is ONE more `target` worth to my cards right now?

    Every "per" card that will see future cards counts – that is all my
    regions (future regions are placed to their right) and all my
    sanctuaries. A region whose requirement is unlikely counts less:

        "2 per night" (no requirement)                -> night: 2
        + "4 per night" (needs 1 thistle, chance 0.6) -> night: 2 + 2.4 = 4.4
        + "1 per yellow or blue"                      -> yellow: 1, blue: 1
    """
    from faraway.bots.heuristic.probability import requirement_chance  # (avoids a circular import)

    stake = {t: 0.0 for t in TARGETS}
    for card in cards:
        if not isinstance(card.scoring, Per):
            continue
        chance = 1.0
        if isinstance(card, Region):
            chance = requirement_chance(card.requirement, cards, rounds_left, base)
        for target in card.scoring.targets:
            stake[target] += chance * card.scoring.points
    return stake


def collect_focus(cards: Sequence[Card], base: Outlook, unseen: Sequence[Card], rounds_left: int,
                  collect: float) -> dict[str, float]:
    """Future region averages for a player who CHASES what their cards pay for.

    The plain outlook assumes my future regions are random cards. But I
    choose them! With "2 per night" + "4 per night" on the table, every night
    is worth 6 points to me, so I will grab night cards whenever I can.

    Model for each target t:
        has      share of unseen regions that carry t at all (e.g. 0.29)
        per_hit  how many t such a card carries on average
        found    chance that one of my COLLECT_CANDIDATES options has t
                 = 1 − (1 − has)^candidates
        pursue   how often I actually go for t:
                 collect × stake[t] / (COLLECT_HALF + all stakes together)
                 (several targets compete for the same card, so they share)

        new average = (1 − pursue) × random average + pursue × found × per_hit

    Why this rewards stacking: the second night card raises the stake, the
    stake raises the expected nights, and MORE nights make BOTH night cards
    worth more – so 2 + 4 per night is worth more than 2 + 4 apart.
    """
    if collect <= 0 or rounds_left <= 0:
        return base.region_avg
    stake = stakes(cards, base, rounds_left)
    total_stake = sum(stake.values())
    if total_stake == 0:
        return base.region_avg

    n = max(1, len(unseen))
    focused = dict(base.region_avg)
    for target, s in stake.items():
        if s <= 0:
            continue
        carriers = sum(1 for card in unseen if count(target, [card]) > 0)
        if carriers == 0:
            continue
        has = carriers / n
        per_hit = base.region_avg[target] / has
        found = 1 - (1 - has) ** COLLECT_CANDIDATES
        pursue = min(1.0, collect * s / (COLLECT_HALF + total_stake))
        focused[target] = (1 - pursue) * base.region_avg[target] + pursue * found * per_hit
    return focused


def make_outlook(obs: Observation, last_card: Region | None, rounds_left: int,
                 sanctuary_now: bool = False, collect: float = 0.0,
                 futures: int = SIMULATIONS) -> Outlook:
    """The outlook of one player, using everything the Observation shows.

    obs            what the player knows
    last_card      the card the player is about to play (or played last)
    rounds_left    how many more region cards will follow it
    sanctuary_now  does last_card give a sanctuary in THIS round already?
                   (Then one more sanctuary is certain.)
    collect        0 … 1: how much I chase what my cards pay for (collect_focus)
    futures        imagined futures for expected_sanctuaries (fewer = faster, rougher)
    """
    unseen, region_avg, region_left, sanctuary_avg, sanctuary_left, _ = _base(obs)
    expected = expected_sanctuaries(obs, last_card, rounds_left, futures) + (1.0 if sanctuary_now else 0.0)
    choices = sanctuary_choices(obs, last_card)
    outlook = Outlook(region_avg, region_left, sanctuary_avg, sanctuary_left, expected, choices)
    if collect > 0:
        mine = list(obs.my_played) + list(obs.my_sanctuaries)
        if last_card is not None and last_card not in obs.my_played:
            mine.append(last_card)
        focused = collect_focus(mine, outlook, unseen, rounds_left, collect)
        outlook = Outlook(focused, region_left, sanctuary_avg, sanctuary_left, expected, choices)
    return outlook

    # IDEA: your own HAND is known and will (mostly) be played. Its icons are
    # a better guess for the next one or two cards than the unseen average.
