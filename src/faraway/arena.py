"""Arena: let bots play many games against each other and measure who is stronger.

Run it from the project folder:

    python -m faraway.arena --bots random,greedy --games 1000
    python -m faraway.arena --bots greedy,greedy,random --games 500 --jobs 4

Fair comparison ("duplicate" format)
------------------------------------
Luck matters a lot in a card game. To remove most of it, every deal (seed)
is played several times with the bots ROTATED through all seats:

    deal 7:  [A, B]  and  [B, A]
    deal 8:  [A, B]  and  [B, A]
    ...

So every bot gets exactly the same cards and seats as every other bot.
`--games` counts deals; the number of games played is deals × players.

What the numbers mean
---------------------
win %     share of games won (a shared first place counts as 1/k win)
± 95%     the true win rate lies within this range with ~95% certainty –
          if two bots' ranges overlap a lot, play more games
avg       average final score
margin    average (own score − best other score); > 0 means "usually ahead"

The same bot twice
------------------
`--bots greedy,greedy` is shown as greedy#1 and greedy#2, each with its own
row. Two copies of the same bot should come out roughly equal – a good
sanity check for the arena itself.

Seeds
-----
Without --seed a random first seed is chosen, so every run plays new deals.
The seed is printed; run again with `--seed <that number>` to get exactly the
same games. When comparing two versions of YOUR bot, fix the seed: then only
the bot changed, not the cards.

Adding a bot: add it to BOTS in faraway/bots/registry.py.
"""

from __future__ import annotations

import argparse
import math
import random
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field

from faraway.bots.registry import BOTS
from faraway.game import new_game
from faraway.runner import play_game



@dataclass
class Stats:
    """Results of one bot over all its games."""

    name: str
    games: int = 0
    wins: float = 0.0
    scores: list[int] = field(default_factory=list)
    margins: list[int] = field(default_factory=list)

    @property
    def win_rate(self) -> float:
        return self.wins / self.games if self.games else 0.0

    @property
    def win_ci(self) -> float:
        """Half-width of the 95% confidence interval of the win rate."""
        if not self.games:
            return 0.0
        p = self.win_rate
        return 1.96 * math.sqrt(max(p * (1 - p), 1e-9) / self.games)

    @property
    def avg_score(self) -> float:
        return sum(self.scores) / len(self.scores) if self.scores else 0.0

    @property
    def avg_margin(self) -> float:
        return sum(self.margins) / len(self.margins) if self.margins else 0.0


def bot_name(label: str) -> str:
    """'greedy#2' -> 'greedy' (the name in BOTS)."""
    return label.split("#")[0]


def make_labels(names: list[str]) -> list[str]:
    """Give every seat a unique label: [greedy, greedy, random] -> [greedy#1, greedy#2, random]."""
    labels = []
    for i, name in enumerate(names):
        if names.count(name) > 1:
            labels.append(f"{name}#{names[:i].count(name) + 1}")
        else:
            labels.append(name)
    return labels


def play_one(lineup: list[str], seed: int) -> list[int]:
    """Play one game: lineup[i] is the bot label in seat i. Returns the scores."""
    bots = [BOTS[bot_name(label)](seed * 31 + i) for i, label in enumerate(lineup)]
    return play_game(new_game(len(lineup), seed=seed), bots)


def _play_deal(args: tuple[list[str], int]) -> list[tuple[list[str], list[int]]]:
    """All seat rotations of one deal (runs in a worker process with --jobs)."""
    names, seed = args
    results = []
    for shift in range(len(names)):
        lineup = names[shift:] + names[:shift]
        results.append((lineup, play_one(lineup, seed)))
    return results


def random_seed() -> int:
    return random.SystemRandom().randrange(1_000_000)


def run_match(names: list[str], deals: int, seed: int | None = None, jobs: int = 1) -> dict[str, Stats]:
    """Play `deals` deals with every seat rotation and collect statistics.

    The same bot may appear several times (e.g. two greedy bots); each copy
    gets its own label and its own Stats entry (greedy#1, greedy#2).
    seed=None picks a random first seed.
    """
    for name in names:
        if name not in BOTS:
            raise ValueError(f"Unknown bot {name!r}. Known: {', '.join(BOTS)}")
    if seed is None:
        seed = random_seed()

    labels = make_labels(names)
    stats = {label: Stats(label) for label in labels}
    tasks = [(labels, seed + d) for d in range(deals)]

    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            deal_results = list(pool.map(_play_deal, tasks, chunksize=max(1, deals // (jobs * 8))))
    else:
        deal_results = [_play_deal(task) for task in tasks]

    for results in deal_results:
        for lineup, scores in results:
            best = max(scores)
            winners = scores.count(best)
            for i, name in enumerate(lineup):
                s = stats[name]
                s.games += 1
                s.scores.append(scores[i])
                s.margins.append(scores[i] - max(sc for j, sc in enumerate(scores) if j != i))
                if scores[i] == best:
                    s.wins += 1 / winners
    return stats


def report(stats: dict[str, Stats]) -> str:
    rows = sorted(stats.values(), key=lambda s: s.win_rate, reverse=True)
    lines = [f"{'bot':<14}{'games':>7}{'win %':>8}{'± 95%':>8}{'avg':>8}{'margin':>8}"]
    for s in rows:
        lines.append(
            f"{s.name:<14}{s.games:>7}{s.win_rate * 100:>8.1f}{s.win_ci * 100:>8.1f}"
            f"{s.avg_score:>8.1f}{s.avg_margin:>+8.1f}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="faraway.arena", description="Let bots play against each other.")
    parser.add_argument("--bots", default="random,greedy", help=f"comma-separated, from: {', '.join(BOTS)}")
    parser.add_argument("--games", type=int, default=500, help="number of deals (each is played once per seat rotation)")
    parser.add_argument("--seed", type=int, default=None, help="first seed (same seed = same deals; default: random)")
    parser.add_argument("--jobs", type=int, default=1, help="parallel processes (use your CPU cores)")
    args = parser.parse_args(argv)

    names = [n.strip() for n in args.bots.split(",") if n.strip()]
    if not 2 <= len(names) <= 6:
        parser.error("2–6 bots needed")

    seed = args.seed if args.seed is not None else random_seed()
    start = time.perf_counter()
    stats = run_match(names, args.games, seed=seed, jobs=args.jobs)
    seconds = time.perf_counter() - start
    total = args.games * len(names)
    print(report(stats))
    if "heuristic" in names:
        from faraway.bots.heuristic_bot import opening_book_status

        status = opening_book_status()
        if status != "ok":
            print(f"note: the heuristic bot's opening book is {status} - rebuild it with: "
                  "python -m faraway.opening --save-book --jobs 8")
    print(f"\n{total} games in {seconds:.1f}s ({seconds / total * 1000:.1f} ms/game)")
    print(f"seed {seed} – repeat exactly these games with --seed {seed}")


if __name__ == "__main__":
    main()
