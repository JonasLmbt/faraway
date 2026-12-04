"""The arena on the website: bots play against each other, everybody can watch.

How it works
------------
- Somebody picks 2–6 bots and starts a RUN. Like in faraway.arena, every deal
  is played once per seat rotation, so all bots get the same cards.
- The games are played in separate processes (ProcessPoolExecutor). They use
  only half of the CPU cores with low priority, so people playing in the rooms
  don't notice.
- Every game is recorded (see faraway/replay.py), so it can be watched later.
- The browser asks every second for the games it doesn't know yet.

The website is public, so there are limits: one run at a time, MAX_DEALS deals
and TIME_LIMIT seconds. Runs live in memory: a server restart deletes them. Only
the all-time statistics are kept (see bot_stats.py).
"""

from __future__ import annotations

import logging
import os
import random
import secrets
import threading
import time
from concurrent.futures import FIRST_COMPLETED, Executor, ProcessPoolExecutor, wait
from dataclasses import dataclass, field
from typing import Any

from faraway.arena import make_labels
from faraway.bots.registry import ready_bots
from faraway.game import MAX_PLAYERS, MIN_PLAYERS
from faraway.replay import GameRecord, record_game
from faraway.web.bot_stats import BotStats

log = logging.getLogger(__name__)

MAX_DEALS = 200
TIME_LIMIT = 10 * 60  # seconds; afterwards the run ends with the games it has
KEEP_RUNS = 20  # older runs are forgotten


class ArenaError(Exception):
    """An invalid request; the text is an error code for the browser."""


def _low_priority() -> None:
    """Runs once in every worker process: let the website go first."""
    if hasattr(os, "nice"):  # Linux/macOS only
        os.nice(10)


def make_pool() -> Executor:
    return ProcessPoolExecutor(max(1, (os.cpu_count() or 2) // 2), initializer=_low_priority)


def play_task(names: list[str], seed: int, shift: int) -> tuple[int, GameRecord]:
    """One game with everybody moved on by `shift` seats (runs in a worker process)."""
    return shift, record_game(names[shift:] + names[:shift], seed)


@dataclass
class Run:
    """One run of the arena.

    names:  bot types, e.g. ["greedy", "greedy", "heuristic"]
    games:  finished games as (shift, record). With shift 1 the seats are
            taken by the bots 1, 2, 0 – see seats().
    token:  secret of the person who started it (only they may stop it)
    stats:  every finished game is also counted here
    """

    id: int
    names: list[str]
    deals: int
    seed: int
    token: str
    stats: BotStats
    state: str = "running"  # "running" | "done" | "stopped" | "time" (limit reached) | "error"
    games: list[tuple[int, GameRecord]] = field(default_factory=list)
    stop_requested: bool = False

    @property
    def total(self) -> int:
        return self.deals * len(self.names)

    def seats(self, shift: int) -> list[int]:
        """Which bot (index into names) sits in seat 0, 1, 2, …?"""
        n = len(self.names)
        return [(seat + shift) % n for seat in range(n)]

    def play(self) -> None:
        """Play all games (in a background thread)."""
        start = time.monotonic()
        try:
            with make_pool() as pool:
                waiting = {pool.submit(play_task, self.names, self.seed + deal, shift)
                           for deal in range(self.deals) for shift in range(len(self.names))}
                while waiting:
                    finished, waiting = wait(waiting, timeout=0.5, return_when=FIRST_COMPLETED)
                    for future in finished:
                        shift, record = future.result()
                        self.games.append((shift, record))
                        self.stats.add(record)
                    if self.stop_requested or time.monotonic() - start > TIME_LIMIT:
                        self.state = "stopping"
                        pool.shutdown(wait=False, cancel_futures=True)  # games in progress are lost
                        break
            self.stats.save()
            if self.state == "running":
                self.state = "done"
            else:
                self.state = "stopped" if self.stop_requested else "time"
        except Exception:
            log.exception("Arena run %s crashed", self.id)
            self.state = "error"

    def info(self) -> dict[str, Any]:
        return {"id": self.id, "bots": self.names, "labels": make_labels(self.names),
                "state": self.state, "done": len(self.games), "total": self.total}

    def games_json(self, first: int = 0) -> list[dict[str, Any]]:
        """The finished games from number `first` on (without the moves)."""
        return [{"seats": self.seats(shift), "scores": record.scores, "seed": record.seed}
                for shift, record in self.games[first:]]


class Arena:
    """All runs of this server."""

    def __init__(self, stats: BotStats | None = None) -> None:
        self.stats = stats or BotStats()
        self.runs: dict[int, Run] = {}
        self.counter = 0

    def start(self, names: Any, deals: Any) -> Run:
        if not isinstance(names, list) or not MIN_PLAYERS <= len(names) <= MAX_PLAYERS:
            raise ArenaError("arena_bots")
        if any(name not in ready_bots() for name in names):
            raise ArenaError("unknown_bot")
        if not isinstance(deals, int) or not 1 <= deals <= MAX_DEALS:
            raise ArenaError("arena_deals")
        if any(run.state in ("running", "stopping") for run in self.runs.values()):
            raise ArenaError("arena_busy")

        self.counter += 1
        run = Run(self.counter, names, deals, random.randrange(1_000_000), secrets.token_urlsafe(16),
                  self.stats)
        self.runs[run.id] = run
        for old in sorted(self.runs)[:-KEEP_RUNS]:
            del self.runs[old]
        threading.Thread(target=run.play, daemon=True).start()
        return run

    def get(self, run_id: int) -> Run:
        if run_id not in self.runs:
            raise ArenaError("arena_gone")
        return self.runs[run_id]

    def stop(self, run_id: int, token: Any) -> None:
        run = self.get(run_id)
        if token != run.token:
            raise ArenaError("host_only")
        run.stop_requested = True
