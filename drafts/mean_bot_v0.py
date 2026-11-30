"""
Mean Bot is a bot that plays the game in a mean way. 

It will try to maximize its own score while minimizing the score of the other players.

For each region or sanctionary the bot calculates the score for itself and the score for the other players,
and chooses the option that maximizes its own score while minimizing the score of the other players.    
"""


from __future__ import annotations

from faraway.cards import Region, Sanctuary
from faraway.game import Observation
from faraway.scoring import score_player 


class MeanBot:
    def __init__(self, name: str = "MeanBot"):
        self.name = name

    def choose_region_to_play(self, obs: Observation) -> Region:
        best_points = -1
        best_region = None
        for region in obs.hand:
            # pretend to play this region and score the tableau
            my_points = score_player(list(obs.my_played) + [region], list(obs.my_sanctuaries)).total
            other_points = sum(score_player(list(p.played) + [region], list(p.sanctuaries)).total for p in obs.others)
            points = my_points - other_points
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
