"""Tests for recording games and playing them back."""

from faraway.replay import record_game, replay


def test_replay_ends_with_the_same_scores():
    for seed in range(5):
        record = record_game(["heuristic", "random", "greedy"], seed)
        frames, _ = replay(record)
        assert frames[-1]["event"] == "game_over"
        assert [p["score"] for p in frames[-1]["players"]] == record.scores


def test_frames_show_what_happened():
    record = record_game(["greedy", "heuristic"], seed=3)
    frames, _ = replay(record)
    assert [f["event"] for f in frames].count("played") == 8
    assert [f["event"] for f in frames].count("market") == 7 * 2
    for frame in frames:
        if frame["event"] == "played":
            assert frame["cards"] == [p["played"][-1] for p in frame["players"]]
        if frame["event"] == "sanctuary":
            assert frame["card"] in frame["options"]
            assert frame["card"] == frame["players"][frame["player"]]["sanctuaries"][-1]
        if frame["event"] == "market":
            assert frame["card"] in frame["players"][frame["player"]]["hand"]


def test_heuristic_journal_is_what_the_bot_really_chose():
    record = record_game(["heuristic", "greedy"], seed=8)
    _, journals = replay(record)
    assert set(journals) == {0}
    assert [entry["chosen"] for entry in journals[0]] == record.choices[0]


def test_montecarlo_journal_is_recorded_while_playing(monkeypatch):
    from faraway.bots.montecarlo import MonteCarloBot
    from faraway.bots.registry import BOTS

    monkeypatch.setitem(BOTS, "montecarlo", lambda seed=None: MonteCarloBot(simulations=1, seed=seed))
    record = record_game(["montecarlo", "random"], seed=1)
    _, journals = replay(record)
    assert [entry["chosen"] for entry in journals[0]] == record.choices[0]
