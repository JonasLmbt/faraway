"""Tests for game.py – work through them in the order of the sections below.

Run one section at a time, e.g.:
    python -m pytest tests/test_game.py -k new_game -v
"""

import random

import pytest

from faraway.game import (
    HAND_SIZE,
    ROUNDS,
    GameState,
    PlayerState,
    draw_all_sanctuaries,
    draw_sanctuaries,
    end_round,
    enough_sanctuaries,
    final_scores,
    is_over,
    keep_sanctuaries,
    keep_sanctuary,
    needs_sanctuary,
    new_game,
    play_cards,
    take_from_market,
    turn_order,
)


def ids(cards):
    return [card.id for card in cards]


def small_state(players, regions=(), sanctuaries=()):
    """A hand-made GameState for focused tests."""
    return GameState(players=players, region_deck=list(regions), sanctuary_deck=list(sanctuaries))


# ---------------------------------------------------------------- new_game


@pytest.mark.parametrize("n", [2, 3, 6])
def test_new_game_deals_hands_and_market(n):
    state = new_game(n, seed=1)
    assert len(state.players) == n
    assert all(len(p.hand) == HAND_SIZE for p in state.players)
    assert all(p.played == [] and p.sanctuaries == [] for p in state.players)
    assert len(state.market) == n + 1
    assert len(state.region_deck) == 68 - n * HAND_SIZE - (n + 1)
    assert len(state.sanctuary_deck) == 45
    assert state.round == 1


def test_new_game_uses_every_region_exactly_once():
    state = new_game(4, seed=1)
    all_ids = ids(state.region_deck) + ids(state.market)
    for player in state.players:
        all_ids += ids(player.hand)
    assert sorted(all_ids) == list(range(1, 69))


def test_new_game_same_seed_same_game():
    a, b = new_game(3, seed=42), new_game(3, seed=42)
    assert [ids(p.hand) for p in a.players] == [ids(p.hand) for p in b.players]
    assert ids(a.market) == ids(b.market)
    assert ids(a.region_deck) == ids(b.region_deck)
    assert ids(a.sanctuary_deck) == ids(b.sanctuary_deck)


def test_new_game_different_seed_different_game():
    assert ids(new_game(3, seed=1).region_deck) != ids(new_game(3, seed=2).region_deck)


def test_new_game_is_shuffled():
    assert ids(new_game(2, seed=1).region_deck) != sorted(ids(new_game(2, seed=1).region_deck))


@pytest.mark.parametrize("n", [0, 1, 7])
def test_new_game_rejects_bad_player_count(n):
    with pytest.raises(ValueError):
        new_game(n)


# ---------------------------------------------------------------- play_cards


def test_play_cards_moves_card_from_hand_to_row(region):
    a, b, c, d = region(1), region(2), region(3), region(4)
    state = small_state([PlayerState(hand=[a, b]), PlayerState(hand=[c, d])])
    play_cards(state, [b, c])
    assert state.players[0].hand == [a] and state.players[0].played == [b]
    assert state.players[1].hand == [d] and state.players[1].played == [c]


def test_play_cards_appends_to_the_right(region):
    old, new = region(1), region(2)
    state = small_state([PlayerState(hand=[new], played=[old])])
    play_cards(state, [new])
    assert state.players[0].played == [old, new]


def test_play_cards_rejects_card_not_in_hand(region):
    a, b, stranger = region(1), region(2), region(99)
    state = small_state([PlayerState(hand=[a]), PlayerState(hand=[b])])
    with pytest.raises(ValueError):
        play_cards(state, [a, stranger])
    assert state.players[0].hand == [a]  # nothing changed, not even for player 0


def test_play_cards_rejects_wrong_number_of_choices(region):
    a = region(1)
    state = small_state([PlayerState(hand=[a]), PlayerState(hand=[region(2)])])
    with pytest.raises(ValueError):
        play_cards(state, [a])


# ---------------------------------------------------------------- turn_order


def test_turn_order_lowest_card_first(region):
    state = small_state(
        [
            PlayerState(played=[region(5), region(40)]),
            PlayerState(played=[region(60), region(7)]),
            PlayerState(played=[region(1), region(23)]),
        ]
    )
    assert turn_order(state) == [1, 2, 0]


# ---------------------------------------------------------------- needs_sanctuary


def test_no_sanctuary_in_round_one(region):
    assert needs_sanctuary(PlayerState(played=[region(68)])) is False


def test_sanctuary_after_higher_card(region):
    assert needs_sanctuary(PlayerState(played=[region(10), region(30)])) is True


def test_no_sanctuary_after_lower_card(region):
    assert needs_sanctuary(PlayerState(played=[region(30), region(10)])) is False


def test_only_the_last_two_cards_matter(region):
    assert needs_sanctuary(PlayerState(played=[region(50), region(10), region(20)])) is True


# ---------------------------------------------------------------- draw / keep sanctuary


def test_draw_one_sanctuary_without_clues(region, sanctuary):
    deck = [sanctuary(i) for i in range(1, 6)]
    state = small_state([PlayerState(played=[region(1), region(2)])], sanctuaries=deck)
    drawn = draw_sanctuaries(state, 0)
    assert len(drawn) == 1
    assert len(state.sanctuary_deck) == 4
    assert drawn[0] not in state.sanctuary_deck


def test_clues_in_regions_and_sanctuaries_add_cards(region, sanctuary):
    deck = [sanctuary(i) for i in range(1, 7)]
    player = PlayerState(
        played=[region(1, clue=1), region(2, clue=1)],
        sanctuaries=[sanctuary(99, clue=1)],
    )
    state = small_state([player], sanctuaries=deck)
    drawn = draw_sanctuaries(state, 0)
    assert len(drawn) == 4  # 1 + 3 clues
    assert len(state.sanctuary_deck) == 2
    assert set(ids(drawn)).isdisjoint(ids(state.sanctuary_deck))


def test_draw_stops_when_deck_runs_out(region, sanctuary):
    player = PlayerState(played=[region(1, clue=1), region(2, clue=1)])
    state = small_state([player], sanctuaries=[sanctuary(1)])
    assert len(draw_sanctuaries(state, 0)) == 1
    assert state.sanctuary_deck == []


def test_keep_sanctuary(sanctuary):
    s = sanctuary(7)
    state = small_state([PlayerState(), PlayerState()])
    keep_sanctuary(state, 1, [s], s)
    assert state.players[1].sanctuaries == [s]
    assert state.players[0].sanctuaries == []


def test_unchosen_sanctuaries_go_under_the_deck(region, sanctuary):
    deck = [sanctuary(i) for i in range(1, 6)]
    player = PlayerState(played=[region(1, clue=1), region(2, clue=1)])
    state = small_state([player], sanctuaries=deck)
    options = draw_sanctuaries(state, 0)  # 3 cards, deck now has 2
    keep_sanctuary(state, 0, options, options[1])
    assert state.players[0].sanctuaries == [options[1]]
    assert len(state.sanctuary_deck) == 4  # 2 + 2 returned
    assert set(ids(state.sanctuary_deck[:2])) == {options[0].id, options[2].id}  # at the bottom


def test_keep_sanctuary_rejects_card_not_in_options(sanctuary):
    state = small_state([PlayerState()])
    with pytest.raises(ValueError):
        keep_sanctuary(state, 0, [sanctuary(1)], sanctuary(2))
    assert state.players[0].sanctuaries == []


# ---------------------------------------------------------------- simultaneous sanctuaries


def two_drawing_players(region, sanctuary, deck_size):
    """Player 0 and 1 may draw (1 and 2 cards wanted), player 2 may not."""
    players = [
        PlayerState(played=[region(1), region(30)]),  # higher -> draws 1
        PlayerState(played=[region(2, clue=1), region(20)]),  # higher, 1 clue -> draws 2
        PlayerState(played=[region(50), region(3)]),  # lower -> no sanctuary
    ]
    return small_state(players, sanctuaries=[sanctuary(i) for i in range(1, deck_size + 1)])


def test_enough_sanctuaries(region, sanctuary):
    assert enough_sanctuaries(two_drawing_players(region, sanctuary, 3)) is True
    assert enough_sanctuaries(two_drawing_players(region, sanctuary, 2)) is False


def test_draw_all_sanctuaries(region, sanctuary):
    state = two_drawing_players(region, sanctuary, 10)
    options = draw_all_sanctuaries(state)
    assert set(options) == {0, 1}
    assert len(options[0]) == 1 and len(options[1]) == 2
    assert len(state.sanctuary_deck) == 7


def test_keep_sanctuaries(region, sanctuary):
    state = two_drawing_players(region, sanctuary, 10)
    options = draw_all_sanctuaries(state)
    keep_sanctuaries(state, options, {0: options[0][0], 1: options[1][1]})
    assert state.players[0].sanctuaries == [options[0][0]]
    assert state.players[1].sanctuaries == [options[1][1]]
    assert state.players[2].sanctuaries == []
    assert state.sanctuary_deck[0] == options[1][0]  # unchosen card went under the deck
    assert len(state.sanctuary_deck) == 8


def test_keep_sanctuaries_validates_everything_first(region, sanctuary):
    state = two_drawing_players(region, sanctuary, 10)
    options = draw_all_sanctuaries(state)
    with pytest.raises(ValueError):
        keep_sanctuaries(state, options, {0: options[0][0], 1: sanctuary(99)})
    with pytest.raises(ValueError):
        keep_sanctuaries(state, options, {0: options[0][0]})  # player 1 missing
    assert all(p.sanctuaries == [] for p in state.players)


# ---------------------------------------------------------------- take_from_market


def test_take_from_market(region):
    a, b, c = region(1), region(2), region(3)
    state = small_state([PlayerState(hand=[a])])
    state.market = [b, c]
    take_from_market(state, 0, c)
    assert state.players[0].hand == [a, c]
    assert state.market == [b]


def test_take_from_market_rejects_missing_card(region):
    state = small_state([PlayerState()])
    state.market = [region(1)]
    with pytest.raises(ValueError):
        take_from_market(state, 0, region(2))


# ---------------------------------------------------------------- end_round / is_over


def test_end_round_refills_market(region):
    deck = [region(i) for i in range(10, 20)]
    state = small_state([PlayerState(), PlayerState()], regions=deck)
    state.market = [region(1)]  # leftover card
    end_round(state)
    assert state.round == 2
    assert len(state.market) == 3
    assert 1 not in ids(state.market)
    assert len(state.region_deck) == 7


def test_no_market_for_last_round(region):
    deck = [region(i) for i in range(10, 20)]
    state = small_state([PlayerState(), PlayerState()], regions=deck)
    state.round = ROUNDS - 1
    state.market = [region(1)]
    end_round(state)
    assert state.round == ROUNDS
    assert state.market == []
    assert len(state.region_deck) == 10


def test_is_over():
    state = small_state([PlayerState()])
    state.round = ROUNDS
    assert is_over(state) is False
    end_round(state)
    assert is_over(state) is True


# ---------------------------------------------------------------- final_scores


def test_final_scores(region, sanctuary):
    p0 = PlayerState(played=[region(1, scoring="flat:5")], sanctuaries=[sanctuary(1, scoring="flat:2")])
    p1 = PlayerState(played=[region(2, scoring="flat:3")])
    assert final_scores(small_state([p0, p1])) == [7, 3]


# ---------------------------------------------------------------- a whole game


def play_random_game(state, pick):
    """The round loop from the game.py docstring, with random decisions."""
    while not is_over(state):
        play_cards(state, [pick.choice(p.hand) for p in state.players])

        if enough_sanctuaries(state):
            options = draw_all_sanctuaries(state)
            keep_sanctuaries(state, options, {i: pick.choice(o) for i, o in options.items()})
            for i in turn_order(state):
                if state.round < ROUNDS:
                    take_from_market(state, i, pick.choice(state.market))
        else:
            for i in turn_order(state):
                if needs_sanctuary(state.players[i]):
                    options = draw_sanctuaries(state, i)
                    if options:
                        keep_sanctuary(state, i, options, pick.choice(options))
                if state.round < ROUNDS:
                    take_from_market(state, i, pick.choice(state.market))

        end_round(state)


@pytest.mark.parametrize("n", [2, 4, 6])
def test_full_random_game(n):
    """Plays a complete game with random decisions, using all functions together."""
    state = new_game(n, seed=n)
    play_random_game(state, random.Random(0))

    assert state.round == ROUNDS + 1
    for player in state.players:
        assert len(player.played) == ROUNDS
        assert len(player.hand) == HAND_SIZE - 1  # 2 unused cards remain
    scores = final_scores(state)
    assert len(scores) == n and all(s >= 0 for s in scores)


def test_full_game_with_sanctuary_shortage():
    """Only 3 sanctuaries in the deck -> the shortage rule must kick in and still work."""
    state = new_game(6, seed=7)
    state.sanctuary_deck = state.sanctuary_deck[:3]
    play_random_game(state, random.Random(1))
    assert is_over(state)
    total = len(state.sanctuary_deck) + sum(len(p.sanctuaries) for p in state.players)
    assert total == 3  # no sanctuary was lost or duplicated


# ---------------------------------------------------------------- discarded market cards


def test_end_round_keeps_track_of_discarded_cards(region):
    deck = [region(i) for i in range(10, 20)]
    state = small_state([PlayerState(), PlayerState()], regions=deck)
    leftover = region(1)
    state.market = [leftover]
    end_round(state)
    assert state.discarded == [leftover]


def test_one_card_is_discarded_per_market_round():
    state = new_game(3, seed=5)
    play_random_game(state, random.Random(2))
    assert len(state.discarded) == ROUNDS - 1  # rounds 1–7 each leave one card
