"""HTTP + WebSocket server (Starlette).

Run locally:
    python -m faraway.web            # http://127.0.0.1:8095

Routes
------
GET  /                      the single-page app (also /r/<CODE>)
POST /api/rooms             {"name"}  -> {"code", "token"}   create a room
POST /api/rooms/<CODE>/join {"name"}  -> {"code", "token"}   take a free seat
WS   /ws/<CODE>?token=...   live connection to a room

Messages from the browser over the WebSocket ({"action": ..., ...}):
    add_bot(kind) | remove_seat(seat) | start | choose(card) | takeover(seat) | lobby

The server answers every change with a personalised {"type": "view"} for
each browser, or {"type": "error", "error": <code>} for invalid requests.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Mount, Route, WebSocketRoute
from starlette.staticfiles import StaticFiles
from starlette.websockets import WebSocket, WebSocketDisconnect

from faraway.web.rooms import RoomError, Rooms

STATIC = Path(__file__).parent / "static"
rooms = Rooms()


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



async def _name_from(request: Request) -> str:
    try:
        body = await request.json()
    except Exception:
        body = {}
    return str(body.get("name", "")) if isinstance(body, dict) else ""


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
                    await ws.send_json(await room.hint(token))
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
        WebSocketRoute("/ws/{code}", room_socket),
        Mount("/static", StaticFiles(directory=STATIC), name="static"),
    ]
)
