"""Exercise the public CLI and optionally capture reproducible evidence."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def run_case(self, messages, expected, *, args=(), status=0, absent=()):
        result = subprocess.run(
            [sys.executable, "-m", "p22", *args],
            cwd=ROOT,
            input="\n".join(messages) + "\n" if messages else "",
            text=True,
            capture_output=True,
            timeout=10,
        )
        evidence_dir = os.getenv("P22_EVIDENCE_DIR")
        if evidence_dir:
            log = (
                f"Command arguments: {['-m', 'p22', *args]!r}\n"
                f"Input lines: {messages!r}\n"
                f"Exit status: {result.returncode}\n\n"
                f"STDOUT\n{result.stdout}\nSTDERR\n{result.stderr}"
            )
            Path(evidence_dir).mkdir(parents=True, exist_ok=True)
            (Path(evidence_dir) / f"{self._testMethodName}.txt").write_text(log, encoding="utf-8")
        self.assertEqual(result.returncode, status)
        output = result.stdout + result.stderr
        position = 0
        for phrase in expected:
            match = output.find(phrase, position)
            self.assertGreaterEqual(match, 0, f"Missing or out of order: {phrase!r}\n{output}")
            position = match + len(phrase)
        for phrase in absent:
            self.assertNotIn(phrase, output)

    def test_01_role_and_skill(self):
        self.run_case(["SQL practice for a data analyst", "/quit"],
                      ["Practice resources for data analyst", "[R01]"],
                      absent=["[R04]"])

    def test_02_semantic_paraphrase(self):
        self.run_case(["Putting things in order and finding items quickly", "/quit"],
                      ["[R03] Sorting and binary search exercise"])

    def test_03_context_continuity(self):
        self.run_case(["SQL practice for data analyst", "What about interpreting charts?",
                       "/context", "/quit"],
                      ["[R01]", "Practice resources for data analyst", "[R02]",
                       "Role: data analyst", "Last successful skill request: What about interpreting charts?"])

    def test_04_switch_role(self):
        self.run_case(["SQL practice for data analyst", "Switch to backend developer for database practice",
                       "/context", "/quit"],
                      ["[R01]", "Practice resources for backend developer", "[R04]",
                       "Role: backend developer"])

    def test_05_unsupported_topic(self):
        self.run_case(["Show me quantum computing practice", "/quit"],
                      ["No catalogue skill recognized"], absent=["Practice resources for"])

    def test_06_blank_input(self):
        self.run_case(["   ", "/quit"], ["Enter a question between 1 and 500 characters."])

    def test_07_missing_catalogue(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = str(Path(directory) / "missing.json")
            self.run_case([], ["Could not load the resource catalogue"], args=("--catalogue", missing),
                          status=2)

    def test_08_no_matching_role_skill_pair_and_reset(self):
        self.run_case(["backend developer", "charts", "/reset", "charts", "/quit"],
                      ["Practice resources for backend developer", "No matching resources",
                       "Session context cleared", "Practice resources for all roles", "[R02]"])


if __name__ == "__main__":
    unittest.main()
