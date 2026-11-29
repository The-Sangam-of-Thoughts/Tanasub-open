import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import grade_card as gc  # noqa: E402

TEXT = "The kettle sang. A wave of sadness washed over her. India's number one sweet shop."


def sp(a, b):
    return {"start": a, "end": b, "quote": TEXT[a:b]}


def fl(fid, gate, a, b, sev="minor", cat="slop", action="cut", status=None, gs=12, msg="m"):
    f = {"id": fid, "gate": gate, "span": sp(a, b) if a is not None else None, "guidestone": gs,
         "category": cat, "severity": sev, "message": msg, "fix": {"action": action},
         "evidence": {"kind": "pattern", "refs": ["pat_x"]}, "method": "D", "status": status or "open"}
    return f


def out(gate, flags, passed=None, cost=None):
    return {"run_id": "run_t", "gate": gate, "gate_version": "t", "flags": flags,
            "metrics": {}, "pass": passed,
            "cost": cost or {"model_calls": 0, "input_tokens": 0, "output_tokens": 0}}


class OverlapRule(unittest.TestCase):
    def test_higher_severity_wins_across_gate_order(self):
        g1 = fl("a", "G1", 17, 50, sev="minor")
        g4 = fl("b", "G4", 20, 40, sev="major", cat="over_explain", gs=1)
        flags, _ = gc.merge([out("G4", [g4]), out("G1", [g1])])
        self.assertEqual(g1.get("superseded_by"), "b")
        self.assertNotIn("superseded_by", g4)

    def test_tie_goes_to_earlier_gate(self):
        g5 = fl("c", "G5", 17, 30, cat="word_fit", action="swap", gs=9)
        g2 = fl("d", "G2", 20, 40, cat="symbol", action="sharpen", gs=7)
        gc.merge([out("G2", [g2]), out("G5", [g5])])
        self.assertEqual(g2.get("superseded_by"), "c")
        self.assertNotIn("superseded_by", g5)


class Card(unittest.TestCase):
    def test_error_output_becomes_error_row(self):
        card = gc.build_card([out("G1", []), {"gate": "G3", "error": "graph missing"}])
        rows = {r["gate"]: r for r in card["rows"]}
        self.assertEqual(rows["G3"]["status"], "error")
        self.assertEqual(rows["G1"]["status"], "not_calibrated")
        self.assertIn("COULD NOT RUN", gc.render_markdown(card))

    def test_unreadable_file_and_bad_flag_become_error(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d, "g2_out.json")
            bad.write_text("{not json", encoding="utf-8")
            outs = gc.load_outputs([str(bad)])
        broken = out("G6", [dict(fl("e", "G6", 0, 5), category="sensitivity")])
        card = gc.build_card(outs + [broken])
        self.assertEqual([r["status"] for r in card["rows"]], ["error", "error"])
        self.assertEqual([r["gate"] for r in card["rows"]], ["G2", "G6"])

    def test_status_values(self):
        card = gc.build_card([out("G1", [], passed=True), out("G5", [fl("f", "G5", 0, 3)], passed=False)])
        self.assertEqual([r["status"] for r in card["rows"]], ["pass", "flag"])

    def test_legal_always_in_legal_notes(self):
        legal = fl("L", "G3", 52, 66, sev="info", cat="legal", action="ask_user", gs=6,
                   msg="A superiority claim with no proof on file.")
        big = fl("M", "G1", 50, 70, sev="major")  # overlaps the legal span and outranks it
        card = gc.build_card([out("G1", [big]), out("G3", [legal])])
        self.assertEqual([f["id"] for f in card["legal_notes"]], ["L"])
        g3 = card["rows"][1]
        self.assertEqual(g3["counts"], {"info": 0, "minor": 0, "major": 0})
        self.assertEqual(g3["top"], [])
        self.assertIn("⚖️ Verify with CA/lawyer", gc.render_markdown(card))

    def test_top_three_severity_first_with_category_cap(self):
        flags = [fl(f"s{i}", "G1", i * 3, i * 3 + 2, sev="minor") for i in range(4)]
        flags += [fl("maj", "G1", 40, 45, sev="major", cat="voice_drift", gs=10)]
        card = gc.build_card([out("G1", flags)])
        top = card["rows"][0]["top"]
        self.assertEqual(len(top), 3)
        self.assertEqual(top[0]["id"], "maj")
        self.assertEqual(sum(f["category"] == "slop" for f in top), 2)
        self.assertEqual(card["rows"][0]["counts"], {"info": 0, "minor": 4, "major": 1})

    def test_fixed_counted_apart_and_logged(self):
        card = gc.build_card([out("G1", [fl("x", "G1", 0, 3, status="fixed")])], loops=1)
        row = card["rows"][0]
        self.assertEqual((row["fixed"], row["counts"]["minor"]), (1, 0))
        self.assertEqual(card["changes"][0]["kind"], "applied")
        self.assertEqual(card["loops_used"], 1)

    def test_loops_limit_and_cost_sum(self):
        with self.assertRaises(ValueError):
            gc.build_card([], loops=3)
        c = {"model_calls": 2, "input_tokens": 100, "output_tokens": 10}
        card = gc.build_card([out("G2", [], cost=c), out("G4", [], cost=c)])
        self.assertEqual(card["cost"], {"model_calls": 4, "input_tokens": 200, "output_tokens": 20})

    def test_templates_are_observations_not_orders(self):
        for text in list(gc.TRY.values()) + list(gc.ASK.values()):
            self.assertNotRegex(text.lower(), r"\byou must\b|\bnever\b")
        self.assertEqual(set(gc.ASK), set(gc.CATEGORIES))


class Targets(unittest.TestCase):
    def test_exclusions(self):
        flags = [
            fl("keep", "G1", 0, 16, status="protected_by_user"),
            fl("onkept", "G5", 4, 10, sev="major", cat="word_fit", action="swap", gs=9),  # on a kept span
            fl("win", "G1", 17, 50, sev="major"),
            fl("lose", "G4", 20, 40, cat="over_explain", gs=1, msg="restates"),  # superseded
            fl("info", "G1", 52, 60, sev="info"),
            fl("ask", "G6", 60, 70, cat="genre_cliche", action="ask_user", gs=3),
            fl("whole", "G6", None, None, cat="genre_missing", action="rewrite", gs=8),
            fl("done", "G5", 70, 75, cat="word_fit", action="swap", status="fixed", gs=9),
        ]
        by_gate = {}
        for f in flags:
            by_gate.setdefault(f["gate"], []).append(f)
        tg = gc.targets([out(g, fs) for g, fs in by_gate.items()])
        self.assertEqual([t["flag_id"] for t in tg], ["win"])
        self.assertEqual(tg[0]["also_keep_in_mind"], ["restates"])
        self.assertEqual((tg[0]["intent"], tg[0]["scope"], tg[0]["origin"]), ("cut", "span", "flag"))

    def test_reverted_and_legal_excluded(self):
        tg = gc.targets([out("G1", [fl("r", "G1", 0, 5, status="reverted"),
                                    fl("lg", "G1", 10, 15, cat="legal", gs=6),
                                    fl("ok", "G1", 20, 25)])])
        self.assertEqual([t["flag_id"] for t in tg], ["ok"])

    def test_user_text_coach_mode_and_mixed(self):
        outs = [out("G1", [fl("a", "G1", 0, 5), fl("b", "G1", 30, 40)])]
        self.assertEqual(gc.targets(outs, origin="user"), [])
        self.assertEqual(gc.targets(outs, mode="coach"), [])
        self.assertEqual(gc.targets(outs, origin="mixed"), [])  # unknown split: loop nothing
        tg = gc.targets(outs, origin="mixed", skill_spans=[{"start": 25, "end": 50}])
        self.assertEqual([t["flag_id"] for t in tg], ["b"])
        with self.assertRaises(ValueError):
            gc.targets(outs, origin="robot")


class Cli(unittest.TestCase):
    def test_cli_card_and_targets(self):
        with tempfile.TemporaryDirectory() as d:
            p1 = Path(d, "g1.json")
            p1.write_text(json.dumps(out("G1", [fl("a", "G1", 17, 50)])), encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT / "tools/grade_card.py"), str(p1),
                                "--loops", "2", "--lang", "hinglish"],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
            res = json.loads(r.stdout)
            self.assertEqual(res["card"]["loops_used"], 2)
            self.assertTrue(res["translate"])
            self.assertIn("Fresh phrasing (G1)", res["markdown"])
            r = subprocess.run([sys.executable, str(ROOT / "tools/grade_card.py"), "targets", str(p1)],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual([t["flag_id"] for t in json.loads(r.stdout)], ["a"])
            r = subprocess.run([sys.executable, str(ROOT / "tools/grade_card.py"), "targets", str(p1),
                                "--origin", "user", "--mode", "write"],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(json.loads(r.stdout), [])


if __name__ == "__main__":
    unittest.main()
