"""Tests for bots/greedy_bot.py – make them pass one by one:

    python -m pytest tests/test_greedy_bot.py -x -v
"""

from faraway.bots.greedy_bot import GreedyBot
from faraway.game import Observation


def observation(hand=(), played=(), sanctuaries=(), market=()):
    """A hand-made Observation for player 0 in a 2-player game."""
    return Observation(
        player_index=0,
        round=len(played) + 1,
        hand=tuple(hand),
        played=(tuple(played), ()),
        sanctuaries=(tuple(sanctuaries), ()),
        market=tuple(market),
        region_deck_size=40,
        sanctuary_deck_size=40,
    )


# ---------------------------------------------------------------- play


def test_plays_the_card_worth_most(region):
    small, big, nothing = region(10, scoring="flat:3"), region(20, scoring="flat:9"), region(5)
    assert GreedyBot().choose_region_to_play(observation(hand=[small, big, nothing])) is big


def test_unfulfilled_requirement_is_worth_nothing(region):
    picky = region(1, req="stone=1", scoring="flat:10")  # alone it sees no stone -> 0
    modest = region(2, scoring="flat:2")
    assert GreedyBot().choose_region_to_play(observation(hand=[picky, modest])) is modest


def test_counts_what_the_new_card_does_for_earlier_cards(region):
    picky = region(3, req="stone=1", scoring="flat:10")  # already played, waits for a stone
    stone = region(4, stone=1)  # worth 0 itself, but makes `picky` score 10
    flat = region(5, scoring="flat:3")
    bot = GreedyBot()
    assert bot.choose_region_to_play(observation(hand=[flat, stone], played=[picky])) is stone


def test_tie_goes_to_the_lowest_number(region):
    a, b = region(30, scoring="flat:5"), region(12, scoring="flat:5")
    assert GreedyBot().choose_region_to_play(observation(hand=[a, b])) is b


# ---------------------------------------------------------------- sanctuary


def test_keeps_the_best_sanctuary(region, sanctuary):
    played = [region(1, color="red"), region(2, color="red")]
    red_lover = sanctuary(7, scoring="per:red:1")  # 2 points
    blue_lover = sanctuary(3, scoring="per:blue:1")  # 0 points
    bot = GreedyBot()
    assert bot.choose_sanctuary(observation(played=played), [blue_lover, red_lover]) is red_lover


def test_sanctuary_can_fulfil_a_requirement(region, sanctuary):
    picky = region(1, req="stone=1", scoring="flat:10")
    stone = sanctuary(9, stone=1)  # makes picky worth 10
    flat = sanctuary(2, scoring="flat:5")
    assert GreedyBot().choose_sanctuary(observation(played=[picky]), [flat, stone]) is stone


# ---------------------------------------------------------------- market


def test_takes_the_best_market_card(region):
    meh, good = region(40, scoring="flat:2"), region(50, scoring="flat:7")
    assert GreedyBot().choose_from_market(observation(market=[meh, good]), [meh, good]) is good


def test_market_tie_goes_to_the_lowest_number(region):
    a, b = region(44, scoring="flat:4"), region(33, scoring="flat:4")
    assert GreedyBot().choose_from_market(observation(market=[a, b]), [a, b]) is b


# ---------------------------------------------------------------- strength


def test_greedy_beats_random():
    from faraway.arena import run_match

    stats = run_match(["random", "greedy"], deals=100, seed=1)
    assert stats["greedy"].win_rate > 0.6
