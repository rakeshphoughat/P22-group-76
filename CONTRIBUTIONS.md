# Participant work packages

These are the work packages for Group 76, coordinated by Rakesh Phoughat (2025AB05309). Codex generated this application baseline, test harness, and draft documentation. Each participant should verify their own component, make and test a substantive change they understand, and record their actual commits, review, technical challenge, and demo timestamp. Use the actual authorship and AI assistance in each declaration.

| Participant | Component to take ownership of | Demonstration and technical artifact | Cross-module review |
|---|---|---|---|
| 2025AB05309 (Rakesh Phoughat) | Dialogue routing and CLI integration in `p22/dialogue.py` and `p22/__main__.py` | Start the app and explain how it validates, routes and formats a role-plus-skill turn. Compare a supported and unsupported request. | Review the memory interface and reset behavior. |
| 2025AA05723 | Session memory in `p22/memory.py` and its call sites | Demonstrate role carry-over, an explicit role switch, and reset. Record the observed state at each turn. | Review role filtering in retrieval. |
| 2025AB05015 | Search and synthetic catalogue in `p22/retrieval.py` and `data/resources.json` | Demonstrate the sorting/searching paraphrase, explain the rank calculation, and record a small vocabulary coverage experiment. | Review test assertions for result IDs and ordering. |
| 2025AA05474 | Evaluation and evidence in `tests/test_cli.py` and `evidence/` | Run the suite and demonstrate blank input and missing catalogue recovery. Record the failure boundaries and results. | Review CLI error handling. |

For each participant, add the owned functions and files, verified commit IDs, test and review artifact references, one challenge and how it was resolved, and the Microsoft Stream timestamp after recording.
