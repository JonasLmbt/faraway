"""Tests for the Monte Carlo bot."""

import random

import pytest

from faraway.bots.heuristic import HeuristicBot
from faraway.bots.montecarlo import MonteCarloBot, copy_state, imagine_world, play_to_end
from faraway.bots.montecarlo.bot import is_clearly_worse
from faraway.bots.montecarlo.playout import waits_for_sanctuary
from faraway.bots.random_bot import RandomBot
from faraway.cards import all_regions, all_sanctuaries
from faraway.game import PlayerState, is_over, new_game
from faraway.runner import play_game, play_round


class Spy(RandomBot):
    """Plays at random and calls check(kind, obs, options) at every decision."""

    def __init__(self, check, seed=0):
        super().__init__(seed=seed)
        self.check = check

    def choose_region_to_play(self, obs):
        self.check("play", obs, obs.hand)
        return super().choose_region_to_play(obs)

    def choose_sanctuary(self, obs, options):
        self.check("sanctuary", obs, options)
        return super().choose_sanctuary(obs, options)

    def choose_from_market(self, obs, market):
        self.check("market", obs, market)
        return super().choose_from_market(obs, market)


def drawn(kind, options):
    return options if kind == "sanctuary" else ()


@pytest.mark.parametrize("players", [2, 3, 6])
def test_imagined_world_fits_the_real_game_at_every_decision(players):
    """Same hand sizes, market and deck as in reality; every card exists exactly once."""
    state = new_game(players, seed=players)
    rng = random.Random(1)
    checked = []

    def check(kind, obs, options):
        world = imagine_world(obs, rng, drawn(kind, options))
        assert [len(p.hand) for p in world.players] == [len(p.hand) for p in state.players]
        assert len(world.market) == len(state.market)
        assert len(world.region_deck) == len(state.region_deck)
        assert world.players[obs.player_index].hand == list(obs.hand)

        regions = [c.id for p in world.players for c in p.hand + p.played]
        regions += [c.id for c in world.market + world.region_deck + world.discarded]
        assert sorted(regions) == sorted(all_regions())
        sanctuaries = [c.id for p in world.players for c in p.sanctuaries]
        sanctuaries += [c.id for c in world.sanctuary_deck] + [c.id for c in drawn(kind, options)]
        assert sorted(sanctuaries) == sorted(all_sanctuaries())
        checked.append(kind)

    play_game(state, [Spy(check, seed=i) for i in range(players)])
    assert set(checked) == {"play", "sanctuary", "market"}


def test_every_option_can_be_played_to_the_end():
    """From any point of the game (also the middle of a round) to 8 full rows."""
    rng = random.Random(1)
    bots = [RandomBot(seed=i) for i in range(3)]

    def check(kind, obs, options):
        world = imagine_world(obs, rng, drawn(kind, options))
        for card in options:
            trial = copy_state(world)
            scores = play_to_end(trial, obs.player_index, kind, card, options, bots)
            assert len(scores) == 3 and is_over(trial)
            me = trial.players[obs.player_index]
            assert all(len(p.played) == 8 for p in trial.players)
            # everybody got exactly the sanctuaries they earned – none missing, none twice
            for p in trial.players:
                assert len(p.sanctuaries) == sum(b.id > a.id for a, b in zip(p.played, p.played[1:]))
            if kind == "play":
                assert me.played[obs.round - 1] is card
            elif kind == "sanctuary":
                assert card in me.sanctuaries

    play_game(new_game(3, seed=5), [Spy(check, seed=i) for i in range(3)])


def test_copy_is_independent():
    state = new_game(3, seed=1)
    before = copy_state(state)
    play_round(copy_state(state), [RandomBot(seed=i) for i in range(3)])
    assert state == before


def test_waits_for_sanctuary():
    r, s = all_regions(), all_sanctuaries()
    row = [r[10], r[30], r[20], r[50]]  # two steps up
    assert waits_for_sanctuary(PlayerState([], row, [s[1]]))
    assert not waits_for_sanctuary(PlayerState([], row, [s[1], s[2]]))


def test_is_clearly_worse():
    other = [50.0, 50.0, 50.0, 50.0]
    assert is_clearly_worse([55.0, 57.0, 56.0, 56.0], other)
    assert not is_clearly_worse([70.0, 41.0, 65.0, 48.0], other)  # same average lead, but could be luck
    assert not is_clearly_worse(other, other)


def test_same_seed_same_game():
    def play():
        bots = [MonteCarloBot(simulations=1, seed=4), RandomBot(seed=1)]
        return play_game(new_game(2, seed=3), bots)

    assert play() == play()


def test_last_card_is_chosen_correctly():
    """In round 8 nothing is random for a low card: the bot must find the best one."""
    seen = []

    def check(kind, obs, options):
        if kind == "play" and obs.round == 8 and all(c.id < obs.my_played[-1].id for c in options):
            from faraway.scoring import score_player
            value = {c.id: score_player(list(obs.my_played) + [c], list(obs.my_sanctuaries)).total for c in options}
            card = MonteCarloBot(simulations=2, seed=1).choose_region_to_play(obs)
            assert value[card.id] == max(value.values())
            seen.append(card)

    for seed in range(15):
        play_game(new_game(2, seed=seed), [Spy(check, seed=seed), RandomBot(seed=seed)])
    assert seen


def test_journal_lists_the_chosen_card_first():
    bot = MonteCarloBot(simulations=2, seed=1, explain=True)
    play_game(new_game(2, seed=1), [bot, HeuristicBot()])
    assert {entry["kind"] for entry in bot.journal} >= {"play", "market"}
    for entry in bot.journal:
        assert entry["options"][0]["card"] == entry["chosen"]


def test_time_limit_stops_early():
    bot = MonteCarloBot(simulations=10**6, seed=1, time_limit=0.01, explain=True)
    play_game(new_game(2, seed=1), [bot, RandomBot(seed=1)])
    assert all(option["worlds"] < 100 for entry in bot.journal for option in entry["options"])
