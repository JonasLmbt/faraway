# Faraway – rules engine, bots and an online table

A hobby project to get back into Python: the card game **Faraway** rebuilt as a
Python rules engine, a set of bots that try to play it as well as possible, and
a small website where friends and bots sit at the same table.

> **Unofficial fan project.** Faraway is a game by Johannes Goupy and Corentin
> Lebrat, published by Catch Up Games. This repository is not affiliated with
> them. It is meant for learning and for playing with people who own the game –
> if you like it, buy the real thing.

- **Play online:** https://faraway.lmbt.app – create a room, share the code,
  add bots. It starts as a terminal (type `help`); the icon in the top right
  turns it into a wooden table and back at any time.
- **Play locally:** `python -m faraway` in your terminal, against bots.

## The game in 30 seconds

Everyone plays 8 region cards in a row, one per round. A card played *higher*
than your previous one earns a sanctuary. After each round you pick a new card
from a market – lower numbers pick first. The twist: the row is scored
**backwards**, from the last card to the first, and each card only sees the
cards played *after* it. So the cards you play late decide what your early
cards are worth. Full rules: the **i** icon on the website, or `rules` in the
terminal.

## What's in here

```
cards.xlsx                     all 68 regions and 45 sanctuaries as data
src/faraway/
  cards.py                     card types and the loader for cards.xlsx
  scoring.py                   final scoring (right to left)
  game.py                      game state, rounds, sanctuaries, market;
                               Observation = what one player may see
  runner.py                    plays a game with any mix of bots
  cli.py                       play in the terminal (English/German)
  arena.py                     bots against bots, with statistics
  replay.py                    record games and play them back step by step
  opening.py                   which card is the best first card?
  explain.py                   replay a game and show why the bots chose what they chose
  bots/
    random_bot.py              plays at random
    greedy_bot.py              takes what scores most right now
    mean_bot.py                plays low cards to pick first and takes what the others want
    heuristic/                 estimates the final score, split into readable parts (see below)
    montecarlo/                the strongest bot: simulates the rest of the game (see below)
    registry.py                all bots in one place (arena + website)
  web/                         Starlette + WebSockets server and the browser client
tests/                         pytest, one file per module
deploy/                        Dockerfile, docker-compose, nginx, deploy script
results/                       measurement output (opening ranking)
```

## The bots

| bot       | idea | wins in a 3-player game against the other two |
|-----------|------|------|
| random    | baseline | – |
| greedy    | maximise the current score | 15 % |
| mean      | play low, take the card the next player wants | 14 % |
| heuristic | estimate the **final** score of every option | 71 % |

The **Monte Carlo bot** (`src/faraway/bots/montecarlo/`) is the strongest one. It
deals the hidden cards at random, plays every promising option to the end in
many such imagined games, and takes the one with the best average. With 0.6
seconds per move it wins about 65 % of 3-player games against two heuristic bots
(33 % would be equal strength). It is much slower than the others: use few games
in the arena, e.g. `--bots heuristic,montecarlo --games 20 --jobs 8`.

The heuristic bot (`src/faraway/bots/heuristic/`) is written to be read, in this order:

1. `outlook.py` – what can still come? Averages over the cards nobody has seen
   yet, how many sanctuaries I will probably still get (a quick simulation
   over card numbers), how many sanctuaries I can choose from (clue icons).
2. `probability.py` – how likely is a requirement like "needs 3 stones" to be
   met at the end? (Poisson distribution, capped by what is left.)
3. `estimate.py` – expected points of a card and of a whole row.
4. `opening_book.py` – precomputed value of every card as the first card.
5. `bot.py` – the three decisions, each value split into named parts
   (`final_estimate`, `sanctuary`, `future_sanctuaries`, `market`, `opening`).

Every change is measured in the arena before it stays. Ideas that did *not*
help are kept in the code with weight 0 and a note, so they can be tried again.

### Why did the bot do that?

```powershell
python -m faraway.explain --seed 4711 --player 3            # every decision of player 3
python -m faraway.explain --seed 4711 --player 3 --round 7  # only round 7
```

prints every option the bot considered with its value, the parts it is made
of, and which cards of the row gain how many points from it
(`points: itself +2.0 · 42 +4.6` – the card is worth little on its own, but
makes card 42 much better). On the website the same appears after a game:
`why N` in the terminal, or the **Why?** button next to a bot at the table.

### Watch the bots play

The website has an arena (`/arena`): choose the bots, let them play, and open any
game – the highest score, the lowest, the closest – to follow it move by move with
all hands open and the bots' reasons. On your own computer it runs the same way,
with more CPU cores: `python -m faraway.web`, then http://127.0.0.1:8095/arena.

`/bots` explains how every bot works and shows its all-time statistics, including
the best game ever. Set `FARAWAY_DATA` to a folder to keep them across restarts.

## Getting started

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1          # Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

```powershell
python -m faraway                                     # play in the terminal (--lang de, --bots 3, --watch)
python -m faraway.web                                 # website on http://127.0.0.1:8095
python -m faraway.arena --bots greedy,heuristic,mean --games 300 --jobs 8
python -m faraway.opening --games 300 --jobs 8        # rank all opening cards
python -m faraway.opening --save-book --jobs 8        # rebuild the heuristic bot's opening book
```

The opening book belongs to one version of the heuristic bot: whenever its
code changes, the arena reports the book as outdated and the bot ignores it
until it is rebuilt.

Adding a bot: write a class with `choose_region_to_play`, `choose_sanctuary`
and `choose_from_market` (see `bots/base.py`), add one line to
`bots/registry.py`, and it shows up in the arena and on the website.

## Deployment

The website runs in a Docker container behind nginx and a Cloudflare tunnel;
`deploy/deploy.ps1` copies the source to the server and rebuilds the container.
Rooms live in memory – a restart ends running games.

## Roadmap

- Endgame search: in the last rounds, compute the best order of the remaining cards exactly.
- Market choice that also values clue icons and completing colour sets.
- Search-based bot (ISMCTS) and a learned evaluation.
