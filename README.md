# P22 Placement Preparation Resource Finder

A Python terminal assistant that indexes permitted aptitude and interview resources in **SQLite** and **FAISS**, searches by role or skill, persists student goals across sessions, and provides **skill-gap analysis** with prioritized practice recommendations.

## Features

- **Permitted Resource Indexing**: Loads `data/resources.json` (`R01`–`R16` across aptitude and interview categories), skips unpermitted entries (`permitted: false`, e.g., `R99`), syncs permitted records into SQLite, and builds a normalized dense vector index in FAISS (`faiss.IndexFlatIP`).
- **Role & Semantic Search (L6)**: Filters by target role (`data analyst`, `backend developer`, `software engineer`) and ranks permitted resources using FAISS vector similarity + concept overlap.
- **Persistent Student Goal Memory (L5)**: Stores target role, goal notes, known skills, weak areas, completed resource IDs, and interaction history in SQLite (`data/p22.db` by default, configurable via `--db` and `--profile`).
- **Skill-Gap Analysis & Recommendations**: `/gap` (or `"what should I practice next"`) compares the student's known/completed and weak skills against the target role's competency matrix and recommends prioritized uncompleted aptitude and interview exercises.

## Setup

```sh
pip install -r requirements.txt
```

## Run

From this directory, run:

```sh
python -m p22
```

Optional flags:

- `--catalogue PATH` — custom JSON catalogue following the `data/resources.json` schema.
- `--db PATH` — SQLite database path (defaults to `data/p22.db`, or `P22_DB_PATH` env var; use `:memory:` for ephemeral runs).
- `--profile ID` — student profile ID inside SQLite (defaults to `default`).
- `--faiss-index PATH` — optional path to save the built FAISS index file.

Example session:

```text
/goal data analyst preparing for campus placements
/skills sql
/weak statistics
/done R01
/gap
What about interpreting charts?
/context
/quit
```

Use `/help` for supported roles and commands (`/goal`, `/skills`, `/weak`, `/done`, `/gap`, `/stats`, `/context`, `/reset`, `/quit`).

## Reproduce the evaluation

```sh
python -m unittest discover -v
P22_EVIDENCE_DIR=evidence python -m unittest discover -v
```

Each integration test launches the CLI in an isolated temporary SQLite database. See [the design and evaluation notes](docs/phase-i.md) for the Phase I baseline notes and [the participant work packages](CONTRIBUTIONS.md) for ownership assignments.
