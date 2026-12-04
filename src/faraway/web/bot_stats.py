"""All-time statistics of the bots: every arena game on the website counts.

For every bot type we keep the number of games, wins and points, plus its best
and its worst game as a full recording – so they can be watched forever.

Wins alone are not a fair comparison: against RandomBots everybody wins a lot.
That is why there are also DUELS: whenever two bot types sit at the same table,
we note who of the two had more points.

    duels["greedy"]["heuristic"] = [3.5, 20]     3.5 of 20 duels won (a tie = 0.5)

Everything is kept in one JSON file, so it survives a restart of the server.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Any

from faraway.replay import GameRecord, replay


class BotStats:
    def __init__(self, file: Path | None = None) -> None:
        """file: where to keep the statistics (None = only in memory)."""
        self.file = file
        self.bots: dict[str, dict[str, Any]] = {}
        self.duels: dict[str, dict[str, list[float]]] = {}
        # Games are added in the arena's thread while the website reads.
        self.lock = threading.Lock()
        if file and file.exists():
            data = json.loads(file.read_text(encoding="utf-8"))
            self.bots, self.duels = data["bots"], data["duels"]

    def save(self) -> None:
        if self.file is None:
            return
        with self.lock:
            text = json.dumps({"bots": self.bots, "duels": self.duels})
        # Write a new file first, then swap: a crash never leaves half a file.
        new = self.file.with_suffix(".new")
        new.write_text(text, encoding="utf-8")
        os.replace(new, self.file)

    # ------------------------------------------------------------ counting

    def add(self, record: GameRecord) -> None:
        """Count one finished game."""
        top = max(record.scores)
        seats = list(enumerate(zip(record.bots, record.scores)))
        with self.lock:
            for seat, (name, score) in seats:
                bot = self.bots.setdefault(name, {"games": 0, "wins": 0.0, "points": 0})
                bot["games"] += 1
                bot["points"] += score
                if score == top:
                    bot["wins"] += 1 / record.scores.count(top)  # a shared win counts partly
                if "best" not in bot or score > bot["best"]["score"]:
                    bot["best"] = {"score": score, "seat": seat, "record": asdict(record)}
                if "worst" not in bot or score < bot["worst"]["score"]:
                    bot["worst"] = {"score": score, "seat": seat, "record": asdict(record)}

                for _, (other, other_score) in seats:
                    if other != name:
                        duel = self.duels.setdefault(name, {}).setdefault(other, [0.0, 0])
                        duel[0] += 1.0 if score > other_score else 0.5 if score == other_score else 0.0
                        duel[1] += 1

    # ------------------------------------------------------------ reading

    def game(self, name: str, which: str) -> GameRecord | None:
        """The "best" or "worst" game of a bot type."""
        with self.lock:
            entry = self.bots.get(name, {}).get(which)
        if entry is None:
            return None
        data = dict(entry["record"])
        data["journals"] = {int(seat): journal for seat, journal in data["journals"].items()}  # JSON keys are text
        return GameRecord(**data)

    def summary(self) -> dict[str, Any]:
        """Everything the info page shows."""
        with self.lock:
            bots = {name: {"games": b["games"], "win": b["wins"] / b["games"], "average": b["points"] / b["games"],
                           "best": b["best"]["score"], "worst": b["worst"]["score"]}
                    for name, b in self.bots.items()}
            duels = {name: {other: won / played for other, (won, played) in row.items()}
                     for name, row in self.duels.items()}
        return {"bots": bots, "duels": duels, "champion": self._champion(bots)}

    def _champion(self, bots: dict[str, Any]) -> dict[str, Any] | None:
        """The highest score ever, with the cards that brought it."""
        if not bots:
            return None
        name = max(bots, key=lambda n: bots[n]["best"])
        record = self.game(name, "best")
        seat = record.scores.index(max(record.scores))
        frames, _ = replay(record, explain=False)
        return {"bot": name, "bots": record.bots, "scores": record.scores, "seat": seat,
                **frames[-1]["players"][seat]}
