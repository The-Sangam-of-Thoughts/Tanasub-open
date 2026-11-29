"""tools/run.py: init + gates + finish on a test case, with and without host answers."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASE = ROOT / "tests" / "fixtures" / "case_c01"


def run(*args):
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "run.py"), *map(str, args)],
                       capture_output=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise AssertionError(r.stderr)
    return r.stdout


class RunTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.rdir = Path(cls.tmp.name) / "r"
        run("init", "--brief", CASE / "brief.json", "--draft", CASE / "draft.md",
            "--run-dir", cls.rdir, "--run-id", "run_test")
        run("gates", cls.rdir)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def load(self, name):
        return json.loads((self.rdir / name).read_text(encoding="utf-8"))

    def test_input(self):
        gi = self.load("input.json")
        self.assertEqual(gi["genre_refs"], ["P02/1.2"])
        self.assertTrue(gi["segments"])
        self.assertIn("strictest", gi["dials"])
        self.assertEqual(gi["draft"]["version"], 1)

    def test_todo_names_existing_prompts(self):
        steps = self.load("todo.json")["steps"]
        self.assertTrue(steps)
        self.assertIn("G3", {s["gate"] for s in steps})  # G3 always needs the host's claims
        for s in steps:
            self.assertTrue(Path(s["prompt"]).exists(), s["prompt"])
            self.assertTrue(s["write"].endswith(".json"))
            for r in s["read"]:
                self.assertTrue(Path(r).exists(), r)

    def test_finish_without_answers(self):
        out = run("finish", self.rdir)
        self.assertIn("(G1)", out)
        self.assertIn("(G5)", out)
        rows = {r["gate"]: r["status"] for r in self.load("card.json")["card"]["rows"]}
        self.assertEqual(rows["G3"], "error")
        self.assertEqual(rows["G1"], "not_calibrated")
        self.assertIsInstance(self.load("targets.json"), list)

    def test_subgenres_skip_notes(self):
        out = run("subgenres", "P03")
        self.assertIn("P03/1.1", out)
        self.assertNotIn("P03/1.0", out)

    def test_host_g1_flags_checked(self):
        text = self.load("input.json")["draft"]["text"]
        quote = text.split("\n")[0][:30]
        good = {"span": {"quote": quote}, "guidestone": 9, "category": "slop", "severity": "minor",
                "message": "One voice for every character.", "subtype": "hc_craft9_001"}
        bad = {**good, "span": {"quote": "words that are not in the draft at all"}}
        with tempfile.TemporaryDirectory() as t:
            r2 = Path(t) / "r"
            run("init", "--brief", CASE / "brief.json", "--draft", CASE / "draft.md",
                "--run-dir", r2, "--prior", self.rdir)
            (r2 / "g1_host_flags.json").write_text(json.dumps({"flags": [good, bad]}), encoding="utf-8")
            run("finish", r2)
            g1 = json.loads((r2 / "out_G1.json").read_text(encoding="utf-8"))
            self.assertEqual(json.loads((r2 / "input.json").read_text(encoding="utf-8"))["draft"]["version"], 2)
        host = [f for f in g1["flags"] if f["id"].startswith("flg_g1_host")]
        self.assertEqual(len(host), 1)
        self.assertEqual(host[0]["span"]["start"], text.find(quote))
        self.assertEqual(g1["metrics"]["host_flags_rejected"], 1)


if __name__ == "__main__":
    unittest.main()
