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
`python -m faraway.explain` prints it for a whole game, and on the website
you can open it for every heuristic bot once the game is over.
"""

from __future__ import annotations

from faraway.bots.heuristic.estimate import estimate_final
from faraway.bots.heuristic.opening_book import load_opening_book
from faraway.bots.heuristic.outlook import make_outlook, sanctuary_quality
from faraway.cards import Region, Sanctuary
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


class HeuristicBot:
    """Values every option by its estimated final score plus rules of thumb."""

    def __init__(self, name: str = "HeuristicBot", weights: dict[str, float] | None = None,
                 explain: bool = False):
        """weights: only the ones you want to change, e.g. {"market": 4.0}.
        explain: write every decision into self.journal (see the top of this file)."""
        self.name = name
        self.weights = {**DEFAULT_WEIGHTS, **(weights or {})}
        self.explain = explain
        self.journal: list[dict] = []

    def _decide(self, obs: Observation, kind: str, options, evaluate):
        """Evaluate every option, note it in the journal, return the best one.

        evaluate(card) returns the parts of the value; their sum counts.
        Journal entry (only with explain=True), options sorted best first:

            {"round": 3, "kind": "play", "chosen": 18,
             "options": [{"card": 18, "total": 46.6, "parts": {...}}, ...]}
        """
        parts = {card.id: evaluate(card) for card in options}
        best = _best(options, lambda card: sum(parts[card.id].values()))
        if self.explain:
            rows = [
                {"card": card.id, "total": round(sum(parts[card.id].values()), 2),
                 "parts": {name: round(value, 2) for name, value in parts[card.id].items()}}
                for card in options
            ]
            rows.sort(key=lambda row: -row["total"])
            self.journal.append({"round": obs.round, "kind": kind, "chosen": best.id, "options": rows})
        return best

    # ------------------------------------------------------------ playing a region

    def evaluate_play(self, obs: Observation, card: Region) -> dict[str, float]:
        """All parts of the value of playing `card` now (their sum is the total)."""
        played = list(obs.my_played)
        # After this round's card, ROUNDS − round more regions will follow it.
        rounds_left = ROUNDS - obs.round
        gives_sanctuary = bool(played) and card.id > played[-1].id

        # What can still come if I play this card? (A high card makes future
        # sanctuaries less likely, a card that gives one now makes one certain.)
        outlook = make_outlook(obs, card, rounds_left, sanctuary_now=gives_sanctuary,
                               collect=self.weights["collect"])

        parts = {}

        # The heart of the bot: what will my tableau be worth at the end?
        parts["final_estimate"] = estimate_final(
            played + [card], obs.my_sanctuaries, rounds_left, outlook, self.weights["progress"]
        )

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
        return self._decide(obs, "play", obs.hand, lambda card: self.evaluate_play(obs, card))

        # IDEA: think two cards ahead – which card would you play NEXT round
        # with the rest of your hand? A strong pair beats a strong single card.

    # ------------------------------------------------------------ keeping a sanctuary

    def evaluate_sanctuary(self, obs: Observation, sanctuary: Sanctuary) -> dict[str, float]:
        """Value of keeping `sanctuary`: my estimated final score with it."""
        rounds_left = ROUNDS - obs.round
        outlook = make_outlook(obs, _last(obs), rounds_left, collect=self.weights["collect"])
        estimate = estimate_final(obs.my_played, list(obs.my_sanctuaries) + [sanctuary], rounds_left,
                                  outlook, self.weights["progress"])
        return {"final_estimate": estimate}

    def choose_sanctuary(self, obs: Observation, options: list[Sanctuary]) -> Sanctuary:
        """The sanctuary that raises my estimated final score the most."""
        return self._decide(obs, "sanctuary", options, lambda s: self.evaluate_sanctuary(obs, s))

    # ------------------------------------------------------------ taking from the market

    def evaluate_market(self, obs: Observation, card: Region) -> dict[str, float]:
        """Value of taking `card`: my estimated final score if I played it NEXT round."""
        # A market card can be played next round at the earliest, so one
        # region fewer will follow it than follow this round's card.
        rounds_left = ROUNDS - obs.round - 1
        outlook = make_outlook(obs, _last(obs), rounds_left + 1, collect=self.weights["collect"])
        estimate = estimate_final(list(obs.my_played) + [card], obs.my_sanctuaries, rounds_left, outlook,
                                  self.weights["progress"])
        return {"final_estimate": estimate}

    def choose_from_market(self, obs: Observation, market: list[Region]) -> Region:
        """The market card that would be best to play NEXT round."""
        return self._decide(obs, "market", market, lambda card: self.evaluate_market(obs, card))

        # IDEA: combine with your MeanBot – add a share of what the card would
        # bring the opponents who pick after you.
