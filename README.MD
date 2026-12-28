# Kickoff

A multiplayer soccer party draft game for the browser. 2–8 friends join a room by code, build squads by competing over mystery footballers, then watch their teams play a simulated tournament. A full game takes 10–15 minutes and works on phones.

> **Status:** early. You can play a whole Game in the terminal: draft real footballers from clues, steal picks with a penalty, then watch your Squad play a simulated tournament. This README is also the project scope and roadmap.

## How a game works

1. **Lobby:** the host creates a room and shares a 4-letter code. Others join with a nickname. No account is needed.
2. **Draft (11 rounds):** each round fills one position in a 4-3-3. Everyone sees the same board of footballers, with names and ratings hidden behind one clue each, and secretly claims one. If several players claim the same footballer, they play a minigame for him, and the losers get a random leftover and a random perk.
3. **Steals:** each player has one steal per game, used after a round's reveal to try to swap their pick for someone else's. A penalty shootout kick decides it.
4. **Tournament:** squads play a simulated round-robin, shown live one matchday at a time.
5. **Awards:** final table, a winner, and an AI pundit's grade and roast for every squad.

## Features

### Version 1

- Rooms by code for 2–8 players, with the host controlling start and rematch
- Shared-board draft rounds with clues, secret claims and one steal per player
- Two minigames: Closest Guess for contested claims, Penalty for steals
- Two perks: Peek (a second clue) and Hint (a narrower guess). Everyone starts with one of each and can hold three
- Bots that fill empty seats, playing with only what a human can see
- Match simulator driven by squad ratings
- LLM-generated squad grades
- Reconnecting to a game after a dropped connection
- Mobile-first interface
- Tests on the game logic, CI on each push, and a deployed link

### Not in version 1

- Accounts, friends lists and saved leagues
- Public matchmaking with strangers
- Auctions and more minigames, such as Who Is He? and Higher or Lower (designed for, not built)
- Chemistry and formation choices
- Difficulty and pool modes (see stretch goals)
- Real-time match visuals

## Tech stack

| Layer | Choice |
|---|---|
| Backend | Python, FastAPI with WebSockets |
| Live room state | In memory at first, Redis later |
| Database | PostgreSQL for finished games and shareable results; live play never depends on it |
| Front end | React with TypeScript |
| Player data | EA FC 27 men's ratings, filtered to 80 overall and up (about 510 footballers), plus FC 26 reputation scores for fame and Transfermarkt facts for clues. Footballers are rated at their peak, and 87 legends and recent retirees are mixed in |
| Pundit | An LLM API |

## Architecture

- **The server owns the game.** Clients send only choices ("I claim footballer 2"). The server validates them and broadcasts the new state. Hidden names and ratings are never sent to the browser before the reveal.
- **The room is a state machine:** lobby → claim → contest → reveal → steal → penalty → next round → tournament → awards.
- **Minigames are plug-ins.** Each one implements three steps: set up, collect choices, resolve. It also says what a Hint does in it, if anything. Closest Guess and Penalty are the first, so auctions or Who Is He? can be added later without touching the room or timer code.
- **The game logic is a pure Python package** with no networking in it, so bots, tests and the server all use the same code.

### Planned layout

```
kickoff/
├── game/        # pure game logic: draft, minigames, steals, perks, simulator, bots
├── terminal/    # play in the terminal
├── server/      # FastAPI app, WebSocket handlers, room manager
├── web/         # React front end
├── data/        # player dataset and cleaning scripts
├── datasets/    # raw Kaggle downloads, not in git
├── tests/       # unit tests for the game package
├── docs/adr/    # decision records
├── GLOSSARY.md  # shared terms
└── README.MD
```

## AI components

- **Match simulator:** goals are drawn from a Poisson model based on each squad's attack and defence ratings. It is tuned by running 10,000 simulated games, so better squads win more often but upsets still happen. Forwards count most in attack, defenders and the goalkeeper in defence, and midfielders in both.
- **Draft bots:** rule-based in version 1. They claim from the clues with some randomness, and make guesses with a realistic error.
- **LLM pundit:** takes each squad and its results, and returns a grade and a short roast. All grades are generated in one call at the end of the game. If it fails or takes over 15 seconds, pre-written lines are shown instead.
- **Stretch goal:** bots that learn pick and steal strategy from thousands of simulated drafts.

## Roadmap

Planned at about 5–10 hours a week. The order matters more than the dates: the online build starts only once the terminal version is fun.

| Step | Deliverable | Main skill |
|---|---|---|
| 1 | Footballer dataset cleaned, clues generated from it | Data wrangling |
| 2 | Full game in the terminal against bots, with tests | Design, testing |
| – | **Fun check: change the rules here while it's cheap** | Product iteration |
| 3 | Match simulator tuned to the win-rate targets | Probability, simulation |
| 4 | Live rooms, timers and reconnecting | WebSockets, server state |
| 5 | Phone interface | Front end |
| 6 | Pundit, saved results, deployment and load test | LLM integration, shipping |

If time runs short, perks are cut first, then the pundit.

### Progress

- [ ] Footballer dataset and clues
- [ ] Terminal game against bots
- [ ] Fun check
- [ ] Match simulator tuning
- [ ] Live rooms, timers and reconnecting
- [ ] Phone interface
- [ ] Pundit and saved results
- [ ] Deployment and load test

## Success criteria

- Four people on phones can finish a game with no instructions and no crashes.
- A player who drops can rejoin within the same round.
- In simulation, the top-rated squad wins the tournament about 65% of the time with 2 players, 45% with 4 and 35% with 8. These are starting targets, to be adjusted from playtest feedback.
- The server handles 50 rooms at once in a load test.
- The playtest group asks for a rematch.

## Risks

| Risk | Plan |
|---|---|
| Edge cases in live rooms (disconnects, double clicks, the host leaving) | Step 4 covers these before the phone interface is built |
| 11 rounds may drag | Cut to 7-a-side or shorten timers after playtesting |
| Steals feel unfair | Limit them to certain rounds, or give the victim a replacement pick |
| LLM cost and delay | One call at the end, with the table shown while it loads |
| Real player names | Fine for a portfolio project, but needs a proper look before charging money |

## Stretch goals

- More minigames: Who Is He?, Higher or Lower, and auctions
- Clue difficulty: easy (overall rating, club), pro (niche facts), normal (a mix)
- Pool modes: star (only world-famous footballers) and prime (footballers at their absolute best)
- More Kaggle datasets, for richer clues and a larger pool
- Chemistry bonuses for shared club or nation
- Accounts, saved leagues and a season mode
- Themed drafts, such as legends or one league only
- A fighter-roster version built on the same room code

## Getting started

You need [uv](https://docs.astral.sh/uv/), which installs everything else.

```
uv run python -m terminal.play --sample   # play with a small made-up Pool
uv run python -m terminal.play --bots 3   # play with real footballers against 1 to 7 Bots
uv run pytest                             # run the tests
uv run mypy                               # check the types
```

Real footballers need the list below to be built first. Add `--seed 42` to replay a Game; a seed only gives the same Game with the same list.

### Building the real footballer list

1. Download the three datasets from Kaggle and put these files in `datasets/`:

   | Dataset | File in the download | Save as |
   |---|---|---|
   | [FC 27 ratings](https://www.kaggle.com/datasets/mikedpad/ea-sports-fc27-player-ratings) | `players.csv` | `players.csv` |
   | [FC 26 player data](https://www.kaggle.com/datasets/rovnez/fc-26-fifa-26-player-data) | `FC26_20250921.csv` | `FC26_20250921.csv` |
   | [Transfermarkt](https://www.kaggle.com/datasets/davidcariboo/player-scores) | `players.csv` | `transfermrkrplayers.csv` |
   | Transfermarkt | `transfers.csv` | `transfers.csv` |

2. Run `uv run python -m data.build_footballers`, which writes `data/footballers.json` and reports how many footballers each position has.
