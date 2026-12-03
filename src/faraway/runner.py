"""Plays a complete game with a list of players (bots and/or humans).

This is the round loop from the game.py docstring, with the decisions
coming from player objects (see faraway.bots.base.Bot).

Listener
--------
play_game() does not print anything. If you pass a `listener`, it is
called after every public event, so a UI can show what happened:

    listener(event, state, **info)

    "round_start"  –                       a new round begins
    "played"       choices: list[Region]   everyone revealed their card
    "sanctuary"    player: int,            a player kept a sanctuary
                   card: Sanctuary
    "market_revealed"  –                   the market is turned face up
    "market"       player: int,            a player took a market card
                   card: Region
    "game_over"    scores: list[int]       final scores

The listener receives the full GameState – it is meant for display, not
for players. Players only ever see an Observation.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from faraway.bots.base import Bot
from faraway.game import (
    ROUNDS,
    GameState,
    draw_all_sanctuaries,
    draw_sanctuaries,
    end_round,
    enough_sanctuaries,
    final_scores,
    is_over,
    keep_sanctuaries,
    keep_sanctuary,
    needs_sanctuary,
    observe,
    play_cards,
    reveal_market,
    take_from_market,
    turn_order,
)

Listener = Callable[..., Any]


def _ignore(*args, **kwargs) -> None:
    pass


def play_game(state: GameState, players: Sequence[Bot], listener: Listener = _ignore) -> list[int]:
    """Play `state` to the end and return the final scores.

    players[i] makes the decisions for state.players[i].
    """
    if len(players) != len(state.players):
        raise ValueError(f"Need {len(state.players)} players, got {len(players)}")

    while not is_over(state):
        play_round(state, players, listener)

    scores = final_scores(state)
    listener("game_over", state, scores=scores)
    return scores


def play_round(state: GameState, players: Sequence[Bot], listener: Listener = _ignore) -> None:
    """Play one complete round: play cards, sanctuaries, market, end of round."""
    listener("round_start", state)

    # 1. Play – SIMULTANEOUS: all observations are taken before anyone plays,
    #    so nobody can react to another player's choice.
    observations = [observe(state, i) for i in range(len(players))]
    choices = [p.choose_region_to_play(obs) for p, obs in zip(players, observations)]
    play_cards(state, choices)
    listener("played", state, choices=choices)

    # 2. + 3. Sanctuaries and market
    if enough_sanctuaries(state):
        # Normal case: everyone draws and chooses at once, then the market.
        options = draw_all_sanctuaries(state)
        picks = {
            i: _choose_sanctuary(players[i], observe(state, i), opts)
            for i, opts in options.items()
        }
        keep_sanctuaries(state, options, picks)
        for i, card in picks.items():
            listener("sanctuary", state, player=i, card=card)
        for i in turn_order(state):
            _market_turn(state, players, i, listener)
    else:
        # Shortage rule: player by player, sanctuary then market.
        for i in turn_order(state):
            if needs_sanctuary(state.players[i]):
                opts = draw_sanctuaries(state, i)
                if opts:
                    card = _choose_sanctuary(players[i], observe(state, i), opts)
                    keep_sanctuary(state, i, opts, card)
                    listener("sanctuary", state, player=i, card=card)
            _market_turn(state, players, i, listener)

    end_round(state)


def _choose_sanctuary(player: Bot, obs, options):
    """Ask the player – unless there is only one option anyway."""
    if len(options) == 1:
        return options[0]
    return player.choose_sanctuary(obs, list(options))


def _market_turn(state: GameState, players: Sequence[Bot], i: int, listener: Listener) -> None:
    """Player i takes a card from the market (not in the last round)."""
    if state.round >= ROUNDS:
        return
    if not state.market_revealed:  # the first market turn of the round turns it face up
        reveal_market(state)
        listener("market_revealed", state)
    market = list(state.market)
    card = market[0] if len(market) == 1 else players[i].choose_from_market(observe(state, i), market)
    take_from_market(state, i, card)
    listener("market", state, player=i, card=card)
