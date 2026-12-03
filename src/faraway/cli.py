"""Terminal mode: play against bots by typing numbers.

Start with:
    python -m faraway                 # you vs. 2 random bots
    python -m faraway --bots 4        # you vs. 4 bots
    python -m faraway --seed 7        # reproducible game
    python -m faraway --watch         # only bots, you just watch
    python -m faraway --lang de       # German texts (default: English)

The module has four parts:
  0. Texts – every visible string in English and German.
  1. Formatting – turn cards and rows into readable (colored) text.
  2. HumanPlayer – implements the Bot interface by asking you via input().
  3. Listener + main() – prints what happens and starts the game.

The game rules are NOT here: they live in game.py and runner.py. This file
only displays things and reads input.
"""

from __future__ import annotations

import argparse
import os
import sys

from faraway.bots.random_bot import RandomBot
from faraway.cards import Card, Color, ColorSet, Flat, Icons, Per, Region, Sanctuary, Scoring
from faraway.game import ROUNDS, GameState, Observation, needs_sanctuary, new_game
from faraway.runner import play_game
from faraway.scoring import score_player

# --------------------------------------------------------------------------
# 0. Texts
#
# Every visible string lives in TEXTS, once per language. Code never writes
# text directly but calls t("key", ...), which looks the string up in the
# current language and fills in the {placeholders}.
#
# Sentences about a player come in two forms, because the verb changes:
#   "you_take":   "You take {card} from the market"
#   "they_take":  "{who} takes {card} from the market"
# --------------------------------------------------------------------------

TEXTS: dict[str, dict[str, str]] = {
    "en": {
        # cards
        "red": "red", "green": "green", "blue": "blue", "yellow": "yellow",
        "stone": "stone", "chimera": "chimera", "thistle": "thistle",
        "clue": "clue", "night": "night",
        "needs": "needs {icons}",
        "flat": "{points} points",
        "per": "{points} per {targets}",
        "color_set": "{points} per color set",
        # table
        "round": "Round {round}/{rounds}",
        "market": "Market:",
        "market_hidden": "hidden until the sanctuaries are chosen",
        "sanctuaries": "Sanctuaries:",
        "your_row": "Your row:",
        "your_sanctuaries": "Your sanctuaries:",
        "your_hand": "Your hand:",
        "preview": "Score if the game ended now:",
        "hint_sanctuary": "→ sanctuary",
        # questions
        "ask_play": "Which card do you play?",
        "ask_sanctuary": "Which sanctuary do you keep?",
        "ask_market": "Which card do you take?",
        "ask_range": "[1-{n}, q = quit]",
        "ask_invalid": "Please enter a number from 1 to {n}.",
        "you_draw_sanctuaries": "You draw sanctuaries:",
        "you_take_market": "You take a card from the market:",
        # events
        "revealed": "Revealed:",
        "you_draw": "you draw a sanctuary",
        "they_draw": "draws a sanctuary",
        "you_keep": "You keep sanctuary {card}",
        "they_keep": "{who} keeps sanctuary {card}",
        "you_take": "You take {card} from the market",
        "they_take": "{who} takes {card} from the market",
        # end
        "scoring": "Scoring",
        "result": "Result",
        "points": "{points} points",
        # players
        "you": "You",
        "bot": "Bot {n}",
        # command line
        "cli_description": "Play Faraway in the terminal",
        "cli_bots": "number of bots (1–5, default 2)",
        "cli_seed": "seed for a reproducible game",
        "cli_watch": "only bots play, you watch",
        "cli_lang": "language of the texts (default: en)",
    },
    "de": {
        "red": "rot", "green": "grün", "blue": "blau", "yellow": "gelb",
        "stone": "Stein", "chimera": "Chimäre", "thistle": "Distel",
        "clue": "Hinweis", "night": "Nacht",
        "needs": "braucht {icons}",
        "flat": "{points} Punkte",
        "per": "{points} pro {targets}",
        "color_set": "{points} pro Farbsatz",
        "round": "Runde {round}/{rounds}",
        "market": "Markt:",
        "market_hidden": "verdeckt, bis die Heiligtümer gewählt sind",
        "sanctuaries": "Heiligtümer:",
        "your_row": "Deine Reihe:",
        "your_sanctuaries": "Deine Heiligtümer:",
        "your_hand": "Deine Hand:",
        "preview": "Wertung, wenn jetzt Schluss wäre:",
        "hint_sanctuary": "→ Heiligtum",
        "ask_play": "Welche Karte spielst du aus?",
        "ask_sanctuary": "Welches Heiligtum behältst du?",
        "ask_market": "Welche Karte nimmst du?",
        "ask_range": "[1-{n}, q = beenden]",
        "ask_invalid": "Bitte eine Zahl von 1 bis {n} eingeben.",
        "you_draw_sanctuaries": "Du ziehst Heiligtümer:",
        "you_take_market": "Du nimmst eine Karte aus dem Markt:",
        "revealed": "Aufgedeckt:",
        "you_draw": "ziehst Heiligtum",
        "they_draw": "zieht Heiligtum",
        "you_keep": "Du behältst Heiligtum {card}",
        "they_keep": "{who} behält Heiligtum {card}",
        "you_take": "Du nimmst {card} aus dem Markt",
        "they_take": "{who} nimmt {card} aus dem Markt",
        "scoring": "Wertung",
        "result": "Ergebnis",
        "points": "{points} Punkte",
        "you": "Du",
        "bot": "Bot {n}",
        "cli_description": "Faraway im Terminal spielen",
        "cli_bots": "Anzahl Bots (1–5, Standard 2)",
        "cli_seed": "Seed für eine reproduzierbare Partie",
        "cli_watch": "nur Bots spielen, du schaust zu",
        "cli_lang": "Sprache der Texte (Standard: en)",
    },
}

LANG = "en"


def set_language(lang: str) -> None:
    global LANG  # `global` lets this function change the module-level variable
    if lang not in TEXTS:
        raise ValueError(f"Unknown language {lang!r}, choose from {sorted(TEXTS)}")
    LANG = lang


def t(key: str, **values) -> str:
    """Look up `key` in the current language and fill in the placeholders.

    t("points", points=12) -> "12 points"  (en) / "12 Punkte"  (de)
    """
    return TEXTS[LANG][key].format(**values)


# --------------------------------------------------------------------------
# 1. Formatting
# --------------------------------------------------------------------------

ANSI = {Color.RED: "31", Color.GREEN: "32", Color.BLUE: "34", Color.YELLOW: "33"}
ICON_NAMES = ("stone", "chimera", "thistle", "clue", "night")

USE_COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ


def paint(text: str, code: str) -> str:
    """Wrap text in an ANSI color code (if the terminal supports it)."""
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else text


def bold(text: str) -> str:
    return paint(text, "1")


def fmt_icons(icons: Icons) -> str:
    """Icons(stone=2, night=1) -> '2×stone night'"""
    parts = []
    for name in ICON_NAMES:
        n = getattr(icons, name)
        if n:
            parts.append(t(name) if n == 1 else f"{n}×{t(name)}")
    return " ".join(parts)


def fmt_scoring(scoring: Scoring | None) -> str:
    match scoring:
        case None:
            return ""
        case Flat(points):
            return t("flat", points=points)
        case Per(targets, points):
            return t("per", points=points, targets="/".join(t(x) for x in targets))
        case ColorSet(points):
            return t("color_set", points=points)
    return str(scoring)


def fmt_tag(card: Card) -> str:
    """Short colored label: '[ 41 green ]' for regions, '[S12 blue  ]' for sanctuaries."""
    number = f"{card.id:>3}" if isinstance(card, Region) else f"S{card.id:<2}"
    width = max(len(t(c.value)) for c in Color)  # widest color name in this language
    color = t(card.color.value) if card.color else "—"
    text = f"[{number} {color:<{width}}]"
    return paint(text, ANSI[card.color]) if card.color else text


def fmt_card(card: Card) -> str:
    """One full line: tag | icons | requirement | scoring."""
    cols = [fmt_tag(card), f"{fmt_icons(card.icons):<20}"]
    req = card.requirement if isinstance(card, Region) else Icons()
    cols.append(f"{t('needs', icons=fmt_icons(req)) if req != Icons() else '':<28}")
    cols.append(fmt_scoring(card.scoring))
    return "  ".join(cols).rstrip()


def fmt_row(cards) -> str:
    """Compact row of tags, e.g. for other players."""
    return " ".join(fmt_tag(c) for c in cards) or "—"


def heading(text: str) -> None:
    print()
    print(bold(f"══════ {text} " + "═" * max(0, 50 - len(text))))


# --------------------------------------------------------------------------
# 2. The human player
# --------------------------------------------------------------------------


def ask_index(prompt: str, n: int) -> int:
    """Ask for a number 1..n until the answer is valid. Returns 0..n-1."""
    while True:
        try:
            answer = input(f"{prompt} {t('ask_range', n=n)}: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            raise SystemExit(0)
        if answer in ("q", "quit", "exit"):
            raise SystemExit(0)
        if answer.isdigit() and 1 <= int(answer) <= n:
            return int(answer) - 1
        print("  " + t("ask_invalid", n=n))


class HumanPlayer:
    """Implements the Bot interface by showing the table and asking via input()."""

    def __init__(self, name: str, names: list[str]):
        self.name = name
        self.names = names  # names of all players, for display

    def show_table(self, obs: Observation) -> None:
        print()
        market = fmt_row(obs.market) if obs.market else t("market_hidden")
        print(f"{t('market'):<9}{market}")
        for i, name in enumerate(self.names):
            if i == obs.player_index:
                continue
            sanct = f"   {t('sanctuaries')} {fmt_row(obs.sanctuaries[i])}" if obs.sanctuaries[i] else ""
            print(f"{name:<8} {fmt_row(obs.played[i])}{sanct}")

        print()
        print(bold(t("your_row")))
        for n, card in enumerate(obs.my_played, start=1):
            print(f"  {n}. {fmt_card(card)}")
        if not obs.my_played:
            print("  —")
        if obs.my_sanctuaries:
            print(bold(t("your_sanctuaries")))
            for card in obs.my_sanctuaries:
                print(f"     {fmt_card(card)}")
        preview = score_player(obs.my_played, obs.my_sanctuaries).total
        print(f"{t('preview')} {bold(str(preview))}")

    def choose_region_to_play(self, obs: Observation) -> Region:
        heading(t("round", round=obs.round, rounds=ROUNDS))
        self.show_table(obs)
        last = obs.my_played[-1].id if obs.my_played else None
        print()
        print(bold(t("your_hand")))
        for n, card in enumerate(obs.hand, start=1):
            hint = "  " + t("hint_sanctuary") if last is not None and card.id > last else ""
            print(f"  {n}) {fmt_card(card)}{paint(hint, '35')}")
        return obs.hand[ask_index(t("ask_play"), len(obs.hand))]

    def choose_sanctuary(self, obs: Observation, options: list[Sanctuary]) -> Sanctuary:
        print()
        print(bold(t("you_draw_sanctuaries")))
        for n, card in enumerate(options, start=1):
            print(f"  {n}) {fmt_card(card)}")
        return options[ask_index(t("ask_sanctuary"), len(options))]

    def choose_from_market(self, obs: Observation, market: list[Region]) -> Region:
        print()
        print(bold(t("you_take_market")))
        print(f"{t('your_hand')} {fmt_row(obs.hand)}")
        for n, card in enumerate(market, start=1):
            print(f"  {n}) {fmt_card(card)}")
        return market[ask_index(t("ask_market"), len(market))]


# --------------------------------------------------------------------------
# 3. Listener and main
# --------------------------------------------------------------------------


def make_listener(names: list[str], watch: bool):
    """Return a function that prints the public events of the game."""
    you = t("you")

    def about(i: int, you_key: str, they_key: str, **values) -> str:
        """Pick the 'you' or 'they' form of a sentence for player i."""
        if names[i] == you:
            return t(you_key, **values)
        return t(they_key, who=names[i], **values)

    def listener(event: str, state: GameState, **info) -> None:
        if event == "round_start" and watch:
            heading(t("round", round=state.round, rounds=ROUNDS))

        elif event == "played":
            print()
            print(bold(t("revealed")))
            for i, card in enumerate(info["choices"]):
                extra = ""
                if needs_sanctuary(state.players[i]):
                    extra = "  → " + (t("you_draw") if names[i] == you else t("they_draw"))
                print(f"  {names[i]:<8} {fmt_card(card)}{paint(extra, '35')}")
            if state.market:  # revealed now that everyone has played
                print(f"  {t('market'):<9}{fmt_row(state.market)}")

        elif event == "sanctuary":
            print("  " + about(info["player"], "you_keep", "they_keep", card=fmt_tag(info["card"])))

        elif event == "market":
            print("  " + about(info["player"], "you_take", "they_take", card=fmt_tag(info["card"])))

        elif event == "game_over":
            show_final(state, names, info["scores"])

    return listener


def show_final(state: GameState, names: list[str], scores: list[int]) -> None:
    """Per-card breakdown for every player, then the ranking."""
    heading(t("scoring"))
    for i, player in enumerate(state.players):
        result = score_player(player.played, player.sanctuaries)
        print()
        print(bold(f"{names[i]}: {t('points', points=result.total)}"))
        for card, pts in zip(player.played, result.region_points):
            print(f"  {pts:>3}  {fmt_card(card)}")
        for card, pts in zip(player.sanctuaries, result.sanctuary_points):
            print(f"  {pts:>3}  {fmt_card(card)}")

    heading(t("result"))
    ranking = sorted(range(len(names)), key=lambda i: scores[i], reverse=True)
    for place, i in enumerate(ranking, start=1):
        print(f"  {place}. {names[i]:<8} {t('points', points=f'{scores[i]:>3}')}")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    # The language decides the help texts, so it is read in a first, quick pass.
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--lang", choices=sorted(TEXTS), default="en")
    set_language(pre.parse_known_args(argv)[0].lang)

    parser = argparse.ArgumentParser(prog="faraway", description=t("cli_description"))
    parser.add_argument("--bots", type=int, default=2, help=t("cli_bots"))
    parser.add_argument("--seed", type=int, default=None, help=t("cli_seed"))
    parser.add_argument("--watch", action="store_true", help=t("cli_watch"))
    parser.add_argument("--lang", choices=sorted(TEXTS), default="en", help=t("cli_lang"))
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)

    if os.name == "nt":
        os.system("")  # enables ANSI colors in older Windows consoles

    n_players = args.bots if args.watch else args.bots + 1
    state = new_game(n_players, seed=args.seed)

    # Seat 0 is you (unless watching); the others are bots numbered from 1.
    human_seats = 0 if args.watch else 1
    names = [t("bot", n=i + 1 - human_seats) for i in range(n_players)]
    if not args.watch:
        names[0] = t("you")

    players = []
    for i, name in enumerate(names):
        if i == 0 and not args.watch:
            players.append(HumanPlayer(name, names))
        else:
            seed = None if args.seed is None else args.seed + i
            players.append(RandomBot(name, seed=seed))

    play_game(state, players, make_listener(names, args.watch))


if __name__ == "__main__":
    main()
