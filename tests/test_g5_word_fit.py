"""G5 word-fit gate: planted faults, clean text, Hinglish, contract shape (stdlib unittest)."""

import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures" / "g5"
sys.path.insert(0, str(ROOT / "gates"))

import g5_word_fit as g5  # noqa: E402

CASUAL = {"form": "short story", "audience": {"age_band": "18 to 25", "region": "Lucknow, India",
                                               "language": "en", "formality": "low"}}
CODEMIX = {"tag_edge", "tag_reuse", "alternation", "language_mismatch"}


def load(name):
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


def gi_of(text, brief=None, **extra):
    return {"run_id": "run_t", "draft": {"id": "d", "text": text, "version": 1},
            "brief": copy.deepcopy(brief or CASUAL), **extra}


def by_quote(out, quote):
    return [f for f in out["flags"] if f["span"]["quote"].lower() == quote.lower()]


def check_flag(tc, f, text):
    tc.assertEqual(set(f) - {"related_span", "subtype", "superseded_by"},
                   {"id", "gate", "span", "guidestone", "category", "severity", "message", "fix",
                    "evidence", "method", "status"})
    tc.assertTrue(f["id"].startswith("flg_"))
    tc.assertEqual(f["gate"], "G5")
    tc.assertEqual(f["category"], "word_fit")
    tc.assertIn(f["guidestone"], range(1, 13))
    tc.assertIn(f["severity"], {"info", "minor", "major"})
    tc.assertIn(f["fix"]["action"], {"cut", "bridge", "swap", "rewrite", "sharpen", "ask_user", "keep"})
    tc.assertLessEqual(set(f["fix"]), {"action", "suggestion"})
    tc.assertIn(f["evidence"]["kind"], {"pattern", "rate", "reading", "graph", "genre_rule", "source"})
    tc.assertIsInstance(f["evidence"]["refs"], list)
    tc.assertIn(f["method"], {"D", "M"})
    tc.assertTrue(isinstance(f["message"], str) and f["message"])
    for key in ("span", "related_span"):
        if key in f:
            s = f[key]
            tc.assertTrue(0 <= s["start"] <= s["end"] <= len(text))
            tc.assertEqual(text[s["start"]:s["end"]], s["quote"])


def check_output(tc, out, text):
    tc.assertEqual(out["gate"], "G5")
    tc.assertIsNone(out["pass"])
    tc.assertEqual(out["cost"], {"model_calls": 0, "input_tokens": 0, "output_tokens": 0})
    tc.assertIsInstance(out["metrics"], dict)
    for f in out["flags"]:
        check_flag(tc, f, text)


class Register(unittest.TestCase):
    def test_formal_word_flagged_for_casual_reader(self):
        gi = load("casual_formal")
        out = g5.run(gi)
        f = by_quote(out, "commence")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["subtype"], "register")
        self.assertEqual(f[0]["fix"], {"action": "swap", "suggestion": "start"})
        self.assertTrue(by_quote(out, "endeavour"))

    def test_same_word_not_flagged_at_high_formality(self):
        gi = load("casual_formal")
        gi["brief"]["audience"]["formality"] = "high"
        self.assertFalse(by_quote(g5.run(gi), "commence"))

    def test_dialogue_speaker_who_fits_is_not_flagged(self):
        out = g5.run(load("dialogue_fit"))  # a judge says "commence"
        self.assertFalse(by_quote(out, "commence"))

    def test_dialogue_speaker_unknown_fit_goes_to_m1_as_info(self):
        out = g5.run(load("dialogue_unfit"))  # a student says it: candidate for M1, never minor
        f = by_quote(out, "commence")
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0]["subtype"], f[0]["severity"]), ("speaker_fit", "info"))
        self.assertTrue(out["metrics"]["m1"]["needed"])

    def test_three_rare_words_in_one_sentence_is_minor(self):
        out = g5.run(gi_of("We shall subsequently commence and endeavour to win."))
        reg = [f["severity"] for f in out["flags"] if f["subtype"] == "register"]
        self.assertEqual(reg, ["minor"] * 3)

    def test_voice_samples_using_the_word_turn_it_to_keep(self):
        gi = load("casual_formal")
        gi["brief"]["voice_samples"] = {"love": ["Let us commence, I said, and we did."], "hate": []}
        self.assertEqual(by_quote(g5.run(gi), "commence")[0]["fix"]["action"], "keep")

    def test_genre_keep_exempts_word(self):
        gi = load("casual_formal")
        gi["brief"]["genre"] = {"keep": ["commence"], "break_on_purpose": []}
        self.assertFalse(by_quote(g5.run(gi), "commence"))

    def test_swap_never_lands_on_user_boundary(self):
        gi = load("casual_formal")
        gi["brief"]["user_boundaries"] = ["start"]
        self.assertEqual(by_quote(g5.run(gi), "commence")[0]["fix"]["suggestion"], "begin")


class Stale(unittest.TestCase):
    def test_stale_idiom_in_narration_is_minor(self):
        f = by_quote(g5.run(gi_of("It was raining cats and dogs when the bus came.")), "raining cats and dogs")
        self.assertEqual((f[0]["severity"], f[0]["evidence"]["refs"]), ("minor", ["stl_0001"]))

    def test_stale_idiom_in_dialogue_is_left_alone(self):
        out = g5.run(gi_of('"It is raining cats and dogs," said Kabir.'))
        self.assertFalse(by_quote(out, "raining cats and dogs"))

    def test_indian_english_only_flagged_for_non_indian_reader(self):
        text = "He passed out of college in 2019 and moved to Pune."
        self.assertFalse(by_quote(g5.run(gi_of(text)), "passed out of"))
        brief = copy.deepcopy(CASUAL)
        brief["audience"]["region"] = "London, UK"
        f = by_quote(g5.run(gi_of(text, brief)), "passed out of")
        self.assertEqual(f[0]["severity"], "info")


class Hinglish(unittest.TestCase):
    def test_latin_hinglish_not_flagged_as_english(self):
        gi = load("hinglish")
        out = g5.run(gi)
        check_output(self, out, gi["draft"]["text"])
        hindi = {t["low"] for t in g5.Doc(gi).toks if t["hi"]}
        self.assertGreater(len(hindi), 10)
        for f in out["flags"]:
            if f["span"]["quote"].lower() in hindi:
                self.assertIn(f["subtype"], CODEMIX)
        self.assertGreater(out["metrics"]["code_mix"]["hi_token_share"], 0.5)
        self.assertFalse([f for f in out["flags"] if f["subtype"] in {"register", "repeat", "spelling_mix"}])

    def test_hindi_in_english_brief_is_one_info_flag(self):
        gi = load("hinglish")
        gi["brief"]["audience"]["language"] = "en"
        mism = [f for f in g5.run(gi)["flags"] if f["subtype"] == "language_mismatch"]
        self.assertEqual(len(mism), 1)
        self.assertEqual((mism[0]["severity"], mism[0]["fix"]["action"]), ("info", "ask_user"))

    def test_tag_word_at_every_sentence_edge(self):
        brief = load("hinglish")["brief"]
        text = "Exam was tough, yaar. Bhai, the canteen was closed. We went home early, yaar. Bhai, tomorrow is better."
        out = g5.run(gi_of(text, brief))
        self.assertEqual(len([f for f in out["flags"] if f["subtype"] == "tag_edge"]), 4)


class RepeatsFlowSpelling(unittest.TestCase):
    def test_repeated_word_and_openers(self):
        text = "The lantern swung. The lantern creaked. The wind pushed the lantern again."
        out = g5.run(gi_of(text))
        rep = [f for f in out["flags"] if f["subtype"] == "repeat"]
        self.assertEqual(rep[0]["span"]["quote"], "lantern")
        self.assertIn("related_span", rep[0])
        self.assertTrue([f for f in out["flags"] if f["subtype"] == "repeat_opener"])

    def test_dialogue_echo_by_different_speakers_not_a_repeat(self):
        text = ('"Where is the lantern?" asked Kabir. "The lantern is outside," said Mehra. '
                '"Which lantern?" asked Kabir.')
        self.assertFalse([f for f in g5.run(gi_of(text))["flags"] if f["subtype"] == "repeat"])

    def test_flow_gap_run_in_essay(self):
        brief = {"form": "essay", "audience": {"language": "en", "formality": "mid", "awareness": "problem"}}
        text = ("Rivers carry silt to the sea. Markets in the old city open at dawn. "
                "Monsoon clouds gather over the hills in June. Cricket matches fill the parks on Sundays.")
        f = [f for f in g5.run(gi_of(text, brief))["flags"] if f["subtype"] == "flow_gap"]
        self.assertEqual((len(f), f[0]["severity"]), (1, "minor"))

    def test_flow_off_for_poem(self):
        brief = {"form": "poem", "audience": {"language": "en", "formality": "mid"}}
        text = "Rivers carry silt. Markets open at dawn. Clouds gather in June. Cricket fills the parks."
        self.assertEqual(g5.run(gi_of(text, brief))["metrics"]["flow_checks_run"], [])

    def test_spelling_mix(self):
        out = g5.run(gi_of("The colour matched her favorite scarf. Her favourite colour was green."))
        f = [f for f in out["flags"] if f["subtype"] == "spelling_mix"]
        self.assertEqual([x["span"]["quote"] for x in f], ["favorite"])
        self.assertEqual(f[0]["fix"]["suggestion"], "favourite")


class Clean(unittest.TestCase):
    def test_clean_text_has_no_major_or_minor(self):
        gi = load("clean")
        out = g5.run(gi)
        check_output(self, out, gi["draft"]["text"])
        self.assertFalse([f for f in out["flags"] if f["severity"] in ("major", "minor")])

    def test_prior_flags_do_not_drop_g5_flags(self):  # R1 M9: overlap is the grade card's job
        gi = load("casual_formal")
        i = gi["draft"]["text"].index("commence")
        gi["prior_flags"] = [{"gate": "G1", "span": {"start": i, "end": i + 8, "quote": "commence"}}]
        self.assertTrue(by_quote(g5.run(gi), "commence"))


class WordFitRegressions(unittest.TestCase):
    """Regression cases for G5."""

    def test_m1_india_uses_shared_check(self):
        text = "He passed out of college in 2019 and moved to Shillong."
        for region in ("Meghalaya", "pan-India", "Tamil Nadu (a national campus)"):
            brief = copy.deepcopy(CASUAL)
            brief["audience"]["region"] = region
            self.assertFalse(by_quote(g5.run(gi_of(text, brief)), "passed out of"), region)

    def test_m6_two_uses_is_ordinary_english(self):
        out = g5.run(gi_of("The kettle sang. She lifted the kettle off the stove."))
        self.assertFalse([f for f in out["flags"] if f["subtype"] == "repeat"])

    def test_m6_repeats_are_info_and_skip_anchor_nouns(self):
        text = "\n\n".join(f"The kettle was old. Ravi filled the kettle and the kettle sang, part {n}." for n in range(3))
        self.assertFalse([f for f in g5.run(gi_of(text))["flags"] if f["subtype"] == "repeat"])  # in 3 paragraphs
        out = g5.run(gi_of("Basically he ran the shop, basically ran the band, and basically ran the house."))
        rep = [f for f in out["flags"] if f["subtype"] == "repeat"]
        self.assertEqual([(f["span"]["quote"], f["severity"]) for f in rep], [("basically", "info")])

    def test_m6_cap_keeps_real_findings_ahead_of_repeats(self):
        names = [f"zor{chr(97 + n % 26)}{chr(97 + n // 26)}x" for n in range(30)]
        words = " ".join(f"{w} {w} {w}." for w in names)
        text = words + " It was raining cats and dogs."
        out = g5.run(gi_of(text))
        self.assertGreater(out["metrics"]["more_flags"], 0)
        self.assertTrue(by_quote(out, "raining cats and dogs"))
        self.assertFalse(out["metrics"]["m1"]["reasons"].count("candidates") and
                         all(f["subtype"] == "repeat" for f in out["flags"]))

    def test_m6_repeat_only_drafts_do_not_need_m1(self):
        out = g5.run(gi_of("The lantern swung. The lantern creaked. The wind pushed the lantern again."))
        self.assertNotIn("candidates", out["metrics"]["m1"]["reasons"])

    def test_m7_ghazal_radif_not_flagged(self):
        brief = {"form": "ghazal (English)", "genre": {"primary": "P12/1.2", "keep": [], "break_on_purpose": []},
                 "audience": {"language": "en", "formality": "mid"}}
        text = ("Who left the lamp on late at night in this house?\nWho kept the old slow light in this house?\n\n"
                "My father counted coins and then forgot;\nhe lost the sums' delight in this house.\n\n"
                "The neem grew past the quarrel at its root;\nits shadow takes the yard, left and right, in this house.")
        self.assertFalse([f for f in g5.run(gi_of(text, brief))["flags"] if f["span"]["quote"].lower() == "house"])
        brief["form"] = "poem"
        brief["genre"]["primary"] = "P07/1.1"  # a radif ends 3+ lines in any form
        self.assertFalse([f for f in g5.run(gi_of(text, brief))["flags"] if f["span"]["quote"].lower() == "house"])

    def test_m8_names_must_include_and_homographs_not_hindi(self):
        brief = copy.deepcopy(CASUAL)
        brief["context"] = {"facts": [], "must_include": ["Dadi"], "uploads": []}
        text = "Her grandson Abhi hands Dadi the petals. The shop sits in a niche by the gate."
        self.assertFalse([f for f in g5.run(gi_of(text, brief))["flags"] if f["subtype"] == "language_mismatch"])

    def test_m9_prior_flags_ignored(self):
        gi = gi_of("It was raining cats and dogs.", prior_flags=[
            {"gate": "G1", "span": {"start": 7, "end": 28, "quote": "raining cats and dogs"}}])
        self.assertTrue(by_quote(g5.run(gi), "raining cats and dogs"))

    def test_n6_flow_off_for_hinglish(self):
        self.assertEqual(g5.run(load("hinglish"))["metrics"]["flow_checks_run"], [])

    def test_n7_slang_in_dialogue_of_formal_piece(self):
        brief = {"form": "myth retelling", "audience": {"language": "en", "formality": "high"}}
        f = by_quote(g5.run(gi_of('"Chill, it is just a long trip," said Arjun.', brief)), "Chill")
        self.assertEqual((f[0]["subtype"], f[0]["severity"]), ("speaker_fit", "info"))

    def test_alternation_only_for_monolingual_swaps_when_not_native(self):
        brief = copy.deepcopy(load("hinglish")["brief"])
        brief["audience"]["code_mix"] = "light"
        text = ("Kal exam hai aur mujhe kuch yaad nahi. The library closes at nine tonight. "
                "Phir bhi mujhe kuch yaad nahi hai. The canteen coffee is terrible today. "
                "Phir bhi padh rahi hoon.")
        out = g5.run(gi_of(text, brief))
        self.assertTrue([f for f in out["flags"] if f["subtype"] == "alternation"])
        brief["audience"]["code_mix"] = "native"
        self.assertFalse([f for f in g5.run(gi_of(text, brief))["flags"] if f["subtype"] == "alternation"])

    def test_n9_m1_scan_cap_is_per_chunk_and_start_hint(self):
        gi = load("casual_formal")
        out = g5.run(gi)
        text = gi["draft"]["text"]
        i = text.index("the board")
        v = [{"quote": "the", "start": i, "label": "dated", "reason": "r"}] +             [{"quote": w, "label": "dated", "reason": "r"} for w in ("game", "dinner", "sister", "shrugged")]
        out = g5.apply_m1(gi, out, {"verdicts": v})
        self.assertEqual(out["metrics"]["m1"]["new"], 3)
        self.assertTrue([f for f in out["flags"] if f["span"]["start"] == i and f["span"]["quote"] == "the"])


class M1(unittest.TestCase):
    def test_apply_verdicts(self):
        gi = load("casual_formal")
        out = g5.run(gi)
        ids = {f["span"]["quote"]: f["id"] for f in out["flags"]}
        verdicts = {"verdicts": [
            {"flag_id": ids["commence"], "label": "fits", "reason": "Exact here.", "confidence": "high"},
            {"flag_id": ids["endeavour"], "label": "too_formal", "reason": "Kabir is ten.",
             "swaps": ["try"], "confidence": "low"},
            {"quote": "set out the board", "label": "dated", "reason": "Old phrasing.", "swaps": ["set up"],
             "confidence": "mid"},
            {"quote": "not in the draft", "label": "dated"},
            {"flag_id": "x", "label": "rubbish"}]}
        out = g5.apply_m1(gi, out, verdicts)
        check_output(self, out, gi["draft"]["text"])
        self.assertFalse(by_quote(out, "commence"))
        e = by_quote(out, "endeavour")[0]
        self.assertEqual((e["method"], e["fix"]["action"], e["evidence"]["kind"]), ("M", "ask_user", "reading"))
        n = by_quote(out, "set out the board")[0]
        self.assertEqual((n["severity"], n["fix"]["suggestion"]), ("minor", "set up"))
        m = out["metrics"]["m1"]
        self.assertEqual((m["dropped"], m["new"], m["invalid"]), (1, 1, 2))


class CLI(unittest.TestCase):
    def run_cli(self, *args):
        r = subprocess.run([sys.executable, str(ROOT / "gates" / "g5_word_fit.py"), *args],
                           capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_markdown_draft(self):
        out = self.run_cli(str(FIX / "clean.md"))
        check_output(self, out, (FIX / "clean.md").read_text(encoding="utf-8"))

    def test_m1_flag_file(self):
        out = self.run_cli(str(FIX / "casual_formal.json"), "--m1", str(FIX / "m1_verdicts.json"))
        self.assertFalse(by_quote(out, "commence"))
        self.assertTrue(out["metrics"]["m1"]["applied"])

    def test_every_fixture_validates(self):
        for p in sorted(FIX.glob("*.json")):
            if p.name.startswith("m1_"):
                continue
            gi = json.loads(p.read_text(encoding="utf-8"))
            check_output(self, self.run_cli(str(p)), gi["draft"]["text"])


if __name__ == "__main__":
    unittest.main()
