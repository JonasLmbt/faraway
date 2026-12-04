"""Rooms: a lobby, seats for humans and bots, and an async game loop.

How the web version works
-------------------------
- A Room has up to 6 Seats. A seat is either a human (identified by a
  secret token stored in their browser) or a bot.
- The game loop (Room._run_game) mirrors runner.play_round, but it is
  async: when a human has to decide, the loop waits on an asyncio.Future
  that is resolved when that human's browser sends its choice. Decisions
  that happen simultaneously (playing cards, keeping sanctuaries) wait for
  all players at once with asyncio.gather.
- After every change the room pushes a personalised "view" to every
  connected browser (see Room.view_for). A view only contains what that
  seat may see – the same idea as game.Observation.

Everything runs in one asyncio event loop (one thread), so no locks are
needed: code between two `await`s can never be interrupted.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
import string
import time
from dataclasses import dataclass, field
from typing import Any

import random

from faraway.bots.heuristic import HeuristicBot
from faraway.bots.montecarlo import MonteCarloBot
from faraway.bots.registry import BOTS, ready_bots
from faraway.cards import Card, ColorSet, Flat, Icons, Per, Region, Sanctuary, all_regions, all_sanctuaries
from faraway.game import (
    ROUNDS,
    GameState,
    draw_all_sanctuaries,
    draw_sanctuaries,
    end_round,
    enough_sanctuaries,
    final_scores,
    is_over,
    keep_sanctuaries,
    keep_sanctuary,
    needs_sanctuary,
    new_game,
    observe,
    play_cards,
    reveal_market,
    take_from_market,
    turn_order,
)
from faraway.scoring import score_player

log = logging.getLogger(__name__)

MAX_SEATS = 6
MIN_SEATS = 2
BOT_MARKET_DELAY = 0.7  # seconds – so humans can follow the bots' market picks
BOT_THINKING_TIME = 1.0  # seconds per decision for bots that simulate (Monte Carlo)
ROOM_IDLE_TIMEOUT = 60 * 60  # remove rooms nobody has looked at for an hour
CODE_ALPHABET = "".join(c for c in string.ascii_uppercase if c not in "IO")


# --------------------------------------------------------------------------
# Card -> JSON
# --------------------------------------------------------------------------


def icons_json(icons: Icons) -> dict[str, int]:
    return {k: v for k, v in vars(icons).items() if v}


def card_json(card: Card) -> dict[str, Any]:
    """Everything the browser needs to draw a card."""
    match card.scoring:
        case Flat(points):
            scoring = {"type": "flat", "points": points}
        case Per(targets, points):
            scoring = {"type": "per", "targets": list(targets), "points": points}
        case ColorSet(points):
            scoring = {"type": "set", "points": points}
        case _:
            scoring = None
    data = {
        "id": card.id,
        "kind": "region" if isinstance(card, Region) else "sanctuary",
        "color": card.color.value if card.color else None,
        "icons": icons_json(card.icons),
        "scoring": scoring,
    }
    if isinstance(card, Region):
        data["requirement"] = icons_json(card.requirement)
    return data


def cards_json(cards) -> list[dict[str, Any]]:
    return [card_json(c) for c in cards]


# --------------------------------------------------------------------------
# Seats and pending decisions
# --------------------------------------------------------------------------


@dataclass
class Pending:
    """A decision the game loop is waiting for."""

    kind: str  # "play" | "sanctuary" | "market"
    options: list[Card]
    future: asyncio.Future


@dataclass
class Seat:
    name: str
    token: str | None = None  # None for bots
    bot: Any = None  # the bot object (None for humans)
    kind: str | None = None  # bot type from bots/registry.py, e.g. "greedy"
    connections: int = 0  # open browser tabs of this human

    @property
    def is_bot(self) -> bool:
        return self.bot is not None


class RoomError(Exception):
    """An invalid request (shown to the user, never crashes the room)."""


@dataclass
class Room:
    code: str
    seats: list[Seat] = field(default_factory=list)
    host_token: str = ""
    phase: str = "lobby"  # "lobby" | "playing" | "over"
    state: GameState | None = None
    pending: dict[int, Pending] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)
    event_counter: int = 0
    thinking: set[int] = field(default_factory=set)  # seats of bots that are simulating right now
    clients: dict[Any, str] = field(default_factory=dict)  # websocket -> token
    last_activity: float = field(default_factory=time.monotonic)
    task: asyncio.Task | None = None
    seed: int | None = None  # seed of the current game (python -m faraway.explain --seed …)

    # ---------------------------------------------------------------- lobby

    def seat_of(self, token: str) -> int | None:
        for i, seat in enumerate(self.seats):
            if seat.token == token:
                return i
        return None

    def add_human(self, name: str) -> str:
        if self.phase != "lobby":
            raise RoomError("game_running")
        if len(self.seats) >= MAX_SEATS:
            raise RoomError("room_full")
        token = secrets.token_urlsafe(16)
        self.seats.append(Seat(name=clean_name(name), token=token))
        return token

    def add_bot(self, kind: str = "random") -> None:
        """Add a bot of type `kind` (a name from bots/registry.py that works)."""
        if self.phase != "lobby":
            raise RoomError("game_running")
        if len(self.seats) >= MAX_SEATS:
            raise RoomError("room_full")
        if kind not in ready_bots():
            raise RoomError("unknown_bot")
        n = sum(s.kind == kind for s in self.seats) + 1
        name = f"{kind.capitalize()} {n}"
        self.seats.append(Seat(name=name, bot=make_room_bot(kind), kind=kind))

    def remove_seat(self, index: int) -> None:
        if self.phase != "lobby":
            raise RoomError("game_running")
        seat = self.seats[index]
        if seat.token == self.host_token:
            raise RoomError("cannot_remove_host")
        del self.seats[index]

    def start(self) -> None:
        if self.phase == "playing":
            raise RoomError("game_running")
        if len(self.seats) < MIN_SEATS:
            raise RoomError("not_enough_players")
        self.phase = "playing"
        self.events = []
        self.pending = {}
        self.seed = secrets.randbelow(1_000_000)
        self.state = new_game(len(self.seats), seed=self.seed)
        for seat in self.seats:
            if seat.is_bot and hasattr(seat.bot, "journal"):
                seat.bot.journal = []  # a fresh journal for every game
        self.task = asyncio.create_task(self._run_game())

    def back_to_lobby(self) -> None:
        if self.phase != "over":
            raise RoomError("game_running")
        self.phase = "lobby"
        self.state = None
        self.events = []

    def takeover(self, index: int) -> None:
        """A bot takes over a human seat (e.g. someone left mid-game)."""
        seat = self.seats[index]
        if seat.is_bot or seat.token == self.host_token:
            raise RoomError("cannot_takeover")
        seat.kind = "greedy" if "greedy" in ready_bots() else "random"
        seat.bot = BOTS[seat.kind](None)
        seat.name = f"{seat.name} (Bot)"
        pending = self.pending.get(index)
        if pending and not pending.future.done():
            pending.future.set_result(self._bot_choice(index, pending.kind, pending.options))
            del self.pending[index]

    # ---------------------------------------------------------------- decisions

    def choose(self, token: str, card_id: int) -> None:
        """A human's browser answered the pending decision."""
        index = self.seat_of(token)
        pending = self.pending.get(index) if index is not None else None
        if pending is None or pending.future.done():
            raise RoomError("nothing_to_choose")
        for card in pending.options:
            if card.id == card_id:
                pending.future.set_result(card)
                # Remove it right away: the broadcast that follows must no
                # longer show this decision (the game loop resumes only later).
                del self.pending[index]
                return
        raise RoomError("invalid_choice")

    def _bot_choice(self, i: int, kind: str, options: list[Card]) -> Card:
        """Ask the bot of seat i. If it crashes or answers nonsense, pick at
        random instead – a buggy bot must never break a game with friends."""
        bot = self.seats[i].bot
        obs = observe(self.state, i)
        try:
            if kind == "play":
                choice = bot.choose_region_to_play(obs)
            elif kind == "sanctuary":
                choice = bot.choose_sanctuary(obs, options)
            else:
                choice = bot.choose_from_market(obs, options)
            if choice in options:
                return choice
            log.warning("Bot %s chose an invalid card in room %s", self.seats[i].kind, self.code)
        except Exception:
            log.exception("Bot %s crashed in room %s", self.seats[i].kind, self.code)
        return random.choice(options)

    async def _decide(self, i: int, kind: str, options: list[Card]) -> Card:
        """Ask seat i to pick one of `options`; humans are awaited via a Future."""
        if len(options) == 1 and kind != "play":
            return options[0]
        if self.seats[i].is_bot:
            if kind == "market":
                await asyncio.sleep(BOT_MARKET_DELAY)
            if not hasattr(self.seats[i].bot, "time_limit"):
                return self._bot_choice(i, kind, options)
            # This bot thinks for seconds: let it work in a thread, so all
            # rooms keep running, and show the others whom they wait for.
            self.thinking.add(i)
            await self.broadcast()
            try:
                return await asyncio.to_thread(self._bot_choice, i, kind, options)
            finally:
                self.thinking.discard(i)

        future = asyncio.get_running_loop().create_future()
        self.pending[i] = Pending(kind, list(options), future)
        await self.broadcast()
        try:
            return await future
        finally:
            self.pending.pop(i, None)

    # ---------------------------------------------------------------- hints

    async def hint(self, token: str, kind: str = "heuristic") -> dict[str, Any]:
        """What would a bot (heuristic or montecarlo) do in this player's place – and why?

        Only for the decision the player is facing right now, and only with
        what the player may see (observe()), so it never reveals secrets.
        The bot thinks in a worker thread, so the room keeps running.
        """
        index = self.seat_of(token)
        pending = self.pending.get(index) if index is not None else None
        if pending is None or pending.future.done():
            raise RoomError("nothing_to_choose")
        obs = observe(self.state, index)
        options = list(pending.options)
        if kind == "montecarlo":
            # shortlist=None: show a result for EVERY option
            advisor = MonteCarloBot(simulations=400, time_limit=BOT_THINKING_TIME, shortlist=None)
        else:
            kind, advisor = "heuristic", HeuristicBot("advisor")
        entry = await asyncio.to_thread(advisor.explain_decision, obs, pending.kind, options)
        return {"type": "hint", "bot": kind, **entry_json(entry)}

    # ---------------------------------------------------------------- game loop

    def _event(self, kind: str, **data) -> None:
        """Record a public event. `n` is a running number, so a browser can
        tell which events it has already shown (the list keeps only the last 60)."""
        self.event_counter += 1
        self.events.append({"n": self.event_counter, "kind": kind, "round": self.state.round, **data})
        self.events = self.events[-60:]

    async def _run_game(self) -> None:
        state = self.state
        try:
            while not is_over(state):
                await self._play_round(state)
            self.phase = "over"
            self._event("game_over")
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Game in room %s crashed", self.code)
            self.phase = "over"
            self._event("error")
        await self.broadcast()

    async def _play_round(self, state: GameState) -> None:
        n = len(self.seats)
        self._event("round")
        await self.broadcast()

        # 1. Play – simultaneous
        hands = [list(p.hand) for p in state.players]
        choices = await asyncio.gather(*(self._decide(i, "play", hands[i]) for i in range(n)))
        play_cards(state, list(choices))
        for i, card in enumerate(choices):
            self._event("played", seat=i, card=card_json(card), sanctuary=needs_sanctuary(state.players[i]))
        await self.broadcast()

        # 2. + 3. Sanctuaries and market
        if enough_sanctuaries(state):
            options = draw_all_sanctuaries(state)
            seats = list(options)
            picks = await asyncio.gather(*(self._decide(i, "sanctuary", options[i]) for i in seats))
            picks = dict(zip(seats, picks))
            keep_sanctuaries(state, options, picks)
            for i, card in picks.items():
                self._event("sanctuary", seat=i, card=card_json(card))
            await self.broadcast()
            for i in turn_order(state):
                await self._market_turn(state, i)
        else:
            for i in turn_order(state):
                if needs_sanctuary(state.players[i]):
                    opts = draw_sanctuaries(state, i)
                    if opts:
                        card = await self._decide(i, "sanctuary", opts)
                        keep_sanctuary(state, i, opts, card)
                        self._event("sanctuary", seat=i, card=card_json(card))
                        await self.broadcast()
                await self._market_turn(state, i)

        end_round(state)

    async def _market_turn(self, state: GameState, i: int) -> None:
        if state.round >= ROUNDS:
            return
        if not state.market_revealed:
            reveal_market(state)  # the first market turn of the round turns it face up
            await self.broadcast()
        card = await self._decide(i, "market", list(state.market))
        take_from_market(state, i, card)
        self._event("market", seat=i, card=card_json(card))
        await self.broadcast()

    # ---------------------------------------------------------------- views

    def view_for(self, token: str) -> dict[str, Any]:
        """Everything one browser may see, as JSON."""
        me = self.seat_of(token)
        state = self.state
        seats = []
        for i, seat in enumerate(self.seats):
            info = {
                "name": seat.name,
                "bot": seat.is_bot,
                "kind": seat.kind,
                "host": seat.token == self.host_token and seat.token is not None,
                "connected": seat.is_bot or seat.connections > 0,
                "waiting": i in self.pending or i in self.thinking,
            }
            if state is not None:
                p = state.players[i]
                result = score_player(p.played, p.sanctuaries)
                info.update(
                    played=cards_json(p.played),
                    sanctuaries=cards_json(p.sanctuaries),
                    hand_size=len(p.hand),
                    score=result.total,
                    region_points=list(result.region_points),
                    sanctuary_points=list(result.sanctuary_points),
                )
                # Why did the bot play like that? Only after the game – during
                # the game the journal would reveal the bot's hand.
                if self.phase == "over" and seat.is_bot and getattr(seat.bot, "journal", None):
                    info["journal"] = journal_json(seat.bot.journal)
            seats.append(info)

        view: dict[str, Any] = {
            "type": "view",
            "code": self.code,
            "phase": self.phase,
            "you": me,
            "is_host": token == self.host_token,
            "seats": seats,
            "max_seats": MAX_SEATS,
            "bot_kinds": ready_bots(),
            "events": self.events,
        }
        if self.phase == "over" and self.seed is not None:
            view["seed"] = self.seed
        if state is not None:
            view.update(
                round=min(state.round, ROUNDS),
                rounds=ROUNDS,
                market=cards_json(state.market) if state.market_revealed else None,
                market_size=len(state.market),
                region_deck=len(state.region_deck),
                sanctuary_deck=len(state.sanctuary_deck),
                hand=cards_json(state.players[me].hand) if me is not None else [],
            )
            pending = self.pending.get(me) if me is not None else None
            if pending is not None:
                view["decision"] = {"kind": pending.kind, "options": cards_json(pending.options)}
        return view

    async def broadcast(self) -> None:
        self.last_activity = time.monotonic()
        for ws, token in list(self.clients.items()):
            try:
                await ws.send_json(self.view_for(token))
            except Exception:
                self.clients.pop(ws, None)


def entry_json(entry: dict) -> dict:
    """One journal entry (see bots/heuristic/bot.py) with full card data for the browser."""
    cards = all_sanctuaries() if entry["kind"] == "sanctuary" else all_regions()

    def effect_json(effect: dict) -> dict:
        source = all_regions() if effect["region"] else all_sanctuaries()
        return {"card": card_json(source[effect["card"]]), "points": effect["points"]}

    options = [{**option, "card": card_json(cards[option["card"]]),
                "effects": [effect_json(e) for e in option.get("effects", [])]}
               for option in entry["options"]]
    return {**entry, "options": options}


def journal_json(journal: list[dict]) -> list[dict]:
    """A whole bot journal for the browser."""
    return [entry_json(entry) for entry in journal]


def make_room_bot(kind: str):
    """A bot for a room seat. Bots that can explain themselves keep a journal."""
    bot = BOTS[kind](None)
    if hasattr(bot, "explain"):
        bot.explain = True
    if hasattr(bot, "time_limit"):
        bot.time_limit = BOT_THINKING_TIME
        bot.simulations = 200  # as many as fit into the time
    return bot


def clean_name(name: str) -> str:
    name = " ".join(str(name).split())[:20]
    return name or "Player"


# --------------------------------------------------------------------------
# Registry of all rooms
# --------------------------------------------------------------------------


class Rooms:
    def __init__(self) -> None:
        self.rooms: dict[str, Room] = {}

    def create(self, host_name: str) -> tuple[Room, str]:
        self.cleanup()
        code = self._new_code()
        room = Room(code=code)
        token = room.add_human(host_name)
        room.host_token = token
        room.add_bot()  # a sensible default: you + 1 bot
        self.rooms[code] = room
        return room, token

    def get(self, code: str) -> Room:
        room = self.rooms.get(code.upper())
        if room is None:
            raise RoomError("room_not_found")
        return room

    def cleanup(self) -> None:
        now = time.monotonic()
        for code, room in list(self.rooms.items()):
            if not room.clients and now - room.last_activity > ROOM_IDLE_TIMEOUT:
                if room.task:
                    room.task.cancel()
                del self.rooms[code]

    def _new_code(self) -> str:
        while True:
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(5))
            if code not in self.rooms:
                return code
