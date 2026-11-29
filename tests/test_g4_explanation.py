import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gates"))

import g4_explanation as g4  # noqa: E402
from common import CATEGORIES, FIX_ACTIONS, SEVERITY_RANK, segments  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "g4"


def load(name):
    gi = json.loads((FIX / name).read_text(encoding="utf-8"))
    gi.setdefault("segments", segments(gi["draft"]["text"]))
    return gi


def check_flag(tc, f, text):
    """Flag shape."""
    for k in ("id", "gate", "span", "guidestone", "category", "severity", "message", "fix", "evidence", "method"):
        tc.assertIn(k, f)
    tc.assertTrue(f["id"].startswith("flg_"))
    tc.assertEqual(f["gate"], "G4")
    tc.assertIn(f["category"], {"over_explain", "under_explain"})
    tc.assertIn(f["category"], CATEGORIES)
    tc.assertIn(f["severity"], SEVERITY_RANK)
    tc.assertTrue(1 <= f["guidestone"] <= 12)
    tc.assertIn(f["fix"]["action"], FIX_ACTIONS)
    tc.assertIn(f["evidence"]["kind"], {"pattern", "rate", "reading", "graph", "genre_rule", "source"})
    tc.assertIsInstance(f["evidence"]["refs"], list)
    tc.assertIn(f["method"], {"D", "M"})
    tc.assertIsInstance(f["message"], str)
    s = f["span"]
    if s is not None:
        tc.assertLessEqual(s["start"], s["end"])
        if s["start"] == s["end"]:  # item 22: zero-width, quote is the nearest sentence
            tc.assertEqual(f["category"], "under_explain")
            tc.assertTrue(text.startswith(s["quote"], s["start"]))
        else:
            tc.assertEqual(text[s["start"]:s["end"]], s["quote"])


def over(out):
    return [f for f in out["flags"] if f["category"] == "over_explain"]


class TestG4(unittest.TestCase):
    def test_lean_literary_named_emotion_is_over_explain(self):
        gi = load("slammed_door_lean.json")
        out = g4.run(gi)
        hit = [f for f in over(out) if f["span"]["quote"] == "She was angry."]
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0]["severity"], "minor")  # code-only flags are capped (R3 M4)
        self.assertEqual(hit[0]["guidestone"], 1)
        r = g4.run(gi, {"over": [{"sentence": 3, "verdict": "same", "rule_id": "O1"}]})
        self.assertEqual([f["severity"] for f in over(r)], ["major"])  # M2b can raise it
        self.assertEqual(out["metrics"]["named_emotions"], 1)
        for f in out["flags"]:
            check_flag(self, f, gi["draft"]["text"])

    def test_guided_childrens_brief_tolerates_more(self):
        lean = g4.run(load("slammed_door_lean.json"))
        gi = load("slammed_door_lean.json")
        gi["brief"]["explain_level"] = "guided"
        gi["brief"]["genre"]["primary"] = "P09/1.6"  # middle grade
        guided = g4.run(gi)
        sev = lambda o: max((SEVERITY_RANK[f["severity"]] for f in over(o)), default=-1)
        self.assertLess(sev(guided), sev(lean))
        self.assertGreater(guided["metrics"]["effective_levels"]["feeling"],
                           lean["metrics"]["effective_levels"]["feeling"])

    def test_unbridged_jump_is_zero_width_under_explain(self):
        gi = load("jump.json")
        readings = json.loads((FIX / "jump_readings.json").read_text(encoding="utf-8"))
        out = g4.run(gi, readings)
        under = [f for f in out["flags"] if f["category"] == "under_explain"]
        self.assertEqual(len(under), 1)
        f = under[0]
        self.assertEqual(f["span"]["start"], f["span"]["end"])
        self.assertTrue(f["span"]["quote"].startswith("Ravi stood at the departure gate"))
        self.assertEqual((f["severity"], f["fix"]["action"], f["method"]), ("major", "bridge", "M"))
        self.assertEqual(out["metrics"]["planned_gaps_seen"], 0)
        for f in out["flags"]:
            check_flag(self, f, gi["draft"]["text"])

    def test_planned_gap_is_not_flagged_and_hidden_gap_is_info(self):
        gi = load("jump.json")
        r = {"under": [{"sentence": 4, "kind": "cause", "severity_read": "lost", "missing": "x",
                        "planned_gap_id": "oq1"}],
             "planned": [{"planned_gap_id": "oq1", "noticed": False}]}
        out = g4.run(gi, r)
        self.assertEqual(out["metrics"]["planned_gaps_seen"], 1)
        self.assertEqual([(f["severity"], f["span"]) for f in out["flags"]], [("info", None)])

    def test_reading_adds_clears_d_flag(self):
        gi = load("slammed_door_lean.json")
        out = g4.run(gi, {"over": [{"sentence": 3, "verdict": "adds", "rule_id": "O1"}]})
        self.assertEqual(over(out), [])

    def test_prior_g2_over_explain_not_duplicated(self):
        gi = load("slammed_door_lean.json")
        text = gi["draft"]["text"]
        a = text.index("She was angry.")
        gi["prior_flags"] = [{"id": "flg_g2_1", "gate": "G2", "category": "over_explain", "severity": "minor",
                              "span": {"start": a, "end": a + 14, "quote": "She was angry."}}]
        reading = {"over": [{"sentence": 3, "verdict": "same", "rule_id": "O1"}]}
        out = g4.run(gi, reading)  # G4 major outranks G2 minor: G4 keeps its flag (R3 M3)
        self.assertEqual([f["severity"] for f in over(out)], ["major"])
        self.assertEqual(out["metrics"]["prior_over_explain_skipped"], 0)
        gi["prior_flags"][0]["severity"] = "major"
        out = g4.run(gi, reading)
        self.assertEqual(over(out), [])
        self.assertEqual(out["metrics"]["prior_over_explain_skipped"], 1)
        gi["prior_flags"][0]["severity"] = "minor"
        out = g4.run(gi)  # code-only G4 minor ties G2 minor: G2 wins, no duplicate
        self.assertFalse([f for f in over(out) if f["span"]["quote"] == "She was angry."])

    def test_break_on_purpose_caps_and_asks(self):
        gi = load("slammed_door_lean.json")
        gi["brief"]["genre"]["break_on_purpose"] = ["narrated feelings", "explain things my way"]
        out = g4.run(gi)
        f = [x for x in over(out) if x["span"]][0]
        self.assertEqual((f["severity"], f["fix"]["action"]), ("info", "keep"))
        self.assertTrue(any(x["fix"]["action"] == "ask_user" and x["span"] is None for x in out["flags"]))

    def test_levels_from_norms_and_awareness(self):
        lv = g4.resolve_levels({"explain_level": None, "genre": {"primary": "P02/1.3"}})
        self.assertEqual(lv["source"], "genre")
        self.assertEqual(lv["levels"], {"feeling": 2, "plot": 2, "rules": 6, "knowledge": 2})
        lv = g4.resolve_levels({"explain_level": None, "genre": {"primary": "P07/1.1"}})  # R3 M5
        self.assertEqual((lv["levels"]["feeling"], lv["levels"]["plot"]), (2, 4))
        lv = g4.resolve_levels({"explain_level": "guided", "genre": {"primary": "P02/1.99"}})
        self.assertEqual(lv["norm"], "package")
        lv = g4.resolve_levels({"explain_level": "balanced", "genre": {"primary": "P15/1.6"},
                                "audience": {"awareness": "most"}})
        self.assertEqual(lv["levels"]["knowledge"], 2)

    def test_level_monotonic(self):
        ranks = []
        for level in ("lean", "balanced", "guided"):
            gi = load("slammed_door_lean.json")
            gi["brief"]["explain_level"] = level
            ranks.append(sum(SEVERITY_RANK[f["severity"]] + 1 for f in over(g4.run(gi))))
        self.assertEqual(ranks, sorted(ranks, reverse=True))

    def test_plan_gaps_hide_candidates(self):
        gi = load("slammed_door_lean.json")
        plan = g4.run(gi, plan=True)
        ch = plan["chunks"][0]
        self.assertEqual(plan["stage"], "predict")
        self.assertIn("[GAP 3]", ch["text_with_gaps"])
        self.assertNotIn("She was angry.", json.dumps(plan))  # nothing reveals a gap (R3 M2)
        self.assertNotIn("sentences", ch)
        self.assertEqual(plan["prompt"], "prompts/g4-explanation.md")
        # predictions missing one gap: refused
        part = {"predictions": [{"sentence": 3, "prediction": "she is furious"}]}
        err = g4.run(gi, plan=True, predictions=part)
        self.assertEqual(err["stage"], "error")
        self.assertTrue(err["missing"])
        full = {"predictions": [{"sentence": n, "prediction": "x"} for n in ch["gaps"]]}
        read = g4.run(gi, plan=True, predictions=full)
        self.assertEqual(read["stage"], "read")
        self.assertEqual(read["chunks"][0]["gaps"][0]["prediction"], "x")
        self.assertIn("She was angry.", json.dumps(read))

    def test_closing_paragraph_and_lesson_caught(self):  # R3 M1
        gi = load("lesson_childrens.json")
        plan = g4.run(gi, plan=True)
        gaps = [n for c in plan["chunks"] for n in c["gaps"]]
        text = plan["chunks"][-1]["text_with_gaps"]
        self.assertIn("Ammu", text)  # the paragraph before stays visible
        self.assertNotIn("teaches us", text)
        self.assertGreaterEqual(len(gaps), 2)
        out = g4.run(gi)
        hit = [f for f in over(out) if "teaches us" in f["span"]["quote"]]
        self.assertEqual([(f["subtype"], f["severity"]) for f in hit], [("O3", "minor")])
        for p in ("This taught her that sharing is good.", "She learned that friends help.",
                  "The moral of the story is plain."):
            self.assertTrue(any(r == "O3" and rx.search(p) for r, rx in g4._PATTERNS), p)

    def test_c05_eval_lesson_caught(self):
        p = ROOT / "tests" / "fixtures" / "input_c05_childrens.json"
        if not p.exists():
            self.skipTest("c05 input fixture not present")
        out = g4.run(json.loads(p.read_text(encoding="utf-8")))
        self.assertTrue(any(f["span"] and f["span"]["quote"].startswith("This teaches us") for f in over(out)))

    def test_weather_words_not_o1(self):  # R3 M4
        gi = load("slammed_door_lean.json")
        gi["draft"]["text"] = ("Asha laughed at the boat. The river was calm. The water looked calm.\n\n"
                               "The sky was pale and the mother was content.")
        gi["segments"] = segments(gi["draft"]["text"])
        out = g4.run(gi)
        self.assertFalse([f for f in over(out) if f.get("subtype") == "O1"])
        self.assertFalse([f for f in out["flags"] if f["severity"] == "major"])

    def test_devanagari_words(self):  # R3 M6
        self.assertEqual(g4._WORD.findall("रीना बहुत दुखी थी।"), ["रीना", "बहुत", "दुखी", "थी"])

    def test_honorifics_do_not_split(self):  # R3 M7
        sents, _, _ = g4.split("Mr. Kharkongor spoke from the doorway. Smt. Das nodded. Dr. Rao left.")
        self.assertEqual([s["text"] for s in sents],
                         ["Mr. Kharkongor spoke from the doorway.", "Smt. Das nodded.", "Dr. Rao left."])

    def test_bad_host_json_does_not_crash(self):  # R3 M8
        gi = load("slammed_door_lean.json")
        out = g4.run(gi, {"over": [{"sentence": "3", "verdict": "same", "rule_id": "O1"}, "junk",
                                   {"sentence": "x", "verdict": "same"}]})
        self.assertEqual([f["severity"] for f in over(out)], ["major"])
        self.assertEqual(out["metrics"]["readings_ignored"], 1)
        out = g4.run(gi, ["not", "a", "dict"])
        self.assertEqual(out["metrics"]["readings_ignored"], 1)
        bom = FIX / "_bom_readings.json"
        bom.write_bytes(b'\xef\xbb\xbf{"over": []}')
        try:
            r = subprocess.run([sys.executable, str(ROOT / "gates" / "g4_explanation.py"),
                                str(FIX / "slammed_door_lean.json"), "--readings", str(bom)],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
        finally:
            bom.unlink()

    def test_cli_and_prompt(self):
        r = subprocess.run([sys.executable, str(ROOT / "gates" / "g4_explanation.py"),
                            str(FIX / "jump.json"), "--readings", str(FIX / "jump_readings.json")],
                           capture_output=True, text=True, encoding="utf-8", check=True)
        out = json.loads(r.stdout)
        self.assertEqual((out["gate"], out["pass"]), ("G4", None))
        prompt = (ROOT / "prompts" / "g4-explanation.md").read_text(encoding="utf-8")
        self.assertLess(len(prompt.split()), 800)

    def test_config_marked_for_calibration(self):
        self.assertEqual(g4.CFG["calibrate"], "pending")


if __name__ == "__main__":
    unittest.main()
