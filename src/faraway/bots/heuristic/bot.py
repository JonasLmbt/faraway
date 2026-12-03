"""Part 5 – THE DECISIONS.

HeuristicBot makes the three decisions of the game:

    choose_region_to_play   which hand card to play this round
    choose_sanctuary        which of the drawn sanctuaries to keep
    choose_from_market      which market card to take

For each option it computes a value and takes the best one. The value is
the estimated final score (estimate.py) plus a few rules of thumb whose
strength is set by WEIGHTS – numbers you can change and measure.

Explainable decisions
---------------------
evaluate_play() returns the value as separate PARTS instead of one number:

    {"final_estimate": 41.2, "sanctuary": 4.0, "future_sanctuaries": 2.3,
     "market": -0.9, "opening": 0.0}

describe(parts) turns that into a sentence:

    final_estimate 41.2 + sanctuary 4.0 + future_sanctuaries 2.3 + market -0.9
    + opening 0.0 = 46.6

so you can see WHY the bot prefers one card over another – very handy when a
move looks strange.

The journal
-----------
HeuristicBot(explain=True) writes down EVERY decision in bot.journal: the
round, what was decided, every option with its parts, and what it chose.
Each option also lists its EFFECTS: which cards of my tableau gain or lose
how many (estimated) points, e.g. "27: itself +2.5, card 20 +3.0".
`python -m faraway.explain` prints it for a whole game, and on the website
you can open it for every heuristic bot once the game is over.
"""

from __future__ import annotations

from typing import NamedTuple

from faraway.bots.heuristic.estimate import card_effects, estimate_cards, estimate_final
from faraway.bots.heuristic.opening_book import load_opening_book
from faraway.bots.heuristic.outlook import SIMULATIONS, Outlook, make_outlook, sanctuary_quality
from faraway.cards import Card, Region, Sanctuary
from faraway.game import ROUNDS, Observation

# Weights of the rules of thumb. Change them and measure in the arena!
DEFAULT_WEIGHTS = {
    # points for playing a higher number than last round: the sanctuary's OWN
    # points (its icons are already part of the outlook). Multiplied by the
    # sanctuary quality: with clue icons you choose from more sanctuaries.
    "sanctuary": 3.0,
    # points per sanctuary I will PROBABLY still get in later rounds (same
    # quality factor). Makes cards that keep future sanctuaries possible –
    # low numbers, clue icons – more attractive.
    "future_sanctuary": 1.5,
    # points for a low number: you pick earlier from the market
    # (applied as −market × number / 68, so card 68 costs the full amount)
    "market": 2.0,
    # how much the opening book counts in round 1 (1.0 = its value in points)
    "opening": 1.0,
    # 0 … 1: how strongly I go for things my cards already pay for
    # ("2 points per night" -> I will pick night cards more often than a
    # random player would). See outlook.collect_focus.
    "collect": 0.0,
    # 0 … 1: credit per collected wonder on top of the probability
    # (see estimate.estimate_card – measured: 0 is best)
    "progress": 0.0,
}


def describe(parts: dict[str, float]) -> str:
    """Readable explanation of an evaluation, e.g. 'final_estimate 12.5 + sanctuary 3.0 = 15.5'."""
    terms = " + ".join(f"{name} {value:.1f}" for name, value in parts.items())
    return f"{terms} = {sum(parts.values()):.1f}"


def _last(obs: Observation) -> Region | None:
    """My most recently played card (None before the first one)."""
    return obs.my_played[-1] if obs.my_played else None


def _best(options, value):
    """The option with the highest value; ties go to the lowest card id.

    max() compares the tuples (value, −id): first by value, and only if
    two values are equal, the lower id wins (−id is larger).
    """
    return max(options, key=lambda card: (value(card), -card.id))


class Situation(NamedTuple):
    """My tableau before and after one option, and the future it is valued against.

    Example – taking market card 27 in round 2:
        before = ([20, 33], [S12])      after = ([20, 33, 27], [S12])
        rounds_left = 5  (regions that will follow card 27)
    """

    before: tuple[list[Region], list[Sanctuary]]
    after: tuple[list[Region], list[Sanctuary]]
    rounds_left: int
    outlook: Outlook


class HeuristicBot:
    """Values every option by its estimated final score plus rules of thumb."""

    def __init__(self, name: str = "HeuristicBot", weights: dict[str, float] | None = None,
                 explain: bool = False, futures: int = SIMULATIONS):
        """weights: only the ones you want to change, e.g. {"market": 4.0}.
        explain: write every decision into self.journal (see the top of this file).
        futures: see outlook.expected_sanctuaries; fewer = faster, but rougher."""
        self.name = name
        self.weights = {**DEFAULT_WEIGHTS, **(weights or {})}
        self.explain = explain
        self.futures = futures
        self.journal: list[dict] = []

    def situation(self, obs: Observation, kind: str, card: Card) -> Situation:
        """The tableau before/after choosing `card` in a decision of type `kind`."""
        played, sanctuaries = list(obs.my_played), list(obs.my_sanctuaries)
        collect = self.weights["collect"]
        if kind == "play":
            # After this round's card, ROUNDS − round more regions will follow it.
            rounds_left = ROUNDS - obs.round
            # A high card makes future sanctuaries less likely; a card that
            # gives one now makes one certain.
            gives_sanctuary = bool(played) and card.id > played[-1].id
            outlook = make_outlook(obs, card, rounds_left, sanctuary_now=gives_sanctuary, collect=collect,
                                   futures=self.futures)
            return Situation((played, sanctuaries), (played + [card], sanctuaries), rounds_left, outlook)
        if kind == "sanctuary":
            rounds_left = ROUNDS - obs.round
            outlook = make_outlook(obs, _last(obs), rounds_left, collect=collect, futures=self.futures)
            return Situation((played, sanctuaries), (played, sanctuaries + [card]), rounds_left, outlook)
        # market: the card can be played next round at the earliest, so one
        # region fewer will follow it than follow this round's card.
        rounds_left = ROUNDS - obs.round - 1
        outlook = make_outlook(obs, _last(obs), rounds_left + 1, collect=collect, futures=self.futures)
        return Situation((played, sanctuaries), (played + [card], sanctuaries), rounds_left, outlook)

    def effects(self, obs: Observation, kind: str, card: Card) -> list[tuple[Card, float]]:
        """Which of my cards gain how much if I choose `card`? [(card, +points), ...]

        The chosen card itself counts with its full value; a card it helps
        (e.g. "2 per night" when it brings a night) with the difference.
        """
        s = self.situation(obs, kind, card)
        p = self.weights["progress"]
        before = estimate_cards(*s.before, s.rounds_left, s.outlook, p)
        after = estimate_cards(*s.after, s.rounds_left, s.outlook, p)
        return card_effects(before, after)

    def explain_decision(self, obs: Observation, kind: str, options) -> dict:
        """Everything about one decision, best option first (one journal entry).

            {"round": 3, "kind": "play", "chosen": 18,
             "options": [{"card": 18, "total": 46.6, "parts": {...},
                          "effects": [{"card": 18, "region": True, "points": 8.0}, ...]}, ...]}

        Also used for hints: "what would the bot do in MY place, and why?"
        """
        evaluate = {"play": self.evaluate_play, "sanctuary": self.evaluate_sanctuary,
                    "market": self.evaluate_market}[kind]
        parts = {card.id: evaluate(obs, card) for card in options}
        best = _best(options, lambda card: sum(parts[card.id].values()))
        rows = []
        for card in options:
            rows.append({
                "card": card.id,
                "total": round(sum(parts[card.id].values()), 2),
                "parts": {name: round(value, 2) for name, value in parts[card.id].items()},
                "effects": [{"card": c.id, "region": isinstance(c, Region), "points": round(d, 2)}
                            for c, d in self.effects(obs, kind, card)],
            })
        rows.sort(key=lambda row: -row["total"])
        return {"round": obs.round, "kind": kind, "chosen": best.id, "options": rows}

    def _decide(self, obs: Observation, kind: str, options):
        """Evaluate every option and return the best one (with explain=True:
        also note the whole decision in the journal, see explain_decision)."""
        if self.explain:
            entry = self.explain_decision(obs, kind, options)
            self.journal.append(entry)
            return next(card for card in options if card.id == entry["chosen"])
        evaluate = {"play": self.evaluate_play, "sanctuary": self.evaluate_sanctuary,
                    "market": self.evaluate_market}[kind]
        parts = {card.id: evaluate(obs, card) for card in options}
        return _best(options, lambda card: sum(parts[card.id].values()))

    # ------------------------------------------------------------ playing a region

    def evaluate_play(self, obs: Observation, card: Region) -> dict[str, float]:
        """All parts of the value of playing `card` now (their sum is the total)."""
        gives_sanctuary = bool(obs.my_played) and card.id > obs.my_played[-1].id
        # My tableau with this card, and what can still come after it.
        s = self.situation(obs, "play", card)
        outlook = s.outlook

        parts = {}

        # The heart of the bot: what will my tableau be worth at the end?
        parts["final_estimate"] = estimate_final(*s.after, s.rounds_left, outlook, self.weights["progress"])

        # Rule of thumb 1: a higher number than last round gives a sanctuary –
        # a better one, the more clue icons I have (more to choose from).
        quality = sanctuary_quality(outlook.sanctuary_choices)
        parts["sanctuary"] = self.weights["sanctuary"] * quality if gives_sanctuary else 0.0

        # Rule of thumb 1b: sanctuaries I will probably get in LATER rounds.
        later = outlook.sanctuaries_expected - (1.0 if gives_sanctuary else 0.0)
        parts["future_sanctuaries"] = self.weights["future_sanctuary"] * quality * later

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
        return self._decide(obs, "play", obs.hand)

        # IDEA: think two cards ahead – which card would you play NEXT round
        # with the rest of your hand? A strong pair beats a strong single card.

    # ------------------------------------------------------------ keeping a sanctuary

    def evaluate_sanctuary(self, obs: Observation, sanctuary: Sanctuary) -> dict[str, float]:
        """Value of keeping `sanctuary`: my estimated final score with it."""
        s = self.situation(obs, "sanctuary", sanctuary)
        return {"final_estimate": estimate_final(*s.after, s.rounds_left, s.outlook, self.weights["progress"])}

    def choose_sanctuary(self, obs: Observation, options: list[Sanctuary]) -> Sanctuary:
        """The sanctuary that raises my estimated final score the most."""
        return self._decide(obs, "sanctuary", options)

    # ------------------------------------------------------------ taking from the market

    def evaluate_market(self, obs: Observation, card: Region) -> dict[str, float]:
        """Value of taking `card`: my estimated final score if I played it NEXT round."""
        s = self.situation(obs, "market", card)
        return {"final_estimate": estimate_final(*s.after, s.rounds_left, s.outlook, self.weights["progress"])}

    def choose_from_market(self, obs: Observation, market: list[Region]) -> Region:
        """The market card that would be best to play NEXT round."""
        return self._decide(obs, "market", market)

        # IDEA: combine with your MeanBot – add a share of what the card would
        # bring the opponents who pick after you.
