# Phase I design and evaluation notes

## Problem and scope

Placement candidates need a quick way to find practice by role or skill and refine a search conversationally. The prototype searches eight synthetic practice exercises for data analyst, backend developer and software engineer roles. It tracks the role and last successful skill during one session. Accounts, external catalogues and interview scoring are outside scope.

The project number comes from the supplied ID suffixes. Their sum is 21,521 and (21,521 mod 50) + 1 gives P22.

## Architecture

```mermaid
flowchart LR
  U[Student] --> C[Python terminal CLI]
  C --> D[Dialogue controller]
  D <--> M[Session role and last skill]
  D --> I[Concept search and role filter]
  J[Synthetic JSON catalogue] --> I
  I --> D
  D --> R[Formatted result IDs or guidance]
  R --> C
```

```mermaid
flowchart TD
  A[Input line] --> B[Validate length and identify commands]
  B -->|Reset or context command| C[Read or clear session state]
  B -->|Search request| D[Recognize role and skill phrases]
  D --> E[Update role when explicitly supplied]
  E --> F[Filter by session role and rank by concept overlap]
  F -->|Matches| G[Store successful skill and format results]
  F -->|Empty| H[Return guidance]
  B -->|Invalid| H
```

| Component | Interface and choice |
|---|---|
| CLI and dialogue | `Assistant.respond(message)` takes a text turn and returns formatted text. Deterministic response rules make the workflow easy to reproduce. |
| Session | `Session` stores a role and last successful skill request in process memory. Each CLI launch starts a fresh session. |
| Search | `ResourceIndex.search(query, role)` detects concepts, applies an exact role filter and sorts by Jaccard overlap. Ties use the resource ID. The scan is linear in catalogue size. |
| Catalogue and reliability | The app validates catalogue records on startup and reports load errors. The JSON file is sufficient for eight local records. There are no external dependencies or per-request service costs. |

## Scenarios and measured results

Each evidence file contains the original process output and the exact inputs supplied by the test harness. The expected results below are checked automatically.

| ID | Input and context | Expected operation and response | Observed | Result | Lessons |
|---|---|---|---|---|---|
| 01 | SQL practice for a data analyst | Apply the role filter and retrieve R01. Exclude backend-only R04. | R01 returned, R04 absent | Pass | L1–L3, L5–L6 |
| 02 | Putting things in order and finding items quickly | Map both informal phrases to concepts and return R03. | R03 returned | Pass | L6 |
| 03 | Set analyst role with SQL, then ask about charts | Read retained role and return R02 in analyst scope. Confirm via /context. | R02 and retained role shown | Pass | L5–L6 |
| 04 | Start with analyst, then switch to backend and ask for database practice | Replace stored role and include R04. | Backend scope and R04 shown | Pass | L5–L6 |
| 05 | Quantum computing practice | Respond with guidance when the skill is outside the vocabulary. | Guidance returned without resources | Pass | L1–L3, L6 |
| 06 | Whitespace-only input | Reject the empty turn and keep the CLI usable. | Validation text and clean exit | Pass | L1–L3 |
| 07 | Start with missing catalogue path | Print a catalogue error and return exit status 2. | Error and exit status 2 | Pass | L1–L3 |
| 08 | Ask for charts with backend selected, then reset and retry | Show no match under backend; return chart resource after reset. | No-match guidance followed by R02 | Pass | L5–L6 |

## Limitations and Phase II plan

The hand-curated vocabulary handles known paraphrases. Unseen phrasing and skills may require an explicit supported term. Multiple roles in one turn are ambiguous. State ends when the terminal session closes, and search results are ranked against a small synthetic catalogue. The test suite measures representative behavior under controlled inputs. A possible Phase II enhancement is personalized practice recommendations based on a learner's demonstrated skill gaps.
