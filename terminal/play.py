"""Draft a Squad against Bots: uv run python -m terminal.play --bots 3

This only shows views and submits actions. Every rule lives in game/engine.py.
"""

import argparse
import random
import time
from collections.abc import Sequence

from data.pool import load_pool
from game.bots import choose_action
from game.closest_guess import Question
from game.engine import MAX_PLAYERS, MIN_PLAYERS, Action, Claim, Game, Guess, InvalidAction, View
from game.footballer import Footballer
from game.sample_pool import SAMPLE_POOL

YOU = "You"
MYSTERY = "??? (Mystery Footballer)"
# How long a Bot takes to answer in a Contest. The earlier of two equal guesses wins.
BOT_THINKING_SECONDS = (2.0, 10.0)


def describe(footballer: Footballer) -> str:
    return f"{footballer.name} ({footballer.overall})"


def show_board(view: View) -> None:
    print(f"\nRound {view.round} of {len(view.position_order)}: {view.position}")
    for place in view.board:
        print(f"  {place.number}. {place.clue.text if place.clue else MYSTERY}")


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
    """Ask until the engine accepts a Claim, or stop if you skip."""
    while answer := input("Claim a number (Enter to skip): ").strip():
        try:
            game.submit(YOU, Claim(int(answer)))
            return
        except InvalidAction as problem:
            print(f"  {problem}.")
        except ValueError:
            print("  Type a number from the Board.")


def ask_guess(question: Question) -> int | None:
    """Ask until you give a whole number in the range, or None if you skip."""
    while answer := input(f"Your guess ({question.low} to {question.high}, Enter to skip): "):
        try:
            guess = int(answer.strip())
        except ValueError:
            print("  Type a whole number.")
            continue
        if question.low <= guess <= question.high:
            return guess
        print(f"  Guess from {question.low} to {question.high}.")
    return None


def play_contests(game: Game, bots: list[str], bot_rng: random.Random) -> None:
    """Collect every guess, then submit them fastest first, as a server would receive them."""
    answers: list[tuple[float, str, Action]] = []
    for bot in bots:
        if action := choose_action(game.view(bot), bot_rng):
            answers.append((bot_rng.uniform(*BOT_THINKING_SECONDS), bot, action))
    view = game.view(YOU)
    if view.contest:
        rivals = ", ".join(p for p in view.contest.players if p != YOU)
        print(f"\nContest for number {view.contest.number} against {rivals}")
        print(f"  {view.contest.question.text}")
        started = time.monotonic()
        if (guess := ask_guess(view.contest.question)) is not None:
            answers.append((time.monotonic() - started, YOU, Guess(guess)))
    else:
        print("\nOther Players are settling a Contest.")
    for _, player, action in sorted(answers, key=lambda answer: answer[0]):
        game.submit(player, action)
    if game.view(YOU).step == "contest":  # someone skipped
        game.time_up()


def play(bots: list[str], pool: Sequence[Footballer], seed: int) -> None:
    game = Game.start([YOU, *bots], pool, seed)
    # Separate from the engine's generator, so Bots can't affect its randomness.
    bot_rng = random.Random(f"bots {seed}")
    print(f"Seed {seed}. Positions: {', '.join(game.view(YOU).position_order)}")

    while (view := game.view(YOU)).step != "finished":
        if view.step == "claim":
            show_board(view)
            for bot in bots:
                if action := choose_action(game.view(bot), bot_rng):
                    game.submit(bot, action)
            submit_your_claim(game)
            if game.view(YOU).step == "claim":  # you skipped
                game.time_up()
        elif view.step == "contest":
            play_contests(game, bots, bot_rng)
        else:
            show_reveal(view)
            input("Press Enter to continue ")
            game.time_up()

    print("\nFinal Squads")
    show_squads(game.view(YOU))


def main() -> None:
    parser = argparse.ArgumentParser(description="Draft a Squad against Bots.")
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
