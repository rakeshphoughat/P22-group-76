"""Exercise the public CLI, SQLite persistence, FAISS retrieval, and skill-gap analysis."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import faiss

from p22.retrieval import ResourceIndex
from p22.storage import PlacementDatabase

ROOT = Path(__file__).resolve().parents[1]
CATALOGUE = ROOT / "data" / "resources.json"


class CliTests(unittest.TestCase):
    def run_case(self, messages, expected, *, args=(), status=0, absent=(), db_path=None):
        with tempfile.TemporaryDirectory() as tmp_dir:
            env = os.environ.copy()
            env["P22_DB_PATH"] = str(db_path or (Path(tmp_dir) / "test.db"))
            result = subprocess.run(
                [sys.executable, "-m", "p22", *args],
                cwd=ROOT,
                env=env,
                input="\n".join(messages) + "\n" if messages else "",
                text=True,
                capture_output=True,
                timeout=15,
            )
        evidence_dir = os.getenv("P22_EVIDENCE_DIR")
        if evidence_dir:
            log=f"Command arguments: {['-m','p22',*args]!r}\nInput lines: {messages!r}\nExit status: {result.returncode}\n\nSTDOUT\n{result.stdout}\nSTDERR\n{result.stderr}"
            Path(evidence_dir).mkdir(parents=True,exist_ok=True); (Path(evidence_dir)/f"{self._testMethodName}.txt").write_text(log,encoding="utf-8")
        self.assertEqual(result.returncode,status); output=result.stdout+result.stderr; position=0
        for phrase in expected:
            match = output.find(phrase, position)
            self.assertGreaterEqual(match, 0, f"Missing or out of order: {phrase!r}\n{output}")
            position = match + len(phrase)
        for phrase in absent:
            self.assertNotIn(phrase, output)

    def test_01_role_and_skill(self):
        self.run_case(
            ["SQL practice for a data analyst", "/quit"],
            ["Practice resources for data analyst", "[R01]"],
            absent=["[R04]"],
        )

    def test_02_semantic_paraphrase(self):
        self.run_case(
            ["Putting things in order and finding items quickly", "/quit"],
            ["[R03] Sorting and binary search exercise"],
        )

    def test_03_context_continuity(self):
        self.run_case(
            ["SQL practice for data analyst", "What about interpreting charts?", "/context", "/quit"],
            [
                "[R01]",
                "Practice resources for data analyst",
                "[R02]",
                "Role: data analyst",
                "Last successful skill request: What about interpreting charts?",
            ],
        )

    def test_04_switch_role(self):
        self.run_case(
            [
                "SQL practice for data analyst",
                "Switch to backend developer for database practice",
                "/context",
                "/quit",
            ],
            [
                "[R01]",
                "Practice resources for backend developer",
                "[R04]",
                "Role: backend developer",
            ],
        )

    def test_05_unsupported_topic(self):
        self.run_case(
            ["Show me quantum computing practice", "/quit"],
            ["No catalogue skill recognized"],
            absent=["Practice resources for"],
        )

    def test_06_blank_input(self):
        self.run_case(["   ", "/quit"], ["Enter a question between 1 and 500 characters."])

    def test_07_missing_catalogue(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = str(Path(directory) / "missing.json")
            self.run_case(
                [],
                ["Could not load the resource catalogue"],
                args=("--catalogue", missing),
                status=2,
            )

    def test_08_no_matching_role_skill_pair_and_reset(self):
        self.run_case(
            ["backend developer", "charts", "/reset", "charts", "/quit"],
            [
                "Practice resources for backend developer",
                "No matching resources",
                "Session context cleared",
                "Practice resources for all roles",
                "[R02]",
            ],
        )

    def test_09_aptitude_and_permitted_only_indexing(self):
        self.run_case(
            [
                "/stats",
                "quantitative aptitude percentages",
                "logical reasoning puzzles",
                "algorithms",
                "/quit",
            ],
            [
                "Indexed 16 permitted resources (5 aptitude, 11 interview; 1 unpermitted skipped) across 16 FAISS vectors.",
                "[R09]",
                "[R11]",
                "[R14]",
            ],
            absent=["[R99]"],
        )

    def test_10_sqlite_persistence_across_sessions(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "student.db"
            self.run_case(
                [
                    "/goal backend developer preparing for campus placements",
                    "/skills sql",
                    "/weak apis",
                    "/done R01",
                    "/quit",
                ],
                [
                    "Goal saved. Target role: backend developer.",
                    "Recorded known skills: sql.",
                    "Recorded weak areas: api.",
                    "Marked completed: R01.",
                ],
                args=("--db", str(db_path), "--profile", "alice"),
                db_path=db_path,
            )
            self.run_case(
                ["/context", "/quit"],
                [
                    "Role: backend developer",
                    "Goal notes: backend developer preparing for campus placements",
                    "Known skills: sql",
                    "Weak skills: api",
                    "Completed resources: R01",
                ],
                args=("--db", str(db_path), "--profile", "alice"),
                db_path=db_path,
            )

    def test_11_skill_gap_analysis_and_recommendations(self):
        self.run_case(
            [
                "/goal data analyst",
                "/skills sql",
                "/weak statistics",
                "/done R01",
                "/gap",
                "/quit",
            ],
            [
                "Skill-gap analysis for data analyst (readiness: 14%):",
                "Covered skills: sql",
                "Weak areas: statistics",
                "Missing skills: visualization, spreadsheets, quantitative, logical_reasoning, behavioral",
                "Recommended next practice:",
                "[R06]",
                "Addresses weak area: statistics",
            ],
            absent=["[R01] Sampling", "- [R01] SQL joins"],
        )

    def test_12_faiss_index_and_free_text_retrieval(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = PlacementDatabase(Path(tmp_dir) / "vec.db")
            faiss_file = Path(tmp_dir) / "p22.faiss"
            try:
                index = ResourceIndex(CATALOGUE, db=db, faiss_index_path=faiss_file)
                self.assertTrue(faiss_file.exists())
                loaded = faiss.read_index(str(faiss_file))
                self.assertEqual(loaded.ntotal, 16)
                self.assertEqual(index.skipped_unpermitted, 1)
                self.assertIsNone(index.get_by_id("R99"))

                cohort_hits = index.search("cohort retention", role="data analyst", limit=1)
                self.assertEqual([r.id for r in cohort_hits], ["R16"])

                seating_hits = index.search("circular seating", limit=1)
                self.assertEqual([r.id for r in seating_hits], ["R12"])
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
