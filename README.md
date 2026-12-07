# P22 Placement Preparation Resource Finder

A Python terminal assistant that finds practice exercises by role or skill and retains the user's target role across turns. The catalogue contains eight synthetic exercises. The app runs offline on Python 3.10 or later using only the standard library.

## Run

From this directory, run:

```sh
python3 -m p22
```

Try these turns in the same session:

```text
I want SQL practice for a data analyst role
What about interpreting charts?
/context
Switch to backend developer for database practice
/quit
```

The first query returns R01. The chart follow-up returns R02 under the remembered data analyst role. The switch enables backend resources such as R04. Use `/help` for roles and commands and `/reset` to clear the active session. Use `python3 -m p22 --catalogue PATH` to supply a catalogue with the same schema as `data/resources.json`.

## Reproduce the evaluation

```sh
python3 -m unittest discover -v
P22_EVIDENCE_DIR=evidence python3 -m unittest discover -v
```

Each integration test launches the actual CLI. The second command records its submitted input lines, stdout, stderr and exit status. See [the design and evaluation notes](docs/phase-i.md) for scenario expectations and limitations, and [the participant work packages](CONTRIBUTIONS.md) for ownership and demo assignments.

The rule-based workflow covers L1–L3. A per-session state object provides L5 memory. The L6 index maps phrases to shared concepts and ranks catalogue records by concept overlap after role filtering. The approach is appropriate for the small controlled catalogue and has no API charges or model startup. Vocabulary coverage is limited to the concepts and aliases in the index.

## Assignment package

[The technical report](report/Group_PENDING_A1_PhaseI_Report.pdf) includes the project calculation, diagrams, implementation and test results. The filename contains `PENDING` because the official group ID was unavailable. [The demonstration and declaration sheet](docs/demo-and-declarations.md) contains the four-person recording outline and fields for verified participant evidence.
