"""tools/checkpoint.py: save/load round trip, identity stripping, commit-staged, delete."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import checkpoint as cp  # noqa: E402


def node(i, kind="character", **attrs):
    return {"id": i, "kind": kind, "label": i, "attrs": attrs,
            "first_seen": {"start": 0, "end": 1, "quote": "x", "draft_id": "ch2", "draft_version": 3}}


class Store(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_round_trip_strips_identity(self):
        ck = {"brief": {"form": "story"}, "graph": {"nodes": [node("nod_a")], "edges": []},
              "user_email": "someone@example.com", "user_name": "X"}
        dropped = cp.save(self.dir, "proj-1", ck)
        self.assertEqual(dropped, ["user_email", "user_name"])
        back = cp.load(self.dir, "proj-1")
        self.assertEqual(back["graph"], ck["graph"])
        self.assertEqual(back["project_id"], "proj-1")
        self.assertNotIn("user_email", json.dumps(back))
        self.assertTrue((Path(self.dir) / "proj-1" / "checkpoint.json").exists())

    def test_commit_staged_upserts_and_drops_dangling(self):
        cp.save(self.dir, "p", {"graph": {"nodes": [node("nod_a"), node("nod_q", "open_question",
                                                                          state="open")], "edges": []}})
        out = {"writes": {"staged": True, "graph_updates": [
            node("nod_q", "open_question", state="paid"),
            node("nod_c", "claim", text="t"),
            {"id": "edg_1", "from": "nod_a", "to": "nod_c", "rel": "knows",
             "evidence": {"start": 0, "end": 1, "quote": "x", "draft_id": "ch2", "draft_version": 3}},
            {"id": "edg_2", "from": "nod_a", "to": "free text fact", "rel": "knows", "evidence": {}}]}}
        res = cp.commit_staged(self.dir, "p", out)
        self.assertEqual((res["added"], res["replaced"]), (3, 1))
        self.assertEqual(res["dangling_edges_dropped"], ["edg_2"])
        ck = cp.load(self.dir, "p")
        self.assertEqual(len(ck["graph"]["nodes"]), 3)
        self.assertEqual([e["id"] for e in ck["graph"]["edges"]], ["edg_1"])
        self.assertEqual(ck["open_questions"], [])
        self.assertEqual(ck["claims"], ["nod_c"])
        self.assertEqual(ck["graph_meta"]["committed_drafts"], [{"draft_id": "ch2", "version": 3}])

    def test_delete_and_bad_id(self):
        cp.save(self.dir, "p", {})
        self.assertTrue(cp.delete(self.dir, "p"))
        self.assertFalse((Path(self.dir) / "p").exists())
        self.assertFalse(cp.delete(self.dir, "p"))
        with self.assertRaises(ValueError):
            cp.save(self.dir, "../escape", {})

    def test_cli(self):
        f = Path(self.dir) / "in.json"
        f.write_text(json.dumps({"graph": {"nodes": [], "edges": []}}), encoding="utf-8")
        run = lambda *a: subprocess.run([sys.executable, str(ROOT / "tools" / "checkpoint.py"), *a,
                                         "--dir", self.dir], capture_output=True, text=True)
        self.assertEqual(run("save", "cli", str(f)).returncode, 0)
        self.assertEqual(json.loads(run("load", "cli").stdout)["project_id"], "cli")
        self.assertEqual(json.loads(run("delete", "cli").stdout), {"deleted": True})
        self.assertEqual(run("load", "cli").returncode, 1)


class GraphIntegrity(unittest.TestCase):
    """One test per R2 must-fix in the store (7, 8, 9) plus the store-root rule."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_delete_refuses_unmarked_folder(self):  # must-fix 7
        src = self.dir / "src"
        src.mkdir()
        (src / "main.py").write_text("print(1)", encoding="utf-8")
        with self.assertRaises(ValueError):
            cp.delete(self.dir, "src")
        self.assertTrue((src / "main.py").exists())

    def test_delete_removes_whole_marked_project(self):  # E2E: runs live in the project folder
        cp.save(self.dir, "p", {})
        (self.dir / "p" / "runs" / "run_1").mkdir(parents=True)
        (self.dir / "p" / "runs" / "run_1" / "input.json").write_text("{}", encoding="utf-8")
        (self.dir / "q").mkdir()  # a sibling project is untouched
        self.assertTrue(cp.delete(self.dir, "p"))
        self.assertFalse((self.dir / "p").exists())
        self.assertTrue((self.dir / "q").exists())

    def test_delete_rejects_unsafe_ids(self):  # store-root rule
        for bad in ("..", "../x", "a/b", "a\b", ".hidden", ""):
            with self.assertRaises(ValueError, msg=bad):
                cp.delete(self.dir, bad)

    def test_cli_delete_of_code_folder_fails_safely(self):  # must-fix 7, via the CLI
        (self.dir / "src").mkdir()
        (self.dir / "src" / "main.py").write_text("x", encoding="utf-8")
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "checkpoint.py"), "delete", "src",
                            "--dir", str(self.dir)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertTrue((self.dir / "src" / "main.py").exists())

    def test_nested_identity_dropped(self):  # must-fix 8
        dropped = cp.save(self.dir, "p", {"brief": {"form": "story", "author": "A R", "email": "a@b.c",
                                                    "context": {"facts": ["f"], "user_name": "x"}},
                                          "voice_samples": {"user": ["kept"]}})
        back = cp.load(self.dir, "p")
        self.assertEqual(back["brief"], {"form": "story", "context": {"facts": ["f"]}})
        self.assertEqual(back["voice_samples"], {"user": ["kept"]})
        self.assertIn("brief.author", dropped)
        self.assertIn("brief.context.user_name", dropped)

    def test_case_insensitive_ids(self):  # must-fix 9
        cp.save(self.dir, "Novel", {"emotion_so_far": "x"})
        self.assertEqual(cp.load(self.dir, "novel")["project_id"], "novel")
        self.assertEqual([p.name for p in self.dir.iterdir()], ["novel"])


if __name__ == "__main__":
    unittest.main()
