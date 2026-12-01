"""BriefCard helper and validator.

    python tools/brief.py validate brief.json   prints "ok" or one error per line (exit 1)
    python tools/brief.py new                   prints an empty BriefCard template
    python tools/brief.py checklist P07/1.1     prints reader expectations & cliches to keep or break

Standard library only. A field listed in answered_by_user ("you decide") may be
null (scalar) or [] (list); form, permissions.*, confirmed, id, version and
project_id may never be delegated.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gates"))
from common import load_data, read_json  # noqa: E402

E = {  # fixed enums
    "length.unit": {"words", "seconds", "lines"},
    "audience.formality": {"low", "mid", "high"},
    "audience.awareness": {"unaware", "problem", "solution", "product", "most"},
    "audience.script": {"latin", "devanagari", "both"},
    "audience.code_mix": {"none", "light", "native"},
    "explain_level": {"lean", "balanced", "guided"},
    "ending": {"closed", "open", "twist", "call_to_action"},
    "symbols.mode": {"clear", "layered", "open"},
    "pace": {"slow", "steady", "fast"},
}
SOURCE_KINDS = {"user", "draft", "checkpoint", "research", "genre_package"}
FIELD_SOURCES = {"user", "you_decide", "checkpoint_confirmed", "rule_default"}
NEVER_DELEGATED = {"id", "version", "confirmed", "project_id", "form",
                   "permissions", "permissions.invent_personal_detail",
                   "permissions.parts_allowed"}

# path, type, required.  "strs" = list of strings, "list" = list of objects.
FIELDS = [
    ("id", "str", True), ("version", "int", True), ("confirmed", "bool", True),
    ("project_id", "str", True), ("form", "str", True),
    ("length", "dict", True), ("length.unit", "str", True),
    ("length.target_words", "int", False), ("length.target_seconds", "int", False),
    ("length.target_lines", "int", False),
    ("venue", "str", True), ("continuation_of", "str", False),
    ("genre", "dict", True), ("genre.primary", "str", True), ("genre.blend", "strs", False),
    ("genre.keep", "strs", True), ("genre.break_on_purpose", "strs", True),
    ("genre_answers", "list", False),
    ("effect", "dict", True), ("effect.rasa", "str", True),
    ("effect.supporting", "strs", False), ("effect.reader_feels", "str", True),
    ("purpose", "dict", True), ("purpose.think_or_do", "str", True),
    ("purpose.success_test", "str", True),
    ("audience", "dict", True), ("audience.age_band", "str", True),
    ("audience.background", "str", True), ("audience.region", "str", False),
    ("audience.language", "str", True), ("audience.formality", "str", True),
    ("audience.awareness", "str", True), ("audience.script", "str", False),
    ("audience.code_mix", "str", False),
    ("context", "dict", True), ("context.facts", "strs", True),
    ("context.must_include", "strs", True), ("context.uploads", "list", True),
    ("context.telling_note", "dict", False),
    ("pov", "str", True), ("tense", "str", True),
    ("voice_samples", "dict", True), ("voice_samples.love", "strs", True),
    ("voice_samples.hate", "strs", True),
    ("explain_level", "str", True), ("ending", "str", True),
    ("symbols", "dict", True), ("symbols.mode", "str", True), ("symbols.intended", "list", True),
    ("pace", "str", True), ("user_boundaries", "strs", True),
    ("claims_allowed", "list", False), ("angle_seed", "str", False),
    ("permissions", "dict", True), ("permissions.invent_personal_detail", "bool", True),
    ("permissions.parts_allowed", "strs", False), ("permissions.recorded_words", "str", False),
    ("answered_by_user", "strs", True), ("field_source", "dict", False),
]
CHECK_KEY = re.compile(r"^P\d\d/[\d.]+#[MC]\d+$")
_MISSING = object()
_TYPE_LABELS = {
    "str": "text (string)",
    "strs": "a list of text items",
    "int": "a whole number",
    "bool": "true or false",
    "dict": "a JSON object",
    "list": "a list",
}
_CHECK_LABELS = {
    ("must", "core"): "must-have (genre core)",
    ("must", "mode"): "must-have (subgenre)",
    ("cliche", "core"): "cliche to avoid/twist (genre core)",
    ("cliche", "mode"): "cliche to avoid/twist (subgenre)",
}


def get(obj, path):
    for part in path.split("."):
        if not isinstance(obj, dict) or part not in obj:
            return _MISSING
        obj = obj[part]
    return obj


def type_ok(v, typ) -> bool:
    if typ == "int":
        return isinstance(v, int) and not isinstance(v, bool)
    if typ == "strs":
        return isinstance(v, list) and all(isinstance(x, str) for x in v)
    return isinstance(v, {"str": str, "bool": bool, "dict": dict, "list": list}[typ])


def objects_ok(v, keys: tuple[str, ...]) -> bool:
    return isinstance(v, list) and all(
        isinstance(x, dict) and all(isinstance(x.get(k), str) for k in keys) for x in v)


_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def source_ok(s) -> bool:
    return (isinstance(s, dict) and s.get("kind") in SOURCE_KINDS
            and isinstance(s.get("ref"), str)
            and isinstance(s.get("date"), str) and bool(_DATE_RE.match(s["date"])))


def validate(brief: dict, genre_refs: set[str] | None = None,
             check_keys: set[str] | None = None) -> list[str]:
    if not isinstance(brief, dict):
        return ["brief: must be a JSON object"]
    errs: list[str] = []
    delegated = brief.get("answered_by_user")
    delegated = set(delegated) if isinstance(delegated, list) else set()

    for path in sorted(delegated & NEVER_DELEGATED):
        errs.append(f"{path}: may not be 'you decide'")

    for path, typ, required in FIELDS:
        v = get(brief, path)
        if v is _MISSING:
            if required:
                errs.append(f"{path}: missing")
            continue
        if v is None:
            if required and path not in delegated:
                errs.append(f"{path}: null but not in answered_by_user")
            continue
        if not type_ok(v, typ):
            errs.append(f"{path}: expected {_TYPE_LABELS[typ]}")
        elif path in E and v not in E[path]:
            errs.append(f"{path}: {v!r} not one of {sorted(E[path])}")

    if isinstance(brief.get("id"), str) and not brief["id"].startswith("brf_"):
        errs.append("id: must start with 'brf_'")
    if type_ok(brief.get("version"), "int") and brief["version"] < 1:
        errs.append("version: must be 1 or more")

    unit = get(brief, "length.unit")
    if unit in E["length.unit"]:
        tpath = f"length.target_{unit}"
        if get(brief, tpath) in (_MISSING, None) and tpath not in delegated:
            errs.append(f"{tpath}: target number needed when length.unit is {unit!r}")

    # memoir permission: present, boolean, consistent (founder rule)
    perm = get(brief, "permissions.invent_personal_detail")
    parts = get(brief, "permissions.parts_allowed")
    parts = parts if isinstance(parts, list) else []
    if perm is False and parts:
        errs.append("permissions.parts_allowed: must be empty when invent_personal_detail is false")
    if perm is True and not parts:
        errs.append("permissions.parts_allowed: list which real-life details the user allowed")

    # GenreRefs must exist in the compiled data
    if genre_refs is None:
        genre_refs = {n["ref"] for n in load_data("genre_norms.json")["norms"]}
    refs = [("genre.primary", get(brief, "genre.primary"))]
    blend = get(brief, "genre.blend")
    refs += [("genre.blend", r) for r in (blend if isinstance(blend, list) else [])]
    for path, r in refs:
        if isinstance(r, str) and r.split("#")[0] not in genre_refs:
            errs.append(f"{path}: unknown GenreRef {r!r} (run 'python tools/run.py subgenres <Pxx>' for valid codes)")
    # "you decide" on B1 is resolved before confirm: dials and G6 need a real ref (R4 M10)
    if brief.get("confirmed") is True and not isinstance(refs[0][1], str):
        errs.append("genre.primary: a confirmed brief needs a chosen subgenre (GenreRef); propose one and confirm it")

    # keep / break_on_purpose: check keys must exist; free text is allowed
    for path in ("genre.keep", "genre.break_on_purpose"):
        items = get(brief, path)
        keys = [k for k in (items if isinstance(items, list) else [])
                if isinstance(k, str) and CHECK_KEY.match(k)]
        if keys:
            if check_keys is None:
                check_keys = {r["key"] for r in load_data("g6_checklist.json")["records"]}
            errs += [f"{path}: unknown check key {k!r}" for k in keys if k not in check_keys]

    for path, keys in (("genre_answers", ("q", "label", "answer")),
                       ("symbols.intended", ("symbol", "meaning")),
                       ("claims_allowed", ("claim", "proof"))):
        v = get(brief, path)
        if isinstance(v, list) and not objects_ok(v, keys):
            errs.append(f"{path}: each item needs text fields {list(keys)}")
    ups = get(brief, "context.uploads")
    if isinstance(ups, list) and not all(source_ok(s) for s in ups):
        errs.append("context.uploads: each item must be a JSON object with text fields {kind, ref, date} (date as YYYY-MM-DD)")
    tn = get(brief, "context.telling_note")
    if isinstance(tn, dict) and not source_ok(tn):
        errs.append("context.telling_note: must be a JSON object with text fields {kind, ref, date} (date as YYYY-MM-DD)")
    fs = get(brief, "field_source")
    if isinstance(fs, dict):
        errs += [f"field_source.{k}: {v!r} not one of {sorted(FIELD_SOURCES)}"
                 for k, v in fs.items() if v not in FIELD_SOURCES]
    return errs


def new() -> dict:
    """Empty BriefCard. Memoir permission starts false (founder rule)."""
    return {
        "id": "brf_", "version": 1, "confirmed": False, "project_id": "",
        "form": "",
        "length": {"unit": "words", "target_words": None, "target_seconds": None,
                   "target_lines": None},
        "venue": None, "continuation_of": None,
        "genre": {"primary": None, "blend": [], "keep": [], "break_on_purpose": []},
        "genre_answers": [],
        "effect": {"rasa": None, "supporting": [], "reader_feels": None},
        "purpose": {"think_or_do": None, "success_test": None},
        "audience": {"age_band": None, "background": None, "region": None,
                     "language": None, "formality": None, "awareness": None,
                     "script": None, "code_mix": None},
        "context": {"facts": [], "must_include": [], "uploads": [], "telling_note": None},
        "pov": None, "tense": None,
        "voice_samples": {"love": [], "hate": []},
        "explain_level": None, "ending": None,
        "symbols": {"mode": None, "intended": []},
        "pace": None, "user_boundaries": [], "claims_allowed": [], "angle_seed": None,
        "permissions": {"invent_personal_detail": False, "parts_allowed": [],
                        "recorded_words": None},
        "answered_by_user": [], "field_source": {},
    }


def checklist(ref: str) -> list[dict]:
    """Picker items for B2: must-haves (promises) then cliches for one GenreRef."""
    recs = [r for r in load_data("g6_checklist.json")["records"] if ref in r["applies_to"]]
    recs.sort(key=lambda r: (r["kind"] != "must", r["tier"] != "core"))
    return [{"key": r["key"], "kind": r["kind"], "tier": r["tier"], "text": r["text"]}
            for r in recs]


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "new":
        print(json.dumps(new(), indent=2))
        return 0
    if cmd == "validate" and len(argv) == 3:
        try:
            brief = read_json(argv[2])
        except (OSError, json.JSONDecodeError) as e:
            print(f"error: cannot read {argv[2]}: {e}")
            return 1
        errs = validate(brief)
        print("\n".join(errs) if errs else "ok")
        return 1 if errs else 0
    if cmd == "checklist" and len(argv) == 3:
        items = checklist(argv[2])
        if not items:
            print(f"error: no checklist items for {argv[2]!r} (run 'python tools/run.py subgenres <Pxx>' for valid codes)")
            return 1
        for it in items:
            label = _CHECK_LABELS.get((it["kind"], it["tier"]), f"{it['kind']}/{it['tier']}")
            print(f"{it['key']}\t{label}\t{it['text']}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
