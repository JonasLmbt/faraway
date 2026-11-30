"""Tests for bots/heuristic_bot.py – work through the sections in order:

    python -m pytest tests/test_heuristic_bot.py -k average -v
    python -m pytest tests/test_heuristic_bot.py -k expected -v
    ...
"""

import pytest

from faraway.bots.heuristic_bot import (
    HeuristicBot,
    average_per_region,
    estimate_card,
    estimate_final,
    expected_count,
    requirement_chance,
)
from faraway.bots.random_bot import RandomBot
from faraway.cards import Icons
from faraway.game import Observation, new_game
from faraway.runner import play_game
from faraway.scoring import score_player


def observation(hand=(), played=(), sanctuaries=(), market=(), round=None):
    """A hand-made Observation for player 0 in a 2-player game."""
    return Observation(
        player_index=0,
        round=round if round is not None else len(played) + 1,
        hand=tuple(hand),
        played=(tuple(played), ()),
        sanctuaries=(tuple(sanctuaries), ()),
        market=tuple(market),
        region_deck_size=40,
        sanctuary_deck_size=40,
    )


# ---------------------------------------------------------------- 1. average_per_region


def test_average_colors():
    avg = average_per_region()
    for color in ("red", "green", "blue", "yellow"):
        assert avg[color] == pytest.approx(0.25)  # 17 of 68 each


def test_average_icons():
    avg = average_per_region()
    assert avg["stone"] == pytest.approx(18 / 68)
    assert avg["night"] == pytest.approx(20 / 68)
    assert set(avg) == {"stone", "chimera", "thistle", "clue", "night", "red", "green", "blue", "yellow"}


# ---------------------------------------------------------------- 2. expected_count


def test_expected_count_without_future_is_the_real_count(region):
    visible = [region(1, night=1), region(2, night=1), region(3)]
    assert expected_count("night", visible, rounds_left=0) == 2


def test_expected_count_adds_the_future(region):
    visible = [region(1, night=1)]
    assert expected_count("night", visible, rounds_left=3) == pytest.approx(1 + 3 * 20 / 68)


# ---------------------------------------------------------------- 3. requirement_chance


def test_requirement_already_fulfilled(region):
    assert requirement_chance(Icons(stone=1), [region(1, stone=2)], rounds_left=5) == 1.0


def test_empty_requirement():
    assert requirement_chance(Icons(), [], rounds_left=0) == 1.0


def test_requirement_still_possible(region):
    # 1 stone missing, 8 × 0.265 ≈ 2.1 stones expected -> possible
    assert requirement_chance(Icons(stone=1), [region(1)], rounds_left=8) == 0.5


def test_requirement_hopeless(region):
    # 5 stones missing, only 1 round left
    assert requirement_chance(Icons(stone=5), [region(1)], rounds_left=1) == 0.0


def test_requirement_every_wonder_must_be_possible(region):
    # stone is fine, but 3 thistles in 2 rounds are hopeless
    assert requirement_chance(Icons(stone=1, thistle=3), [region(1, stone=1)], rounds_left=2) == 0.0


# ---------------------------------------------------------------- 4. estimate_card


def test_estimate_flat_card(region):
    card = region(1, scoring="flat:7")
    assert estimate_card(card, [card], rounds_left=4) == 7


def test_estimate_halves_uncertain_requirement(region):
    card = region(1, req="stone=1", scoring="flat:10")
    assert estimate_card(card, [card], rounds_left=8) == pytest.approx(5)


def test_estimate_counts_future_icons(region):
    card = region(1, night=1, scoring="per:night:2")
    assert estimate_card(card, [card], rounds_left=2) == pytest.approx(2 * (1 + 2 * 20 / 68))


def test_estimate_color_sets(region):
    card = region(1, color="red", scoring="set:4colors:10")
    visible = [card, region(2, color="green"), region(3, color="blue"), region(4, color="yellow")]
    assert estimate_card(card, visible, rounds_left=0) == 10
    assert estimate_card(card, visible, rounds_left=2) == pytest.approx(10 * (1 + 2 * 0.25))


def test_estimate_sanctuary_has_no_requirement(sanctuary):
    s = sanctuary(1, scoring="flat:5")
    assert estimate_card(s, [s], rounds_left=3) == 5


# ---------------------------------------------------------------- 5. estimate_final


def test_estimate_final_without_future_equals_real_score():
    """Play random games and compare the estimate with the real scoring."""
    for seed in range(20):
        state = new_game(3, seed=seed)
        play_game(state, [RandomBot(seed=seed + i) for i in range(3)])
        for p in state.players:
            real = score_player(p.played, p.sanctuaries).total
            assert estimate_final(p.played, p.sanctuaries, rounds_left=0) == pytest.approx(real)


def test_estimate_final_values_future_potential(region):
    picky = region(1, req="stone=1", scoring="flat:10")  # sees no stone yet
    assert estimate_final([picky], [], rounds_left=0) == 0
    assert estimate_final([picky], [], rounds_left=6) == pytest.approx(5)


# ---------------------------------------------------------------- 6. the bot


def test_evaluate_play_parts(region):
    last = region(20, scoring="flat:1")
    card = region(34, scoring="flat:4")
    parts = HeuristicBot().evaluate_play(observation(hand=[card], played=[last]), card)
    assert set(parts) == {"final_estimate", "sanctuary", "market"}
    assert parts["final_estimate"] == pytest.approx(5)
    assert parts["sanctuary"] == 3.0  # 34 > 20
    assert parts["market"] == pytest.approx(-2.0 * 34 / 68)


def test_no_sanctuary_bonus_in_round_one_or_for_lower_cards(region):
    bot = HeuristicBot()
    card = region(10)
    assert bot.evaluate_play(observation(hand=[card]), card)["sanctuary"] == 0
    assert bot.evaluate_play(observation(hand=[card], played=[region(50)]), card)["sanctuary"] == 0


def test_no_market_part_in_the_last_round(region):
    card = region(60)
    obs = observation(hand=[card], played=[region(i) for i in range(1, 8)], round=8)
    assert HeuristicBot().evaluate_play(obs, card)["market"] == 0


def test_heuristic_plays_requirement_card_early(region):
    """Greedy would play the flat 3 – the heuristic sees that the 10 is likely to come true."""
    picky = region(1, req="stone=1", scoring="flat:10")
    flat = region(2, scoring="flat:3")
    bot = HeuristicBot(weights={"sanctuary": 0, "market": 0})
    assert bot.choose_region_to_play(observation(hand=[flat, picky])) is picky


def test_heuristic_choices_come_from_the_options(region, sanctuary):
    bot = HeuristicBot()
    hand = [region(5, scoring="flat:2"), region(9, night=1)]
    assert bot.choose_region_to_play(observation(hand=hand)) in hand
    options = [sanctuary(1, scoring="flat:2"), sanctuary(2, scoring="flat:4")]
    assert bot.choose_sanctuary(observation(), options) is options[1]
    market = [region(30, scoring="flat:1"), region(31, scoring="flat:6")]
    assert bot.choose_from_market(observation(market=market), market) is market[1]


def test_heuristic_beats_greedy():
    from faraway.arena import run_match

    stats = run_match(["greedy", "heuristic"], deals=200, seed=1)
    assert stats["heuristic"].win_rate > 0.55
