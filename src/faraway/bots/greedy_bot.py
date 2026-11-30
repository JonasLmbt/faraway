"""GreedyBot – YOUR TASK. The tests in tests/test_greedy_bot.py show what is expected.

Idea
----
"Greedy" means: look only one step ahead and take whatever looks best
right now. For every option the bot asks:

    "If I did this, how many points would my tableau be worth
     if the game ended immediately?"

and picks the option with the most points. To compute that you already have
score_player(regions, sanctuaries) from scoring.py.

The three decisions
-------------------
choose_region_to_play(obs)
    For every card in obs.hand:
        score_player(my played regions + [card], my sanctuaries).total
    Play the card with the highest value.

choose_sanctuary(obs, options)
    For every sanctuary in options:
        score_player(my played regions, my sanctuaries + [sanctuary]).total
    Keep the one with the highest value.

choose_from_market(obs, market)
    You cannot play a market card right now, so pretend you would play it
    next: for every card in market:
        score_player(my played regions + [card], my sanctuaries).total
    Take the card with the highest value.

Ties: if several options have the same value, take the one with the LOWEST
card id (a low number is better for the market order).

Useful:
    obs.my_played        your regions (a tuple)  -> list(obs.my_played) + [card]
    obs.my_sanctuaries   your sanctuaries (a tuple)
    max(items, key=...)  finds the best item – the key can return a tuple,
                         e.g. (points, -card.id) to break ties

Why greedy is weak (and what comes next)
----------------------------------------
A card just played sees almost nothing yet – most requirements are only
fulfilled by cards played LATER (to the right). Greedy cannot know that, so
it undervalues exactly the cards that become strong at the end. That is the
starting point for a better heuristic bot.
"""

from __future__ import annotations

from faraway.cards import Region, Sanctuary
from faraway.game import Observation
from faraway.scoring import score_player 


class GreedyBot:
    def __init__(self, name: str = "GreedyBot"):
        self.name = name

    def choose_region_to_play(self, obs: Observation) -> Region:
        best_points = -1
        best_region = None
        for region in obs.hand:
            # pretend to play this region and score the tableau
            points = score_player(list(obs.my_played) + [region], list(obs.my_sanctuaries)).total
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
        best_points = -1
        best_region = None
        for region in market:
            # pretend to play this region and score the tableau
            points = score_player(list(obs.my_played) + [region], list(obs.my_sanctuaries)).total
            # break ties by taking the region with the lowest id
            if best_region is None or points > best_points or (points == best_points and region.id < best_region.id):
                best_points = points
                best_region = region
        return best_region
