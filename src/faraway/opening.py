"""Opening ranking: how good is each region card as the FIRST card of a game?

Run it from the project folder:

    python -m faraway.opening --games 300 --jobs 4
    python -m faraway.opening --games 300 --jobs 4 --players 2 --bot greedy
    python -m faraway.opening --save-book --jobs 8      # rebuild the heuristic bot's opening book

The method (a controlled experiment, like in a lab)
---------------------------------------------------
For every card c (1..68) and every seed:
  1. Deal a normal game with that seed.
  2. Make sure player 0 holds c: swap c into their hand (with a random card
     from their hand, wherever c was – deck, market or another hand).
  3. Player 0 MUST play c in round 1; after that, and for all other players,
     the chosen bot (default: heuristic) plays normally.
  4. Record player 0's final score and whether they won.

All cards are tested with the SAME seeds, so the only difference between
the experiments is the opening card. The average result per card is its
"opening value".

What the numbers mean
---------------------
avg      average final score of player 0
win %    how often player 0 won (fair share: 1 / players)
vs avg   avg minus the average over all 68 cards – how much better or worse
         than an "average" opening this card is, in points

Keep in mind: this is the value of a card ON AVERAGE, over random second and
third hand cards and random opponents' cards. In a real game the best
opening also depends on the other two cards in your hand.
"""

from __future__ import annotations

import argparse
import csv
import random
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from faraway.arena import Stats, random_seed
from faraway.bots.registry import BOTS
from faraway.cards import all_regions
from faraway.game import new_game
from faraway.runner import play_game


class ForcedOpening:
    """Plays `card` in round 1, then behaves exactly like `bot`."""

    def __init__(self, card_id: int, bot):
        self.card_id = card_id
        self.bot = bot
        self.name = f"opening-{card_id}"

    def choose_region_to_play(self, obs):
        if obs.round == 1:
            return next(c for c in obs.hand if c.id == self.card_id)
        return self.bot.choose_region_to_play(obs)

    def choose_sanctuary(self, obs, options):
        return self.bot.choose_sanctuary(obs, options)

    def choose_from_market(self, obs, market):
        return self.bot.choose_from_market(obs, market)


def give_card(state, card_id: int, rng: random.Random) -> None:
    """Swap card `card_id` into player 0's hand, keeping every card exactly once."""
    hand = state.players[0].hand
    if any(c.id == card_id for c in hand):
        return
    swap_index = rng.randrange(len(hand))
    # find the list that currently holds the card and swap it with a hand card
    places = [p.hand for p in state.players[1:]] + [state.market, state.region_deck]
    for place in places:
        for i, card in enumerate(place):
            if card.id == card_id:
                place[i], hand[swap_index] = hand[swap_index], place[i]
                return
    raise ValueError(f"card {card_id} not found")


def play_opening(args: tuple[int, int, int, str]) -> tuple[int, int, bool]:
    """One experiment: returns (card id, player 0's score, did player 0 win)."""
    card_id, seed, players, bot_name = args
    state = new_game(players, seed=seed)
    give_card(state, card_id, random.Random(seed))
    bots = [ForcedOpening(card_id, BOTS[bot_name](seed))] + [BOTS[bot_name](seed + i) for i in range(1, players)]
    scores = play_game(state, bots)
    return card_id, scores[0], scores[0] == max(scores)


def rank_openings(games: int, players: int = 3, bot: str = "heuristic", seed: int | None = None,
                  jobs: int = 1) -> dict[int, Stats]:
    """Run the experiment for all 68 cards. Returns {card id: Stats}."""
    seed = random_seed() if seed is None else seed
    tasks = [(card_id, seed + g, players, bot) for card_id in all_regions() for g in range(games)]
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            results = list(pool.map(play_opening, tasks, chunksize=50))
    else:
        results = [play_opening(task) for task in tasks]

    stats = {card_id: Stats(str(card_id)) for card_id in all_regions()}
    for card_id, score, won in results:
        s = stats[card_id]
        s.games += 1
        s.scores.append(score)
        s.wins += 1 if won else 0
    return stats


def describe_card(card) -> str:
    """Short text like 'needs 2 stone · 3 per night' (for the table)."""
    from faraway.cli import fmt_icons, fmt_scoring, set_language

    set_language("en")
    needs = fmt_icons(card.requirement)
    parts = [f"needs {needs}" if needs else "", fmt_scoring(card.scoring), f"has {fmt_icons(card.icons)}" if fmt_icons(card.icons) else ""]
    return " · ".join(p for p in parts if p)


def report(stats: dict[int, Stats]) -> list[dict]:
    regions = all_regions()
    overall = sum(s.avg_score for s in stats.values()) / len(stats)
    rows = []
    for card_id, s in stats.items():
        card = regions[card_id]
        rows.append({
            "card": card_id,
            "color": card.color.value,
            "avg": round(s.avg_score, 2),
            "vs_avg": round(s.avg_score - overall, 2),
            "win_pct": round(s.win_rate * 100, 1),
            "win_ci": round(s.win_ci * 100, 1),
            "description": describe_card(card),
        })
    rows.sort(key=lambda r: r["avg"], reverse=True)
    return rows


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="faraway.opening", description="Rank all cards as opening card.")
    parser.add_argument("--games", type=int, default=200, help="games per card")
    parser.add_argument("--players", type=int, default=3)
    parser.add_argument("--bot", default="heuristic", help=f"who plays the rest of the game: {', '.join(BOTS)}")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--csv", default="results/opening_ranking.csv", help="where to save the full table")
    parser.add_argument("--save-book", action="store_true",
                        help="store the result as opening book of the heuristic bot (at least 600 games, 3 players)")
    args = parser.parse_args(argv)
    if args.save_book:
        if args.bot != "heuristic" or args.players != 3:
            parser.error("--save-book only works with --bot heuristic --players 3")
        args.games = max(args.games, 600)

    start = time.perf_counter()
    rows = report(rank_openings(args.games, args.players, args.bot, args.seed, args.jobs))
    seconds = time.perf_counter() - start

    print(f"{'rank':>4} {'card':>4} {'color':<7}{'avg':>7}{'vs avg':>8}{'win %':>7}{'±':>5}  description")
    for rank, r in enumerate(rows, start=1):
        print(f"{rank:>4} {r['card']:>4} {r['color']:<7}{r['avg']:>7.1f}{r['vs_avg']:>+8.1f}{r['win_pct']:>7.1f}{r['win_ci']:>5.1f}  {r['description']}")

    path = Path(args.csv)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    total = args.games * len(rows)
    print(f"\n{total} games in {seconds:.0f}s · saved to {path}")

    if args.save_book:
        from faraway.bots.heuristic.opening_book import BOOK_PATH, save_opening_book

        save_opening_book({r["card"]: r["vs_avg"] for r in rows}, games=args.games, players=args.players)
        print(f"opening book saved to {BOOK_PATH}")


if __name__ == "__main__":
    main()
