"""Part 1 – WHAT COULD THE HIDDEN CARDS BE?

To play a game to the end you need a complete GameState: every hand, the
market, both decks. A player only has an Observation, where those are missing.

imagine_world() fills the gaps at random: it takes all cards I have not seen,
shuffles them and deals them out. The result is ONE possible truth. (In game
theory this is called a "determinization": hidden information is replaced by
a definite guess.)

    what I know  (stays exactly as it is)    my hand, all rows, all kept
                                             sanctuaries, the visible market
    what I don't know  (dealt at random)     the others' hands, the hidden
                                             market, both decks
"""

from __future__ import annotations

import random
from collections.abc import Sequence

from faraway.cards import Sanctuary
from faraway.game import HAND_SIZE, ROUNDS, GameState, Observation, PlayerState


def hand_size(obs: Observation, player: int) -> int:
    """How many cards does another player hold right now?

    Everybody starts a round with HAND_SIZE (3) cards, plays one (2 left) and
    takes one from the market (3 again). So it depends on the moment:

        I am choosing a card to play                  -> 3 (nobody has played yet)
        everybody has played, market still hidden     -> 2
        market visible: lower cards pick first, so
            players with a lower last card than mine  -> 3 (already picked)
            players with a higher last card           -> 2 (still waiting)
    """
    everybody_played = len(obs.my_played) == obs.round
    if not everybody_played:
        return HAND_SIZE
    market_open = bool(obs.market)
    already_picked = market_open and obs.played[player][-1].id < obs.my_played[-1].id
    return HAND_SIZE if already_picked else HAND_SIZE - 1


def imagine_world(obs: Observation, rng: random.Random, drawn: Sequence[Sanctuary] = ()) -> GameState:
    """A complete GameState that fits everything `obs` shows.

    Args:
        obs:   what I see.
        rng:   source of randomness – every call gives a different world.
        drawn: the sanctuaries I have just drawn and am choosing from. They are
               in my hands, so they must not be in the deck as well.
    """
    # Everything I haven't seen, in random order.
    regions = obs.unseen_regions()
    rng.shuffle(regions)
    drawn_ids = {card.id for card in drawn}
    sanctuaries = [card for card in obs.unseen_sanctuaries() if card.id not in drawn_ids]
    rng.shuffle(sanctuaries)

    def deal(n: int) -> list:
        """Take the next n cards from the shuffled unseen regions."""
        return [regions.pop() for _ in range(n)]

    # The players: rows and sanctuaries are public, only the others' hands are guessed.
    players = []
    for i in range(len(obs.played)):
        hand = list(obs.hand) if i == obs.player_index else deal(hand_size(obs, i))
        players.append(PlayerState(hand, list(obs.played[i]), list(obs.sanctuaries[i])))

    # The market: visible -> take it as it is; hidden -> guess it.
    # (In the last round there is no market.)
    if obs.market:
        market = list(obs.market)
    elif obs.round < ROUNDS:
        market = deal(len(players) + 1)
    else:
        market = []

    return GameState(
        players=players,
        region_deck=regions,  # whatever is left after dealing
        sanctuary_deck=sanctuaries,
        market=market,
        market_revealed=bool(obs.market),
        discarded=list(obs.discarded),
        round=obs.round,
    )


def copy_state(state: GameState) -> GameState:
    """An independent copy, so that several options can be tried in the SAME world.

    Playing a game changes the state's lists, so every try needs its own lists.
    The cards inside never change and can be shared – that makes this much
    faster than copy.deepcopy().
    """
    return GameState(
        players=[PlayerState(list(p.hand), list(p.played), list(p.sanctuaries)) for p in state.players],
        region_deck=list(state.region_deck),
        sanctuary_deck=list(state.sanctuary_deck),
        market=list(state.market),
        market_revealed=state.market_revealed,
        discarded=list(state.discarded),
        round=state.round,
        rng=state.rng,  # only used for shuffling at the start of a game
    )
