import copy
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import brief  # noqa: E402

VALID = {
    "id": "brf_0001", "version": 2, "confirmed": True, "project_id": "proj_rain",
    "form": "story",
    "length": {"unit": "words", "target_words": 1500},
    "venue": "website or blog", "continuation_of": None,
    "genre": {"primary": "P07/1.1", "blend": ["P10/1.1"],
              "keep": ["P07/1.1#M1"], "break_on_purpose": ["P07/1.1#C2", "no meet-cute at a wedding"]},
    "genre_answers": [{"q": "P07/Q6", "label": "heat", "answer": "implied"}],
    "effect": {"rasa": "love", "supporting": ["laughter"],
               "reader_feels": "warm, a little embarrassed for them"},
    "purpose": {"think_or_do": "text someone they miss", "success_test": "a friend smiles at the last line"},
    "audience": {"age_band": "18 to 25", "background": "college students", "region": "Pune",
                 "language": "hinglish", "formality": "low", "awareness": None,
                 "script": "latin", "code_mix": "native"},
    "context": {"facts": ["the bus stop has no roof"], "must_include": ["a borrowed umbrella"],
                "uploads": [{"kind": "user", "ref": "style.md", "date": "2026-11-28"}]},
    "pov": "close third", "tense": "past",
    "voice_samples": {"love": ["Short lines. Wet shoes."], "hate": []},
    "explain_level": "lean", "ending": "open",
    "symbols": {"mode": "layered", "intended": [{"symbol": "umbrella", "meaning": "shared shelter"}]},
    "pace": "steady", "user_boundaries": ["no cheating plot"],
    "angle_seed": None,
    "permissions": {"invent_personal_detail": False, "parts_allowed": []},
    "answered_by_user": ["audience.awareness", "angle_seed", "voice_samples.hate"],
    "field_source": {"audience.awareness": "you_decide", "pov": "user"},
}


class BriefValidatorTest(unittest.TestCase):
    def errs(self, b):
        return brief.validate(b)

    def test_full_valid_brief_passes(self):
        self.assertEqual(self.errs(VALID), [])

    def test_bad_enum_rejected(self):
        b = copy.deepcopy(VALID)
        b["pace"] = "breakneck"
        self.assertTrue(any(e.startswith("pace:") for e in self.errs(b)))

    def test_missing_memoir_permission_rejected(self):
        b = copy.deepcopy(VALID)
        del b["permissions"]["invent_personal_detail"]
        self.assertIn("permissions.invent_personal_detail: missing", self.errs(b))

    def test_non_boolean_memoir_permission_rejected(self):
        b = copy.deepcopy(VALID)
        b["permissions"]["invent_personal_detail"] = "yes"
        self.assertTrue(any("invent_personal_detail" in e for e in self.errs(b)))

    def test_memoir_permission_cannot_be_delegated(self):
        b = copy.deepcopy(VALID)
        b["permissions"]["invent_personal_detail"] = None
        b["answered_by_user"].append("permissions.invent_personal_detail")
        errs = self.errs(b)
        self.assertIn("permissions.invent_personal_detail: may not be 'you decide'", errs)

    def test_unknown_genre_ref_rejected(self):
        b = copy.deepcopy(VALID)
        b["genre"]["primary"] = "P99/1.1"
        self.assertTrue(any("unknown GenreRef" in e for e in self.errs(b)))

    def test_unknown_check_key_rejected_free_text_allowed(self):
        b = copy.deepcopy(VALID)
        b["genre"]["keep"] = ["P07/1.1#M999", "slow burn"]
        errs = self.errs(b)
        self.assertEqual([e for e in errs if "check key" in e],
                         ["genre.keep: unknown check key 'P07/1.1#M999'"])

    def test_null_only_when_delegated(self):
        b = copy.deepcopy(VALID)
        b["pov"] = None
        self.assertIn("pov: null but not in answered_by_user", self.errs(b))
        b["answered_by_user"].append("pov")
        self.assertEqual(self.errs(b), [])

    def test_delegated_primary_rejected_once_confirmed(self):  # R4 M10
        b = copy.deepcopy(VALID)
        b["genre"]["primary"] = None
        b["answered_by_user"].append("genre.primary")
        self.assertTrue(any(e.startswith("genre.primary: a confirmed brief")
                            for e in self.errs(b)))
        b["confirmed"] = False
        self.assertEqual(self.errs(b), [])

    def test_new_template_has_memoir_false(self):
        t = brief.new()
        self.assertIs(t["permissions"]["invent_personal_detail"], False)

    def test_quiz_prompt_template_matches_new(self):
        md = (ROOT / "prompts" / "quiz.md").read_text(encoding="utf-8")
        block = re.search(r"```json\n(.*?)```", md, re.S)
        self.assertIsNotNone(block, "quiz.md needs a ```json BriefCard template")
        tpl = json.loads(block.group(1))

        def keys(d, p=""):
            out = set()
            for k, v in d.items():
                out.add(p + k)
                if isinstance(v, dict) and k != "field_source":
                    out |= keys(v, p + k + ".")
            return out
        self.assertEqual(keys(tpl), keys(brief.new()))

    def test_quiz_prompt_avoids_jargon_and_keeps_mappings(self):
        md = (ROOT / "prompts" / "quiz.md").read_text(encoding="utf-8")
        # Strip the JSON template block and backticked internal schema keys/paths before jargon checks
        no_tpl = re.sub(r"```json\n.*?```", "", md, flags=re.S)
        # Banned craft jargon must not appear anywhere in prompts/quiz.md (outside JSON template)
        for term in ("novum", "register", "glosses", "proposition", "stylised",
                     "śṛṅgāra", "hāsya", "karuṇa", "raudra", "vīra", "bhayānaka",
                     "bībhatsa", "adbhuta", "śānta", "code-mix"):
            self.assertNotRegex(no_tpl, rf"(?i)\b{re.escape(term)}\b")
        # User-facing lines (outside host instructions / backticked keys) must not show raw "POV"
        for line in no_tpl.splitlines():
            if "never show" in line.lower() or "never use" in line.lower():
                continue
            self.assertNotRegex(line, r"\bPOV\b")
        # Required schema paths & enum mappings must still be documented for the host
        for required in ("effect.rasa", "explain_level", '"lean"', "audience.code_mix",
                         '"low"', '"mid"', '"high"', '"call_to_action"'):
            self.assertIn(required, no_tpl)

    def test_cli(self):
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "brief.py"), "new"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0)
        self.assertIn('"invent_personal_detail": false', r.stdout)

    def test_cli_checklist_plain_labels(self):
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "brief.py"), "checklist", "P07/1.1"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0)
        self.assertIn("must-have (genre core)", r.stdout)
        self.assertIn("cliche to avoid/twist", r.stdout)
        bad = subprocess.run([sys.executable, str(ROOT / "tools" / "brief.py"), "checklist", "P99/9.9"],
                             capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(bad.returncode, 1)


if __name__ == "__main__":
    unittest.main()
