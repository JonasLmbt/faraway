"""MonteCarloBot – a bot that TRIES OUT its options instead of calculating them.

The idea in one sentence
------------------------
HeuristicBot estimates with formulas what a card will be worth at the end.
MonteCarloBot plays the card, plays the rest of the game many times, and
looks at the points it really got.

("Monte Carlo" is named after the casino: the method uses many random
experiments to answer a question that is too hard to calculate exactly.)

A small example
---------------
I hold 12, 40 and 55. The bot imagines a possible "world": it deals the cards
I cannot see at random to the other players, the market and the decks. In
this one world it plays the game to the end three times:

                 play 12    play 40    play 55
    world 1         58         63         60
    world 2         71         70         62
    world 3         49         61         55
    ...            ...        ...        ...
    average         59         65         59      -> play 40

A single world says little (in world 2, 12 was the best card). The average
over many worlds is what counts.

The parts – read them in this order
-----------------------------------
    worlds.py      WHAT COULD THE HIDDEN CARDS BE?
                   Turns an Observation (what I see) into a complete GameState
                   by dealing all unseen cards at random.

    playout.py     HOW DOES THE GAME END?
                   Plays one option in such a world and lets heuristic bots
                   play the rest of the game.

    bot.py         THE DECISIONS
                   MonteCarloBot: repeats this for every option in many
                   worlds and takes the option with the best average.

Each file only uses the ones above it, so you can read top to bottom.

Why the bot does not cheat
--------------------------
It only ever receives an Observation, like every other bot. The hands and
decks it plays with are GUESSED – it never sees the real ones.
"""

from faraway.bots.montecarlo.bot import MonteCarloBot
from faraway.bots.montecarlo.playout import play_to_end
from faraway.bots.montecarlo.worlds import copy_state, imagine_world

__all__ = ["MonteCarloBot", "copy_state", "imagine_world", "play_to_end"]
