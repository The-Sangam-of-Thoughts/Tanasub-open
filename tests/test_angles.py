import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures" / "angles"
sys.path.insert(0, str(ROOT / "tools"))
import angles  # noqa: E402


def load(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


BRIEF, P2, P3, P3_BAD, P4 = (load(n) for n in ("brief.json", "p2.json", "p3_good.json", "p3_bad.json", "p4.json"))
P5, P5_BAD, P6, P6_EARLY = (load(n) for n in ("p5_good.json", "p5_bad.json", "p6_good.json", "p6_early.json"))
RECORDS = load("checklist.json")["records"]


def contract():
    out, errs = angles.build_contract(BRIEF, P2, P5, records=RECORDS)
    assert not errs, errs
    return out["contract"]


class Check(unittest.TestCase):
    def test_good_steps_pass(self):
        for d in (P2, P3, P4, P5, P6):
            self.assertEqual(angles.check(d, BRIEF, P2, "B"), [], d["step"])

    def test_p2_needs_three_takes(self):
        self.assertTrue(angles.check({"step": "P2", "obvious_take": "x", "common_takes": ["y", ""]}))

    def test_p3_bad(self):
        errs = "\n".join(angles.check(P3_BAD, BRIEF, P2, "B"))
        self.assertIn("operators must be the five distinct", errs)
        self.assertIn("a3: working is empty", errs)
        self.assertIn("a5: matches user_boundaries ['dead pet']", errs)

    def test_p3_track_and_seed(self):
        self.assertTrue(any("Track C sample must be empty" in e for e in angles.check(P3, BRIEF, track="C")))
        seeded = dict(BRIEF, angle_seed="a moth")
        self.assertTrue(any("angle_seed" in e for e in angles.check(P3, seeded, track="B")))

    def test_p3_devanagari_boundary_and_reworded_default(self):
        d = copy.deepcopy(P3)
        d["angles"][0]["sample"] = "उस रात हिंसा हुई।"
        d["angles"][1]["line"] = P2["obvious_take"]
        errs = "\n".join(angles.check(d, BRIEF, P2, "B"))
        self.assertIn("a1: matches user_boundaries ['हिंसा']", errs)
        self.assertIn("a2: line reuses the obvious take", errs)

    def test_p4_bad(self):
        d = copy.deepcopy(P4)
        del d["scores"][0]["fitting"]["rasa"]
        d["scores"][1]["new"] = 2
        self.assertEqual(len(angles.check(d)), 2)

    def test_p5_bad_fills(self):
        errs = angles.check(P5_BAD, BRIEF)
        self.assertEqual(len(errs), 3)
        self.assertTrue(any("permissions" in e for e in errs) and any("'form'" in e for e in errs))

    def test_p6_bad(self):
        d = copy.deepcopy(P6)
        d["structure"] = "zigzag"
        d["beats"][1]["n"] = 7
        self.assertEqual(len(angles.check(d)), 2)
        mystery = dict(BRIEF, genre={"primary": "P02/1.2"})
        self.assertTrue(any("solution_note" in e for e in angles.check(P6, mystery)))


class Rank(unittest.TestCase):
    def test_floor_then_new(self):
        out = angles.rank(BRIEF, P3, P4, P2, "B")
        self.assertEqual([o["id"] for o in out["shown"]], ["a4", "a1", "a5"])
        dropped = {d["id"]: d["reason"] for d in out["dropped"]}
        self.assertIn("invent_personal_detail", dropped["a2"])  # memoir hard fail drops it
        self.assertIn("ending_and_pace", dropped["a3"])
        self.assertEqual(out["shown"][0]["bands"]["new"], "high")
        self.assertEqual(out["shown"][2]["bands"]["new"], "medium")
        self.assertEqual(len(out["iteration_state"]["options"]), 5)
        self.assertEqual(out["obvious_take"], P2["obvious_take"])

    def test_track_a_shows_all_passing(self):
        self.assertEqual(len(angles.rank(BRIEF, P3, P4, P2, "A")["shown"]), 3)

    def test_seed_always_shown(self):
        p3 = copy.deepcopy(P3)
        p3["angles"][4]["from_seed"] = True
        p4 = copy.deepcopy(P4)
        p4["scores"][4]["new"] = 0.1
        p4["scores"][2]["fitting"]["ending_and_pace"] = "pass"  # a3 now outranks a5
        shown = angles.rank(BRIEF, p3, p4, P2, "B")["shown"]
        self.assertEqual(shown[-1]["id"], "a5")
        self.assertEqual(shown[-1]["label"], "your seed")
        self.assertEqual(len(shown), 3)

    def test_overlap_caps_new_and_legal_is_kept(self):
        p3, p4 = copy.deepcopy(P3), copy.deepcopy(P4)
        p3["angles"][0]["line"] = P2["obvious_take"]
        p4["scores"][4]["hard_fail"] = "uses a claim outside claims_allowed"
        out = angles.rank(BRIEF, p3, p4, P2, "B")
        opts = {o["id"]: o for o in out["iteration_state"]["options"]}
        self.assertEqual(opts["a1"]["scores"]["new"], angles.CONFIG["new_cap"])
        self.assertTrue(opts["a5"]["legal_note"].endswith("⚖️ Verify with CA/lawyer"))
        self.assertNotEqual(opts["a5"]["status"], "dropped")

    def test_partials_below_floor_drop(self):
        p4 = copy.deepcopy(P4)
        p4["scores"][0]["fitting"] = dict(dict.fromkeys(angles.FIT_ITEMS, "partial"), rasa="pass")  # 4/7
        self.assertIn("a1", [o["id"] for o in angles.rank(BRIEF, P3, p4, P2, "B")["shown"]])
        orig, angles.CONFIG = angles.CONFIG, dict(angles.CONFIG, fit_floor=0.6)
        try:
            dropped = {d["id"] for d in angles.rank(BRIEF, P3, p4, P2, "B")["dropped"]}
        finally:
            angles.CONFIG = orig
        self.assertIn("a1", dropped)


class Contract(unittest.TestCase):
    def test_banned_moves(self):
        c = contract()
        bm = c["banned_moves"]
        for b in BRIEF["user_boundaries"]:
            self.assertIn(b, bm)  # verbatim, Devanagari included
        self.assertIn("closing line that states the lesson about family", bm)
        self.assertIn("epiphany close", bm)
        self.assertNotIn("a wise elder explains the meaning", bm)  # kept in genre.keep
        self.assertNotIn("secret passage beyond one", bm)  # other genre
        self.assertNotIn("a consistent point of view", bm)  # a must, not a cliché
        self.assertIn(P2["obvious_take"], bm)
        self.assertIn(P2["common_takes"][1], bm)

    def test_markers_stripped(self):
        recs = RECORDS + [dict(RECORDS[1], key="P01/1.1#C9", text="the returning-to-sell-the-house setup *hypothesis*"),
                          dict(RECORDS[1], key="P01/1.1#C10", text='"bustling bazaar" (snippet)')]
        p5 = dict(P5, hate_moves=["a *tidy* moral, calibrate: pending"])
        bm = angles.build_contract(BRIEF, P2, p5, records=recs)[0]["contract"]["banned_moves"]
        self.assertIn("the returning-to-sell-the-house setup", bm)
        self.assertIn('"bustling bazaar"', bm)
        self.assertIn("a tidy moral", bm)
        self.assertFalse(any("*" in b or "hypothesis" in b or "snippet" in b for b in bm))

    def test_fields(self):
        out, _ = angles.build_contract(BRIEF, P2, P5, records=RECORDS)
        c = out["contract"]
        self.assertTrue(c["id"].startswith("ang_"))
        self.assertEqual(c["obvious_take"], P2["obvious_take"])
        self.assertEqual(c["rasa"], "karuna")
        self.assertEqual(c["pov"], "third person, close on the moth")
        self.assertEqual(c["scores"]["calibrate"], "pending")
        self.assertEqual(c["intended_symbols"], BRIEF["symbols"]["intended"])
        self.assertEqual(out["symbols_to_confirm"][0]["symbol"], "the moth")
        self.assertEqual(out["brief_update"], {"id": "brf_diwali1", "version": 2, "confirmed": False,
                                               "fills": P5["brief_fills"]})

    def test_rejects_bad_fills(self):
        out, errs = angles.build_contract(BRIEF, P2, P5_BAD, records=RECORDS)
        self.assertIsNone(out)
        self.assertEqual(len(errs), 3)

    def test_missing_pov_is_an_error(self):
        p5 = dict(P5, brief_fills=[])
        out, errs = angles.build_contract(BRIEF, P2, p5, records=RECORDS)
        self.assertIsNone(out)
        self.assertIn("pov", errs[0])


class Beats(unittest.TestCase):
    def test_good(self):
        self.assertEqual(angles.check_beats(BRIEF, contract(), P6), [])

    def test_early_turn(self):
        errs = angles.check_beats(BRIEF, contract(), P6_EARLY)
        self.assertEqual(len(errs), 1)
        self.assertIn("turn at beat 2 comes early", errs[0])

    def test_each_check(self):
        p6 = copy.deepcopy(P6)
        p6["beats"][2]["setback"] = False
        p6["beats"][2]["covers"] = []
        p6["beats"][4]["question"] = None
        p6["beats"][0]["words"] = 900
        p6["beats"][1]["new_info"] = "a DEAD PET on the stairs"
        errs = "\n".join(angles.check_beats(BRIEF, contract(), p6))
        for part in ("does not close a question", "'a power cut' is in no beat", "no setback",
                     "add to 1700", "beat 2: matches user_boundaries"):
            self.assertIn(part, errs)

    def test_beat_count_and_open_on_purpose(self):
        c = contract()
        c["open_questions"] = [{"question": "Does she come back?", "payoff_at": "open on purpose"}]
        errs = angles.check_beats(BRIEF, c, P6)
        self.assertTrue(any("ending is not open" in e for e in errs))
        self.assertEqual(angles.check_beats(dict(BRIEF, ending="open"), c, P6), [])
        long = dict(BRIEF, length={"target_words": 5000, "unit": "words"})
        p6 = copy.deepcopy(P6)
        for b in p6["beats"]:
            b["words"] = 1000
        self.assertTrue(any("5 beats for 5000 words" in e for e in angles.check_beats(long, c, p6)))

    def test_four_part(self):
        p6 = copy.deepcopy(P6)
        p6["structure"] = "four_part"
        p6["beats"] = p6["beats"][:4]
        brief = dict(BRIEF, length={"target_words": 800, "unit": "words"})
        p6["beats"][2]["turn"] = True
        p6["beats"][3]["question"] = "close"
        p6["beats"][3]["covers"] = ["a power cut"]
        c = dict(contract(), open_questions=[{"question": "q", "payoff_at": "end"}])
        self.assertEqual(angles.check_beats(brief, c, p6), [])
        p6["beats"][2]["turn"], p6["beats"][3]["turn"] = False, True
        self.assertTrue(any("not in part 3" in e for e in angles.check_beats(brief, c, p6)))


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "tools" / "angles.py"), *args],
                              capture_output=True, text=True, encoding="utf-8")

    def test_subcommands(self):
        f = lambda n: str(FIX / n)  # noqa: E731
        r = self.run_cli("check", f("p2.json"))
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "ok"))
        r = self.run_cli("check", f("p3_bad.json"), "--brief", f("brief.json"))
        self.assertEqual(r.returncode, 1)
        self.assertTrue(r.stdout.startswith("error:"))
        r = self.run_cli("rank", "--brief", f("brief.json"), "--p2", f("p2.json"), f("p3_good.json"), f("p4.json"))
        self.assertEqual([o["id"] for o in json.loads(r.stdout)["shown"]], ["a4", "a1", "a5"])
        r = self.run_cli("contract", "--brief", f("brief.json"), f("p2.json"), f("p5_good.json"))
        self.assertIn("dead pet", json.loads(r.stdout)["contract"]["banned_moves"])  # real g6 data
        r = self.run_cli("contract", "--brief", f("brief.json"), f("p2.json"), f("p5_bad.json"))
        self.assertEqual(r.returncode, 1)
        r = self.run_cli("beats", "--brief", f("brief.json"), "--contract", f("p5_good.json"), f("p6_early.json"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("comes early", r.stdout)


if __name__ == "__main__":
    unittest.main()
