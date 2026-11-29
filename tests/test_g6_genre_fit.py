import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures" / "g6"
sys.path.insert(0, str(ROOT / "gates"))
import g6_genre_fit as g6  # noqa: E402
from common import CATEGORIES, FIX_ACTIONS, SEVERITY_RANK  # noqa: E402

RECORDS = json.loads((FIX / "checklist.json").read_text(encoding="utf-8"))["records"]
NORMS = json.loads((FIX / "norms.json").read_text(encoding="utf-8"))
ANSWERS = json.loads((FIX / "answers.json").read_text(encoding="utf-8"))
TEXT = (FIX / "cozy_whole.md").read_text(encoding="utf-8")


def gi(position=None, **brief):
    b = {"genre": {"primary": "P02/1.2", "keep": [], "break_on_purpose": []},
         "permissions": {"invent_personal_detail": False}}
    for k, v in brief.items():
        if k in ("keep", "break_on_purpose", "blend", "primary"):
            b["genre"][k] = v
        else:
            b[k] = v
    return {"run_id": "run_t", "draft": {"id": "d1", "text": TEXT, "version": 1,
                                        "position": position or {"part_of_work": "whole"}},
            "brief": b, "angle": {}, "graph": {"nodes": [], "edges": []}}


def run(g, answers=None):
    return g6.run(g, answers, records=RECORDS, norms=NORMS)


def by_ref(out, key):
    return [f for f in out["flags"] if key in f["evidence"]["refs"]]


def q_keys(out):
    return {q["key"] for q in out["metrics"]["host_questions"]}


def check_span(t, s, text):
    t.assertEqual(text[s["start"]:s["end"]], s["quote"])


def check_flag(t, f, text):
    t.assertEqual(f["gate"], "G6")
    t.assertTrue(f["id"].startswith("flg_"))
    t.assertIn(f["category"], CATEGORIES)
    t.assertIn(f["category"], {"genre_missing", "genre_cliche", "legal"})
    t.assertIn(f["severity"], SEVERITY_RANK)
    t.assertIn(f["fix"]["action"], FIX_ACTIONS)
    t.assertTrue(1 <= f["guidestone"] <= 12)
    t.assertEqual(f["evidence"]["kind"], "genre_rule")
    t.assertTrue(f["evidence"]["refs"])
    t.assertIn(f["method"], ("D", "M"))
    t.assertIsInstance(f["message"], str)
    if f["span"] is not None:
        check_span(t, f["span"], text)
    if "anchor" in f["fix"]:
        check_span(t, f["fix"]["anchor"], text)


class TestG6(unittest.TestCase):
    def test_missing_must_has_null_span_and_anchor(self):
        out = run(gi())
        [f] = by_ref(out, "P02/1.2#M7")
        self.assertEqual(f["category"], "genre_missing")
        self.assertIsNone(f["span"])
        self.assertEqual(f["severity"], "major")  # core + sourced (J4 row 4)
        self.assertTrue(f["fix"]["anchor"]["quote"].startswith("She sat by the oven"))
        for f in out["flags"]:
            check_flag(self, f, TEXT)
        self.assertEqual(out["metrics"]["stage"], "questions")
        self.assertIsNone(out["pass"])

    def test_d_detectors(self):
        out = run(gi())
        self.assertFalse(by_ref(out, "P02/1.2#M9"))   # lexicon: "village" present
        self.assertFalse(by_ref(out, "P02/1.2#M13"))  # count: 5 paragraphs
        self.assertFalse(by_ref(out, "P02/1.2#M14"))  # opening regex
        self.assertIn("P02/1.2#M8", q_keys(out))      # empty graph falls back to a question
        self.assertEqual(out["metrics"]["handoff_to_other_gates"],
                         [{"key": "P02/1.2#M11", "covered_by": "G4"}])
        g = gi()
        g["graph"]["nodes"] = [{"id": "nod_1", "kind": "character", "attrs": {"role": "amateur_sleuth"}}]
        self.assertNotIn("P02/1.2#M8", q_keys(run(g)))

    def test_break_on_purpose_cliche_not_flagged(self):
        plain = run(gi())
        self.assertIn("P02/1.2#C3", q_keys(plain))  # needs the "turned?" answer
        out = run(gi(break_on_purpose=["P02/1.2#C3"]))
        self.assertNotIn("P02/1.2#C3", q_keys(out))
        final = run(gi(break_on_purpose=["P02/1.2#C3"]), ANSWERS)
        self.assertFalse(by_ref(final, "P02/1.2#C3"))
        self.assertEqual(final["metrics"]["cliche_chosen"], 1)

    def test_part_one_of_three_suppresses_end_musts(self):
        out = run(gi({"part_of_work": "part", "index": 1, "total": 3}))
        self.assertFalse(by_ref(out, "P02/1.2#M7"))
        self.assertNotIn("P02/1.2#M12", q_keys(out))
        self.assertEqual(out["metrics"]["must_not_yet"], 3)  # M7, M12, M15
        self.assertFalse(by_ref(out, "P02/1.2#M14"))  # opening still checked, and present
        later = run(gi({"part_of_work": "part", "index": 2, "total": 3}))
        self.assertEqual(later["metrics"]["must_not_applicable"], 1)  # opening record on part 2
        last = run(gi({"part_of_work": "part", "index": 3, "total": 3}))
        self.assertTrue(by_ref(last, "P02/1.2#M7"))

    def test_length_guess_when_no_position(self):
        g = gi(length={"target_words": 5000})
        del g["draft"]["position"]
        self.assertFalse(by_ref(run(g), "P02/1.2#M7"))

    def test_answers_merge_gives_valid_flags(self):
        out = run(gi(), ANSWERS)
        m = out["metrics"]
        self.assertEqual(m["stage"], "final")
        self.assertEqual(m["host_questions"], [])
        for f in out["flags"]:
            check_flag(self, f, TEXT)
        self.assertFalse(by_ref(out, "P02/1.2#M1"))  # quote in paragraph 1, max_index 2
        self.assertFalse(by_ref(out, "P02/1.2#M8"))
        [m12] = by_ref(out, "P02/1.2#M12")
        self.assertEqual((m12["method"], m12["severity"]), ("M", "minor"))
        self.assertIn("anchor", m12["fix"])
        self.assertIn("P02/1.2#M15", m["cannot_tell"])  # quote not in draft
        [c3] = by_ref(out, "P02/1.2#C3")
        self.assertEqual((c3["category"], c3["severity"], c3["span"]["quote"]),
                         ("genre_cliche", "info", "secret passage"))
        self.assertFalse(by_ref(out, "P02/1.2#C8"))
        self.assertEqual(m["answers_ignored"], ["P99/9.9#M1"])

    def test_turned_cliche_is_chosen(self):
        ans = copy.deepcopy(ANSWERS)
        ans["answers"][6] = {"key": "P02/1.2#C3", "turned": "yes",
                             "turned_quote": "That night Meera found a secret passage"}
        self.assertFalse(by_ref(run(gi(), ans), "P02/1.2#C3"))

    def test_banned_and_loved(self):
        g = gi()
        g["angle"]["banned_moves"] = ["P02/1.2#C3"]
        [f] = by_ref(run(g), "P02/1.2#C3")
        self.assertEqual(f["severity"], "major")
        g = gi(voice_samples={"love": ["I adore a secret passage in a mystery"], "hate": []})
        out = run(g)
        self.assertFalse(by_ref(out, "P02/1.2#C3"))
        self.assertNotIn("P02/1.2#C3", q_keys(out))

    def test_break_on_purpose_must(self):
        g = gi(break_on_purpose=["P02/1.2#M7"])
        out = run(g)
        self.assertEqual([q["type"] for q in out["metrics"]["host_questions"] if q["key"] == "P02/1.2#M7"],
                         ["break_intent"])
        [f] = by_ref(run(g, {"answers": [{"key": "P02/1.2#M7", "alternative": "no"}]}), "P02/1.2#M7")
        self.assertEqual((f["severity"], f["fix"]["action"]), ("info", "ask_user"))
        ok = {"answers": [{"key": "P02/1.2#M7", "alternative": "yes",
                           "alternative_quote": "Something did not fit"}]}
        out = run(g, ok)
        self.assertFalse(by_ref(out, "P02/1.2#M7"))
        self.assertEqual(out["metrics"]["must_broken_on_purpose"], 1)

    def test_blend_merge(self):
        g = gi(blend=["P02/1.4"])
        _, _, chosen, _ = g6.resolve(g, RECORDS)
        keys = {r["key"] for r in chosen}
        self.assertNotIn("P02/1.4#C2", keys)  # rule 4: blend's cliche is the primary's must
        ans = {"answers": [{"key": "P02/1.4#M20", "answer": "no"}]}
        [f] = by_ref(run(g, ans), "P02/1.4#M20")
        self.assertEqual(f["severity"], "info")
        self.assertTrue(f["message"].startswith("From your blend, P02/1.4"))

    def test_brief_vs_norm(self):
        m = run(gi(explain_level="lean", pace="fast"))["metrics"]
        self.assertEqual(len(m["brief_vs_norm"]), 2)
        self.assertEqual(run(gi(explain_level="balanced", pace="steady"))["metrics"]["brief_vs_norm"], [])
        m = run(gi(explain_level="lean", break_on_purpose=["explain_level"]))["metrics"]
        self.assertEqual(m["brief_vs_norm"], [])
        self.assertEqual(m["keep_break_unmapped"], [])

    def test_memoir_question(self):
        g = gi(primary="P14/1.1")
        out = run(g)
        self.assertIn("memoir", q_keys(out))
        ans = {"answers": [], "memoir": [{"quote": "Mrs Sen", "kind": "person"}, {"quote": "not in text"}]}
        [f] = by_ref(run(g, ans), "memoir")
        self.assertEqual((f["severity"], f["fix"]["action"], f["span"]["quote"]), ("info", "ask_user", "Mrs Sen"))
        g["brief"]["permissions"]["invent_personal_detail"] = True
        self.assertNotIn("memoir", q_keys(run(g)))

    def test_dedupe_against_g1(self):
        s = TEXT.index("secret passage")
        g = gi()
        g["prior_flags"] = [{"gate": "G1", "severity": "minor",
                             "span": {"start": s, "end": s + 14, "quote": "secret passage"}}]
        out = run(g, ANSWERS)
        self.assertFalse(by_ref(out, "P02/1.2#C3"))
        self.assertEqual(out["metrics"]["cliche_deduped"], 1)

    def test_filter_to_brief_genre(self):
        extra = [dict(RECORDS[0], key="P02/0#M90", applies_to=["P02"], text="a puzzle the reader can follow"),
                 dict(RECORDS[10], key="P02/1.2#C11", text="Secret passage beyond one."),
                 dict(RECORDS[11], key="P02/1.2#C12", text="any item in G1(b)"),
                 dict(RECORDS[0], key="P12/1.2#M1", applies_to=["P12/1.2"], text="matla")]
        out = g6.run(gi(), records=RECORDS + extra, norms=NORMS)
        m = out["metrics"]
        self.assertIn("P02/0#M90", q_keys(out))  # package-wide record loads
        self.assertNotIn("P02/1.4#M20", q_keys(out))  # other subgenre does not
        self.assertNotIn("P12/1.2#M1", q_keys(out))  # other package does not
        self.assertEqual(m["records_skipped"], {"other_subgenre": 2, "dropped": 0, "duplicate": 1})
        self.assertIn({"key": "P02/1.2#C12", "covered_by": "G1"}, m["handoff_to_other_gates"])

    def test_not_applicable_answer(self):
        ans = copy.deepcopy(ANSWERS)
        ans["answers"][2] = {"key": "P02/1.2#M12", "answer": "not_applicable"}
        ans["answers"][6] = {"key": "P02/1.2#C3", "answer": "not_applicable"}
        out = run(gi(), ans)
        self.assertFalse(by_ref(out, "P02/1.2#M12"))
        self.assertFalse(by_ref(out, "P02/1.2#C3"))
        self.assertEqual(out["metrics"]["must_not_applicable"], 1)

    def test_form_aware_fixes(self):
        poem = ("The lamp burns low, and still you keep the night,\n"
                "I fold my hands around the old, slow light.\n")
        recs = [dict(RECORDS[0], key="P12/1.2#M10", applies_to=["P12/1.2"], tier="core", when="by_end",
                     text="maqta with the poet's name", evidence={"status": "sourced", "rows": ["E1"], "source_line": "t"},
                     detector={"type": "regex", "spec": {"pattern": "Asha", "flags": ""}}),
                dict(RECORDS[10], key="P12/1.2#C4", applies_to=["P12/1.2"], text="a rhyme from the narrow pool",
                     detector={"type": "regex", "spec": {"pattern": r"\blight\b", "flags": "i"}})]
        g = gi(primary="P12/1.2", form="ghazal (English)")
        g["draft"]["text"] = poem
        out = g6.run(g, {"answers": [{"key": "P12/1.2#C4", "turned": "no"}]}, records=recs, norms=[])
        [m10] = by_ref(out, "P12/1.2#M10")
        self.assertEqual(m10["fix"]["action"], "ask_user")  # never "rewrite"/"cut" on a form element
        [c4] = by_ref(out, "P12/1.2#C4")
        self.assertEqual(c4["fix"]["action"], "ask_user")
        g["brief"]["context"] = {"facts": ["Qafiya: the '-ight' sound"], "must_include": []}
        out = g6.run(g, {"answers": []}, records=recs, norms=[])
        self.assertFalse(by_ref(out, "P12/1.2#C4"))  # the user's own stated rhyme is a choice
        self.assertEqual(out["metrics"]["cliche_chosen"], 1)

    def test_no_questions_is_final_and_legal_tail_once(self):
        rec = dict(RECORDS[1], legal=True, text="a disclosure label. ⚖️ Verify with CA/lawyer")
        out = g6.run(gi(), records=[rec], norms=[])
        self.assertEqual(out["metrics"]["stage"], "final")
        [f] = out["flags"]
        self.assertEqual(f["message"].count("Verify with CA/lawyer"), 1)

    def test_cli_on_real_data(self):
        """Smoke: the shipped checklist loads and both passes print valid output."""
        with tempfile.TemporaryDirectory() as d:
            inp, ans = Path(d) / "in.json", Path(d) / "ans.json"
            inp.write_text(json.dumps(gi()), encoding="utf-8")
            ans.write_text('{"answers": []}', encoding="utf-8")
            cmd = [sys.executable, str(ROOT / "gates" / "g6_genre_fit.py")]
            p1 = json.loads(subprocess.run(cmd + [str(inp)], capture_output=True, check=True,
                                           encoding="utf-8").stdout)
            self.assertEqual(p1["gate"], "G6")
            self.assertTrue(p1["metrics"]["host_questions"])
            p2 = json.loads(subprocess.run(cmd + ["--answers", str(ans), str(inp)], capture_output=True,
                                           check=True, encoding="utf-8").stdout)
            self.assertEqual(p2["metrics"]["stage"], "final")
            for f in p2["flags"]:
                check_flag(self, f, TEXT)


if __name__ == "__main__":
    unittest.main()
