"""G3 continuity: planted continuity flaws and decoys (original fixture text)."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gates"))
import g3_continuity as g3  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "g3"


def gi(text, graph=None, position=None, brief=None, angle=None):
    d = {"id": "ch2", "version": 1, "text": text}
    if position:
        d["position"] = position
    return {"run_id": "run_t", "draft": d, "brief": brief or {}, "angle": angle or {},
            "graph": graph or {"nodes": [], "edges": []}}


def ext(**kinds):
    return {k: kinds.get(k, []) for k in g3.KINDS}


def by_sub(out, sub):
    return [f for f in out["flags"] if f.get("subtype") == sub]


class Fixture(unittest.TestCase):
    def test_cli_eye_colour_and_dead_speaker(self):
        r = subprocess.run([sys.executable, str(ROOT / "gates" / "g3_continuity.py"),
                            str(FIX / "input.json"), "--claims", str(FIX / "claims.json")],
                           capture_output=True, text=True, encoding="utf-8", check=True)
        out = json.loads(r.stdout)
        self.assertEqual(out["gate"], "G3")
        self.assertIsNone(out["pass"])
        c1, c4 = by_sub(out, "C1"), by_sub(out, "C4")
        self.assertEqual(len(c1), 1)
        self.assertEqual(c1[0]["span"]["quote"], "her green eyes")
        self.assertEqual(c1[0]["related_span"]["draft_id"], "ch1")
        self.assertEqual(c1[0]["related_span"]["quote"], "her brown eyes narrowed")
        self.assertEqual(len(c4), 1)
        self.assertEqual(c4[0]["severity"], "major")
        self.assertEqual(c4[0]["related_span"]["quote"], "Ravi died that winter")
        self.assertTrue(out["writes"]["staged"])
        self.assertTrue(all(f["guidestone"] == 6 for f in out["flags"]))


class AttributeClash(unittest.TestCase):
    TEXT = "Meera was twenty-eight. She moved to Delhi in May. Her home in Delhi was small. Meera was 31."

    def test_change_event_closes_old_value_and_numbers_parse(self):
        graph = {"nodes": [{"id": "nod_m", "kind": "character", "label": "Meera", "attrs": {}},
                           {"id": "nod_old", "kind": "fact", "label": "home",
                            "attrs": {"subject": "nod_m", "slot": "home", "value": "Pune", "stance": "narrated"},
                            "first_seen": {"start": 0, "end": 4, "quote": "Pune", "draft_id": "ch1"}}],
                 "edges": []}
        e = ext(
            events=[{"ref": "v1", "participants": ["nod_m"], "frame": "present",
                     "changes": [{"subject": "nod_m", "slot": "home", "to": "Delhi"}],
                     "quote": "She moved to Delhi in May"}],
            facts=[{"ref": "f1", "subject": "nod_m", "slot": "age", "value": "twenty-eight",
                    "stance": "narrated", "quote": "Meera was twenty-eight"},
                   {"ref": "f2", "subject": "nod_m", "slot": "home", "value": "Delhi",
                    "stance": "narrated", "quote": "Her home in Delhi was small"},
                   {"ref": "f3", "subject": "nod_m", "slot": "age", "value": "31",
                    "stance": "narrated", "quote": "Meera was 31"}])
        out = g3.run(gi(self.TEXT, graph), e)
        c1 = by_sub(out, "C1")
        self.assertEqual(len(c1), 1, c1)  # the move to Delhi is a change, not a clash
        self.assertEqual(c1[0]["severity"], "major")  # 28 vs 31, both numbers
        self.assertEqual(c1[0]["fix"]["action"], "ask_user")  # both sides in this draft
        self.assertEqual(c1[0]["related_span"]["quote"], "Meera was twenty-eight")

    def test_character_lie_is_not_a_clash(self):
        e = ext(facts=[{"ref": "f1", "subject": "x", "slot": "age", "value": "40", "stance": "narrated",
                        "quote": "Meera was twenty-eight"},
                       {"ref": "f2", "subject": "x", "slot": "age", "value": "31", "stance": "said_by",
                        "by": "y", "quote": "Meera was 31"}])
        self.assertEqual(by_sub(g3.run(gi(self.TEXT), e), "C1"), [])


class DeadThenActive(unittest.TestCase):
    TEXT = "Ravi died that winter. Years later Ravi laughed at the window."

    def _ext(self, frame):
        return ext(events=[
            {"ref": "v1", "participants": ["e1"], "frame": "present",
             "changes": [{"subject": "e1", "slot": "alive", "to": "false"}], "quote": "Ravi died that winter"},
            {"ref": "v2", "participants": ["e1"], "frame": frame, "quote": "Ravi laughed at the window"}])

    def test_flagged_in_present(self):
        f = by_sub(g3.run(gi(self.TEXT), self._ext("present")), "C4")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["related_span"]["quote"], "Ravi died that winter")

    def test_flashback_is_exempt(self):
        self.assertEqual(by_sub(g3.run(gi(self.TEXT), self._ext("flashback")), "C4"), [])


class WorldRule(unittest.TestCase):
    TEXT = "No boat crosses the river after dark. At midnight they rowed out under the stars."

    def test_forbidden_tag_flagged(self):
        e = ext(rules=[{"ref": "r1", "text": "No boat crosses after dark", "forbids": ["cross_river_night"],
                        "quote": "No boat crosses the river after dark"}],
                events=[{"ref": "v1", "participants": [], "frame": "present", "tags": ["cross_river_night"],
                         "quote": "they rowed out under the stars"}],
                rule_uses=[{"rule": "r1", "event": "v1", "quote": "they rowed out under the stars"}])
        f = by_sub(g3.run(gi(self.TEXT), e), "C6")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["related_span"]["quote"], "No boat crosses the river after dark")

    def test_rule_fit_not_flagged(self):
        e = ext(rules=[{"ref": "r1", "text": "t", "forbids": ["cross_river_night"],
                        "quote": "No boat crosses the river after dark"}],
                rule_uses=[{"rule": "r1", "event": None, "tags": ["wait"], "direction": "fits",
                            "quote": "At midnight"}])
        self.assertEqual(by_sub(g3.run(gi(self.TEXT), e), "C6"), [])


class Knowledge(unittest.TestCase):
    def test_unknown_source_flagged_witness_passes(self):
        text = "Kabir hid the key in the well. Later Tara went straight to the well."
        base = dict(
            events=[{"ref": "v1", "participants": ["kab"], "frame": "present", "quote": "Kabir hid the key"}],
            facts=[{"ref": "f1", "subject": "key", "slot": "location", "value": "well", "stance": "narrated",
                    "holds_from": "v1", "quote": "the key in the well"}])
        k = {"character": "tara", "kind": "uses", "fact": "f1", "quote": "Tara went straight to the well"}
        out = g3.run(gi(text), ext(**base, knowledge=[{**k, "how": "unknown"}]))
        self.assertEqual(len(by_sub(out, "C5")), 1)
        self.assertEqual(by_sub(out, "C5")[0]["fix"]["action"], "bridge")
        base["events"][0]["participants"].append("tara")
        out = g3.run(gi(text), ext(**base, knowledge=[{**k, "how": "witnessed"}]))
        self.assertEqual(by_sub(out, "C5"), [])


class OpenQuestions(unittest.TestCase):
    TEXT = "There was a letter with no name on it. The train left at six."
    Q = [{"ref": "q1", "text": "Who left the letter?", "qkind": "mystery",
          "quote": "a letter with no name on it"}]

    def test_not_flagged_before_last_part(self):
        out = g3.run(gi(self.TEXT, position={"part_of_work": "part", "index": 1, "total": 3}),
                     ext(questions_planted=self.Q))
        self.assertEqual(by_sub(out, "C10"), [])
        self.assertEqual(out["metrics"]["open_questions_open"], 1)

    def test_flagged_in_last_part(self):
        out = g3.run(gi(self.TEXT, position={"part_of_work": "part", "index": 3, "total": 3}),
                     ext(questions_planted=self.Q))
        f = by_sub(out, "C10")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["severity"], "minor")

    def test_paid_or_graph_question_in_last_part(self):
        last = {"part_of_work": "part", "index": 3, "total": 3}
        paid = [{"question": "q1", "how": "x", "quote": "The train left at six"}]
        self.assertEqual(by_sub(g3.run(gi(self.TEXT, position=last),
                                       ext(questions_planted=self.Q, questions_paid=paid)), "C10"), [])
        graph = {"nodes": [{"id": "nod_q0", "kind": "open_question", "label": "q",
                            "attrs": {"text": "Whose ring?", "state": "open"},
                            "first_seen": {"start": 0, "end": 3, "quote": "ring", "draft_id": "ch1"}}],
                 "edges": []}
        f = by_sub(g3.run(gi(self.TEXT, graph, position=last), ext()), "C10")
        self.assertEqual(len(f), 1)
        self.assertIsNone(f[0]["span"])
        self.assertEqual(f[0]["related_span"]["draft_id"], "ch1")


class Claims(unittest.TestCase):
    TEXT = "SunTile cuts your power bill by 40% in the first month."
    C = [{"ref": "c1", "text": "Cuts your power bill by 40%", "ctype": "number", "topic_key": "bill_saving",
          "quote": "cuts your power bill by 40%"}]

    def test_no_proof_is_legal_info(self):
        f = by_sub(g3.run(gi(self.TEXT), ext(claims=self.C)), "C9a")
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0]["category"], f[0]["severity"]), ("legal", "info"))
        self.assertTrue(f[0]["message"].endswith("⚖️ Verify with CA/lawyer"))

    def test_claim_in_brief_passes(self):
        brief = {"claims_allowed": [{"claim": "cuts your power bill by 40%", "proof": "test report 7"}]}
        out = g3.run(gi(self.TEXT, brief=brief), ext(claims=self.C))
        self.assertEqual(by_sub(out, "C9a"), [])
        claim = next(w for w in out["writes"]["graph_updates"] if w["kind"] == "claim")
        self.assertEqual(claim["attrs"]["proof"], "test report 7")


class Anchoring(unittest.TestCase):
    def test_bad_quote_dropped_and_spans_from_code(self):
        text = "Asha   waited\nby the  gate."
        e = ext(entities=[{"ref": "e1", "name_as_written": "Asha", "quote": "Asha waited by the gate"},
                          {"ref": "e2", "name_as_written": "Nobody", "quote": "not in the text"}])
        out = g3.run(gi(text), e)
        self.assertEqual(out["metrics"]["quote_check_failed"], 1)
        node = out["writes"]["graph_updates"][0]
        self.assertEqual(node["first_seen"]["quote"], "Asha   waited\nby the  gate")
        self.assertEqual(node["first_seen"]["draft_version"], 1)

    def test_possible_same_asks_user(self):
        e = ext(entities=[{"ref": "e1", "name_as_written": "Bua", "possible_same_as": ["nod_x"],
                           "quote": "Bua"}])
        f = g3.run(gi("Bua came in."), e)["flags"]
        self.assertEqual([x["fix"]["action"] for x in f], ["ask_user"])


class GraphEdgeRules(unittest.TestCase):
    """One test per R2 must-fix in G3 (5, 6, 11)."""

    def test_brief_fact_seeds_c1(self):  # must-fix 5
        brief = {"context": {"facts": ["Meera burned her left hand pulling Kabir from the kiln fire in chapter 1"]}}
        text = "At dawn she flexed her burned right hand and went to the wheel."
        e = ext(facts=[{"ref": "f1", "subject": "nod_meera", "slot": "injury", "value": "burned right hand",
                        "single_valued": True, "stance": "narrated", "quote": "she flexed her burned right hand"}])
        e["brief_facts"] = [{"ref": "b1", "subject": "nod_meera", "slot": "injury", "value": "burned left hand",
                             "single_valued": True, "quote": "Meera burned her left hand"},
                            {"ref": "b2", "subject": "x", "slot": "age", "value": "9", "quote": "not in brief"}]
        out = g3.run(gi(text, brief=brief), e)
        f = by_sub(out, "C1")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["related_span"]["source"], "brief.context.facts[0]")
        self.assertEqual(f[0]["related_span"]["quote"], "Meera burned her left hand")
        self.assertEqual(out["metrics"]["quote_check_failed"], 1)
        seeded = next(w for w in out["writes"]["graph_updates"] if w["id"] == "nod_brief_b1")
        self.assertEqual(seeded["sources"][0]["kind"], "user")

    def test_does_not_know_edge_and_own_line_do_not_count(self):  # must-fix 6
        graph = {"nodes": [{"id": "nod_kabir", "kind": "character", "label": "Kabir", "attrs": {}},
                           {"id": "nod_fact_secret", "kind": "fact", "label": "Kabir does not know Meera can sing rain",
                            "attrs": {}, "first_seen": {"start": 0, "end": 9, "quote": "q", "draft_id": "ch1"}}],
                 "edges": [{"id": "edg_k", "from": "nod_kabir", "to": "nod_fact_secret", "rel": "knows",
                            "attrs": {"value": False}}]}
        text = "Kabir grinned. 'Sing us some rain, then, since you can,' he said."
        q = "Sing us some rain, then, since you can"
        k = {"character": "nod_kabir", "kind": "states", "how": "unknown", "quote": q}
        out = g3.run(gi(text, graph), ext(knowledge=[{**k, "fact": "nod_fact_secret"}]))
        self.assertEqual(len(by_sub(out, "C5")), 1)
        self.assertEqual(by_sub(out, "C5")[0]["related_span"]["draft_id"], "ch1")
        own = ext(facts=[{"ref": "f2", "subject": "nod_meera", "slot": "other:can_sing_rain", "value": "yes",
                          "stance": "said_by", "by": "nod_kabir", "quote": q}],
                  knowledge=[{**k, "fact": "f2"}])
        self.assertEqual(len(by_sub(g3.run(gi(text, graph), own), "C5")), 1)

    def test_graph_rule_message_uses_label(self):  # must-fix 11
        graph = {"nodes": [{"id": "nod_rule_cost", "kind": "world_rule",
                            "label": "Each rain-song costs the singer one memory", "attrs": {"limit": "one"}}],
                 "edges": []}
        text = "She sang three times and kept every memory."
        e = ext(rule_uses=[{"rule": "nod_rule_cost", "direction": "against", "quote": "kept every memory"}])
        f = by_sub(g3.run(gi(text, graph), e), "C6")
        self.assertEqual(len(f), 1)
        self.assertIn("Each rain-song costs the singer one memory", f[0]["message"])
        self.assertNotIn("None", f[0]["message"])


if __name__ == "__main__":
    unittest.main()
