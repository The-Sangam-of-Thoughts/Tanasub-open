"""Regressions found by end-to-end host runs."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gates"))
sys.path.insert(0, str(ROOT / "tools"))
import checkpoint as cp  # noqa: E402
from common import read_json  # noqa: E402
from g3_continuity import clash  # noqa: E402


class TestE2EFixes(unittest.TestCase):
    def test_g3_swap_vs_paraphrase(self):
        self.assertEqual(clash("burned left hand", "burned right hand"), "swap")
        self.assertEqual(clash("retired postmistress", "ran the post office until last year"), "text")

    def test_save_keeps_committed_graph(self):  # E-c01: commit-staged then save lost the graph
        with tempfile.TemporaryDirectory() as d:
            cp.save(d, "p", {"graph": {"nodes": [{"id": "nod_a"}], "edges": []}})
            cp.save(d, "p", {"brief": {"form": "story"}})
            self.assertEqual(cp.load(d, "p")["graph"]["nodes"][0]["id"], "nod_a")

    def test_read_json_handles_bom_and_utf16(self):  # E-c03: PowerShell `>` output
        with tempfile.TemporaryDirectory() as d:
            for enc in ("utf-8-sig", "utf-16"):
                p = Path(d) / f"{enc}.json"
                p.write_text('{"a": "क"}', encoding=enc)
                self.assertEqual(read_json(p), {"a": "क"})


if __name__ == "__main__":
    unittest.main()
