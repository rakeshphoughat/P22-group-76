"""Run the placement resource finder in a terminal."""

import argparse
import os
import sys
from pathlib import Path

from p22.dialogue import Assistant, HELP
from p22.memory import Session
from p22.retrieval import ResourceIndex
from p22.storage import PlacementDatabase

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CATALOGUE = ROOT / "data" / "resources.json"
DEFAULT_DB = ROOT / "data" / "p22.db"


def main(argv=None):
    parser = argparse.ArgumentParser(description="P22 Placement Preparation Resource Finder")
    parser.add_argument("--catalogue", type=Path, default=DEFAULT_CATALOGUE)
    parser.add_argument(
        "--db",
        type=str,
        default=os.getenv("P22_DB_PATH", str(DEFAULT_DB)),
        help="SQLite database path for resources and student goals (or ':memory:').",
    )
    parser.add_argument(
        "--profile",
        type=str,
        default="default",
        help="Student profile identifier stored in SQLite.",
    )
    parser.add_argument(
        "--faiss-index",
        type=Path,
        default=None,
        help="Optional path to persist the FAISS vector index file.",
    )
    args = parser.parse_args(argv)

    db = None
    try:
        db = PlacementDatabase(args.db)
        index = ResourceIndex(args.catalogue, db=db, faiss_index_path=args.faiss_index)
    except (OSError, ValueError, KeyError, TypeError) as error:
        if db is not None:
            db.close()
        print(f"Could not load the resource catalogue: {error}", file=sys.stderr)
        return 2

    try:
        assistant = Assistant(index, Session(db=db, profile_id=args.profile))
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
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
