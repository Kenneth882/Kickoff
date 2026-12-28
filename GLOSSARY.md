# Kickoff

A multiplayer party game where friends draft squads of real footballers and watch them play a simulated tournament.

## Language

### People and places

**Player**:
A seat in a Game, held by a human or a Bot.
_Avoid_: User, participant; never use for a Footballer

**Bot**:
A Player controlled by the computer, added by the Host in the lobby.
_Avoid_: AI player, CPU

**Host**:
The human Player who currently controls a Room's settings, start and rematch.
_Avoid_: Owner, admin

**Room**:
The place Players gather, identified by a 4-letter code. It outlives any one Game, so a rematch is a new Game in the same Room.
_Avoid_: Lobby (only the waiting phase of a Room), session

### The draft

**Game**:
One complete playthrough, from the first draft round to the awards.
_Avoid_: Match, session

**Footballer**:
A real-world footballer who can be drafted. Each appears on at most one Board per Game.
_Avoid_: Player, card

**Pool**:
All the Footballers available to appear on Boards in a Game.
_Avoid_: Deck, dataset

**Round**:
One step of the draft, in which every Player fills the same Position.
_Avoid_: Turn

**Position**:
One of the 11 places in the fixed 4-3-3 that every Squad fills.
_Avoid_: Slot, role

**Board**:
The Footballers offered to every Player at the same time in a Round, one more than the number of Players.
_Avoid_: Hand, deal

**Clue**:
A short fact about a Footballer on the Board, shown before the Reveal in place of his name and full ratings.
_Avoid_: Hint (that is a Perk)

**Mystery Footballer**:
The one Footballer on each Board who has no Clue.

**Claim**:
A Player's secret choice of the one Footballer they want from the Board.
_Avoid_: Bid, vote

**Contest**:
A Minigame between every Player who Claimed the same Footballer; the winner gets him.
_Avoid_: Duel, clash

**Pick**:
The Footballer a Player ends a Round with, whether by an unopposed Claim, a Contest, a random leftover or a Steal.
_Avoid_: Choice, selection

**Reveal**:
The moment in a Round when every Footballer on the Board is named and rated, and every Player's Pick is shown.

**Steal**:
A once-per-Game attempt to swap a Pick with another Player's Pick from the same Round, decided by a Penalty. It is blocked, and kept, if either Pick has already moved that Round.
_Avoid_: Trade, swap

**Perk**:
A single-use advantage a Player holds: a Peek or a Hint.
_Avoid_: Power-up, boost

**Peek**:
A Perk that shows its user a second Clue about one Footballer on the Board.

**Hint**:
A Perk that narrows the possible range in Closest Guess for its user.
_Avoid_: Clue

**Squad**:
The 11 Footballers a Player has drafted.
_Avoid_: Team, roster

### Minigames

**Minigame**:
A short competition that settles a Contest or a Steal.
_Avoid_: Trivia round

**Closest Guess**:
The Minigame for Contests: each Player guesses a number about the Footballer, and the nearest wins.

**Penalty**:
The Minigame for Steals: the thief picks where to shoot and the victim picks where to dive.

### The tournament

**Match**:
One simulated fixture between two Squads.
_Avoid_: Game

**Tournament**:
All the Matches played between the Squads in a Game.
_Avoid_: League, season

**Matchday**:
One step of the Tournament, in which every Squad plays one Match, except that one sits out when the number of Players is odd.
_Avoid_: Round (that is the draft)

**Table**:
The Squads in order of points, then goal difference, then goals scored, then a Shootout.
_Avoid_: Standings, leaderboard

**Shootout**:
The random tiebreak between Squads still level in the Table after the last Matchday. Nobody plays it.
_Avoid_: Penalty (that is the Minigame for Steals)
