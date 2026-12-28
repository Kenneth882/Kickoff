"""Play a Game against Bots: uv run python -m terminal.play --bots 3

This only shows views and submits actions. Every rule lives in game/engine.py.
"""

import argparse
import random
import time
from collections.abc import Sequence

from data.pool import load_pool
from game.actions import DIRECTIONS
from game.bots import choose_action
from game.engine import (
    MAX_PLAYERS,
    MIN_PLAYERS,
    Action,
    Aim,
    Claim,
    Direction,
    Game,
    Guess,
    Hint,
    InvalidAction,
    Pass,
    Peek,
    Perk,
    SettledSteal,
    Steal,
    TournamentView,
    View,
)
from game.footballer import Footballer
from game.sample_pool import SAMPLE_POOL

YOU = "You"
MYSTERY = "??? (Mystery Footballer)"
# How long a Bot takes to answer in a Contest. The earlier of two equal guesses wins.
BOT_THINKING_SECONDS = (2.0, 10.0)


def describe(footballer: Footballer) -> str:
    return f"{footballer.name} ({footballer.overall})"


def describe_perks(perks: Sequence[Perk]) -> str:
    return ", ".join(perk.capitalize() for perk in perks) or "none"


def show_board(view: View) -> None:
    print(f"\nRound {view.round} of {len(view.position_order)}: {view.position}")
    for place in view.board:
        print(f"  {place.number}. {place.clue.text if place.clue else MYSTERY}")
    print(f"Your Perks: {describe_perks(view.my_perks)}")


def show_reveal(view: View) -> None:
    print("\nThe Reveal")
    picked_by = {pick.id: player for player, pick in view.picks.items()}
    for place in view.board:
        if place.footballer:
            player = picked_by.get(place.footballer.id, "nobody")
            print(f"  {place.number}. {describe(place.footballer):<32} {player}")


def show_squads(view: View) -> None:
    for player, squad in view.squads.items():
        average = sum(f.overall for f in squad) / len(squad)
        print(f"\n{player} (average {average:.1f})")
        for position, footballer in zip(view.position_order, squad):
            print(f"  {position:<4} {describe(footballer)}")


def submit_your_claim(game: Game) -> None:
    """Ask until the engine accepts a Claim, or stop if you skip. You can Peek first."""
    while True:
        can_peek = any(place.can_peek for place in game.view(YOU).board)
        peek_help = ", p and a number to Peek" if can_peek else ""
        answer = input(f"Claim a number (Enter to skip{peek_help}): ").strip().lower()
        if not answer:
            return
        peeking = answer.startswith("p")
        try:
            number = int(answer.removeprefix("p"))
        except ValueError:
            print("  Type a number from the Board.")
            continue
        try:
            game.submit(YOU, Peek(number) if peeking else Claim(number))
        except InvalidAction as problem:
            print(f"  {problem}.")
            continue
        if not peeking:
            return
        print(f"  Only you see this. {number}. {game.view(YOU).board[number - 1].peeked[-1].text}")


def ask_guess(game: Game) -> int | None:
    """Ask until you give a whole number in your range, or None if you skip. You can Hint first."""
    while True:
        view = game.view(YOU)
        assert view.contest
        question = view.contest.question
        hint_help = ", h to use a Hint" if view.can_hint else ""
        answer = input(
            f"Your guess ({question.low} to {question.high}, Enter to skip{hint_help}): "
        ).strip().lower()
        if not answer:
            return None
        if answer == "h":
            try:
                game.submit(YOU, Hint())
            except InvalidAction as problem:
                print(f"  {problem}.")
            continue
        try:
            guess = int(answer)
        except ValueError:
            print("  Type a whole number.")
            continue
        if question.low <= guess <= question.high:
            return guess
        print(f"  Guess from {question.low} to {question.high}.")


def play_contests(game: Game, bots: list[str], bot_rng: random.Random) -> None:
    """Collect every guess, then submit them fastest first, as a server would receive them."""
    answers: list[tuple[float, str, Action]] = []
    for bot in bots:
        # A Hint counts at once. Only the guess waits for its turn.
        while isinstance(action := choose_action(game.view(bot), bot_rng), Hint):
            game.submit(bot, action)
        if action:
            answers.append((bot_rng.uniform(*BOT_THINKING_SECONDS), bot, action))
    view = game.view(YOU)
    if view.contest:
        rivals = ", ".join(p for p in view.contest.players if p != YOU)
        print(f"\nContest for number {view.contest.number} against {rivals}")
        print(f"  {view.contest.question.text}")
        started = time.monotonic()
        if (guess := ask_guess(game)) is not None:
            answers.append((time.monotonic() - started, YOU, Guess(guess)))
    else:
        print("\nOther Players are settling a Contest.")
    perks_before = len(game.view(YOU).my_perks)
    for _, player, action in sorted(answers, key=lambda answer: answer[0]):
        game.submit(player, action)
    if game.view(YOU).step == "contest":  # someone skipped
        game.time_up()
    if earned := game.view(YOU).my_perks[perks_before:]:
        print(f"\nYou lost the Contest, but earned a Perk: {describe_perks(earned)}")


def ask_steal(view: View) -> Steal | Pass:
    """Ask until you choose another Player by number, or pass."""
    others = [player for player in view.squads if player != YOU]
    print(f"\nYou can Steal once per Game. Your Pick: {describe(view.picks[YOU])}")
    for number, player in enumerate(others, start=1):
        print(f"  {number}. {player:<8} {describe(view.picks[player])}")
    while True:
        answer = input("Steal from a number (Enter to pass): ").strip()
        if not answer:
            return Pass()
        if answer in map(str, range(1, len(others) + 1)):
            return Steal(others[int(answer) - 1])
        print(f"  Type a number from 1 to {len(others)}.")


def ask_direction(view: View) -> Direction | None:
    """Ask until you choose a direction, or None if you skip."""
    assert view.penalty
    if view.penalty.thief == YOU:
        print(f"\nPenalty! You are shooting against {view.penalty.victim}.")
    else:
        print(f"\nPenalty! {view.penalty.thief} is trying to Steal your Pick. You are diving.")
    while True:
        answer = input("l, m or r for left, middle or right (Enter for random): ").strip().lower()
        if not answer:
            return None
        for direction in DIRECTIONS:
            if answer in (direction, direction[0]):
                return direction
        print("  Type l, m or r.")


def show_steal(steal: SettledSteal, view: View) -> None:
    print(f"\n{steal.thief} tried to Steal from {steal.victim}.")
    if steal.outcome == "blocked":
        print("  Blocked: one of their Picks had already moved. The Steal is kept.")
        return
    print(f"  Shot {steal.shot}, dived {steal.dive}: {steal.outcome}!")
    if steal.outcome == "goal":
        # Neither Pick can move again this Round, so these are still theirs.
        for player in (steal.thief, steal.victim):
            print(f"  {player} now: {describe(view.squads[player][-1])}")


def play_steals(game: Game, bots: list[str], bot_rng: random.Random) -> None:
    """Collect every choice, then play the Penalties one at a time."""
    for bot in bots:
        if action := choose_action(game.view(bot), bot_rng):
            game.submit(bot, action)
    # If you have no Steal left, the Bots' choices have already ended the step.
    if game.view(YOU).step == "steal":
        game.submit(YOU, ask_steal(game.view(YOU)))

    while (view := game.view(YOU)).step == "penalty":
        already_shown = len(view.steals)
        # Everyone chooses before anything is submitted: the last choice starts the next Penalty.
        aims = [(bot, choose_action(game.view(bot), bot_rng)) for bot in bots]
        your_direction = ask_direction(view) if view.penalty else None
        for bot, aim in aims:
            if aim:
                game.submit(bot, aim)
        if your_direction:
            game.submit(YOU, Aim(your_direction))
        elif view.penalty:  # you skipped
            game.time_up()
        view = game.view(YOU)
        for steal in view.steals[already_shown:]:
            show_steal(steal, view)


def show_matchday(tournament: TournamentView) -> None:
    latest = tournament.matchdays[-1]
    print(f"\nMatchday {len(tournament.matchdays)} of {tournament.total_matchdays}")
    for result in latest.results:
        (one, other), (goals, other_goals) = result.players, result.goals
        print(f"  {one:>8} {goals}-{other_goals} {other}")
    if latest.sits_out:
        print(f"  Sitting out: {latest.sits_out}")


def show_table(tournament: TournamentView) -> None:
    print("\n               P  W  D  L  GF  GA  GD  Pts")
    for place, row in enumerate(tournament.table, start=1):
        print(
            f"  {place}. {row.player:<8} {row.played:>2} {row.won:>2} {row.drawn:>2} {row.lost:>2}"
            f" {row.goals_for:>3} {row.goals_against:>3} {row.goal_difference:>+3} {row.points:>4}"
        )
    for shootout in tournament.shootouts:
        print(f"  Level, so decided by a Shootout: {', '.join(shootout)}")


def play(bots: list[str], pool: Sequence[Footballer], seed: int) -> None:
    game = Game.start([YOU, *bots], pool, seed)
    # Separate from the engine's generator, so Bots can't affect its randomness.
    bot_rng = random.Random(f"bots {seed}")
    print(f"Seed {seed}. Positions: {', '.join(game.view(YOU).position_order)}")

    while (view := game.view(YOU)).step != "finished":
        if view.step == "claim":
            show_board(view)
            for bot in bots:
                while action := choose_action(game.view(bot), bot_rng):
                    game.submit(bot, action)
            submit_your_claim(game)
            if game.view(YOU).step == "claim":  # you skipped
                game.time_up()
        elif view.step == "contest":
            play_contests(game, bots, bot_rng)
        elif view.step == "steal":
            play_steals(game, bots, bot_rng)
        elif view.tournament:
            show_matchday(view.tournament)
            input("Press Enter to continue ")
            game.time_up()
        else:
            show_reveal(view)
            input("Press Enter to continue ")
            game.time_up()

    assert view.tournament
    print("\nFinal Squads")
    show_squads(view)
    print("\nFinal table")
    show_table(view.tournament)
    print(f"\nThe winner: {view.tournament.winner}!")


def main() -> None:
    parser = argparse.ArgumentParser(description="Play a Game against Bots.")
    bot_counts = range(MIN_PLAYERS - 1, MAX_PLAYERS)
    parser.add_argument("--bots", type=int, default=3, choices=bot_counts, help="default: 3")
    parser.add_argument("--seed", type=int, help="replay a Game by its seed")
    parser.add_argument("--sample", action="store_true", help="use a small made-up Pool")
    args = parser.parse_args()
    try:
        pool = SAMPLE_POOL if args.sample else load_pool()
    except FileNotFoundError:
        parser.exit(
            1,
            "The Pool hasn't been built yet. See the README to build it with\n"
            "  uv run python -m data.build_footballers\n"
            "or add --sample to play with made-up Footballers.\n",
        )
    seed = random.randrange(1_000_000) if args.seed is None else args.seed
    try:
        play([f"Bot {n}" for n in range(1, args.bots + 1)], pool, seed)
    except (EOFError, KeyboardInterrupt):
        print("\nGame abandoned.")


if __name__ == "__main__":
    main()
