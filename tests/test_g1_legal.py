"""Ad claims compiled as legal patterns become info notes, never slop to rewrite."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestG1Legal(unittest.TestCase):
    def test_ad_claims_are_legal_info(self):
        gi = {"draft": {"id": "t", "version": 1,
                        "text": "Our oil is the best in India. It is 100% natural and the No. 1 choice of "
                                "mothers everywhere, made fresh every morning near Kochi."},
              "brief": {"genre": {"primary": "P15/1.1"}, "audience": {"region": "Kerala"}},
              "genre_refs": ["P15/1.1"]}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(gi, f)
        out = subprocess.run([sys.executable, str(ROOT / "gates" / "g1_slop.py"), f.name],
                             capture_output=True, text=True, encoding="utf-8", check=True).stdout
        flags = json.loads(out)["flags"]
        legal = [x for x in flags if x["category"] == "legal"]
        self.assertEqual({x["span"]["quote"] for x in legal}, {"best", "100% natural", "No. 1"})
        for x in legal:
            self.assertEqual((x["severity"], x["fix"]["action"]), ("info", "keep"))
            self.assertTrue(x["message"].endswith("⚖️ Verify with CA/lawyer"))
        self.assertFalse([x for x in flags if x["category"] == "slop" and x["span"]
                          and x["span"]["quote"] in {"best", "100% natural", "No. 1"}])


if __name__ == "__main__":
    unittest.main()
