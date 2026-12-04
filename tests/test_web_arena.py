"""Tests for the arena on the website."""

import time
from concurrent.futures import ThreadPoolExecutor

import pytest

pytest.importorskip("starlette")
pytest.importorskip("httpx")

from starlette.testclient import TestClient  # noqa: E402

from faraway.web import app as app_module  # noqa: E402
from faraway.web import arena_runs  # noqa: E402
from faraway.web.bot_stats import BotStats  # noqa: E402


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(arena_runs, "make_pool", lambda: ThreadPoolExecutor(1))  # no extra processes in tests
    monkeypatch.setattr(app_module, "arena", arena_runs.Arena())
    return TestClient(app_module.app)


def wait_until_finished(client, run_id):
    for _ in range(300):
        run = client.get(f"/api/arena/{run_id}").json()
        if run["state"] not in ("running", "stopping"):
            return run
        time.sleep(0.05)
    raise AssertionError("the run never finished")


def test_run_and_watch_a_game(client):
    run_id = client.post("/api/arena", json={"bots": ["greedy", "random", "heuristic"], "deals": 2}).json()["id"]
    run = wait_until_finished(client, run_id)
    assert run["state"] == "done"
    assert len(run["games"]) == 6  # 2 deals × 3 seat rotations
    assert {tuple(g["seats"]) for g in run["games"]} == {(0, 1, 2), (1, 2, 0), (2, 0, 1)}
    assert len(client.get(f"/api/arena/{run_id}?from=4").json()["games"]) == 2

    for n, summary in enumerate(run["games"]):
        game = client.get(f"/api/arena/{run_id}/{n}").json()
        assert [p["score"] for p in game["frames"][-1]["players"]] == summary["scores"]
        heuristic_seat = summary["seats"].index(2)
        assert list(game["journals"]) == [str(heuristic_seat)]


@pytest.mark.parametrize("body", [
    {}, {"bots": ["greedy"], "deals": 1}, {"bots": ["greedy", "nobody"], "deals": 1},
    {"bots": ["greedy"] * 7, "deals": 1}, {"bots": ["greedy", "random"], "deals": 10**6},
    {"bots": ["greedy", ["x"]], "deals": 1}, {"bots": ["greedy", "random"], "deals": "5"},
])
def test_invalid_runs_are_rejected(client, body):
    assert client.post("/api/arena", json=body).status_code == 400


def test_only_one_run_at_a_time_and_only_its_owner_can_stop_it(client):
    started = client.post("/api/arena", json={"bots": ["heuristic", "heuristic"], "deals": 200}).json()
    assert client.post("/api/arena", json={"bots": ["greedy", "random"], "deals": 1}).json()["error"] == "arena_busy"
    assert client.post(f"/api/arena/{started['id']}/stop", json={"token": "wrong"}).status_code == 400
    client.post(f"/api/arena/{started['id']}/stop", json={"token": started["token"]})
    run = wait_until_finished(client, started["id"])
    assert run["state"] == "stopped" and run["done"] < run["total"]


def test_statistics_and_best_game_survive_a_restart(client, monkeypatch, tmp_path):
    stats = BotStats(tmp_path / "bots.json")
    monkeypatch.setattr(app_module, "arena", arena_runs.Arena(stats))
    run_id = client.post("/api/arena", json={"bots": ["greedy", "random", "heuristic"], "deals": 3}).json()["id"]
    games = wait_until_finished(client, run_id)["games"]
    monkeypatch.setattr(app_module, "arena", arena_runs.Arena(BotStats(tmp_path / "bots.json")))  # "restart"

    data = client.get("/api/bots").json()
    greedy = [g["scores"][g["seats"].index(0)] for g in games]
    assert data["bots"]["greedy"]["games"] == 9
    assert data["bots"]["greedy"]["average"] == sum(greedy) / 9
    assert (data["bots"]["greedy"]["best"], data["bots"]["greedy"]["worst"]) == (max(greedy), min(greedy))
    assert sum(b["win"] for b in data["bots"].values()) == pytest.approx(1)
    assert data["duels"]["greedy"]["random"] + data["duels"]["random"]["greedy"] == pytest.approx(1)
    assert data["champion"]["score"] == max(s for g in games for s in g["scores"])

    worst = client.get("/api/bots/greedy/worst").json()
    assert worst["scores"][worst["labels"].index("greedy")] == min(greedy)
    assert client.get("/api/bots/mean/best").status_code == 400  # never played


def test_unknown_run_or_game(client):
    assert client.get("/api/arena/99").status_code == 400
    assert client.get("/api/arena/99/0").status_code == 400


def test_pages_and_cards(client):
    assert "Arena" in client.get("/arena").text
    cards = client.get("/api/cards").json()
    assert len(cards["regions"]) == 68 and len(cards["sanctuaries"]) == 45
