"""Shared plain-code pieces every gate uses.

Every gate script follows one CLI:
    python gates/<gate>.py <input.json>    (or "-" for stdin)
and prints one GateOutput JSON object to stdout. The input is a GateInput;
missing optional fields are fine. Standard library only.
"""

from __future__ import annotations

import itertools
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

CATEGORIES = {
    "slop",
    "symbol",
    "continuity",
    "over_explain",
    "under_explain",
    "word_fit",
    "genre_missing",
    "genre_cliche",
    "legal",
    "effect_drift",
    "voice_drift",
}
SEVERITY_RANK = {"info": 0, "minor": 1, "major": 2}
GATE_ORDER = ["G1", "G5", "G3", "G2", "G4", "G6"]
FIX_ACTIONS = {"cut", "bridge", "swap", "rewrite", "sharpen", "ask_user", "keep"}

_ids = itertools.count(1)


def read_text_any(path) -> str:
    """Text from a file the host wrote: UTF-8 with or without BOM, or UTF-16 with BOM
    (Windows PowerShell 5.1 `>` writes UTF-16)."""
    raw = Path(path).read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig")


def read_json(path):
    return json.loads(read_text_any(path))


def load_data(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def span(text: str, start: int, end: int) -> dict:
    return {"start": start, "end": end, "quote": text[start:end]}


def flag(
    gate: str,
    *,
    span_,
    guidestone: int,
    category: str,
    severity: str,
    message: str,
    action: str,
    evidence_kind: str,
    refs: list[str],
    method: str = "D",
    suggestion: str | None = None,
    subtype: str | None = None,
    **extra,
) -> dict:
    """Build one contract Flag; asserts keep every gate inside the contract."""
    assert category in CATEGORIES, category
    assert severity in SEVERITY_RANK, severity
    assert action in FIX_ACTIONS, action
    assert 1 <= guidestone <= 12, guidestone
    f = {
        "id": f"flg_{gate.lower()}_{next(_ids)}",
        "gate": gate,
        "span": span_,
        "guidestone": guidestone,
        "category": category,
        "severity": severity,
        "message": message,
        "fix": {"action": action},
        "evidence": {"kind": evidence_kind, "refs": refs},
        "method": method,
        "status": "open",
    }
    if suggestion:
        f["fix"]["suggestion"] = suggestion
    if subtype:
        f["subtype"] = subtype
    f.update(extra)
    return f


def gate_output(
    gate_input: dict,
    gate: str,
    version: str,
    flags: list[dict],
    metrics: dict,
    writes: dict | None = None,
) -> dict:
    out = {
        "run_id": gate_input.get("run_id", "run_local"),
        "gate": gate,
        "gate_version": version,
        "flags": flags,
        "metrics": metrics,
        "pass": None,  # null until thresholds are calibrated
        "cost": {"model_calls": 0, "input_tokens": 0, "output_tokens": 0},
        "models_used": [],
    }
    if writes:
        out["writes"] = writes
    return out


# ---------------------------------------------------------------- segments

_QUOTED = re.compile(r"[\"“][^\"”]*[\"”]")
_DASH_LINE = re.compile(r"^[ \t]*[—–-]{1,2}[ \t]*\S.*$", re.M)
_HEADING = re.compile(r"^#{1,6}[ \t].*$|^[A-Z][A-Z0-9 .,'\-]{2,}\r?$", re.M)
_VOICEOVER = re.compile(r"^[ \t]*(?:VO|V\.O\.|VOICEOVER|VOICE-OVER)\b.*$", re.M | re.I)
_SAID = re.compile(
    r"\b(?:said|asked|replied|whispered|shouted|says|asks)\s+([A-Z][a-z]+)"
)


def segments(text: str) -> list[dict]:
    """Narration / dialogue / voiceover / heading segments, by quote marks and dashes.

    shortcut: British single quotes are not read as dialogue (apostrophes
    false-positive; upgrade after calibration tests.
    """
    marked: list[tuple[int, int, str]] = []
    for rx, kind in (
        (_HEADING, "heading"),
        (_VOICEOVER, "voiceover"),
        (_QUOTED, "dialogue"),
        (_DASH_LINE, "dialogue"),
    ):
        for m in rx.finditer(text):
            if not any(s < m.end() and m.start() < e for s, e, _ in marked):
                marked.append((m.start(), m.end(), kind))
    marked.sort()
    out, pos = [], 0
    for s, e, kind in marked:
        if s > pos and text[pos:s].strip():
            out.append({"span": span(text, pos, s), "kind": "narration"})
        seg = {"span": span(text, s, e), "kind": kind}
        if kind == "dialogue":
            m = _SAID.search(text, e, min(len(text), e + 40))
            if m:
                seg["speaker"] = m.group(1)
        out.append(seg)
        pos = e
    if text[pos:].strip():
        out.append({"span": span(text, pos, len(text)), "kind": "narration"})
    return out


def segment_kind_at(segs: list[dict], offset: int) -> str:
    for s in segs:
        if s["span"]["start"] <= offset < s["span"]["end"]:
            return s["kind"]
    return "narration"


# ---------------------------------------------------------------- Indian audience (shared by G1, G5)

_INDIA = re.compile(
    r"\b(?:india|indian|pan-india|bharat|hindustan|andhra|arunachal|assam|bihar|chhattisgarh|goa|"
    r"gujarat|haryana|himachal|jharkhand|karnataka|kerala|madhya pradesh|maharashtra|manipur|"
    r"meghalaya|mizoram|nagaland|odisha|orissa|punjab|rajasthan|sikkim|tamil nadu|telangana|"
    r"tripura|uttar pradesh|uttarakhand|bengal|delhi|jammu|kashmir|ladakh|puducherry|pondicherry|"
    r"chandigarh|lakshadweep|andaman|mumbai|bombay|kolkata|calcutta|chennai|madras|bengaluru|"
    r"bangalore|hyderabad|pune|ahmedabad|jaipur|lucknow|patna|bhopal|thrissur|kochi|guwahati|"
    r"north-?east|northeast)\b",
    re.I,
)
_INDIAN_LANGS = {
    "hi",
    "hinglish",
    "bn",
    "ta",
    "te",
    "mr",
    "gu",
    "kn",
    "ml",
    "pa",
    "or",
    "ur",
    "as",
}


def is_indian_audience(brief: dict) -> bool:
    """True if the brief's region names India or an Indian state, city or region,
    or if no region is given and the language is Indian (incl. Hinglish)."""
    aud = (brief or {}).get("audience") or {}
    region = " ".join(str(aud.get(k) or "") for k in ("region", "background"))
    if _INDIA.search(region):
        return True
    return (
        not aud.get("region") and str(aud.get("language", "")).lower() in _INDIAN_LANGS
    )


# ---------------------------------------------------------------- overlap rule


def resolve_overlaps(flags: list[dict]) -> list[dict]:
    """Mark the loser of each overlapping pair `superseded_by`; higher severity wins,
    on a tie the earlier gate in GATE_ORDER wins. Whole-piece flags never overlap."""

    def key(f):
        return (-SEVERITY_RANK[f["severity"]], GATE_ORDER.index(f["gate"]))

    ranked = sorted(flags, key=key)
    for i, f in enumerate(ranked):
        if not f.get("span") or f.get("superseded_by"):
            continue
        for g in ranked[i + 1 :]:
            span_f, span_g = f["span"], g.get("span")
            if not span_g or g.get("superseded_by"):
                continue
            end_f = max(span_f["end"], span_f["start"] + 1)
            end_g = max(span_g["end"], span_g["start"] + 1)
            if span_f["start"] < end_g and span_g["start"] < end_f:
                g["superseded_by"] = f["id"]
    return flags


# ---------------------------------------------------------------- CLI


def read_input(argv: list[str]) -> dict:
    """Read a GateInput. Accepts a JSON file path or '-'; a .md/.txt path is
    wrapped as a bare draft so a gate can run on plain text."""
    if len(argv) > 1 and argv[1] in ("-h", "--help"):
        print(sys.modules["__main__"].__doc__ or __doc__)
        sys.exit(0)
    path = argv[1] if len(argv) > 1 else "-"
    raw = sys.stdin.read() if path == "-" else read_text_any(path)
    if path != "-" and not path.endswith(".json"):
        gi = {"draft": {"id": Path(path).stem, "text": raw, "version": 1}}
    else:
        gi = json.loads(raw)
    gi.setdefault("brief", {})
    text = gi["draft"]["text"]
    gi.setdefault("segments", segments(text))
    return gi


def emit(obj: dict) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    json.dump(obj, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":  # self-check
    t = 'She left.\n"Go home," said Asha. "Now."\n— Fine.\n'
    kinds = [s["kind"] for s in segments(t)]
    assert kinds == ["narration", "dialogue", "narration", "dialogue", "dialogue"], (
        kinds
    )
    a = flag(
        "G1",
        span_=span(t, 0, 9),
        guidestone=3,
        category="slop",
        severity="minor",
        message="m",
        action="cut",
        evidence_kind="pattern",
        refs=["pat_x"],
    )
    b = flag(
        "G5",
        span_=span(t, 4, 9),
        guidestone=5,
        category="word_fit",
        severity="minor",
        message="m",
        action="swap",
        evidence_kind="pattern",
        refs=["x"],
    )
    resolve_overlaps([b, a])
    assert b["superseded_by"] == a["id"] and "superseded_by" not in a
    assert is_indian_audience({"audience": {"region": "Thrissur, Kerala"}})
    assert is_indian_audience({"audience": {"region": "pan-India"}})
    assert is_indian_audience({"audience": {"language": "hinglish"}})
    assert not is_indian_audience(
        {"audience": {"region": "Manchester, UK", "language": "en"}}
    )
    print("common.py self-check ok")
