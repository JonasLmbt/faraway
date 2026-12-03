"""Tests for runner.py, the bots and the terminal mode."""

import pytest

from faraway import cli
from faraway.bots.random_bot import RandomBot
from faraway.game import ROUNDS, is_over, new_game, observe
from faraway.runner import play_game


@pytest.mark.parametrize("n", [2, 3, 6])
def test_random_bots_play_a_full_game(n):
    state = new_game(n, seed=n)
    scores = play_game(state, [RandomBot(seed=i) for i in range(n)])
    assert is_over(state)
    assert len(scores) == n
    assert all(len(p.played) == ROUNDS for p in state.players)


def test_same_seeds_same_result():
    def run():
        return play_game(new_game(3, seed=11), [RandomBot(seed=i) for i in range(3)])

    assert run() == run()


def test_listener_sees_every_round():
    events = []
    play_game(new_game(2, seed=1), [RandomBot(seed=1), RandomBot(seed=2)], lambda e, s, **kw: events.append(e))
    assert events.count("round_start") == ROUNDS
    assert events.count("played") == ROUNDS
    assert events[-1] == "game_over"


def test_play_game_rejects_wrong_number_of_players():
    with pytest.raises(ValueError):
        play_game(new_game(3, seed=1), [RandomBot()])


def test_observation_hides_other_hands():
    state = new_game(3, seed=1)
    obs = observe(state, 1)
    assert obs.hand == tuple(state.players[1].hand)
    assert not hasattr(obs, "players")  # no access to other hands or the decks
    assert obs.region_deck_size == len(state.region_deck)


def test_market_hidden_until_the_market_phase():
    from faraway.game import end_round, play_cards, reveal_market

    state = new_game(2, seed=1)
    assert observe(state, 0).market == ()  # round 1, before playing
    play_cards(state, [p.hand[0] for p in state.players])
    assert observe(state, 0).market == ()  # still hidden while sanctuaries are chosen
    reveal_market(state)
    assert observe(state, 0).market == tuple(state.market)  # revealed
    end_round(state)
    assert observe(state, 0).market == ()  # hidden again in round 2


class SpyBot(RandomBot):
    """Records which market it could see when playing a card or keeping a sanctuary."""

    def __init__(self):
        super().__init__(seed=0)
        self.seen = []
        self.seen_sanctuary = []

    def choose_region_to_play(self, obs):
        self.seen.append(obs.market)
        return super().choose_region_to_play(obs)

    def choose_sanctuary(self, obs, options):
        self.seen_sanctuary.append(obs.market)
        return super().choose_sanctuary(obs, options)


def test_bots_never_see_market_when_playing():
    spy = SpyBot()
    play_game(new_game(2, seed=3), [spy, RandomBot(seed=1)])
    assert spy.seen == [()] * ROUNDS
    assert spy.seen_sanctuary and all(m == () for m in spy.seen_sanctuary)


def test_cli_watch_mode_runs(capsys):
    cli.main(["--watch", "--bots", "3", "--seed", "1"])
    out = capsys.readouterr().out
    assert "Result" in out
    assert "Bot 1" in out and "Bot 3" in out and "Bot 0" not in out


@pytest.mark.parametrize(
    "lang, you, result",
    [("en", "You take", "Result"), ("de", "Du nimmst", "Ergebnis")],
)
def test_cli_human_game_with_scripted_input(monkeypatch, capsys, lang, you, result):
    monkeypatch.setattr("builtins.input", lambda prompt="": "1")
    cli.main(["--bots", "2", "--seed", "1", "--lang", lang])
    out = capsys.readouterr().out
    assert you in out and result in out
    assert "Bot 1" in out and "Bot 2" in out
    cli.set_language("en")  # reset for other tests


def test_both_languages_have_the_same_keys():
    assert cli.TEXTS["en"].keys() == cli.TEXTS["de"].keys()


def test_observation_shows_discarded_cards():
    from faraway.game import end_round, play_cards

    state = new_game(2, seed=4)
    play_cards(state, [p.hand[0] for p in state.players])
    leftover = state.market[-1]
    for i in range(2):
        state.players[i].hand.append(state.market.pop(0))
    end_round(state)
    assert observe(state, 0).discarded == (leftover,)


def test_unseen_regions():
    state = new_game(2, seed=4)
    obs = observe(state, 0)
    unseen = obs.unseen_regions()
    assert len(unseen) == 68 - 3  # only my own hand is known (market still hidden)
    assert not set(c.id for c in obs.hand) & set(c.id for c in unseen)
