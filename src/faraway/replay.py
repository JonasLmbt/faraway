"""Record games and play them back, step by step.

A game is completely determined by two things: how the cards were shuffled
(the seed) and what everybody chose. So a recording is tiny – it stores no
hands, no rows and no market, only:

    seed      42
    choices   what player 1 chose, in order:  [17, 5, 33, ...]
              what player 2 chose, in order:  [60, 12, ...]

To watch the game again, replay() lets the normal engine play it once more
with ScriptedBots that simply repeat the recorded choices. On the way it
takes a "photo" (frame) of the table after every step.

    record = record_game(["greedy", "heuristic"], seed=42)
    record.scores                # [48, 66]
    frames, journals = replay(record)
    frames[0]                    # round 1, all hands dealt

This works for every bot, also for random ones and slow ones: nobody has to
think a second time.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from faraway.bots.heuristic import HeuristicBot
from faraway.bots.registry import BOTS
from faraway.cards import Card
from faraway.game import GameState, Observation, new_game
from faraway.runner import play_game
from faraway.scoring import score_player


@dataclass
class GameRecord:
    """Everything needed to show a game again.

    bots:     type of the bot in every seat, e.g. ["greedy", "heuristic"]
    seed:     how the cards were shuffled
    choices:  choices[i] = ids of the cards player i chose, in order
    scores:   final score of every player
    journals: {player: journal} of bots that explained their moves while playing
    """

    bots: list[str]
    seed: int
    choices: list[list[int]]
    scores: list[int]
    journals: dict[int, list[dict]] = field(default_factory=dict)


# --------------------------------------------------------------------------
# Recording
# --------------------------------------------------------------------------


class RecordingBot:
    """Passes every question on to the real bot and notes the answer."""

    def __init__(self, bot):
        self.bot = bot
        self.name = bot.name
        self.choices: list[int] = []

    def _note(self, card: Card) -> Card:
        self.choices.append(card.id)
        return card

    def choose_region_to_play(self, obs: Observation) -> Card:
        return self._note(self.bot.choose_region_to_play(obs))

    def choose_sanctuary(self, obs: Observation, options: list) -> Card:
        return self._note(self.bot.choose_sanctuary(obs, options))

    def choose_from_market(self, obs: Observation, market: list) -> Card:
        return self._note(self.bot.choose_from_market(obs, market))


def record_game(names: list[str], seed: int) -> GameRecord:
    """Play one game (names[i] = bot type in seat i) and record it."""
    bots = [RecordingBot(BOTS[name](seed * 31 + i)) for i, name in enumerate(names)]
    for name, recorder in zip(names, bots):
        # Simulating again just for the explanation would take far too long, so
        # these bots write their journal now. It costs them almost nothing.
        if name == "montecarlo":
            recorder.bot.explain = True
    scores = play_game(new_game(len(names), seed=seed), bots)
    journals = {i: r.bot.journal for i, r in enumerate(bots) if names[i] == "montecarlo"}
    return GameRecord(list(names), seed, [r.choices for r in bots], scores, journals)


# --------------------------------------------------------------------------
# Playing it back
# --------------------------------------------------------------------------


class ScriptedBot:
    """Repeats recorded choices.

    explain=True: additionally asks a HeuristicBot at every decision how it
    weighs the options. The heuristic bot always decides the same way in the
    same situation, so this is exactly what it thought in the original game.
    (Unless the bot was changed since then: moves it would no longer make stay
    unexplained.)
    """

    def __init__(self, choices: list[int], explain: bool = False):
        self.name = "replay"
        self.script = iter(choices)
        self.advisor = HeuristicBot(explain=True) if explain else None
        self.journal: list[dict] = []
        self.drawn: list[Card] = []  # the sanctuaries it could choose from last time

    def _next(self, obs: Observation, kind: str, options) -> Card:
        chosen = next(self.script)
        if self.advisor:
            entry = self.advisor.explain_decision(obs, kind, options)
            if entry["chosen"] == chosen:
                self.journal.append(entry)
        return next(card for card in options if card.id == chosen)

    def choose_region_to_play(self, obs: Observation) -> Card:
        return self._next(obs, "play", obs.hand)

    def choose_sanctuary(self, obs: Observation, options: list) -> Card:
        self.drawn = list(options)
        return self._next(obs, "sanctuary", options)

    def choose_from_market(self, obs: Observation, market: list) -> Card:
        return self._next(obs, "market", market)


def ids(cards) -> list[int]:
    return [card.id for card in cards]


def photo(state: GameState) -> dict[str, Any]:
    """The whole table as card numbers – ALL hands and the market are open."""
    players = []
    for p in state.players:
        result = score_player(p.played, p.sanctuaries)
        players.append({
            "hand": ids(p.hand),
            "played": ids(p.played),
            "sanctuaries": ids(p.sanctuaries),
            "score": result.total,
            "region_points": list(result.region_points),
            "sanctuary_points": list(result.sanctuary_points),
        })
    return {"round": state.round, "market": ids(state.market), "players": players}


def replay(record: GameRecord, explain: bool = True) -> tuple[list[dict[str, Any]], dict[int, list[dict]]]:
    """Play a recorded game again.

    Returns:
        frames:   one photo per step, plus what just happened:
                  {"event": "round_start"}
                  {"event": "played", "cards": [17, 60]}          everybody's card
                  {"event": "sanctuary", "player": 1, "card": 12, "options": [12, 40]}
                  {"event": "market", "player": 0, "card": 33}
                  {"event": "game_over"}
        journals: {player: [decision, ...]} for every bot that can explain itself
                  (explain=False: only those written while playing – much faster)
    """
    bots = [ScriptedBot(choices, explain=explain and name == "heuristic")
            for name, choices in zip(record.bots, record.choices)]
    frames: list[dict[str, Any]] = []

    def listener(event: str, state: GameState, **info) -> None:
        if event == "market_revealed":
            return  # nothing to see here: the photos always show the market
        frame = {"event": event, **photo(state)}
        if event == "played":
            frame["cards"] = ids(info["choices"])
        elif event in ("sanctuary", "market"):
            frame.update(player=info["player"], card=info["card"].id)
        if event == "sanctuary":
            bot = bots[info["player"]]
            frame["options"] = ids(bot.drawn) or [info["card"].id]  # only one drawn: nobody was asked
            bot.drawn = []
        frames.append(frame)

    play_game(new_game(len(record.bots), seed=record.seed), bots, listener)

    journals = dict(record.journals)
    journals.update({i: bot.journal for i, bot in enumerate(bots) if bot.advisor})
    return frames, journals
