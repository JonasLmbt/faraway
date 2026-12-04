"""Part 3 – THE DECISIONS.

All three decisions of the game work the same way, so they share one method
(compare):

    repeat many times:
        imagine a world (worlds.py)
        for every option:
            play it in a COPY of this world, to the end (playout.py)
            write down the result
    take the option with the best average

Playing thousands of games takes time. The more worlds the bot manages, the
less luck is left in the averages. Four tricks help:

Trick 1 – every option is tried in the SAME worlds
--------------------------------------------------
Some worlds are simply lucky. If card 12 were tried in lucky worlds and card
40 in unlucky ones, 12 would look better than it is. In the same worlds, luck
helps or hurts both, and only the difference between the cards remains. For the
same reason the other players make the same random choices for every option.

Trick 2 – clearly worse options are dropped early
-------------------------------------------------
Every few worlds the bot checks whether an option is behind by more than
chance can explain (see is_clearly_worse). Such an option gets no more
playouts. If only one option is left, the decision is made.

Trick 3 – the HeuristicBot picks the candidates
-----------------------------------------------
With seven cards in the market, most are obviously poor. The HeuristicBot
ranks them in an instant (shortlist), and only the best few are simulated.

Trick 4 – the other players play at random
------------------------------------------
In the imagined games only I think (as a HeuristicBot). What the others do
hardly changes MY score, and random players cost almost no time. Measured
with the same thinking time per move: this is stronger than thinking for everybody.
"""

from __future__ import annotations

import math
import random
import time
from collections.abc import Sequence
from statistics import mean, stdev

from faraway.bots.heuristic import HeuristicBot
from faraway.bots.montecarlo.playout import play_to_end
from faraway.bots.montecarlo.worlds import copy_state, imagine_world
from faraway.bots.random_bot import RandomBot
from faraway.cards import Card, Region, Sanctuary
from faraway.game import Observation

CHECK_EVERY = 16  # after how many worlds clearly worse options are dropped
FUTURES = 8  # HeuristicBot(futures=…) in the imagined games: rough, but fast


def lead(best: list[float], other: list[float]) -> list[float]:
    """World by world: by how much was `best` ahead of `other`?

    An option that was dropped early has fewer results; zip() stops at the
    shorter list, so only worlds in which BOTH were played are compared.
    """
    return [a - b for a, b in zip(best, other)]


def is_clearly_worse(best: list[float], other: list[float]) -> bool:
    """Is `other` behind `best` by more than chance can explain?

    The average lead is never exact: with other worlds it would come out a bit
    differently. How much, is told by the standard error = spread / √(number
    of worlds). A lead of more than 2 standard errors is hardly ever luck.

        leads +5 +7 +6 +6   average 6.0, standard error 0.4  -> clearly worse
        leads +20 -9 +15 -2 average 6.0, standard error 6.9  -> could be luck
    """
    leads = lead(best, other)
    return mean(leads) > 2 * stdev(leads) / math.sqrt(len(leads))


class MonteCarloBot:
    """Tries every option in many imagined worlds and takes the best average."""

    def __init__(self, name: str = "MonteCarloBot", simulations: int = 80, seed: int | None = None,
                 time_limit: float | None = None, shortlist: int | None = 4, explain: bool = False):
        """
        simulations: in how many worlds every option is tried (more = stronger, slower).
        seed:        same seed = same imagined worlds (for repeatable games).
        time_limit:  stop after this many seconds per decision, even if not all
                     worlds were played. None = no limit.
        shortlist:   simulate only this many options, the ones HeuristicBot likes
                     best. None = all options.
        explain:     write every decision into self.journal (like HeuristicBot).
        """
        self.name = name
        self.simulations = simulations
        self.rng = random.Random(seed)
        self.time_limit = time_limit
        self.shortlist = shortlist
        self.advisor = HeuristicBot()  # makes the shortlist
        self.explain = explain
        self.journal: list[dict] = []

    # ------------------------------------------------------------ the three decisions

    def choose_region_to_play(self, obs: Observation) -> Region:
        return self._decide(obs, "play", obs.hand)

    def choose_sanctuary(self, obs: Observation, options: list[Sanctuary]) -> Sanctuary:
        return self._decide(obs, "sanctuary", options)

    def choose_from_market(self, obs: Observation, market: list[Region]) -> Region:
        return self._decide(obs, "market", market)

    def _decide(self, obs: Observation, kind: str, options: Sequence[Card]) -> Card:
        if len(options) == 1:
            return options[0]
        entry = self.explain_decision(obs, kind, options)
        if self.explain:
            self.journal.append(entry)
        return next(card for card in options if card.id == entry["chosen"])

    def explain_decision(self, obs: Observation, kind: str, options: Sequence[Card]) -> dict:
        """Everything about one decision, best option first (like HeuristicBot.explain_decision).

        Also used for hints: "what would the bot do in MY place?"
        """
        results, chosen = self.compare(obs, kind, options, self._candidates(obs, kind, options))
        return self._journal_entry(obs, kind, results, chosen)

    # ------------------------------------------------------------ the heart of the bot

    def _candidates(self, obs: Observation, kind: str, options: Sequence[Card]) -> list[Card]:
        """Trick 3: the options worth simulating, according to HeuristicBot."""
        if self.shortlist is None or len(options) <= self.shortlist:
            return list(options)
        ranking = self.advisor.explain_decision(obs, kind, options)["options"]  # best first
        ids = {row["card"] for row in ranking[:self.shortlist]}
        return [card for card in options if card.id in ids]

    def compare(self, obs: Observation, kind: str, options: Sequence[Card],
                candidates: Sequence[Card]) -> tuple[dict[int, list[float]], int]:
        """Try all candidates in many worlds.

        options:    everything I could choose.
        candidates: the options that are simulated.

        Returns the results {card id: [result in world 1, world 2, ...]} and the
        id of the best card.
        """
        me = obs.player_index
        results: dict[int, list[float]] = {card.id: [] for card in candidates}
        in_the_race = list(candidates)
        start = time.perf_counter()

        for n in range(1, self.simulations + 1):
            # Trick 1: one world, and every option is played in a copy of it.
            world = imagine_world(obs, self.rng, drawn=options if kind == "sanctuary" else ())
            luck = self.rng.randrange(10**6)
            for card in in_the_race:
                bots = self._players(obs, luck)  # new players with the same luck for every option
                scores = play_to_end(copy_state(world), me, kind, card, options, bots)
                results[card.id].append(scores[me])

            # Trick 2: drop what is clearly worse than the current favourite.
            if n % CHECK_EVERY == 0:
                best = self._favourite(in_the_race, results)
                in_the_race = [card for card in in_the_race
                               if card is best or not is_clearly_worse(results[best.id], results[card.id])]
                if len(in_the_race) == 1:
                    break

            if self.time_limit is not None and time.perf_counter() - start > self.time_limit:
                break

        return results, self._favourite(in_the_race, results).id

    def _players(self, obs: Observation, luck: int) -> list:
        """Trick 4: who plays the imagined games – only I think, the others play at random."""
        return [HeuristicBot(futures=FUTURES) if i == obs.player_index else RandomBot(seed=luck + i)
                for i in range(len(obs.played))]

    @staticmethod
    def _favourite(cards: Sequence[Card], results: dict[int, list[float]]) -> Card:
        """The card with the best average (ties: the lower number)."""
        return max(cards, key=lambda card: (mean(results[card.id]), -card.id))

    # ------------------------------------------------------------ explaining

    def _journal_entry(self, obs: Observation, kind: str, results: dict[int, list[float]], chosen: int) -> dict:
        """One decision in the same format as HeuristicBot's journal.

        Options that were dropped early were played in fewer worlds, so their
        plain average is not comparable. Instead: average of the chosen card
        minus its lead in the worlds they shared.
        """
        best = results[chosen]
        rows = []
        for card_id, values in results.items():
            total = round(mean(best) - mean(lead(best, values)), 2)
            rows.append({"card": card_id, "total": total, "parts": {"simulated": total},
                         "worlds": len(values), "effects": []})
        rows.sort(key=lambda row: (row["card"] != chosen, -row["total"]))
        return {"round": obs.round, "kind": kind, "chosen": chosen, "options": rows}
