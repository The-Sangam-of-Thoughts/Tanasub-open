import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import dials  # noqa: E402


def row(word=None, strict=0, text="t", forms=None):
    r = {"text": text, "word": word, "strict": strict, "source": "test"}
    if forms:
        r["forms"] = forms
    return r


def pkg(**over):
    d = {str(n): row(text=f"dial {n}") for n in range(1, 13)}
    d.update(over)
    return d


FAKE = {
    "P01": pkg(**{"1": row("highest", 2, "G1 text"), "4": row("narrowest", 2, "G4 text"),
                  "7": row(None, 2, "G7 text")}),
    "P03": pkg(**{"1": row("medium", 0), "4": row("lean", 1), "8": row(None, 2, "trouble")}),
    "P08": pkg(**{"1": row("medium", 1, forms=[{"form": "history", "word": "medium"},
                                                {"form": "adventure", "word": "high"}])}),
    "P14": pkg(**{"4": row("lean", 1, forms=[{"form": "R", "word": "lean"},
                                              {"form": "explainer", "word": "guided"},
                                              {"form": "op-ed", "word": "balanced"}])}),
}


class Resolve(unittest.TestCase):
    def test_blend_takes_higher_strict_and_notes_word(self):
        r = dials.resolve({"genre": {"primary": "P03/1.1", "blend": ["P01/1.2"]}}, FAKE)
        self.assertEqual(r["1"]["strict"], 2)        # max(P03 0, P01 2)
        self.assertEqual(r["1"]["word"], "medium")   # primary's word
        self.assertIn("(blend: P01 wants highest)", r["1"]["text"])
        self.assertEqual(r["1"]["from"], ["P03/1.1", "P01/1.2"])
        self.assertEqual(r["8"]["strict"], 2)
        self.assertEqual(r["strictest"], [1, 4, 7])  # strict 2 first, then by number; cap 3
        self.assertEqual(set(r) - {"strictest"}, {str(n) for n in range(1, 13)})

    def test_user_answers_override(self):
        r = dials.resolve({"genre": {"primary": "P01"}, "explain_level": "guided",
                           "symbols": {"mode": "open"}}, FAKE)
        self.assertEqual((r["4"]["word"], r["4"]["strict"], r["4"]["overridden_by"]),
                         ("guided", 0, "brief.explain_level"))
        self.assertEqual((r["7"]["word"], r["7"]["strict"]), ("open", 2))  # mode changes word only

    def test_by_form_and_break_on_purpose(self):
        r = dials.resolve({"genre": {"primary": "P08"}, "form": "history story"}, FAKE)
        self.assertEqual((r["1"]["word"], r["1"]["strict"]), ("medium", 0))
        r = dials.resolve({"genre": {"primary": "P08"}, "form": "poem"}, FAKE)
        self.assertEqual((r["1"]["word"], r["1"]["strict"]), ("high", 1))  # no match: strictest form
        r = dials.resolve({"genre": {"primary": "P01", "break_on_purpose": ["guidestone 7"]}}, FAKE)
        self.assertEqual(r["7"]["strict"], 0)
        self.assertNotIn(7, r["strictest"])

    def test_form_labels_match_whole_words_only(self):
        for form, want in [("explainer", "guided"), ("experimental essay", "lean"),
                           ("news report", "lean"), ("an op-ed piece", "balanced"), ("R", "lean")]:
            r = dials.resolve({"genre": {"primary": "P14"}, "form": form}, FAKE)
            self.assertEqual(r["4"]["word"], want, form)  # "lean" for no match = strictest form

    def test_unknown_primary(self):
        with self.assertRaises(ValueError):
            dials.resolve({"genre": {"primary": "P99"}}, FAKE)

    def test_real_data_blend_and_cli(self):
        brief = {"genre": {"primary": "P02/1.2", "blend": ["P04"]}, "form": "short story"}
        r = dials.resolve(brief)
        for n in range(1, 13):
            self.assertTrue(r[str(n)]["text"])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "gi.json")
            p.write_text(json.dumps({"brief": brief}), encoding="utf-8")
            res = subprocess.run([sys.executable, str(ROOT / "tools/dials.py"), str(p)],
                                 capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout), r)


if __name__ == "__main__":
    unittest.main()
