"""Run the placement resource finder in a terminal."""

import argparse
import sys
from pathlib import Path

from p22.dialogue import Assistant, HELP
from p22.memory import Session
from p22.retrieval import ResourceIndex

DEFAULT_CATALOGUE = Path(__file__).resolve().parent.parent / "data" / "resources.json"


def main(argv=None):
    parser = argparse.ArgumentParser(description="P22 Placement Preparation Resource Finder")
    parser.add_argument("--catalogue", type=Path, default=DEFAULT_CATALOGUE)
    args = parser.parse_args(argv)
    try:
        index = ResourceIndex(args.catalogue)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Could not load the resource catalogue: {error}", file=sys.stderr)
        return 2

    assistant = Assistant(index, Session())
    print("P22 Placement Preparation Resource Finder")
    print(HELP)
    while True:
        try:
            message = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nSession closed.")
            return 0
        if message.strip().casefold() == "/quit":
            print("Session closed.")
            return 0
        print(assistant.respond(message))


if __name__ == "__main__":
    raise SystemExit(main())
