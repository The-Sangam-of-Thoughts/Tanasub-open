"""Tests for gates/common.py."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gates"))

from common import flag, resolve_overlaps, span  # noqa: E402


class TestCommon(unittest.TestCase):

    def test_resolve_overlaps_zero_width_spans(self):
        t = "She left the station early."
        # Zero-width span at offset 9 vs normal span [4, 12] -> overlaps
        a = flag("G1", span_=span(t, 4, 12), guidestone=3, category="slop", severity="minor",
                 message="m", action="cut", evidence_kind="pattern", refs=["pat_x"])
        z_in = flag("G4", span_={"start": 9, "end": 9, "quote": "the"}, guidestone=4, category="under_explain",
                    severity="minor", message="m", action="bridge", evidence_kind="reading", refs=["U1"])
        resolve_overlaps([z_in, a])
        self.assertEqual(z_in.get("superseded_by"), a["id"])
        self.assertNotIn("superseded_by", a)

        # Two zero-width spans at the same offset -> earlier gate wins on tie
        z1 = flag("G3", span_={"start": 9, "end": 9, "quote": "the"}, guidestone=6, category="continuity",
                  severity="minor", message="m", action="bridge", evidence_kind="graph", refs=["C1"])
        z2 = flag("G4", span_={"start": 9, "end": 9, "quote": "the"}, guidestone=4, category="under_explain",
                  severity="minor", message="m", action="bridge", evidence_kind="reading", refs=["U1"])
        resolve_overlaps([z2, z1])
        self.assertEqual(z2.get("superseded_by"), z1["id"])
        self.assertNotIn("superseded_by", z1)

        # Zero-width span at offset 12 does NOT overlap [4, 12]
        a2 = flag("G1", span_=span(t, 4, 12), guidestone=3, category="slop", severity="minor",
                  message="m", action="cut", evidence_kind="pattern", refs=["pat_x"])
        z_after = flag("G4", span_={"start": 12, "end": 12, "quote": " station"}, guidestone=4,
                       category="under_explain", severity="minor", message="m", action="bridge",
                       evidence_kind="reading", refs=["U1"])
        resolve_overlaps([z_after, a2])
        self.assertNotIn("superseded_by", z_after)
        self.assertNotIn("superseded_by", a2)


if __name__ == "__main__":
    unittest.main()
