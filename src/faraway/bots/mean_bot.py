"""MeanBot.

The idea
--------
Mean Bot plays for itself, but also tries to keep good cards away from the
others. The only place where you can really take something away from an
opponent is the MARKET: whatever you take, they can't take any more.

That gives a plan in two parts:

1. Play LOW numbers -> you pick early from the market -> more choice,
   both for yourself and for snatching.
2. In the market, value a card by
        what it brings ME  +  deny × what it would bring the BEST opponent
                                       who picks AFTER me

Why only opponents who pick AFTER me? Those who picked before me are done –
I can't take anything away from them any more. Who picks after me? Everyone
whose card this round has a HIGHER number than mine (lowest picks first).

Functions, top to bottom
------------------------
    gain(played, sanctuaries, card)    points a card would add to a tableau now
    later_pickers(obs)                 opponents who pick from the market after me
    MeanBot.choose_region_to_play      own gain, minus a penalty for high numbers
    MeanBot.choose_sanctuary           own gain
    MeanBot.choose_from_market         own gain + deny × best opponent gain

Food for thought (measure each idea in the arena!)
--------------------------------------------------
* Being mean costs points of your own – it pays off mostly with MORE players,
  because there are more opponents to hurt with one card.
* "gain" here is greedy (points NOW). A card that is worth little to an
  opponent now may be worth a lot to them later. Your HeuristicBot's
  estimate_final() could make both your own and the opponents' gain smarter.
* Low numbers vs. sanctuaries: a low number means NO sanctuary this round
  (you need a higher number than last round). Is the first market pick
  worth more than a sanctuary? Try a weight for it.
* Who is leading? Hurting the player in first place is worth more than
  hurting the last one. Try weighting each opponent's gain by their score.
* The last market card is thrown away – if only one opponent picks after
  you, they can choose between the cards you leave. Think about which pair
  you leave them.
* Round 8 has no market, so the low-number penalty makes no sense there.
"""

from __future__ import annotations

from collections.abc import Sequence

from faraway.cards import Region, Sanctuary
from faraway.game import ROUNDS, Observation  # noqa: F401  (you will need ROUNDS)
from faraway.scoring import score_player

DEFAULT_WEIGHTS = {
    "low": 3.0,  # penalty per (card number / 68) when playing – prefers low numbers
    "deny": 0.7,  # how much an opponent's gain counts in the market (1.0 = as much as mine) - how mean the bot is
    "deny_best": 1.0,  # extra factor on "deny" for the LEADING opponent (1.0 = same as the others)
}


def gain(played: Sequence[Region], sanctuaries: Sequence[Sanctuary], card: Region) -> int:
    """How many points would `card` add to this tableau right now?

        score with the card at the end of the row  −  score without it

    Note: adding a card can also make EARLIER cards score (their
    requirement becomes true), so this is not just the card's own points.
    """
    return score_player(list(played) + [card], list(sanctuaries)).total - score_player(list(played), list(sanctuaries)).total


def later_pickers(obs: Observation) -> list[int]:
    """Indices of the opponents who take from the market AFTER me this round.

    Only call this in the market phase (everyone has played this round's
    card): an opponent picks after me if the number of their last played
    card is higher than mine.  Use obs.opponents and obs.played.

    Example: my last card 30, opponents' last cards 10 and 50 -> [the one with 50]
    """
    if not obs.my_played:
        return []
    mine = obs.my_played[-1].id
    return [j for j in obs.opponents if obs.played[j] and obs.played[j][-1].id > mine]


def is_best_opponent(obs: Observation, j: int) -> bool:
    """Is opponent j currently leading (highest score of all opponents)?

    Hurting the leader is worth more than hurting someone far behind, so the
    market weights the leader's gain with deny × deny_best.
    """
    def current(k: int) -> int:
        return score_player(list(obs.played[k]), list(obs.sanctuaries[k])).total

    return all(current(j) >= current(k) for k in obs.opponents)


class MeanBot:
    def __init__(self, name: str = "MeanBot", weights: dict[str, float] | None = None):
        self.name = name
        self.weights = {**DEFAULT_WEIGHTS, **(weights or {})}

    def choose_region_to_play(self, obs: Observation) -> Region:
        """The hand card with the highest

            gain(my played, my sanctuaries, card)  −  weights["low"] × card.id / 68

        In the last round (obs.round == ROUNDS) there is no market any more,
        so the penalty is 0 there. Ties: lowest id.
        """
        best_points = -1
        best_region = None
        for region in obs.hand:
            # pretend to play this region and score the tableau
            points = gain(list(obs.my_played), list(obs.my_sanctuaries), region)
            if obs.round < ROUNDS:
                points -= self.weights["low"] * region.id / 68
            # break ties by taking the region with the lowest id
            if best_region is None or points > best_points or (points == best_points and region.id < best_region.id):
                best_points = points
                best_region = region
        return best_region

    def choose_sanctuary(self, obs: Observation, options: list[Sanctuary]) -> Sanctuary:
        best_points = -1
        best_sanctuary = None
        for sanctuary in options:
            # pretend to keep this sanctuary and score the tableau
            points = score_player(list(obs.my_played), list(obs.my_sanctuaries) + [sanctuary]).total
            # break ties by taking the sanctuary with the lowest id
            if best_sanctuary is None or points > best_points or (points == best_points and sanctuary.id < best_sanctuary.id):
                best_points = points
                best_sanctuary = sanctuary
        return best_sanctuary

    def choose_from_market(self, obs: Observation, market: list[Region]) -> Region:
        """The market card with the highest

            gain(mine)  +  max over later pickers j of  weight(j) × gain(opponent j)

        weight(j) = deny, or deny × deny_best if j is the leading opponent.
        0 for the second part if nobody picks after me. Ties: lowest id.
        """
        # computed once, not again for every market card
        later = later_pickers(obs)
        weight = {
            j: self.weights["deny"] * (self.weights["deny_best"] if is_best_opponent(obs, j) else 1.0)
            for j in later
        }

        best_points = -1
        best_region = None
        for region in market:
            # what the card brings me ...
            my_points = gain(list(obs.my_played), list(obs.my_sanctuaries), region)
            # ... and how much it would hurt the opponent who could use it most
            deny_points = 0
            for j in later:
                deny_points = max(deny_points, weight[j] * gain(list(obs.played[j]), list(obs.sanctuaries[j]), region))
            points = my_points + deny_points
            # break ties by taking the region with the lowest id
            if best_region is None or points > best_points or (points == best_points and region.id < best_region.id):
                best_points = points
                best_region = region
        return best_region
