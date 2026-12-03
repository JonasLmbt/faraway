"""Part 2 – HOW DOES THE GAME END?

A "playout" (also: rollout) takes a complete GameState, makes ONE move for me
and then lets bots play the rest of the game – for everybody, also for me.
The final scores show how good that move was in this world.

How well I play on in the playout matters a lot: if I played at random, a card
that needs three stones would look bad, simply because random players don't
collect stones. That is why my own moves are made by a HeuristicBot.

A decision can happen in the MIDDLE of a round (choosing a sanctuary, taking
a market card). runner.play_round() can only play whole rounds, so
finish_round() first plays the rest of the current one:

    my move  ->  finish_round()  ->  whole rounds until the game is over
"""

from __future__ import annotations

from collections.abc import Sequence

from faraway.bots.base import Bot
from faraway.cards import Card
from faraway.game import (
    HAND_SIZE,
    ROUNDS,
    GameState,
    PlayerState,
    draw_sanctuaries,
    end_round,
    keep_sanctuary,
    observe,
    play_cards,
    reveal_market,
    take_from_market,
    turn_order,
)
from faraway.runner import play_game


def waits_for_sanctuary(player: PlayerState) -> bool:
    """Has this player earned a sanctuary that they haven't taken yet?

    Every step up in the row earns one sanctuary. Example: the row 10, 30, 20, 50
    has two steps up (10->30 and 20->50). With only one sanctuary on the
    table, the second one is still to come.
    """
    steps_up = sum(later.id > earlier.id for earlier, later in zip(player.played, player.played[1:]))
    return steps_up > len(player.sanctuaries)


def finish_round(state: GameState, bots: Sequence[Bot]) -> None:
    """Play the rest of a round in which everybody has already played their card.

    Works from any point: whoever already has their sanctuary or market card
    is skipped.
    """
    order = turn_order(state)

    for i in order:
        if waits_for_sanctuary(state.players[i]):
            options = draw_sanctuaries(state, i)
            if options:
                card = bots[i].choose_sanctuary(observe(state, i), options)
                keep_sanctuary(state, i, options, card)

    if state.round < ROUNDS:
        reveal_market(state)
        for i in order:
            if len(state.players[i].hand) < HAND_SIZE:  # 2 cards = hasn't picked yet
                card = bots[i].choose_from_market(observe(state, i), list(state.market))
                take_from_market(state, i, card)

    end_round(state)


def play_to_end(state: GameState, me: int, kind: str, card: Card, options: Sequence[Card],
                bots: Sequence[Bot]) -> list[int]:
    """Choose `card` for player `me`, let `bots` play the rest, return the final scores.

    Args:
        state:   a complete (imagined) game. It is changed – pass a copy.
        kind:    which decision it is: "play", "sanctuary" or "market".
        options: all cards I could choose from (the sanctuaries I don't keep go
                 back under the deck).
        bots:    bots[i] decides for player i.
    """
    if kind == "play":
        # Everybody plays at the same time: my card is fixed, the others choose.
        play_cards(state, [card if i == me else bots[i].choose_region_to_play(observe(state, i))
                           for i in range(len(bots))])
    elif kind == "sanctuary":
        keep_sanctuary(state, me, list(options), card)
    else:
        take_from_market(state, me, card)

    finish_round(state, bots)
    return play_game(state, bots)  # plays all remaining rounds
