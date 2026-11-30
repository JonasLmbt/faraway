"""HeuristicBot – a bot that estimates the FINAL score instead of the current one.

The idea in one sentence
------------------------
GreedyBot asks "what is my tableau worth NOW?". HeuristicBot asks "what will
it be worth at the END?" – and adds a few rules of thumb on top.

Why that matters: a card at position i sees, at the end, every card to its
right – including the cards of the rounds that are still to come. We don't
know those cards, but we can ESTIMATE them:

    5 rounds left, an average region has 0.265 stones
    -> about 5 × 0.265 ≈ 1.3 more stones will appear to the right

How the file is built (each step uses the previous ones)
--------------------------------------------------------
    1. average_per_region()      how often does each icon/color appear per region card?
    2. expected_count()          visible count + what will probably still come
    3. requirement_chance()      will a requirement be fulfilled? 1.0 / 0.5 / 0.0
    4. estimate_card()           expected points of ONE card
    5. estimate_final()          expected points of a whole tableau
    6. HeuristicBot              uses estimate_final + rules of thumb (weights)

Places marked "IDEA:" are good starting points for your own improvements.
Measure every change, e.g. with a fixed seed:
    python -m faraway.arena --bots greedy,heuristic --games 1000 --seed 1
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import cache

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
# (A quick test: sanctuary 5 / market 4 won ~67 % against greedy, 3 / 2 ~64 %.)
DEFAULT_WEIGHTS = {
    "sanctuary": 3.0,  # bonus for playing a higher number than last round
    "market": 2.0,  # bonus for a low number (you pick earlier from the market)
}

# All things a scoring rule can count: the five icons and the four colors.
TARGETS = (*ICON_NAMES, *(color.value for color in Color))


# --------------------------------------------------------------------------
# 1.–5. Estimating the final score
# --------------------------------------------------------------------------


@cache
def average_per_region() -> dict[str, float]:
    """How often does each target appear on an average REGION card?

    Example: 17 of 68 regions are red -> average["red"] == 0.25

    @cache: computed once, then remembered (the cards never change).
    """
    regions = list(all_regions().values())
    # count() from scoring.py already knows how to count icons AND colors.
    return {target: count(target, regions) / len(regions) for target in TARGETS}

    # IDEA: the average over ALL 68 cards is a rough guess. Cards that are
    # already on the table (any player's row, the market) can't come again.
    # An average over the cards still unseen would be more precise.


def expected_count(target: str, visible: Sequence[Card], rounds_left: int) -> float:
    """How many `target`s will a card probably see at the end?

        what it sees now  +  rounds_left × average per region

    Example: 2 nights visible, 3 rounds left, average night 0.294
             -> 2 + 3 × 0.294 = 2.88
    """
    return count(target, visible) + rounds_left * average_per_region()[target]

    # IDEA: future SANCTUARIES add icons too (they are visible for every
    # card). A small extra term per expected sanctuary would capture that.


def requirement_chance(requirement: Icons, visible: Sequence[Card], rounds_left: int) -> float:
    """A rough chance that `requirement` will be fulfilled at the end.

        nothing missing                                     -> 1.0  (already safe)
        every missing amount ≤ rounds_left × average        -> 0.5  (possible)
        otherwise                                           -> 0.0  (hopeless)
    """
    average = average_per_region()

    # How many of each wonder are still missing? (Only positive amounts.)
    missing = {}
    for wonder in WONDER_NAMES:
        still_needed = getattr(requirement, wonder) - count(wonder, visible)
        if still_needed > 0:
            missing[wonder] = still_needed

    if not missing:
        return 1.0  # already fulfilled (or no requirement at all)

    # Can every missing wonder still arrive in the remaining rounds?
    if all(amount <= rounds_left * average[wonder] for wonder, amount in missing.items()):
        return 0.5

    return 0.0

    # IDEA: 0.5 is a crude constant. A smoother chance would be better, e.g.
    #   expected / needed  (capped at 1), or a real probability (binomial).
    # IDEA: your own HAND is known – if it holds the missing stone, the chance
    # is much higher than the average suggests.


def _points(scoring, visible: Sequence[Card], rounds_left: int) -> float:
    """Like points_for() in scoring.py, but with EXPECTED counts."""
    match scoring:
        case None:
            return 0.0
        case Flat(points):
            return points
        case Per(targets, points):
            return points * sum(expected_count(t, visible, rounds_left) for t in targets)
        case ColorSet(points):
            return points * min(expected_count(c.value, visible, rounds_left) for c in Color)
    raise ValueError(f"Unknown scoring {scoring!r}")


def estimate_card(card: Card, visible: Sequence[Card], rounds_left: int) -> float:
    """Expected points of one card that sees `visible` now.

        chance × points      (sanctuaries have no requirement -> chance 1)

    With rounds_left = 0 this gives exactly the real score of the card.
    """
    if isinstance(card, Region):
        chance = requirement_chance(card.requirement, visible, rounds_left)
        if chance == 0:
            return 0.0  # no need to compute points that will never count
    else:
        chance = 1.0
    return chance * _points(card.scoring, visible, rounds_left)


def estimate_final(played: Sequence[Region], sanctuaries: Sequence[Sanctuary], rounds_left: int) -> float:
    """Expected final score of a tableau – score_player(), but estimated.

    Same structure as score_player():
        region at position i sees  played[i:] + sanctuaries
        every sanctuary sees       played + sanctuaries

    Note: the rounds_left future regions will be placed to the RIGHT of all
    current cards, so every current card sees them – that's why the same
    rounds_left applies to every position.
    """
    played = list(played)
    sanctuaries = list(sanctuaries)
    total = 0.0

    for i, region in enumerate(played):
        visible = played[i:] + sanctuaries
        total += estimate_card(region, visible, rounds_left)

    everything = played + sanctuaries
    for sanctuary in sanctuaries:
        total += estimate_card(sanctuary, everything, rounds_left)

    return total

    # IDEA: the future cards will score points themselves, too. That doesn't
    # change which option is best right now, but it matters if you ever want
    # to compare yourself with the opponents.


# --------------------------------------------------------------------------
# 6. The bot
# --------------------------------------------------------------------------


def describe(parts: dict[str, float]) -> str:
    """Readable explanation of an evaluation, e.g. 'final_estimate 12.5 + sanctuary 3.0 = 15.5'."""
    terms = " + ".join(f"{name} {value:.1f}" for name, value in parts.items())
    return f"{terms} = {sum(parts.values()):.1f}"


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
            -> 'final_estimate 12.5 + sanctuary 3.0 + market -1.0 = 14.5'
        """
        played = list(obs.my_played)
        # After playing this round's card, ROUNDS − round more regions will follow.
        rounds_left = ROUNDS - obs.round

        parts = {}
        parts["final_estimate"] = estimate_final(played + [card], obs.my_sanctuaries, rounds_left)

        # Rule of thumb 1: a higher number than last round gives a sanctuary.
        gives_sanctuary = bool(played) and card.id > played[-1].id
        parts["sanctuary"] = self.weights["sanctuary"] if gives_sanctuary else 0.0

        # Rule of thumb 2: low numbers pick first from the market.
        # (In the last round there is no market, so the number doesn't matter.)
        if obs.round < ROUNDS:
            parts["market"] = -self.weights["market"] * card.id / 68
        else:
            parts["market"] = 0.0

        # IDEA: the sanctuary bonus could grow with your clue icons (more
        # clues = more sanctuaries to choose from).
        # IDEA: look at the OTHER players' last cards: if they are all low,
        # your own low card doesn't win you the first pick anyway.
        return parts

    def choose_region_to_play(self, obs: Observation) -> Region:
        return _best(obs.hand, lambda card: sum(self.evaluate_play(obs, card).values()))

        # IDEA: think two cards ahead – which card would you play NEXT round
        # with the rest of your hand? A strong pair beats a strong single card.

    def choose_sanctuary(self, obs: Observation, options: list[Sanctuary]) -> Sanctuary:
        rounds_left = ROUNDS - obs.round
        return _best(
            options,
            lambda s: estimate_final(obs.my_played, list(obs.my_sanctuaries) + [s], rounds_left),
        )

    def choose_from_market(self, obs: Observation, market: list[Region]) -> Region:
        # A market card can be played next round at the earliest, so one
        # round fewer will follow it.
        rounds_left = ROUNDS - obs.round - 1
        return _best(
            market,
            lambda card: estimate_final(list(obs.my_played) + [card], obs.my_sanctuaries, rounds_left),
        )

        # IDEA: combine with your MeanBot – add a share of what the card would
        # bring the opponents who pick after you.
