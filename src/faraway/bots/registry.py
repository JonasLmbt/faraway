"""All bots in one place – used by the arena AND by the website.

Adding a bot: write the class, then add one line to BOTS below. It then
shows up in `python -m faraway.arena --bots ...` and in the lobby on the
website (as soon as it works, see ready_bots()).
"""

from __future__ import annotations

import random
from collections.abc import Callable
from functools import cache

from faraway.bots.greedy_bot import GreedyBot
from faraway.bots.heuristic import HeuristicBot
from faraway.bots.mean_bot import MeanBot
from faraway.bots.montecarlo import MonteCarloBot
from faraway.bots.random_bot import RandomBot

# name -> function(seed) that creates a fresh bot
BOTS: dict[str, Callable[[int | None], object]] = {
    "random": lambda seed=None: RandomBot("random", seed=seed),
    "greedy": lambda seed=None: GreedyBot("greedy"),
    "heuristic": lambda seed=None: HeuristicBot("heuristic"),
    "mean": lambda seed=None: MeanBot("mean"),
    "montecarlo": lambda seed=None: MonteCarloBot("montecarlo", seed=seed),
}


@cache
def is_ready(name: str) -> bool:
    """Can this bot play a whole game without crashing?

    Bots you haven't finished yet (NotImplementedError) or that have a bug
    are not offered on the website. Checked once per server start.
    """
    from faraway.game import new_game
    from faraway.runner import play_game

    try:
        for seed in range(3):
            bots = [BOTS[name](seed), RandomBot(seed=seed), BOTS[name](seed + 1)]
            for bot in bots:
                if hasattr(bot, "simulations"):
                    bot.simulations = 1  # only check that it works, not how well it plays
            play_game(new_game(3, seed=random.Random(seed).randrange(10**6)), bots)
            if hasattr(bots[0], "simulations"):
                break  # one game is enough for a slow bot
        return True
    except Exception:
        return False


def ready_bots() -> list[str]:
    """Names of all bots that work, in the order of BOTS."""
    return [name for name in BOTS if is_ready(name)]
