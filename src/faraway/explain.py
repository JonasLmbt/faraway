"""Explain a game: play it with heuristic bots and show WHY they chose what they chose.

Run it from the project folder:

    python -m faraway.explain                         # random game, 3 heuristic bots
    python -m faraway.explain --seed 4711 --player 3  # only player 3's decisions
    python -m faraway.explain --seed 4711 --player 3 --round 6
    python -m faraway.explain --bots heuristic,greedy,mean --weights collect=0.5

For every decision you see all options, best first, with the parts of their
value (see bots/heuristic/bot.py):

    Round 7 · play
      > 38   41.3 = final 39.0 + sanct 3.0 + future 0.0 + market -1.1
        12   40.8 = final 40.8 + sanct 0.0 + future 0.0 + market -0.4

Only heuristic bots keep a journal; other bots just play.

Games on the website show their seed (the shuffle) at the end. With the same
seed and the same deterministic bots, a game replays exactly.
"""

from __future__ import annotations

import argparse

from faraway.arena import random_seed
from faraway.bots.heuristic import HeuristicBot
from faraway.bots.registry import BOTS
from faraway.cards import all_regions, all_sanctuaries
from faraway.cli import fmt_card, set_language
from faraway.game import new_game
from faraway.runner import play_game
from faraway.scoring import score_player

# Short names for the parts, so a line fits into a terminal.
SHORT = {
    "final_estimate": "final",
    "sanctuary": "sanct",
    "future_sanctuaries": "future",
    "market": "market",
    "opening": "opening",
}

KIND_TEXT = {"play": "play", "sanctuary": "keep sanctuary", "market": "take from market"}


def card_of(kind: str, card_id: int):
    """The Card object behind a journal entry (sanctuary ids are their own numbering)."""
    return all_sanctuaries()[card_id] if kind == "sanctuary" else all_regions()[card_id]


def format_option(kind: str, option: dict, chosen: bool, details: bool = True) -> str:
    """One line: '  > 38   41.3 = final 39.0 + sanct 3.0 + …'."""
    mark = ">" if chosen else " "
    label = f"S{option['card']}" if kind == "sanctuary" else str(option["card"])
    parts = " + ".join(f"{SHORT.get(name, name)} {value:.1f}" for name, value in option["parts"].items()
                       if value or name == "final_estimate")
    line = f"  {mark} {label:>4} {option['total']:>6.1f} = {parts}"
    if details:
        line += f"\n           {fmt_card(card_of(kind, option['card']))}"
    return line


def format_journal(journal: list[dict], round: int | None = None, details: bool = True) -> str:
    """The whole journal (or one round of it) as text."""
    lines = []
    for entry in journal:
        if round is not None and entry["round"] != round:
            continue
        lines.append(f"Round {entry['round']} · {KIND_TEXT[entry['kind']]}")
        for option in entry["options"]:
            lines.append(format_option(entry["kind"], option, option["card"] == entry["chosen"], details))
    return "\n".join(lines)


def make_bot(name: str, seed: int, weights: dict[str, float]):
    """A bot from the registry – heuristic bots get a journal (and the given weights)."""
    if name == "heuristic":
        return HeuristicBot("heuristic", weights=weights, explain=True)
    return BOTS[name](seed)


def parse_weights(text: str) -> dict[str, float]:
    """'collect=0.5,market=3' -> {'collect': 0.5, 'market': 3.0}"""
    if not text:
        return {}
    return {key.strip(): float(value) for key, value in (item.split("=") for item in text.split(","))}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="faraway.explain", description="Play one game and explain the bots' decisions.")
    parser.add_argument("--bots", default="heuristic,heuristic,heuristic", help=f"comma separated: {', '.join(BOTS)}")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--player", type=int, default=None, help="only this player (1, 2, …)")
    parser.add_argument("--round", type=int, default=None, help="only this round")
    parser.add_argument("--weights", default="", help="for the heuristic bots, e.g. collect=0.5,market=3")
    parser.add_argument("--short", action="store_true", help="no card descriptions under the options")
    args = parser.parse_args(argv)
    set_language("en")

    names = [n.strip() for n in args.bots.split(",")]
    seed = random_seed() if args.seed is None else args.seed
    bots = [make_bot(name, seed + i, parse_weights(args.weights)) for i, name in enumerate(names)]
    state = new_game(len(bots), seed=seed)
    scores = play_game(state, bots)

    print(f"seed {seed}")
    for i, (name, player) in enumerate(zip(names, state.players), start=1):
        if args.player is not None and i != args.player:
            continue
        result = score_player(player.played, player.sanctuaries)
        print()
        print(f"══════ Player {i} ({name}) · {scores[i - 1]} points " + "═" * 30)
        print("regions:     " + "  ".join(f"{c.id}:{p}" for c, p in zip(player.played, result.region_points)))
        print("sanctuaries: " + "  ".join(f"S{c.id}:{p}" for c, p in zip(player.sanctuaries, result.sanctuary_points)))
        journal = getattr(bots[i - 1], "journal", None)
        if journal:
            print()
            print(format_journal(journal, args.round, details=not args.short))


if __name__ == "__main__":
    main()
