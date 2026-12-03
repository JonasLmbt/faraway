"""Game flow: setting up a game and applying the players' decisions.

This module knows the RULES of a round, but it never decides anything
itself and never asks for input. Every function receives a decision
(which card to play, which sanctuary to keep, ...) and changes the game
state accordingly. Who made the decision – a human in the terminal, a bot,
or a click in the browser – does not matter here. That is what lets the
terminal version, the web server and the bot simulations share this code.

Flow (2–6 players)
------------------
Setup:   Every player gets 3 regions in hand. Player count + 1 regions
         are placed in the middle (the market). The market stays HIDDEN
         until everyone has played their card for the round, so nobody can
         base their play on what they could take afterwards.

8 rounds, each consisting of:
  1. Play: all players SIMULTANEOUSLY choose one card from their hand and
     add it to the right end of their row.
  2. Sanctuaries (from round 2 on): whoever played a HIGHER number than in
     the previous round draws 1 + (clue icons in their tableau) sanctuaries,
     keeps one and puts the rest back UNDER the sanctuary deck.
     All eligible players do this SIMULTANEOUSLY.
  3. Draw (not in round 8): in ascending order of the numbers just played,
     each player takes one card from the market. The leftover card is
     discarded and the market is refilled.

  Shortage rule: if the deck does not hold enough sanctuaries for everyone
  in step 2, steps 2 and 3 are done player by player in turn order instead
  (draw sanctuaries, keep one, return the rest, take a region; next player).

End: scoring.score_player() for every player. Most points wins.

How the functions fit together (one round)
------------------------------------------
    play_cards(state, choices)                  # everyone plays at once

    if enough_sanctuaries(state):               # normal case
        options = draw_all_sanctuaries(state)   # {player: [cards]}
        keep_sanctuaries(state, options, {i: <one of options[i]> for i in options})
        for i in turn_order(state):             # lowest card first
            if state.round < ROUNDS:
                take_from_market(state, i, <one card of state.market>)
    else:                                       # shortage rule
        for i in turn_order(state):
            if needs_sanctuary(state.players[i]):
                options = draw_sanctuaries(state, i)
                if options:
                    keep_sanctuary(state, i, options, <one of options>)
            if state.round < ROUNDS:
                take_from_market(state, i, <one card of state.market>)

    end_round(state)

    ... repeat until is_over(state), then final_scores(state).

tests/test_game.py (test_full_random_game) contains exactly this loop with
random decisions.

Conventions
-----------
- Functions change `state` IN PLACE (they modify its lists) and return
  None, unless the docstring says otherwise.
- Invalid moves raise ValueError and leave the state unchanged.
- Randomness comes only from state.rng, which is created from a seed.
  The same seed always produces the same game – essential for tests,
  debugging and comparing bots fairly.
- The state consists of plain lists and dataclasses, so bots can copy it
  cheaply (copy.deepcopy) and play out hypothetical futures.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from faraway.cards import Region, Sanctuary, all_regions, all_sanctuaries
from faraway.scoring import count, score_player

ROUNDS = 8
HAND_SIZE = 3
MIN_PLAYERS = 2
MAX_PLAYERS = 6


# --------------------------------------------------------------------------
# State
# --------------------------------------------------------------------------


@dataclass
class PlayerState:
    """Everything that belongs to one player.

    hand:        cards that can be played (3 at the start of each round)
    played:      the player's row, in order (index 0 = round 1)
    sanctuaries: sanctuaries the player has kept

    Not frozen (unlike the cards): these lists change during the game.
    """

    hand: list[Region] = field(default_factory=list)
    played: list[Region] = field(default_factory=list)
    sanctuaries: list[Sanctuary] = field(default_factory=list)


@dataclass
class GameState:
    """The complete state of a running game.

    players:        one PlayerState per player, index = player number
    region_deck:    face-down regions still to be drawn (top = last element)
    sanctuary_deck: face-down sanctuaries still to be drawn (top = last element)
    market:         regions in the middle for this round
    market_revealed: False until the market phase of this round (reveal_market()),
                    i.e. hidden while cards are played AND while sanctuaries are chosen.
    discarded:      market cards nobody took – they are out of the game for good
                    (public: everyone saw them in the market)
                    Observations only show the market once it is revealed.
    round:          current round, 1..8; becomes 9 when the game is over
    rng:            the ONLY source of randomness (seeded -> reproducible)

    Note on `field(default_factory=list)`: a dataclass default must not be a
    shared mutable object like `[]` – every instance would get the SAME
    list. default_factory creates a fresh list for every instance.
    """

    players: list[PlayerState]
    region_deck: list[Region]
    sanctuary_deck: list[Sanctuary]
    market: list[Region] = field(default_factory=list)
    market_revealed: bool = False
    discarded: list[Region] = field(default_factory=list)
    round: int = 1
    rng: random.Random = field(default_factory=random.Random)


# --------------------------------------------------------------------------
# Setup
# --------------------------------------------------------------------------


def _draw(deck: list, n: int) -> list:
    """Take n cards from the top of `deck` (removing them) and return them.

    The top of a deck is its LAST element, because list.pop() removes the
    last element quickly. Raises ValueError if the deck has too few cards.
    """
    if n > len(deck):
        raise ValueError(f"Cannot draw {n} cards, only {len(deck)} left")
    return [deck.pop() for _ in range(n)]


def new_game(num_players: int, seed: int | None = None) -> GameState:
    """Create a game ready for round 1.

    Shuffles both decks, deals HAND_SIZE regions to every player and lays
    out num_players + 1 regions as the market.

    Args:
        num_players: between MIN_PLAYERS and MAX_PLAYERS.
        seed: any int makes the game reproducible; None gives a random game.

    Raises:
        ValueError: for an unsupported number of players.

    Example:
        >>> state = new_game(3, seed=42)
        >>> len(state.players), len(state.market)
        (3, 4)
    """
    if not MIN_PLAYERS <= num_players <= MAX_PLAYERS:
        raise ValueError(f"{num_players} players not supported ({MIN_PLAYERS}–{MAX_PLAYERS})")

    rng = random.Random(seed)

    # list(...) makes a COPY – shuffling must not reorder the cached card dicts.
    region_deck = list(all_regions().values())
    sanctuary_deck = list(all_sanctuaries().values())
    rng.shuffle(region_deck)
    rng.shuffle(sanctuary_deck)

    players = [PlayerState(hand=_draw(region_deck, HAND_SIZE)) for _ in range(num_players)]
    market = _draw(region_deck, num_players + 1)

    return GameState(
        players=players,
        region_deck=region_deck,
        sanctuary_deck=sanctuary_deck,
        market=market,
        round=1,
        rng=rng,
    )


# --------------------------------------------------------------------------
# Phase 1: play
# --------------------------------------------------------------------------


def play_cards(state: GameState, choices: list[Region]) -> None:
    """Every player plays one card at the same time.

    choices[i] is the card player i plays. It is moved from that player's
    hand to the end (right side) of their `played` row.

    All choices are validated BEFORE anything changes. Otherwise an invalid
    choice for player 2 would leave players 0 and 1 having already played.

    Raises:
        ValueError: wrong number of choices, or a card not in the hand.
    """
    if len(choices) != len(state.players):
        raise ValueError(f"Expected {len(state.players)} choices, got {len(choices)}")

    # zip pairs up the i-th player with the i-th choice.
    for i, (player, card) in enumerate(zip(state.players, choices)):
        if card not in player.hand:
            raise ValueError(f"Player {i} does not have card {card.id} in hand")

    for player, card in zip(state.players, choices):
        player.hand.remove(card)
        player.played.append(card)


# --------------------------------------------------------------------------
# Phase 2 + 3: order, sanctuaries, market
# --------------------------------------------------------------------------


def turn_order(state: GameState) -> list[int]:
    """Player indices, sorted by the id of their most recently played card (ascending).

    The player with the lowest card acts first in the sanctuary and market
    phase. Ids are unique, so there are never ties.

    Example: last played ids [40, 7, 23] -> [1, 2, 0]
    """
    # Sort the indices 0..n-1. `key` tells sorted() what to compare:
    # for index i, the id of the last card in player i's row.
    return sorted(
        range(len(state.players)),
        key=lambda i: state.players[i].played[-1].id,
    )


def needs_sanctuary(player: PlayerState) -> bool:
    """May the player draw sanctuaries after their most recent play?

    True if the last played card has a HIGHER id than the one before it.
    Always False when fewer than 2 cards have been played (round 1).
    """
    if len(player.played) < 2:
        return False
    return player.played[-1].id > player.played[-2].id


def sanctuaries_wanted(player: PlayerState) -> int:
    """How many sanctuaries the player draws: 1 + clue icons in their tableau.

    The tableau = played regions AND kept sanctuaries; the card just played
    counts too.
    """
    return 1 + count("clue", player.played + player.sanctuaries)  # amount of clues


def enough_sanctuaries(state: GameState) -> bool:
    """Does the deck hold enough sanctuaries for everyone who may draw this round?

    True  -> normal rule: everyone draws and chooses SIMULTANEOUSLY
             (draw_all_sanctuaries + keep_sanctuaries), THEN the market phase.
    False -> shortage rule ("Zu wenig Heiligtümer?"): one player after the
             other in turn order draws, keeps one, returns the rest
             immediately and takes a region; then the next player.
    """
    needed = sum(sanctuaries_wanted(p) for p in state.players if needs_sanctuary(p))
    return needed <= len(state.sanctuary_deck)


def draw_sanctuaries(state: GameState, player_index: int) -> list[Sanctuary]:
    """Draw sanctuaries for ONE player and return them as options to choose from.

    Number of cards: sanctuaries_wanted(player). If the deck has fewer cards
    left, the player gets what is there (possibly nothing).

    The drawn cards are removed from the deck. The caller must then pass
    the options and ONE chosen card to keep_sanctuary(), which returns the
    others to the deck.

    Used directly in the shortage case; in the normal case
    draw_all_sanctuaries() calls it for every eligible player.
    """
    wanted = sanctuaries_wanted(state.players[player_index])
    n = min(wanted, len(state.sanctuary_deck))
    return _draw(state.sanctuary_deck, n)


def draw_all_sanctuaries(state: GameState) -> dict[int, list[Sanctuary]]:
    """Normal case: every eligible player draws their sanctuaries at once.

    Returns {player_index: options} for every player with
    needs_sanctuary() == True. Players who may not draw are not in the dict.
    Call only when enough_sanctuaries(state) is True.

    Every player then picks one card from their options WITHOUT seeing the
    others' choices; pass all picks together to keep_sanctuaries().
    """
    return {
        i: draw_sanctuaries(state, i)
        for i in turn_order(state)
        if needs_sanctuary(state.players[i])
    }


def keep_sanctuary(
    state: GameState, player_index: int, options: list[Sanctuary], chosen: Sanctuary
) -> None:
    """The player keeps `chosen`; the other options go back under the deck.

    Args:
        options: the cards returned by draw_sanctuaries() for this player.
        chosen:  the one card from `options` the player keeps.

    The top of the deck is its LAST element (see _draw), so "under the deck"
    means the FRONT of the list. insert(0, card) puts a card there. Those
    cards will only come up again once the rest of the deck has been drawn.

    Raises:
        ValueError: `chosen` is not one of the options.
    """
    if chosen not in options:
        raise ValueError(f"Sanctuary {chosen.id} is not one of the options")

    rest = list(options)  # copy, so the caller's list stays unchanged
    rest.remove(chosen)

    state.players[player_index].sanctuaries.append(chosen)
    for card in rest:
        state.sanctuary_deck.insert(0, card)


def keep_sanctuaries(
    state: GameState,
    options: dict[int, list[Sanctuary]],
    choices: dict[int, Sanctuary],
) -> None:
    """Normal case: apply everyone's sanctuary choice at once.

    Args:
        options: the dict returned by draw_all_sanctuaries().
        choices: {player_index: chosen card}, one entry for every key in `options`.

    All choices are validated before anything changes (like play_cards).

    Raises:
        ValueError: a player is missing from `choices`, or chose a card
            that is not among their options.
    """
    if choices.keys() != options.keys():
        raise ValueError(f"Expected choices for players {sorted(options)}, got {sorted(choices)}")
    for i, chosen in choices.items():
        if chosen not in options[i]:
            raise ValueError(f"Sanctuary {chosen.id} is not one of player {i}'s options")

    for i in options:  # dict keeps insertion order = turn order
        keep_sanctuary(state, i, options[i], choices[i])


def reveal_market(state: GameState) -> None:
    """Turn the market face up – at the start of the market phase.

    Until then (while playing cards and choosing sanctuaries) nobody may see
    it, so nobody can pick a sanctuary with the market in mind.
    Calling it twice does no harm.
    """
    state.market_revealed = True


def take_from_market(state: GameState, player_index: int, card: Region) -> None:
    """Move `card` from the market into the player's hand.

    Raises:
        ValueError: the card is not in the market.
    """
    if card not in state.market:
        raise ValueError(f"Card {card.id} is not in the market")
    state.market.remove(card)
    state.players[player_index].hand.append(card)


# --------------------------------------------------------------------------
# End of round / end of game
# --------------------------------------------------------------------------


def end_round(state: GameState) -> None:
    """Finish the current round and prepare the next one.

    - The leftover market cards are discarded (market becomes empty). They
      go to state.discarded: they never come back, and everyone saw them.
    - state.round goes up by 1.
    - If the NEW round is before the last round, the market is refilled
      with (number of players + 1) cards. In the last round nobody takes
      from the market, so it stays empty. This also ensures the deck is
      large enough even with 6 players.
    """
    state.discarded.extend(state.market)
    state.market.clear()
    state.market_revealed = False  # the new market stays hidden until reveal_market()
    state.round += 1
    if state.round < ROUNDS:
        state.market = _draw(state.region_deck, len(state.players) + 1)


def is_over(state: GameState) -> bool:
    """True once all ROUNDS rounds have been played (state.round > ROUNDS)."""
    return state.round > ROUNDS


def final_scores(state: GameState) -> list[int]:
    """Total score of every player (index = player number).

    For the per-card breakdown, call score_player() directly.
    """
    return [score_player(p.played, p.sanctuaries).total for p in state.players]


# --------------------------------------------------------------------------
# What a single player is allowed to see
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Observation:
    """Everything ONE player knows at a decision point – and nothing more.

    Bots and the terminal UI only ever receive an Observation, never the
    GameState. That guarantees a bot cannot cheat by looking at other
    players' hands or at the order of the decks.

    player_index:        who is looking (index into `played` / `sanctuaries`)
    round:               current round, 1..8
    hand:                my own hand
    played:              every player's row (public: regions are face up)
    sanctuaries:         every player's kept sanctuaries (public)
    market:              the market – EMPTY while it is still hidden
                         (before everyone has played this round)
    region_deck_size:    how many regions are left (but not which)
    sanctuary_deck_size: how many sanctuaries are left (but not which)
    discarded:           market cards nobody took – out of the game for good

    Tuples instead of lists: an Observation is a snapshot and must not be
    changed by whoever receives it.
    """

    player_index: int
    round: int
    hand: tuple[Region, ...]
    played: tuple[tuple[Region, ...], ...]
    sanctuaries: tuple[tuple[Sanctuary, ...], ...]
    market: tuple[Region, ...]
    region_deck_size: int
    sanctuary_deck_size: int
    discarded: tuple[Region, ...] = ()  # last field with a default, so old code still works

    @property
    def my_played(self) -> tuple[Region, ...]:
        return self.played[self.player_index]

    @property
    def my_sanctuaries(self) -> tuple[Sanctuary, ...]:
        return self.sanctuaries[self.player_index]

    def unseen_regions(self) -> list[Region]:
        """All regions this player has NOT seen yet – the cards that can still
        turn up (in the deck, or in another player's hand).

        = all 68 regions − my hand − every row − the visible market − discarded

        Useful for bots: instead of averaging over all 68 regions, average
        over the cards that can actually still come.
        """
        seen = {card.id for card in self.hand}
        seen.update(card.id for row in self.played for card in row)
        seen.update(card.id for card in self.market)
        seen.update(card.id for card in self.discarded)
        return [card for card in all_regions().values() if card.id not in seen]

    def unseen_sanctuaries(self) -> list[Sanctuary]:
        """All sanctuaries that can still be drawn as far as this player knows.

        = all 45 sanctuaries − every sanctuary kept by any player

        (Sanctuaries that someone drew and put back under the deck are only
        known to that player, so they still count as unseen here.)
        """
        kept = {card.id for row in self.sanctuaries for card in row}
        return [card for card in all_sanctuaries().values() if card.id not in kept]

    @property
    def opponents(self) -> list[int]:
        """Indices of all other players, e.g. [0, 2] if I am player 1 of 3.

        Use them with played / sanctuaries:  obs.played[j], obs.sanctuaries[j]
        """
        return [j for j in range(len(self.played)) if j != self.player_index]


def observe(state: GameState, player_index: int) -> Observation:
    """Build the Observation for one player from the full state."""
    return Observation(
        player_index=player_index,
        round=state.round,
        hand=tuple(state.players[player_index].hand),
        played=tuple(tuple(p.played) for p in state.players),
        sanctuaries=tuple(tuple(p.sanctuaries) for p in state.players),
        market=tuple(state.market) if state.market_revealed else (),
        region_deck_size=len(state.region_deck),
        sanctuary_deck_size=len(state.sanctuary_deck),
        discarded=tuple(state.discarded),
    )
