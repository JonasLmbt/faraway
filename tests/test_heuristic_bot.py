"""Tests for the heuristic bot (src/faraway/bots/heuristic/) – work through the sections in order:

    python -m pytest tests/test_book_module.py -k average -v
    python -m pytest tests/test_book_module.py -k expected -v
    ...
"""

import math

import pytest

from faraway.bots.heuristic import (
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
    assert avg["night"] == pytest.approx(21 / 68)
    assert set(avg) == {"stone", "chimera", "thistle", "clue", "night", "red", "green", "blue", "yellow"}


# ---------------------------------------------------------------- 2. expected_count


def test_expected_count_without_future_is_the_real_count(region):
    visible = [region(1, night=1), region(2, night=1), region(3)]
    assert expected_count("night", visible, rounds_left=0) == 2


def test_expected_count_adds_the_future(region):
    visible = [region(1, night=1)]
    assert expected_count("night", visible, rounds_left=3) == pytest.approx(1 + 3 * 21 / 68)


# ---------------------------------------------------------------- 3. requirement_chance


def test_requirement_already_fulfilled(region):
    assert requirement_chance(Icons(stone=1), [region(1, stone=2)], rounds_left=5) == 1.0


def test_empty_requirement():
    assert requirement_chance(Icons(), [], rounds_left=0) == 1.0


def test_requirement_still_possible(region):
    # 1 stone missing, 8 × 0.265 ≈ 2.1 stones expected -> likely
    chance = requirement_chance(Icons(stone=1), [region(1)], rounds_left=8)
    assert chance == pytest.approx(1 - math.exp(-8 * 18 / 68))  # Poisson: P(at least 1)
    assert 0.8 < chance < 1


def test_collecting_raises_the_chance_step_by_step(region):
    """Every stone already collected makes a 5-stone requirement more likely."""
    chances = [
        requirement_chance(Icons(stone=5), [region(i, stone=1) for i in range(have)], rounds_left=6)
        for have in range(6)
    ]
    assert chances == sorted(chances)  # never goes down
    assert chances[0] < 0.1  # 5 stones from nothing: unlikely
    assert chances[4] > 0.6  # only 1 missing: likely
    assert chances[5] == 1.0  # done


def test_requirement_hopeless(region):
    # 5 stones missing, only 1 round left
    assert requirement_chance(Icons(stone=5), [region(1)], rounds_left=1) == 0.0


def test_requirement_every_wonder_must_be_possible(region):
    # stone is fine, but 3 thistles in 2 rounds are very unlikely
    assert requirement_chance(Icons(stone=1, thistle=3), [region(1, stone=1)], rounds_left=2) < 0.01
    # and 3 thistles in 1 round are impossible (a region has at most 2 of an icon)
    assert requirement_chance(Icons(thistle=3), [region(1)], rounds_left=1) == 0.0


# ---------------------------------------------------------------- 4. estimate_card


def test_estimate_flat_card(region):
    card = region(1, scoring="flat:7")
    assert estimate_card(card, [card], rounds_left=4) == 7


def test_estimate_weights_points_by_chance(region):
    card = region(1, req="stone=1", scoring="flat:10")
    chance = requirement_chance(card.requirement, [card], rounds_left=8)
    assert estimate_card(card, [card], rounds_left=8) == pytest.approx(10 * chance)


def test_progress_credit(region):
    """With progress_weight 1, each visible stone of a '24 points, 5 stones' card counts 24/5."""
    card = region(1, req="stone=5", scoring="flat:24")
    visible = [card, region(2, stone=1), region(3, stone=1)]
    assert estimate_card(card, visible, rounds_left=3, progress_weight=1.0) == pytest.approx(24 * 2 / 5)
    # at the end only the real result counts
    assert estimate_card(card, visible, rounds_left=0, progress_weight=1.0) == 0


def test_estimate_counts_future_icons(region):
    card = region(1, night=1, scoring="per:night:2")
    assert estimate_card(card, [card], rounds_left=2) == pytest.approx(2 * (1 + 2 * 21 / 68))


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
    assert estimate_final([picky], [], rounds_left=6) == pytest.approx(10 * (1 - math.exp(-6 * 18 / 68)))


# ---------------------------------------------------------------- 6. the bot


def test_evaluate_play_parts(region):
    last = region(20, scoring="flat:1")
    card = region(34, scoring="flat:4")
    parts = HeuristicBot().evaluate_play(observation(hand=[card], played=[last]), card)
    assert set(parts) == {"final_estimate", "sanctuary", "future_sanctuaries", "market", "opening"}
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


# ---------------------------------------------------------------- outlook (unseen cards, sanctuaries)

from faraway.bots.heuristic import TARGETS  # noqa: E402
from faraway.bots.heuristic import opening_book as book_module  # noqa: E402
from faraway.bots.heuristic import (  # noqa: E402
    Outlook,
    expected_sanctuaries,
    future_count,
    make_outlook,
)
from faraway.cards import all_regions, all_sanctuaries  # noqa: E402


def zero():
    return {t: 0 for t in TARGETS}


def test_future_count_never_exceeds_what_is_left():
    avg = {t: 0.5 for t in TARGETS}
    left = {**zero(), "thistle": 1}
    outlook = Outlook(avg, left, avg, left, sanctuaries_expected=4)
    # 6 rounds × 0.5 would be 3 thistles, but only 1 thistle region and 1 thistle sanctuary are left
    assert future_count("thistle", 6, outlook) == 2


def test_no_thistle_sanctuary_left_means_none_can_come():
    """If every thistle sanctuary is already on the table, none can come any more."""
    thistle_sanctuaries = [s for s in all_sanctuaries().values() if s.icons.thistle]
    obs = observation(sanctuaries=thistle_sanctuaries, played=[all_regions()[1]])
    outlook = make_outlook(obs, all_regions()[1], rounds_left=5)
    assert outlook.sanctuary_left["thistle"] == 0
    assert outlook.sanctuary_avg["thistle"] == 0


def test_unseen_regions_drive_the_average():
    # all regions with a stone are visible -> no stone can come from regions
    stones = [r for r in all_regions().values() if r.icons.stone]
    obs = observation(played=stones)
    outlook = make_outlook(obs, stones[-1], rounds_left=3)
    assert outlook.region_left["stone"] == 0


def test_expected_sanctuaries_basics(region):
    low, high = region(5), region(60)
    obs = observation(hand=[low, high], played=[region(30)], round=3)
    # a higher card is still in hand -> at least next round's sanctuary is certain
    assert expected_sanctuaries(obs, low, rounds_left=5) >= 1.0
    # no rounds left -> no sanctuaries
    assert expected_sanctuaries(obs, low, rounds_left=0) == 0
    # the same situation always gives the same estimate
    assert expected_sanctuaries(obs, low, rounds_left=5) == expected_sanctuaries(obs, low, rounds_left=5)


def test_high_cards_mean_fewer_sanctuaries(region):
    """Playing 66 and holding 67 and 68 leaves little room upwards – unlike 2 with 3 and 4."""
    low_obs = observation(hand=[region(2), region(3), region(4)], played=[region(1)], round=2)
    high_obs = observation(hand=[region(66), region(67), region(68)], played=[region(65)], round=2)
    low = expected_sanctuaries(low_obs, region(2), rounds_left=6)
    high = expected_sanctuaries(high_obs, region(66), rounds_left=6)
    assert low > high + 0.5


def test_clues_give_more_sanctuary_choices(region, sanctuary):
    from faraway.bots.heuristic.outlook import sanctuary_choices, sanctuary_quality

    obs = observation(played=[region(1, clue=1)], sanctuaries=[sanctuary(1, clue=1)], round=2)
    assert sanctuary_choices(obs, region(2, clue=1)) == 4  # 1 + 3 clues
    assert sanctuary_quality(1) == 1.0
    assert sanctuary_quality(1) < sanctuary_quality(2) < sanctuary_quality(4) < 2


def test_sanctuary_now_counts_one_more(region):
    obs = observation(hand=[region(5)], played=[region(30)], round=3)
    a = make_outlook(obs, region(5), rounds_left=5)
    b = make_outlook(obs, region(5), rounds_left=5, sanctuary_now=True)
    assert b.sanctuaries_expected == a.sanctuaries_expected + 1


# ---------------------------------------------------------------- opening book


def test_outdated_book_is_ignored(tmp_path, monkeypatch):
    monkeypatch.setattr(book_module, "BOOK_PATH", tmp_path / "book.json")
    book_module.load_opening_book.cache_clear()
    assert book_module.opening_book_status() == "missing"

    book_module.save_opening_book({10: 8.0, 57: -7.0})
    assert book_module.opening_book_status() == "ok"
    assert book_module.load_opening_book()[10] == 8.0

    monkeypatch.setattr(book_module, "bot_fingerprint", lambda: "a-newer-version")
    book_module.load_opening_book.cache_clear()
    assert book_module.opening_book_status() == "outdated"
    assert book_module.load_opening_book() is None
    book_module.load_opening_book.cache_clear()


# ---------------------------------------------------------------- collecting


def test_stakes_add_up_per_target(region, sanctuary):
    from faraway.bots.heuristic.outlook import stakes

    cards = [region(1, scoring="per:night:2"), region(2, scoring="per:night:4"),
             sanctuary(1, scoring="per:yellow|blue:1")]
    stake = stakes(cards, make_outlook(observation(), None, 5), rounds_left=5)
    assert stake["night"] == 6
    assert stake["yellow"] == stake["blue"] == 1
    assert stake["stone"] == 0


def test_collecting_expects_more_of_what_pays(region):
    night_card = region(1, scoring="per:night:2")
    obs = observation(played=[night_card], round=2)
    plain = make_outlook(obs, night_card, rounds_left=6)
    keen = make_outlook(obs, night_card, rounds_left=6, collect=1.0)
    assert keen.region_avg["night"] > plain.region_avg["night"]
    assert keen.region_avg["stone"] == plain.region_avg["stone"]  # nothing pays for stones
    assert make_outlook(obs, night_card, rounds_left=6, collect=0.0).region_avg == plain.region_avg


def test_a_second_night_card_is_worth_more_with_collecting(region):
    """2 per night already on the table: a 4-per-night card gains from collecting."""
    first = region(1, scoring="per:night:2")
    second = region(2, scoring="per:night:4")
    obs = observation(hand=[second], played=[first], round=2)
    plain = HeuristicBot(weights={"collect": 0.0}).evaluate_play(obs, second)["final_estimate"]
    keen = HeuristicBot(weights={"collect": 1.0}).evaluate_play(obs, second)["final_estimate"]
    assert keen > plain


# ---------------------------------------------------------------- journal


def test_journal_records_every_decision():
    bots = [HeuristicBot(explain=True), HeuristicBot(), RandomBot(seed=1)]
    play_game(new_game(3, seed=5), bots)
    journal = bots[0].journal
    plays = [e for e in journal if e["kind"] == "play"]
    assert [e["round"] for e in plays] == list(range(1, 9))
    for entry in journal:
        totals = [o["total"] for o in entry["options"]]
        assert totals == sorted(totals, reverse=True)  # best first
        assert entry["chosen"] in [o["card"] for o in entry["options"]]
    assert bots[1].journal == []  # without explain=True nothing is written


def test_explain_tool_prints_the_decisions(capsys):
    from faraway import explain

    explain.main(["--seed", "3", "--player", "1", "--round", "2", "--short"])
    out = capsys.readouterr().out
    assert "seed 3" in out
    assert "Round 2 · play" in out
    assert "Round 3" not in out


def test_estimate_cards_add_up_to_the_final_estimate():
    from faraway.bots.heuristic.estimate import estimate_cards

    state = new_game(3, seed=11)
    play_game(state, [HeuristicBot(), HeuristicBot(), HeuristicBot()])
    p = state.players[0]
    per_card = estimate_cards(p.played, p.sanctuaries, rounds_left=0)
    assert len(per_card) == len(p.played) + len(p.sanctuaries)
    assert sum(points for _, points in per_card) == pytest.approx(score_player(p.played, p.sanctuaries).total)


def test_effects_show_which_cards_gain(region):
    """A night card helps the '2 per night' card already in the row."""
    per_night = region(1, scoring="per:night:2")
    night = region(2, "blue", night=1)
    obs = observation(hand=[night], played=[per_night], round=2)
    effects = dict((card.id, points) for card, points in HeuristicBot().effects(obs, "play", night))
    assert effects[1] == pytest.approx(2.0)  # +1 night for the per-night card
    assert 2 not in effects  # the night card itself scores nothing


def test_journal_lists_effects():
    bots = [HeuristicBot(explain=True), RandomBot(seed=2), RandomBot(seed=3)]
    play_game(new_game(3, seed=8), bots)
    assert any(option["effects"] for entry in bots[0].journal for option in entry["options"])
