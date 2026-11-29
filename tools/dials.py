"""Resolve dials for a brief.

    python tools/dials.py <brief.json | gate_input.json>   (or "-" for stdin)

Reads brief.genre.primary + blend, form, explain_level, symbols.mode and
genre.break_on_purpose; prints ResolvedDials JSON. Plain code, no model call.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gates"))
from common import emit, load_data  # noqa: E402

CONFIG = json.loads((Path(__file__).with_name("dials_config.json")).read_text(encoding="utf-8"))

# Strict rank from the word, for G1 and G4 only.
WORD_STRICT = {
    1: {"low": 0, "medium": 0, "high": 1, "very_high": 2, "highest": 2},
    4: {"guided": 0, "balanced": 0, "lean": 1, "narrow": 2, "narrowest": 2},
}
EXPLAIN_STRICT = {"lean": 1, "balanced": 0, "guided": 0}
_BREAK = re.compile(r"^\s*(?:guidestone|dial)\s*(\d{1,2})\s*$", re.I)


def _pkg(ref: str) -> str:
    return ref.split("/")[0].strip().upper()


def _pick_form(row: dict, n: int, form: str) -> tuple[str | None, int]:
    """By-form rows (P08, P09, P13, P14, P15): match brief.form, else the strictest form."""
    forms = [f for f in row.get("forms") or [] if f.get("form")]
    if len(forms) < 2 or n not in WORD_STRICT:
        return row.get("word"), row.get("strict", 0)
    scale = WORD_STRICT[n]
    form = (form or "").strip().lower()
    # Exact label first, then whole-word, longest label first; one-letter labels ("R") exact only.
    labels = sorted(((x.strip().lower(), f) for f in forms for x in f["form"].split(",") if x.strip()),
                    key=lambda lf: -len(lf[0]))
    for lab, f in labels:
        if form == lab:
            return f["word"], scale.get(f["word"], 0)
    for lab, f in labels:
        if len(lab) >= 2 and form and re.search(rf"(?<!\w){re.escape(lab)}(?!\w)", form):
            return f["word"], scale.get(f["word"], 0)
    best = max(forms, key=lambda f: scale.get(f["word"], 0))
    return best["word"], scale.get(best["word"], 0)


def resolve(brief: dict, dials: dict | None = None) -> dict:
    dials = dials if dials is not None else load_data("dials.json")["dials"]
    genre = brief.get("genre") or {}
    primary = genre.get("primary")
    if not primary or _pkg(primary) not in dials:
        raise ValueError(f"brief.genre.primary is missing or unknown: {primary!r}")
    blends = [b for b in (genre.get("blend") or []) if _pkg(b) in dials and _pkg(b) != _pkg(primary)]
    form = brief.get("form") or ""
    broken = {int(m.group(1)) for b in genre.get("break_on_purpose") or []
              if isinstance(b, str) and (m := _BREAK.match(b))}

    out: dict = {}
    for n in range(1, 13):
        row = dials[_pkg(primary)][str(n)]
        word, strict = _pick_form(row, n, form)
        text, refs = row["text"], [primary]
        for b in blends:
            brow = dials[_pkg(b)][str(n)]
            bword, bstrict = _pick_form(brow, n, form)
            strict = max(strict, bstrict)
            refs.append(b)
            if bword and bword != word:
                text += f" (blend: {_pkg(b)} wants {bword})"
        line = {"word": word, "strict": strict, "text": text, "from": refs}
        # Precedence: the user's quiz answer beats the genre dial.
        if n == 4 and brief.get("explain_level") in EXPLAIN_STRICT:
            lvl = brief["explain_level"]
            line.update(word=lvl, strict=EXPLAIN_STRICT[lvl], overridden_by="brief.explain_level")
        if n == 7 and (brief.get("symbols") or {}).get("mode"):
            line.update(word=brief["symbols"]["mode"], overridden_by="brief.symbols.mode")
        if n in broken:
            line.update(strict=0, overridden_by="brief.genre.break_on_purpose")
        out[str(n)] = line

    ranked = sorted((n for n in range(1, 13) if n != 11 and out[str(n)]["strict"] > 0),
                    key=lambda n: (-out[str(n)]["strict"], n))
    out["strictest"] = ranked[:CONFIG["strictest_count"]]
    return out


def main(argv: list[str]) -> int:
    path = argv[1] if len(argv) > 1 else "-"
    raw = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    obj = json.loads(raw)
    brief = obj.get("brief", obj)  # a BriefCard, or a GateInput that holds one
    try:
        emit(resolve(brief))
    except ValueError as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
