"""Tests for bots/mean_bot.py:

    python -m pytest tests/test_mean_bot.py -x -v
"""

from faraway.bots.mean_bot import MeanBot, gain, later_pickers
from faraway.game import Observation


def observation(me=0, hand=(), played=((), ()), sanctuaries=None, market=(), round=None):
    """A hand-made Observation. `played` has one row per player."""
    players = len(played)
    return Observation(
        player_index=me,
        round=round if round is not None else len(played[me]) + 1,
        hand=tuple(hand),
        played=tuple(tuple(row) for row in played),
        sanctuaries=tuple(tuple(s) for s in (sanctuaries or [()] * players)),
        market=tuple(market),
        region_deck_size=40,
        sanctuary_deck_size=40,
    )


# ---------------------------------------------------------------- gain


def test_gain_of_a_simple_card(region):
    assert gain([region(1, scoring="flat:2")], [], region(2, scoring="flat:5")) == 5


def test_gain_includes_what_the_card_does_for_earlier_cards(region):
    picky = region(1, req="stone=1", scoring="flat:10")
    assert gain([picky], [], region(2, stone=1)) == 10


# ---------------------------------------------------------------- later_pickers


def test_later_pickers(region):
    obs = observation(me=1, played=([region(10)], [region(30)], [region(50)]))
    assert later_pickers(obs) == [2]


def test_nobody_after_the_highest_card(region):
    obs = observation(me=0, played=([region(60)], [region(5)]))
    assert later_pickers(obs) == []


# ---------------------------------------------------------------- play


def test_prefers_low_numbers_when_gain_is_equal(region):
    low, high = region(3, scoring="flat:4"), region(60, scoring="flat:4")
    assert MeanBot().choose_region_to_play(observation(hand=[high, low])) is low


def test_low_penalty_can_outweigh_a_small_gain(region):
    low, high = region(2, scoring="flat:4"), region(68, scoring="flat:5")
    bot = MeanBot(weights={"low": 3.0})  # 5 − 3×68/68 = 2  <  4 − 3×2/68 ≈ 3.9
    assert bot.choose_region_to_play(observation(hand=[high, low])) is low


def test_no_low_penalty_in_the_last_round(region):
    low, high = region(2, scoring="flat:4"), region(68, scoring="flat:5")
    played = [region(10 + i) for i in range(7)]
    obs = observation(hand=[high, low], played=(played, ()), round=8)
    assert MeanBot().choose_region_to_play(obs) is high


# ---------------------------------------------------------------- sanctuary (your code)


def test_keeps_the_best_sanctuary(sanctuary):
    a, b = sanctuary(1, scoring="flat:2"), sanctuary(2, scoring="flat:6")
    assert MeanBot().choose_sanctuary(observation(), [a, b]) is b


# ---------------------------------------------------------------- market


def test_takes_what_a_later_opponent_wants(region):
    # Opponent (player 1) picks after me and waits for a stone for 10 points.
    picky = region(40, req="stone=1", scoring="flat:10")
    stone = region(11, stone=1)  # worth 0 to me, 10 to the opponent
    small = region(12, scoring="flat:2")  # worth 2 to me
    obs = observation(me=0, played=([region(5)], [picky]), market=[small, stone])
    assert MeanBot(weights={"deny": 0.7}).choose_from_market(obs, [small, stone]) is stone


def test_no_snatching_from_players_who_already_picked(region):
    picky = region(3, req="stone=1", scoring="flat:10")  # opponent's card 3 < my 50: picked before me
    stone = region(11, stone=1)
    small = region(12, scoring="flat:2")
    obs = observation(me=0, played=([region(50)], [picky]), market=[small, stone])
    assert MeanBot().choose_from_market(obs, [small, stone]) is small


def test_without_deny_it_plays_for_itself(region):
    picky = region(40, req="stone=1", scoring="flat:10")
    stone, small = region(11, stone=1), region(12, scoring="flat:2")
    obs = observation(me=0, played=([region(5)], [picky]), market=[small, stone])
    assert MeanBot(weights={"deny": 0}).choose_from_market(obs, [small, stone]) is small


# ---------------------------------------------------------------- strength


def test_mean_beats_random():
    from faraway.arena import run_match

    stats = run_match(["random", "mean"], deals=100, seed=1)
    assert stats["mean"].win_rate > 0.75
