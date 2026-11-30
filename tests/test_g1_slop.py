"""Tests for gates/g1_slop.py. Run from the repo root:
    python -m unittest discover -s tests
"""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gates"))

import g1_slop  # noqa: E402
from common import CATEGORIES, FIX_ACTIONS, SEVERITY_RANK, read_input  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "g1"


def gi_for(text, **extra):
    gi = {"draft": {"id": "drf_t", "text": text, "version": 1}, "brief": {}}
    gi.update(extra)
    return gi


def families(out):
    return {f["subtype"] for f in out["flags"]}


def quotes(out):
    return " | ".join(f["span"]["quote"].lower() for f in out["flags"])


def pat(pid, forms, applies_in="both", scope="all", kind="phrase"):
    return {"id": pid, "family": pid, "kind": kind, "match": {"forms": forms}, "scope": scope,
            "applies_in": applies_in, "mode": "sight", "severity": "minor", "guidestone": 12,
            "fix": {"action": "cut"}, "evidence": {"status": "sourced", "refs": []}}


class TestG1(unittest.TestCase):

    def assert_contract(self, out, text):
        self.assertEqual(out["gate"], "G1")
        self.assertIsNone(out["pass"])
        self.assertEqual(out["cost"]["model_calls"], 0)
        for f in out["flags"]:
            for k in ("id", "gate", "span", "guidestone", "category", "severity", "message", "fix", "evidence", "method"):
                self.assertIn(k, f)
            self.assertTrue(f["id"].startswith("flg_"))
            self.assertEqual((f["gate"], f["category"], f["method"]), ("G1", "slop", "D"))
            self.assertIn(f["category"], CATEGORIES)
            self.assertIn(f["severity"], SEVERITY_RANK)
            self.assertIn(f["fix"]["action"], FIX_ACTIONS)
            self.assertIn(f["evidence"]["kind"], ("pattern", "rate"))
            self.assertTrue(1 <= f["guidestone"] <= 12)
            s = f["span"]
            self.assertEqual(s["quote"], text[s["start"]:s["end"]])
            self.assertNotIn("AI-written", f["message"])

    def test_planted_slop_flags_families(self):
        gi = read_input(["x", str(FIX / "planted_slop.md")])
        out = g1_slop.run(gi)
        self.assert_contract(out, gi["draft"]["text"])
        self.assertTrue({"closer", "orientation_opener", "cluster"} <= families(out), families(out))
        q = quotes(out)
        self.assertIn("heart pounded", q)
        self.assertIn("little did he know", q)
        self.assertIn("in the end", q)
        # under the word floor: rates are measured against the default baseline but not flagged
        self.assertEqual(out["metrics"]["by_family"]["neg_parallel"]["baseline_per_1000"], 2.0)
        self.assertFalse(out["metrics"]["by_family"]["neg_parallel"]["exceeded"])
        self.assertGreater(out["metrics"]["slop_per_1000"], 0)

    def test_ai_vocab_rate_flag_with_default_baseline(self):
        clean = (FIX / "clean.md").read_text(encoding="utf-8")
        text = "\n\n".join([clean] * 3) + "\n\nShe would delve into the intricate tapestry of the market."
        out = g1_slop.run(gi_for(text))
        self.assert_contract(out, text)
        rate = [f for f in out["flags"] if f["evidence"]["kind"] == "rate" and f["subtype"] == "ai_vocab"]
        self.assertEqual(len(rate), 1, out["metrics"]["by_family"])
        self.assertEqual(rate[0]["severity"], "minor")
        self.assertEqual(out["metrics"]["baseline_name"], "default_placeholder")

    def test_rate_flags_with_baseline(self):
        text = (FIX / "planted_slop.md").read_text(encoding="utf-8")
        gi = gi_for("\n\n".join([text] * 4), baseline={"name": "test", "rates": {"neg_parallel": 1.0, "rule_of_three": 1.0}})
        out = g1_slop.run(gi)
        self.assert_contract(out, gi["draft"]["text"])
        self.assertTrue({"neg_parallel", "rule_of_three"} <= families(out), families(out))
        self.assertTrue(out["metrics"]["by_family"]["neg_parallel"]["exceeded"])
        rate_flags = [f for f in out["flags"] if f["evidence"]["kind"] == "rate"]
        self.assertTrue(rate_flags)
        # an Indian audience caps rate flags at info; states and cities count
        for region in ("India", "Uttar Pradesh", "Meghalaya", "pan-India"):
            gi["brief"] = {"audience": {"region": region}}
            out = g1_slop.run(gi)
            rate = [f for f in out["flags"] if f["evidence"]["kind"] == "rate"]
            self.assertTrue(rate and all(f["severity"] == "info" for f in rate), region)

    def test_clean_paragraph_no_major(self):
        gi = read_input(["x", str(FIX / "clean.md")])
        out = g1_slop.run(gi)
        self.assert_contract(out, gi["draft"]["text"])
        self.assertEqual([f for f in out["flags"] if f["severity"] == "major"], [])
        self.assertEqual([f for f in out["flags"] if f["severity"] == "minor"], [])

    def test_love_sample_suppresses_family(self):
        clean = (FIX / "clean.md").read_text(encoding="utf-8")
        text = "\n\n".join([clean] * 3) + "\n\nIn the end, the river kept its own counsel."
        gi = gi_for(text, brief={"voice_samples": {"love": [text]}})
        out = g1_slop.run(gi)
        self.assertNotIn("closer", families(out))
        self.assertIn("closer", out["metrics"]["love_exempted"])
        gi["brief"]["voice_samples"]["love"] = []
        self.assertIn("closer", families(g1_slop.run(gi)))

    def test_short_love_sample_does_not_exempt(self):
        # R1 M12: a love sample under love_min_words proves nothing about the user's rate
        gi = read_input(["x", str(FIX / "love_closer.json")])
        out = g1_slop.run(gi)
        self.assertIn("closer", families(out))
        self.assertEqual(out["metrics"]["love_exempted"], [])

    def test_genre_keep_exempts(self):
        # R1 M11: a convention the user chose to keep is not flagged
        text = "Rohan sold the boat and kept the oars.\n\nIn the end, the river kept its own counsel."
        out = g1_slop.run(gi_for(text, brief={"genre": {"keep": ["the kahani irony closer: In the end, the river kept its own counsel."]}}))
        self.assertNotIn("closer", families(out))
        self.assertEqual(out["metrics"]["exempted"][0]["reason"], "keep")
        out = g1_slop.run(gi_for(text, brief={"genre": {"break_on_purpose": ["closer"]}}))
        self.assertNotIn("closer", families(out))

    def test_heading_not_scanned(self):
        # R1 M2: "SCENE 2." is a heading, not prose
        text = "SCENE 2.\n\nThe scene is a kitchen."
        out = g1_slop.run(gi_for(text), patterns=[pat("pat_scene", ["scene"])])
        self.assertEqual([f["span"]["start"] for f in out["flags"]], [text.index("The scene") + 4])

    def test_lone_ai_word_in_short_piece(self):
        # R1 M3: a lone "tapestry" in a short poem gives one info flag, not silence
        poem = "A tapestry of rain on the tin roof,\nthe neighbour's radio, low.\n"
        out = g1_slop.run(gi_for(poem))
        hit = [f for f in out["flags"] if "tapestry" in f["span"]["quote"].lower()]
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0]["severity"], "info")
        # a rate-only word family with no sight cousin also falls back to one info flag
        rate_pat = dict(pat("pat_promo", ["seamlessly", "elevate"]), mode="rate")
        out = g1_slop.run(gi_for("Elevate your mornings. It works seamlessly."), patterns=[rate_pat])
        self.assertEqual([(f["subtype"], f["severity"]) for f in out["flags"]], [("pat_promo", "info")])
        # structural rate detectors stay silent under the word floor
        out = g1_slop.run(gi_for("Salt, rice, and oil. It is not the price, it is the walk."), patterns=[])
        self.assertEqual(out["flags"], [])

    def test_crlf_paragraphs(self):
        # R1 M5: CRLF text keeps its paragraphs, so the closer is not read in paragraph 1
        text = "CHAPTER ONE\r\n\r\nIn the end, she bought rice.\r\n\r\nThe crow sat on the wall.\r\n"
        out = g1_slop.run(gi_for(text))
        self.assert_contract(out, text)
        self.assertNotIn("closer", families(out))

    def test_dialogue_only_pattern_ignored_in_narration(self):
        text = 'As you know, the dome leaks.\n\n"As you know, the dome leaks," said Ravi.'
        gi = gi_for(text)
        out = g1_slop.run(gi, patterns=[pat("pat_dlg_001", ["as you know"], applies_in="dialogue")])
        self.assert_contract(out, text)
        self.assertEqual(len(out["flags"]), 1)
        self.assertGreater(out["flags"][0]["span"]["start"], text.index('"'))

    def test_narration_only_pattern_ignored_in_dialogue(self):
        text = '"Little did he know," Asha laughed, "is how every bad story starts."'
        out = g1_slop.run(gi_for(text), patterns=[pat("pat_nar_001", ["little did he know"], applies_in="narration")])
        self.assertEqual(out["flags"], [])

    def test_scope_filters_by_genre(self):
        p = [pat("pat_p07_x", ["contract marriage"], scope=["P07/3.4#x"])]
        text = "It began as a contract marriage."
        self.assertEqual(g1_slop.run(gi_for(text), patterns=p)["flags"], [])
        self.assertEqual(len(g1_slop.run(gi_for(text, genre_refs=["P07/1.9"]), patterns=p)["flags"]), 1)

    def test_host_check_skipped_and_returned(self):
        craft = {"id": "hc_craft9_001", "kind": "host_check", "genre_ref": "craft/5#9", "describe": "x"}
        p07 = {"id": "hc_p07_x_001", "kind": "host_check", "genre_ref": "P07/3.4#x", "describe": "y"}
        out = g1_slop.run(gi_for("A plain line."), patterns=[], host_checks=[craft, p07])
        self.assertEqual(out["metrics"]["host_checks"], [craft])
        self.assertEqual(out["flags"], [])
        out = g1_slop.run(gi_for("A plain line.", genre_refs=["P07/1.9"]), patterns=[], host_checks=[craft, p07])
        self.assertEqual(out["metrics"]["host_checks"], [craft, p07])
        # with nothing passed, the data file's top-level host_checks list is read
        real = g1_slop.run(gi_for("A plain line."))["metrics"]["host_checks"]
        self.assertTrue(real and all(h["id"].startswith("hc_") for h in real))

    def test_user_boundary_and_hate(self):
        gi = gi_for("Her eyes sparkled like stars. Then the bell rang.",
                    brief={"user_boundaries": ["'eyes sparkled'"],
                           "voice_samples": {"hate": ["then the bell rang", "x " * 40], "love": []}})
        out = g1_slop.run(gi, patterns=[])
        sev = {f["subtype"]: f["severity"] for f in out["flags"]}
        self.assertEqual(sev, {"user_boundary": "major", "user_hate": "minor"})
        self.assertEqual(out["metrics"]["hate_needs_m1"], 1)
        self.assertEqual(out["metrics"]["hate_hits"], 2)

    def test_quiz_style_boundaries(self):
        # R1 M4: boundaries are instructions; match the quoted term, send unquoted topics to G6
        gi = gi_for("Sir, bhai, the lift is broken.\n\nDon't use delve here.",
                    brief={"user_boundaries": ["no 'bhai' as a filler tag word", "no talking animals", "avoid delve"]})
        out = g1_slop.run(gi, patterns=[])
        self.assertEqual(sorted(f["span"]["quote"] for f in out["flags"]), ["bhai", "delve"])
        self.assertTrue(all(f["severity"] == "major" for f in out["flags"]))
        self.assertEqual(out["metrics"]["boundaries_not_matchable"], ["no talking animals"])
        self.assertEqual(g1_slop.boundary_terms("don't use “yaar” or 'bro'"), ["yaar", "bro"])

    def test_coach_mode_never_rewrites(self):
        gi = read_input(["x", str(FIX / "planted_slop.md")])
        gi["draft"]["origin"] = "user"
        out = g1_slop.run(gi)
        self.assertTrue(out["flags"])
        self.assertNotIn("rewrite", {f["fix"]["action"] for f in out["flags"]})

    def test_offsets_with_curly_quotes_and_devanagari(self):
        text = "नमस्ते 😀 “Her heart pounded,” he said. Her heart pounded."
        out = g1_slop.run(gi_for(text))
        self.assert_contract(out, text)

    def test_check_m1(self):
        gi = gi_for("", brief={"voice_samples": {"hate": ["And so, dear reader, the lesson was clear."],
                                                  "love": ["The lesson was a hard one."]}})
        res = g1_slop.check_m1(gi, [
            {"kind": "phrase", "literal_or_regex": "dear reader", "level": "wording"},
            {"kind": "phrase", "literal_or_regex": "the lesson was", "level": "wording"},
            {"kind": "regex", "literal_or_regex": "(", "level": "wording"},
            {"kind": "phrase", "literal_or_regex": "morals", "level": "topic"},
            {"kind": "phrase", "literal_or_regex": "not in sample", "level": "wording"},
        ])
        self.assertEqual([c["literal_or_regex"] for c in res["kept"]], ["dear reader"])
        self.assertEqual(len(res["rejected"]), 4)

    def test_user_terms_word_boundary(self):
        # Substring in facts ("heartwood" contains "heart", "endless" contains "end") must NOT exempt "heart" or "at the end"
        p = [pat("pat_heart", ["heart"]), pat("pat_end", ["at the end"]), pat("pat_tap", ["tapestry"])]
        gi = gi_for("Her heart raced. At the end, the tapestry remained.",
                    brief={"context": {"facts": ["Heartwood is old.", "At the endless edge, a tapestry hung."]}})
        out = g1_slop.run(gi, patterns=p)
        self.assert_contract(out, gi["draft"]["text"])
        self.assertEqual(families(out), {"pat_heart", "pat_end"})

    def test_rule_of_three_exempts_concrete_and_brief_lists(self):
        clean = (FIX / "clean.md").read_text(encoding="utf-8")
        concrete = "\n\n".join([clean] * 3 + [
            "The pot held lentils, vegetables, and coconut.",
            "She served Sambar, Rasam, and Aviyal for lunch.",
            "The stall stocked lentils, vegetables, and coconut every morning.",
            "On Sundays they ordered Sambar, Rasam, and Aviyal.",
        ])
        out = g1_slop.run(gi_for(concrete, baseline={"name": "test", "rates": {"rule_of_three": 1.0}}), patterns=[])
        self.assert_contract(out, concrete)
        self.assertNotIn("rule_of_three", families(out))
        self.assertNotIn("rule_of_three", out["metrics"]["by_family"])

        # items present in brief.context.must_include or brief.claims_allowed are also exempted
        abstract_text = "\n\n".join([clean] * 3 + [
            "She spoke with clarity, grace, and resilience.",
            "He led with clarity, grace, and resilience.",
        ])
        out_must = g1_slop.run(
            gi_for(abstract_text, brief={"context": {"must_include": ["resilience"]}},
                   baseline={"name": "test", "rates": {"rule_of_three": 1.0}}),
            patterns=[],
        )
        self.assertNotIn("rule_of_three", families(out_must))

        out_claims = g1_slop.run(
            gi_for(abstract_text, brief={"claims_allowed": [{"claim": "builds resilience daily", "proof": "r1"}]},
                   baseline={"name": "test", "rates": {"rule_of_three": 1.0}}),
            patterns=[],
        )
        self.assertNotIn("rule_of_three", families(out_claims))

    def test_rule_of_three_flags_abstract_and_promo_tricolons(self):
        clean = (FIX / "clean.md").read_text(encoding="utf-8")
        slop = "\n\n".join([clean] * 3 + [
            "She spoke with clarity, grace, and resilience.",
            "The market was vibrant, bustling, and timeless.",
        ])
        out = g1_slop.run(gi_for(slop, baseline={"name": "test", "rates": {"rule_of_three": 1.0}}), patterns=[])
        self.assert_contract(out, slop)
        self.assertIn("rule_of_three", families(out))
        self.assertEqual(out["metrics"]["by_family"]["rule_of_three"]["count"], 2)
        self.assertTrue(out["metrics"]["by_family"]["rule_of_three"]["exceeded"])

    def test_cli(self):
        r = subprocess.run([sys.executable, str(ROOT / "gates" / "g1_slop.py"), str(FIX / "planted_slop.md")],
                           capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["gate"], "G1")


if __name__ == "__main__":
    unittest.main()
