"""Token estimate and budget plan.

    python tools/budget.py [--model-window 200000] [--text draft.md] [--language hi]
        [--source user|host|table|api|litellm|litellm_fallback|asked|default|learned]
        [--model-id ID] [--target-words N] [--brief brief.json] [--angle angle.json]
        [--summary]

Prints one BudgetPlan JSON. No window given: the conservative default (D3).
estimate_tokens() is the only token estimator; every package imports it from here.
Standard library only, no network.
"""

from __future__ import annotations

import argparse
import datetime
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gates"))
from common import read_json  # noqa: E402

# Every number is a starting value.
# shortcut: config lives here as a JSON-shaped dict, not a separate file (H1 owns no
# config file); move to tools/budget_config.json if the orchestrator wants one.
CONFIG = {
    "calibrate": "pending",
    "chars_per_token": {"en": 4.0, "hinglish": 3.0, "hi": 1.5},
    "deva_letter_ratio": 0.2,
    "chars_per_word": 5.2,          # en 1.3 tokens/word x 4.0 chars/token
    "default_window": 32000,        # D3
    "effective_cap_tokens": 32000,  # D2 working cap
    "host_overhead_tokens": 4000,
    "margin_verified": 0.10,
    "margin_guess": 0.25,
    "min_output_reserve": 2000,
    "floor_tokens": 8000,
    "guidestones_top": 1200,        
    "guidestones_bottom": 300,
    "brief_default": 1500,          # 1,000 to 2,000
    "angle_default": 500,           # rough starting guess
    "leftover_shares": {"graph_slice": 0.45, "continuity_summary": 0.25,
                        "symbol_slice": 0.15, "voice_samples": 0.15},
}
VERIFIED = {"user", "host", "table", "api", "litellm"}
SOURCES = VERIFIED | {"litellm_fallback", "asked", "default", "learned"}
_ALIASES = {"english": "en", "hindi": "hi", "hi-latn": "hinglish"}


def chars_per_token(language: str | None) -> float:
    lang = _ALIASES.get((language or "").lower(), (language or "").lower())
    table = CONFIG["chars_per_token"]
    # unknown language: the most conservative ratio, because over-counting is the safe error
    return table.get(lang, min(table.values()))


def estimate_tokens(text: str, language: str | None = "en") -> int:
    """ceil(chars / chars_per_token[language]); always rounds up (D4)."""
    return math.ceil(len(text) / chars_per_token(language))


def words_to_tokens(words: int, language: str | None = "en") -> int:
    return math.ceil(words * CONFIG["chars_per_word"] / chars_per_token(language))


def guess_language(text: str) -> str:
    letters = [c for c in text if c.isalpha()]
    deva = sum(1 for c in letters if "ऀ" <= c <= "ॿ")
    return "hi" if letters and deva / len(letters) > CONFIG["deva_letter_ratio"] else "en"


def budget_plan(max_input_tokens: int | None, *, draft_tokens: int, source: str = "user",
                planned_output_tokens: int = 0, brief_tokens: int | None = None,
                angle_tokens: int | None = None, has_summary: bool = False,
                model_id: str = "unknown") -> dict:
    c = CONFIG
    notes = []
    if not max_input_tokens or max_input_tokens <= 0:
        max_input_tokens, source = c["default_window"], "default"
        notes.append("I could not tell your model's size, so I am working in a smaller space. "
                     "Tell me the model name to let me use more.")
    assert source in SOURCES, source
    margin = c["margin_verified"] if source in VERIFIED else c["margin_guess"]
    out_res = max(planned_output_tokens, c["min_output_reserve"])
    safe = math.floor(max_input_tokens * (1 - margin))

    # D2
    if max_input_tokens < c["floor_tokens"] + c["host_overhead_tokens"] + out_res:
        usable = safe - out_res
        notes.append("Your model's window is very small, so Tanasub is working in a very small space.")
    else:
        usable = max(min(safe - c["host_overhead_tokens"] - out_res, c["effective_cap_tokens"]),
                     c["floor_tokens"])
    usable = max(0, min(usable, max_input_tokens))

    # D5: protected parts, then split the leftover
    parts = {
        "output_reserve": out_res,
        "guidestones_top": c["guidestones_top"],
        "guidestones_bottom": c["guidestones_bottom"],
        "angle": c["angle_default"] if angle_tokens is None else angle_tokens,
        "brief": c["brief_default"] if brief_tokens is None else brief_tokens,
        "draft": draft_tokens,
    }
    leftover = usable - sum(v for k, v in parts.items() if k != "output_reserve")
    shares = dict(c["leftover_shares"])
    if not has_summary:  # rule 3: no summary yet, its share goes to the graph
        shares["graph_slice"] += shares.pop("continuity_summary")
        parts["continuity_summary"] = 0
    ok = leftover > 0
    for name, share in shares.items():
        parts[name] = math.floor(leftover * share) if ok else 0
    if ok:  # rounding remainder to the graph, so the split sums to the leftover exactly
        parts["graph_slice"] += leftover - sum(math.floor(leftover * s) for s in shares.values())
    else:
        notes.append("This piece is too long for one call at this model's usable size; "
                     "split the draft by scene or chapter and run the gates per part.")

    return {
        "calibrate": "pending",
        "ok": ok,
        "usable_tokens": usable,
        "leftover": leftover,
        "parts": parts,
        "notes": notes,
        "checkpoint_model": {  # Checkpoint.model
            "id": model_id, "max_input_tokens": max_input_tokens, "usable_tokens": usable,
            "source": source, "checked": datetime.date.today().isoformat(),
            "output_reserve": out_res, "chars_per_token": dict(c["chars_per_token"]),
        },
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Tanasub token budget")
    ap.add_argument("--model-window", type=int, default=None)
    ap.add_argument("--text", default=None, help="draft or span under work (omit at session start)")
    ap.add_argument("--language", default=None, help="en, hi, hinglish (default: guessed from script)")
    ap.add_argument("--source", default=None, choices=sorted(SOURCES))
    ap.add_argument("--model-id", default="unknown")
    ap.add_argument("--target-words", type=int, default=None,
                    help="default: brief.length.target_words when --brief is given")
    ap.add_argument("--brief", default=None)
    ap.add_argument("--angle", default=None)
    ap.add_argument("--summary", action="store_true", help="a continuity summary exists")
    a = ap.parse_args(argv[1:])
    try:
        text = Path(a.text).read_text(encoding="utf-8") if a.text else ""
        brief = read_json(a.brief) if a.brief else {}
        aud = brief.get("audience") or {}
        lang = a.language or aud.get("language") or guess_language(text)
        target = a.target_words
        if target is None:
            target = (brief.get("length") or {}).get("target_words") or 0
        size = lambda p: None if p is None else estimate_tokens(  # noqa: E731
            Path(p).read_text(encoding="utf-8"), lang)
        plan = budget_plan(
            a.model_window, draft_tokens=estimate_tokens(text, lang),
            source=a.source or ("user" if a.model_window else "default"),
            planned_output_tokens=words_to_tokens(target, lang),
            brief_tokens=size(a.brief), angle_tokens=size(a.angle),
            has_summary=a.summary, model_id=a.model_id)
    except (OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    plan["language"] = lang
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(plan, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
