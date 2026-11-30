"""Tests for arena.py."""

import pytest

from faraway import arena
from faraway.bots.random_bot import RandomBot


@pytest.fixture
def two_random_bots(monkeypatch):
    monkeypatch.setitem(arena.BOTS, "r1", lambda seed: RandomBot("r1", seed=seed))
    monkeypatch.setitem(arena.BOTS, "r2", lambda seed: RandomBot("r2", seed=seed + 1000))


def test_every_bot_plays_every_seat_of_every_deal(two_random_bots):
    stats = arena.run_match(["r1", "r2"], deals=5)
    assert stats["r1"].games == stats["r2"].games == 10  # 5 deals × 2 rotations
    assert stats["r1"].wins + stats["r2"].wins == pytest.approx(10)  # one win per game


def test_same_seed_same_result(two_random_bots):
    a = arena.run_match(["r1", "r2"], deals=5, seed=3)
    b = arena.run_match(["r1", "r2"], deals=5, seed=3)
    assert a["r1"].scores == b["r1"].scores


def test_report_lists_all_bots(two_random_bots):
    text = arena.report(arena.run_match(["r1", "r2"], deals=2))
    assert "r1" in text and "r2" in text


def test_unknown_bot():
    with pytest.raises(ValueError):
        arena.run_match(["random", "nobody"], deals=1)


def test_duplicate_bots_get_their_own_rows(two_random_bots):
    stats = arena.run_match(["r1", "r1", "r2"], deals=3, seed=1)
    assert set(stats) == {"r1#1", "r1#2", "r2"}
    assert all(s.games == 9 for s in stats.values())  # 3 deals × 3 rotations
    assert sum(s.wins for s in stats.values()) == pytest.approx(9)


def test_make_labels():
    assert arena.make_labels(["greedy", "random", "greedy"]) == ["greedy#1", "random", "greedy#2"]


def test_no_seed_means_new_games(two_random_bots, monkeypatch):
    seeds = iter([100, 200])
    monkeypatch.setattr(arena, "random_seed", lambda: next(seeds))
    a = arena.run_match(["r1", "r2"], deals=3)
    b = arena.run_match(["r1", "r2"], deals=3)
    assert a["r1"].scores != b["r1"].scores
