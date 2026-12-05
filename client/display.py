HANGMAN = [
    """
  +---+
  |   |
      |
      |
      |
      |
=========""",
    """
  +---+
  |   |
  O   |
      |
      |
      |
=========""",
    """
  +---+
  |   |
  O   |
  |   |
      |
      |
=========""",
    """
  +---+
  |   |
  O   |
 /|   |
      |
      |
=========""",
    """
  +---+
  |   |
  O   |
 /|\\  |
      |
      |
=========""",
    """
  +---+
  |   |
  O   |
 /|\\  |
 /    |
      |
=========""",
    """
  +---+
  |   |
  O   |
 /|\\  |
 / \\  |
      |
=========""",
]


def title(text: str):
    print(f"\n=== {text} ===")


def show_error(response):
    print(f"Server error {response.code}: {response.meaning}")

    if response.get("Message"):
        print(f"  {response.get('Message')}")


def show_status(board: list, guessed: list, lives: int, max_lives: int):
    """Draw the hangman, the word so far, lives and guessed letters."""

    # Pick a drawing based on how many lives are gone.
    wrong = max_lives - lives
    stage = wrong * 6 // max_lives
    print(HANGMAN[stage])

    print(f"Word:    {' '.join(board)}")
    print(f"Lives:   {lives}/{max_lives}")
    print(f"Guessed: {' '.join(sorted(guessed))}")


def show_other_guess(message):
    """Show another player's guess without giving away the letter."""

    guesser = message.get("Guesser", {})
    name = guesser.get("Name", message.get("Player", "Someone"))
    lives = guesser.get("Life", message.get("Lives", "?"))
    state = message.get("State", "InProgress")
    if guesser.get("WordGuessed"):
        state = "Won"
    elif isinstance(lives, int) and lives <= 0:
        state = "Lost"
    correct = guesser.get("LetterValid", message.get("Correct") == "True")

    if state == "Won":
        print(f"\n>> {name} guessed the word!")
    elif state == "Lost":
        print(f"\n>> {name} ran out of lives.")
    elif correct:
        print(f"\n>> {name} guessed a letter right ({lives} lives left)")
    else:
        print(f"\n>> {name} guessed wrong ({lives} lives left)")