"""HTTP + WebSocket server (Starlette).

Run locally:
    python -m faraway.web            # http://127.0.0.1:8095

Routes
------
GET  /                      the single-page app (also /r/<CODE>)
POST /api/rooms             {"name"}  -> {"code", "token"}   create a room
POST /api/rooms/<CODE>/join {"name"}  -> {"code", "token"}   take a free seat
WS   /ws/<CODE>?token=...   live connection to a room

GET  /arena                       watch bots play against each other
GET  /api/cards                   all cards (the arena only sends card numbers)
GET  /api/arena                   bot types and all runs
POST /api/arena                   {"bots": [...], "deals": 20} -> {"id", "token"}   start a run
GET  /api/arena/<RUN>?from=10     state of a run and its games from number 10 on
POST /api/arena/<RUN>/stop        {"token"}
GET  /api/arena/<RUN>/<GAME>      one game, step by step
GET  /bots                        how the bots work and how well they play
GET  /api/bots                    all-time statistics
GET  /api/bots/<BOT>/best         its best game ever, step by step (or: worst)

Messages from the browser over the WebSocket ({"action": ..., ...}):
    add_bot(kind) | remove_seat(seat) | start | choose(card) | takeover(seat) | lobby

The server answers every change with a personalised {"type": "view"} for
each browser, or {"type": "error", "error": <code>} for invalid requests.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import re
from pathlib import Path

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.routing import Mount, Route, WebSocketRoute
from starlette.staticfiles import StaticFiles
from starlette.websockets import WebSocket, WebSocketDisconnect

from faraway.arena import make_labels
from faraway.bots.registry import ready_bots
from faraway.cards import all_regions, all_sanctuaries
from faraway.replay import replay
from faraway.web.arena_runs import Arena, ArenaError
from faraway.web.bot_stats import BotStats
from faraway.web.rooms import RoomError, Rooms, card_json

STATIC = Path(__file__).parent / "static"
rooms = Rooms()
# FARAWAY_DATA: folder for everything that has to survive a restart (set on the server)
DATA = os.environ.get("FARAWAY_DATA")
arena = Arena(BotStats(Path(DATA) / "bots.json" if DATA else None))


def _versioned_html(name: str) -> str:
    """Read an HTML page and add ?v=<content hash> to every /static/ link.

    Cloudflare caches .js/.css files. With the hash in the URL, every deploy
    that changes a file also changes its URL, so browsers get the new one.
    """
    html = (STATIC / name).read_text(encoding="utf-8")

    def add_version(match: re.Match) -> str:
        asset = match.group(1)
        digest = hashlib.sha1((STATIC / asset).read_bytes()).hexdigest()[:10]
        return f'"/static/{asset}?v={digest}"'

    return re.sub(r'"/static/([\w.-]+)"', add_version, html)


NO_CACHE = {"Cache-Control": "no-cache"}


async def index(request: Request) -> HTMLResponse:
    # Built on every request (a few small files) so HTML and assets never get out of sync.
    return HTMLResponse(_versioned_html("index.html"), headers=NO_CACHE)



async def _body(request: Request) -> dict:
    """The JSON object a browser sent ({} if it sent something else)."""
    try:
        body = await request.json()
    except Exception:
        return {}
    return body if isinstance(body, dict) else {}


async def _name_from(request: Request) -> str:
    return str((await _body(request)).get("name", ""))


async def create_room(request: Request) -> JSONResponse:
    room, token = rooms.create(await _name_from(request))
    return JSONResponse({"code": room.code, "token": token})


async def join_room(request: Request) -> JSONResponse:
    try:
        room = rooms.get(request.path_params["code"])
        token = room.add_human(await _name_from(request))
    except RoomError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    await room.broadcast()
    return JSONResponse({"code": room.code, "token": token})


async def room_socket(ws: WebSocket) -> None:
    await ws.accept()
    token = ws.query_params.get("token", "")
    try:
        room = rooms.get(ws.path_params["code"])
    except RoomError as e:
        await ws.send_json({"type": "error", "error": str(e), "fatal": True})
        await ws.close()
        return

    seat = room.seat_of(token)
    if seat is None:
        await ws.send_json({"type": "error", "error": "not_in_room", "fatal": True})
        await ws.close()
        return

    room.clients[ws] = token
    room.seats[seat].connections += 1
    await room.broadcast()
    try:
        while True:
            message = await ws.receive_json()
            if isinstance(message, dict) and message.get("action") == "hint":
                # a hint goes only to the player who asked for it
                try:
                    await ws.send_json(await room.hint(token, message.get("bot")))
                except RoomError as e:
                    await ws.send_json({"type": "error", "error": str(e)})
                continue
            try:
                handle(room, token, message)
            except (RoomError, KeyError, IndexError, TypeError, ValueError) as e:
                await ws.send_json({"type": "error", "error": str(e) or "invalid_request"})
                continue
            await room.broadcast()
    except WebSocketDisconnect:
        pass
    finally:
        room.clients.pop(ws, None)
        if (i := room.seat_of(token)) is not None:
            room.seats[i].connections = max(0, room.seats[i].connections - 1)
        await room.broadcast()


# ---------------------------------------------------------------- arena


async def arena_page(request: Request) -> HTMLResponse:
    return HTMLResponse(_versioned_html("arena.html"), headers=NO_CACHE)


async def cards(request: Request) -> JSONResponse:
    return JSONResponse({"regions": {c.id: card_json(c) for c in all_regions().values()},
                         "sanctuaries": {c.id: card_json(c) for c in all_sanctuaries().values()}})


async def arena_list(request: Request) -> JSONResponse:
    runs = [run.info() for run in reversed(arena.runs.values())]  # newest first
    return JSONResponse({"kinds": ready_bots(), "runs": runs}, headers=NO_CACHE)


async def arena_start(request: Request) -> JSONResponse:
    body = await _body(request)
    run = arena.start(body.get("bots"), body.get("deals"))
    return JSONResponse({"id": run.id, "token": run.token})


async def arena_run(request: Request) -> JSONResponse:
    run = arena.get(request.path_params["run"])
    try:
        first = max(0, int(request.query_params.get("from", 0)))
    except ValueError:
        first = 0
    return JSONResponse({**run.info(), "games": run.games_json(first)}, headers=NO_CACHE)


async def arena_stop(request: Request) -> JSONResponse:
    arena.stop(request.path_params["run"], (await _body(request)).get("token"))
    return JSONResponse({})


async def arena_game(request: Request) -> JSONResponse:
    run, n = arena.get(request.path_params["run"]), request.path_params["game"]
    if n >= len(run.games):
        raise ArenaError("arena_gone")
    shift, record = run.games[n]
    # Replaying takes a moment (the heuristic bots explain themselves): use a thread.
    frames, journals = await asyncio.to_thread(replay, record)
    return JSONResponse({"seats": run.seats(shift), "seed": record.seed, "scores": record.scores,
                         "frames": frames, "journals": journals})


async def bots_page(request: Request) -> RedirectResponse:
    return RedirectResponse("/arena#bots")


async def bots(request: Request) -> JSONResponse:
    summary = await asyncio.to_thread(arena.stats.summary)
    return JSONResponse({"kinds": ready_bots(), **summary}, headers=NO_CACHE)


async def bots_game(request: Request) -> JSONResponse:
    record = arena.stats.game(request.path_params["bot"], request.path_params["which"])
    if record is None:
        raise ArenaError("arena_gone")
    frames, journals = await asyncio.to_thread(replay, record)
    return JSONResponse({"labels": make_labels(record.bots), "seats": list(range(len(record.bots))), "seed": record.seed,
                         "scores": record.scores, "frames": frames, "journals": journals}, headers=NO_CACHE)


async def arena_error(request: Request, error: Exception) -> JSONResponse:
    return JSONResponse({"error": str(error)}, status_code=400)


def handle(room, token: str, message: dict) -> None:
    """Apply one browser message to the room."""
    action = message.get("action")
    if action == "choose":
        room.choose(token, int(message["card"]))
        return

    # Everything else is only allowed for the host.
    if token != room.host_token:
        raise RoomError("host_only")
    if action == "add_bot":
        room.add_bot(str(message.get("kind", "random")))
    elif action == "remove_seat":
        room.remove_seat(int(message["seat"]))
    elif action == "start":
        room.start()
    elif action == "takeover":
        room.takeover(int(message["seat"]))
    elif action == "lobby":
        room.back_to_lobby()
    else:
        raise RoomError("unknown_action")


app = Starlette(
    routes=[
        Route("/", index),
        Route("/r/{code}", index),
        Route("/terminal", index),  # old link from an earlier version
        Route("/api/rooms", create_room, methods=["POST"]),
        Route("/api/rooms/{code}/join", join_room, methods=["POST"]),
        Route("/arena", arena_page),
        Route("/api/cards", cards),
        Route("/api/arena", arena_list),
        Route("/api/arena", arena_start, methods=["POST"]),
        Route("/api/arena/{run:int}", arena_run),
        Route("/api/arena/{run:int}/stop", arena_stop, methods=["POST"]),
        Route("/api/arena/{run:int}/{game:int}", arena_game),
        Route("/bots", bots_page),
        Route("/api/bots", bots),
        Route("/api/bots/{bot}/{which}", bots_game),
        WebSocketRoute("/ws/{code}", room_socket),
        Mount("/static", StaticFiles(directory=STATIC), name="static"),
    ],
    exception_handlers={ArenaError: arena_error},
)
