import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gates"))
import g2_symbolism as g2  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "g2"
CATEGORIES = {"slop", "symbol", "continuity", "over_explain", "under_explain", "word_fit",
              "genre_missing", "genre_cliche", "legal", "effect_drift", "voice_drift"}
ACTIONS = {"cut", "bridge", "swap", "rewrite", "sharpen", "ask_user", "keep"}
EVIDENCE = {"pattern", "rate", "reading", "graph", "genre_rule", "source"}
GLOSS = "It stood for every summer he would not be home."


def load(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


def entry(out, symbol):
    return next(e for e in out["writes"]["symbol_updates"] if e["symbol"] == symbol)


class SpotTest(unittest.TestCase):
    def test_repeated_object_spotted_without_brief(self):
        gi = {"draft": load("kite_input.json")["draft"], "brief": {}}
        out = g2.spot(gi)
        self.assertEqual(out["metrics"]["symbols_deep"], ["kite"])
        self.assertIn("kite", out["reader_pack"]["probes"])
        self.assertEqual(out["metrics"]["k_deep"], 1)  # short-piece cap

    def test_reader_pack_hides_intent(self):
        pack = g2.spot(load("kite_input.json"))["reader_pack"]
        self.assertNotIn("grief", json.dumps(pack))
        self.assertNotIn("symbol", json.dumps(pack["probes"]))


class JudgeTest(unittest.TestCase):
    def run_judge(self, readings, gi=None):
        return g2.judge(gi or load("kite_input.json"), load(readings))

    def test_agreeing_readings_matching_intent_are_clear(self):
        out = self.run_judge("readings_clear.json")
        e = entry(out, "kite")
        self.assertEqual(e["reading_result"], "clear")
        self.assertEqual(e["verdict"], "keep")
        self.assertEqual([f for f in out["flags"] if "kite" in f["message"]], [])
        self.assertEqual(e["reading_stats"]["top_share"], 1.0)

    def test_readers_disagreeing_with_intent_is_misfire(self):
        out = self.run_judge("readings_misfire.json")
        e = entry(out, "kite")
        self.assertEqual(e["reading_result"], "misfire")
        self.assertEqual(e["verdict"], "fix")
        f = [f for f in out["flags"] if f.get("subtype") == "misfire"]
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0]["category"], f[0]["severity"]), ("symbol", "major"))

    def test_quoted_explanation_is_over_signposted(self):
        gi = load("kite_input.json")
        anchor = "a phone number, half rubbed away."
        gi["draft"]["text"] = gi["draft"]["text"].replace(anchor, anchor + " " + GLOSS)
        out = self.run_judge("readings_gloss.json", gi)
        self.assertEqual(entry(out, "kite")["reading_result"], "over_signposted")
        f = [f for f in out["flags"] if f["category"] == "over_explain"]
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0]["guidestone"], f[0]["span"]["quote"]), (1, GLOSS))

    def test_layered_mode_accepts_related_intent(self):
        gi = load("kite_input.json")
        gi["brief"]["symbols"]["mode"] = "layered"
        r = load("readings_misfire.json")
        r["clusters"]["kite"]["intent_match"]["relation"] = "related"
        self.assertEqual(entry(g2.judge(gi, r), "kite")["reading_result"], "clear")

    def test_flags_and_entries_follow_contract(self):
        gi = load("kite_input.json")
        text = gi["draft"]["text"]
        for name in ("readings_clear.json", "readings_misfire.json", "readings_gloss.json"):
            out = g2.judge(copy.deepcopy(gi), load(name))
            self.assertIsNone(out["pass"])
            for f in out["flags"]:
                self.assertTrue(f["id"].startswith("flg_"))
                self.assertEqual(f["gate"], "G2")
                self.assertIn(f["category"], CATEGORIES)
                self.assertIn(f["severity"], {"info", "minor", "major"})
                self.assertIn(f["fix"]["action"], ACTIONS)
                self.assertIn(f["evidence"]["kind"], EVIDENCE)
                self.assertIn(f["method"], {"D", "M"})
                self.assertTrue(1 <= f["guidestone"] <= 12)
                self.assertTrue(f["message"])
                s = f["span"]
                self.assertEqual(text[s["start"]:s["end"]], s["quote"])
            for e in out["writes"]["symbol_updates"]:
                for key in ("id", "node_id", "symbol", "meaning_in_work", "intended_by_user",
                            "arc", "verdict", "tests", "meaning_source"):
                    self.assertIn(key, e)
                self.assertIn(e["verdict"], {"keep", "sharpen", "fix", "cut", "ask_user"})

    def test_phrase_label_attaches_intent_and_misfire_spans_quoted_line(self):
        # intent attaches to a phrase label and a misfire quotes the planted line
        case = ROOT / "tests" / "fixtures" / "case_c08"
        brief = json.loads((case / "brief.json").read_text(encoding="utf-8"))
        text = (case / "draft.md").read_text(encoding="utf-8")
        gi = {"draft": {"id": "c08", "text": text, "version": 1}, "brief": brief,
              "angle": {"intended_symbols": brief["symbols"]["intended"]}}
        self.assertEqual(g2.spot(gi)["metrics"]["intended_missing"], [])
        out = g2.judge(gi, load("readings_c08.json"))
        e = entry(out, "lamp")
        self.assertTrue(e["intended_by_user"])
        self.assertEqual((e["meaning_source"], e["reading_result"]), ("user", "misfire"))
        f = next(f for f in out["flags"] if f.get("subtype") == "misfire")
        planted = "She lit the lamp the way one lights a lamp for the dead, and its smoke rose grey as a pyre."
        self.assertEqual(f["span"]["quote"], planted)
        self.assertEqual(f["related_span"]["start"], text.index("lamp"))

    def test_plain_noun_read_as_nothing_is_not_flagged(self):
        # a spotter-found noun is not a symbol, so no "sharpen" flag
        gi = {"draft": load("kite_input.json")["draft"], "brief": {}}
        out = g2.judge(gi, load("readings_nothing.json"))
        self.assertEqual([f for f in out["flags"] if f["category"] == "symbol"], [])
        self.assertEqual(out["metrics"]["not_symbols"], ["kite"])
        self.assertNotIn("reading_result", entry(out, "kite"))
        named = g2.judge(load("kite_input.json"), load("readings_nothing.json"))
        self.assertEqual([f["subtype"] for f in named["flags"]], ["too_vague"])

    def test_devanagari_words_match_whole(self):
        # vowel signs are word characters
        text = "उसने माला उठाई। माला पुरानी थी। रात को माला टूट गई। मोला नहीं आया।"
        gi = {"draft": {"id": "hi", "text": text, "version": 1},
              "brief": {"audience": {"language": "hi"},
                        "symbols": {"mode": "clear", "intended": [{"symbol": "माला", "meaning": "x"}]}}}
        out = g2.spot(gi)
        self.assertEqual((out["metrics"]["intended_missing"], out["metrics"]["symbols_deep"]), ([], ["माला"]))
        self.assertNotEqual(g2._slug("माला"), g2._slug("मोला"))
        self.assertEqual(len(g2._WORD.findall("माला टूट गई")), 3)

    def test_cli_judge(self):
        p = subprocess.run([sys.executable, str(ROOT / "gates" / "g2_symbolism.py"), "judge",
                            str(FIX / "kite_input.json"), "--readings", str(FIX / "readings_misfire.json")],
                           capture_output=True, text=True, encoding="utf-8", check=True)
        self.assertEqual(json.loads(p.stdout)["gate"], "G2")


if __name__ == "__main__":
    unittest.main()
