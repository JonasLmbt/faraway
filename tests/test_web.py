"""Tests for the web server: rooms over HTTP and WebSocket."""

import pytest

pytest.importorskip("starlette")
pytest.importorskip("httpx")

from starlette.testclient import TestClient  # noqa: E402

from faraway.web import rooms as rooms_module  # noqa: E402
from faraway.web.app import app  # noqa: E402


@pytest.fixture(autouse=True)
def no_bot_delay(monkeypatch):
    monkeypatch.setattr(rooms_module, "BOT_MARKET_DELAY", 0)


def receive_until(ws, predicate, limit=500):
    """Read views until one matches `predicate` (the server pushes many)."""
    for _ in range(limit):
        msg = ws.receive_json()
        if msg["type"] == "view" and predicate(msg):
            return msg
    raise AssertionError("expected view never arrived")


def test_index_page():
    client = TestClient(app)
    assert "Faraway" in client.get("/").text
    assert client.get("/r/ABCDE").status_code == 200
    assert client.get("/static/main.js").status_code == 200


def test_join_unknown_room():
    client = TestClient(app)
    assert client.post("/api/rooms/ZZZZZ/join", json={"name": "x"}).status_code == 400


def test_full_game_against_a_bot():
    client = TestClient(app)
    created = client.post("/api/rooms", json={"name": "Alice"}).json()
    code, token = created["code"], created["token"]

    with client.websocket_connect(f"/ws/{code}?token={token}") as ws:
        lobby = receive_until(ws, lambda v: v["phase"] == "lobby")
        assert [s["name"] for s in lobby["seats"]] == ["Alice", "Random 1"]
        assert lobby["is_host"]

        ws.send_json({"action": "start"})
        while True:
            view = receive_until(ws, lambda v: v.get("decision") or v["phase"] == "over")
            if view["phase"] == "over":
                break
            decision = view["decision"]
            if decision["kind"] == "play":
                assert view["market"] is None  # market hidden while choosing a card
            ws.send_json({"action": "choose", "card": decision["options"][0]["id"]})

        me = view["seats"][view["you"]]
        assert len(me["played"]) == 8
        assert me["score"] == sum(me["region_points"]) + sum(me["sanctuary_points"])


def test_second_player_joins_and_only_host_may_start():
    client = TestClient(app)
    created = client.post("/api/rooms", json={"name": "Host"}).json()
    code = created["code"]
    guest = client.post(f"/api/rooms/{code}/join", json={"name": "<b>Guest</b>"}).json()

    with client.websocket_connect(f"/ws/{code}?token={guest['token']}") as ws:
        view = receive_until(ws, lambda v: True)
        assert view["you"] == 2 and not view["is_host"]
        ws.send_json({"action": "start"})
        error = ws.receive_json()
        assert error == {"type": "error", "error": "host_only"}


def test_view_hides_other_hands():
    client = TestClient(app)
    created = client.post("/api/rooms", json={"name": "A"}).json()
    with client.websocket_connect(f"/ws/{created['code']}?token={created['token']}") as ws:
        receive_until(ws, lambda v: True)
        ws.send_json({"action": "start"})
        view = receive_until(ws, lambda v: v.get("decision"))
        bot = view["seats"][1]
        assert "hand" not in bot and bot["hand_size"] == 3


def test_wrong_token_is_rejected():
    client = TestClient(app)
    created = client.post("/api/rooms", json={"name": "A"}).json()
    with client.websocket_connect(f"/ws/{created['code']}?token=nope") as ws:
        assert ws.receive_json()["error"] == "not_in_room"


def test_choice_disappears_from_the_next_view():
    """After choosing, the very next view must not ask again or show you as waiting."""
    client = TestClient(app)
    created = client.post("/api/rooms", json={"name": "A"}).json()
    with client.websocket_connect(f"/ws/{created['code']}?token={created['token']}") as ws:
        receive_until(ws, lambda v: True)
        ws.send_json({"action": "start"})
        view = receive_until(ws, lambda v: v.get("decision"))
        ws.send_json({"action": "choose", "card": view["decision"]["options"][0]["id"]})
        nxt = ws.receive_json()
        assert nxt.get("decision") is None or nxt["decision"]["kind"] != "play"
        assert nxt["seats"][0]["waiting"] is False or nxt.get("decision")


# ---------------------------------------------------------------- bot types


def test_lobby_offers_working_bot_types():
    client = TestClient(app)
    created = client.post("/api/rooms", json={"name": "A"}).json()
    with client.websocket_connect(f"/ws/{created['code']}?token={created['token']}") as ws:
        view = receive_until(ws, lambda v: True)
        assert "random" in view["bot_kinds"]
        ws.send_json({"action": "add_bot", "kind": "random"})
        view = receive_until(ws, lambda v: len(v["seats"]) == 3)
        assert view["seats"][2]["kind"] == "random" and view["seats"][2]["name"] == "Random 2"


def test_unknown_bot_type_is_rejected():
    client = TestClient(app)
    created = client.post("/api/rooms", json={"name": "A"}).json()
    with client.websocket_connect(f"/ws/{created['code']}?token={created['token']}") as ws:
        receive_until(ws, lambda v: True)
        ws.send_json({"action": "add_bot", "kind": "skynet"})
        assert ws.receive_json() == {"type": "error", "error": "unknown_bot"}


class CrashingBot:
    name = "crash"

    def choose_region_to_play(self, obs):
        raise RuntimeError("boom")

    choose_sanctuary = choose_from_market = choose_region_to_play


def test_a_crashing_bot_does_not_break_the_game():
    from faraway.web.app import rooms

    client = TestClient(app)
    created = client.post("/api/rooms", json={"name": "A"}).json()
    rooms.get(created["code"]).seats[1].bot = CrashingBot()
    with client.websocket_connect(f"/ws/{created['code']}?token={created['token']}") as ws:
        receive_until(ws, lambda v: True)
        ws.send_json({"action": "start"})
        while True:
            view = receive_until(ws, lambda v: v.get("decision") or v["phase"] == "over")
            if view["phase"] == "over":
                break
            ws.send_json({"action": "choose", "card": view["decision"]["options"][0]["id"]})
        assert len(view["seats"][1]["played"]) == 8  # the crashing bot still played (randomly)


def test_bots_explain_their_moves_after_the_game():
    client = TestClient(app)
    created = client.post("/api/rooms", json={"name": "Alice"}).json()
    code, token = created["code"], created["token"]

    with client.websocket_connect(f"/ws/{code}?token={token}") as ws:
        receive_until(ws, lambda v: v["phase"] == "lobby")
        ws.send_json({"action": "remove_seat", "seat": 1})
        ws.send_json({"action": "add_bot", "kind": "heuristic"})
        receive_until(ws, lambda v: len(v["seats"]) == 2 and v["seats"][1]["kind"] == "heuristic")
        ws.send_json({"action": "start"})
        while True:
            view = receive_until(ws, lambda v: v.get("decision") or v["phase"] == "over")
            if view["phase"] == "over":
                break
            assert "journal" not in view["seats"][1]  # secret during the game
            ws.send_json({"action": "choose", "card": view["decision"]["options"][0]["id"]})

        bot = view["seats"][1]
        assert isinstance(view["seed"], int)
        assert [e["round"] for e in bot["journal"] if e["kind"] == "play"] == list(range(1, 9))
        assert "id" in bot["journal"][0]["options"][0]["card"]  # full card data for drawing


def test_hint_shows_what_a_bot_would_do():
    client = TestClient(app)
    created = client.post("/api/rooms", json={"name": "Alice"}).json()
    code, token = created["code"], created["token"]

    with client.websocket_connect(f"/ws/{code}?token={token}") as ws:
        receive_until(ws, lambda v: v["phase"] == "lobby")
        ws.send_json({"action": "hint"})  # nothing to decide in the lobby
        while (msg := ws.receive_json())["type"] != "error":
            pass
        assert msg["error"] == "nothing_to_choose"

        ws.send_json({"action": "start"})
        view = receive_until(ws, lambda v: v.get("decision"))
        for bot in ("heuristic", "montecarlo"):
            ws.send_json({"action": "hint", "bot": bot})
            while (msg := ws.receive_json())["type"] != "hint":
                pass
            assert msg["bot"] == bot
            assert msg["kind"] == view["decision"]["kind"]
            offered = {c["id"] for c in view["decision"]["options"]}
            assert {o["card"]["id"] for o in msg["options"]} == offered
            assert msg["chosen"] in offered
