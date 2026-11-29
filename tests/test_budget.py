import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import budget  # noqa: E402

EN = "The rain came early and nobody had an umbrella at the stop. "
HI = "बारिश जल्दी आ गई और बस स्टॉप पर किसी के पास छाता नहीं था। "


class EstimateTest(unittest.TestCase):
    def test_monotonic_in_length(self):
        for lang, text in (("en", EN), ("hi", HI), ("hinglish", EN)):
            counts = [budget.estimate_tokens(text * n, lang) for n in range(0, 40)]
            self.assertEqual(counts, sorted(counts), lang)
            self.assertLess(counts[1], counts[-1])

    def test_hindi_costs_more_per_word_than_english(self):
        en = budget.estimate_tokens(EN * 20, "en") / len((EN * 20).split())
        hi = budget.estimate_tokens(HI * 20, "hi") / len((HI * 20).split())
        self.assertGreater(hi, en)
        self.assertGreater(budget.words_to_tokens(1000, "hi"), budget.words_to_tokens(1000, "en"))

    def test_english_1000_words_is_1300_tokens(self):
        self.assertEqual(budget.words_to_tokens(1000, "en"), 1300)

    def test_unknown_language_is_conservative(self):
        self.assertGreaterEqual(budget.estimate_tokens(EN, "ta"), budget.estimate_tokens(EN, "hi"))


class PlanTest(unittest.TestCase):
    def test_default_window_matches_example(self):
        # context.md D3: 32,000 default, guess margin, 6,500 output reserve -> 13,500
        p = budget.budget_plan(None, draft_tokens=1000, planned_output_tokens=6500)
        self.assertEqual(p["usable_tokens"], 13500)
        self.assertEqual(p["checkpoint_model"]["source"], "default")
        self.assertTrue(p["notes"])

    def test_invariants(self):
        for window in (4000, 16000, 32000, 200000, 1000000):
            for src in ("user", "asked"):
                p = budget.budget_plan(window, draft_tokens=2000, source=src)
                self.assertLessEqual(p["usable_tokens"], window)
                self.assertLessEqual(p["usable_tokens"], budget.CONFIG["effective_cap_tokens"])
                if p["ok"]:
                    inputs = sum(v for k, v in p["parts"].items() if k != "output_reserve")
                    self.assertEqual(inputs, p["usable_tokens"])

    def test_large_window_capped(self):
        p = budget.budget_plan(1000000, draft_tokens=1000)
        self.assertEqual(p["usable_tokens"], 32000)
        self.assertEqual(p["parts"]["continuity_summary"], 0)

    def test_too_long_draft_fails_with_message(self):
        p = budget.budget_plan(200000, draft_tokens=50000)
        self.assertFalse(p["ok"])
        self.assertIn("split", p["notes"][-1])

    def test_cli_without_text_uses_brief_targets(self):  # R4 M11
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "brief.json"
            f.write_text(json.dumps({"length": {"unit": "words", "target_words": 5000},
                                     "audience": {"language": "en"}}), encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT / "tools" / "budget.py"),
                                "--brief", str(f)],
                               capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        plan = json.loads(r.stdout)
        self.assertEqual(plan["parts"]["draft"], 0)
        self.assertEqual(plan["parts"]["output_reserve"], 6500)
        self.assertEqual(plan["checkpoint_model"]["source"], "default")

    def test_context_prompt_command_matches_cli(self):  # R4 M11
        md = (ROOT / "prompts" / "context.md").read_text(encoding="utf-8")
        cmd = md.split("python tools/budget.py", 1)[1].split("```", 1)[0]
        flags = set(re.findall(r"--[a-z-]+", cmd))
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "budget.py"), "--help"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(flags, set(re.findall(r"--[a-z-]+", r.stdout)) - {"--help"})
        self.assertIn("[--text FILE]", cmd)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "draft.md"
            f.write_text(HI * 10, encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT / "tools" / "budget.py"),
                                "--model-window", "200000", "--text", str(f)],
                               capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        plan = json.loads(r.stdout)
        self.assertEqual(plan["language"], "hi")
        self.assertEqual(plan["checkpoint_model"]["source"], "user")
        self.assertEqual(plan["calibrate"], "pending")


if __name__ == "__main__":
    unittest.main()
