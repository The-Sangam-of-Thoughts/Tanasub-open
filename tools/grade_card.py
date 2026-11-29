"""Grade card builder. Plain code.

    python tools/grade_card.py out1.json out2.json ... [--loops N] [--lang en]
        prints {"card": GradeCard, "markdown": "<card for the user>", "ui_language": ...}
    python tools/grade_card.py targets out1.json ... [--origin user|model|mixed]
                                [--mode coach|write] [--skill-spans spans.json]
        prints RevisionTarget[] for the automatic loop (see prompts/revision.md).
        origin "user" or mode "coach" gives []; origin "mixed" keeps only targets inside the
        skill-written spans ([{start, end}]), or none if those are not given.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gates"))
from common import read_json, CATEGORIES, GATE_ORDER, SEVERITY_RANK, emit, resolve_overlaps  # noqa: E402

CONFIG = json.loads(Path(__file__).with_name("grade_card_config.json").read_text(encoding="utf-8"))
LEGAL_TAIL = "⚖️ Verify with CA/lawyer"
AUTO_ACTIONS = {"cut", "bridge", "swap", "rewrite", "sharpen"}

# Belief and grade-card gloss (same wording as prompts/guidestones.md).
GUIDES = {
    1: ("The reader is a co-author", "Leave the feeling for the reader to find."),
    2: ("One effect rules the piece", "Every part serves one effect."),
    3: ("Fresh first, then fitting", "New first, then right for this brief."),
    4: ("Every explanation is earned", "Explain only what the reader cannot work out."),
    5: ("Specific beats general", "One exact detail beats a general description."),
    6: ("Every promise is kept", "Pay off what you set up, or leave it open on purpose."),
    7: ("A symbol means one thing until the story changes it on purpose",
        "A symbol keeps one meaning unless the story changes it."),
    8: ("Trouble makes the story", "Real trouble, a late turn, a felt cost."),
    9: ("Sound like a person from this place and time", "Words a real person here and now would use."),
    10: ("The writer's voice, not the model's", "Your voice, not the model's."),
    11: ("Ask before assuming", "Ask before assuming."),
    12: ("Less, but truer", "Cut what does no job."),
}
LABELS = {  # row labels
    "G1": "Fresh phrasing", "G5": "Word fit", "G3": "Continuity",
    "G2": "Symbols", "G4": "Explaining", "G6": "Genre promise",
}
STATUS_TEXT = {"pass": "PASS", "flag": "FLAG", "not_calibrated": "NOT YET CALIBRATED",
               "error": "COULD NOT RUN"}
TRY = {  # used when a flag has no fix.suggestion
    "cut": "Remove this; does the paragraph still work?",
    "bridge": "Add one clause that tells the reader where or when they are.",
    "swap": "Use a more specific word.",
    "rewrite": "Say the same thing a different way.",
    "sharpen": "Make one detail exact.",
    "keep": "No change needed unless you disagree.",
}
ASK = {  # one fixed self-check question per category, worded as questions
    "slop": "Which phrase here could sit in anyone's draft?",
    "symbol": "What should this image mean, and does each use point the same way?",
    "continuity": "Does every fact here still agree with what came before?",
    "over_explain": "What would the reader already know at this point without being told?",
    "under_explain": "Where might a first-time reader lose the thread?",
    "word_fit": "Would your reader say this word?",
    "genre_missing": "What does a reader of this kind of piece wait for?",
    "genre_cliche": "Was this familiar move chosen, or did it arrive by default?",
    "legal": "Is there proof on file for this?",
    "effect_drift": "Does this part serve the one effect the piece is after?",
    "voice_drift": "Does this sound like your samples?",
}


# ---------------------------------------------------------------- loading and merging

def _valid_flag(f: dict) -> bool:
    return (f.get("gate") in GATE_ORDER and f.get("severity") in SEVERITY_RANK
            and f.get("category") in CATEGORIES and isinstance(f.get("guidestone"), int))


def load_outputs(paths: list[str]) -> list[dict]:
    """Read GateOutputs. An unreadable file or a malformed output becomes an error entry."""
    outs = []
    for p in paths:
        try:
            o = read_json(p)
        except (OSError, ValueError) as e:
            m = re.search(r"[gG]([1-6])", Path(p).name)
            outs.append({"gate": f"G{m.group(1)}" if m else "?", "error": f"could not read {p}: {e}"})
            continue
        outs.append(o)
    return outs


def merge(outputs: list[dict]) -> tuple[list[dict], dict[str, dict]]:
    """Order outputs by gate order, mark errors, run the overlap rule.
    Returns (all flags, {gate: output})."""
    by_gate: dict[str, dict] = {}
    for o in outputs:
        g = o.get("gate")
        if not o.get("error") and not all(_valid_flag(f) for f in o.get("flags") or []):
            o = {**o, "error": "gate output has a flag outside the contract", "flags": []}
        if g not in GATE_ORDER:
            g = o.get("gate") or "?"
        by_gate[g] = o
    ordered = sorted(by_gate, key=lambda g: GATE_ORDER.index(g) if g in GATE_ORDER else 99)
    flags = [f for g in ordered if not by_gate[g].get("error") for f in by_gate[g].get("flags") or []]
    # Legal notes are information and fixed flags no longer have live text: neither competes.
    resolve_overlaps([f for f in flags if f["category"] != "legal" and f.get("status") != "fixed"])
    return flags, {g: by_gate[g] for g in ordered}


def _live(f: dict) -> bool:
    return f["category"] != "legal" and f.get("status") != "fixed"


def _top(flags: list[dict]) -> list[dict]:
    cand = sorted((f for f in flags if _live(f) and not f.get("superseded_by")),
                  key=lambda f: (-SEVERITY_RANK[f["severity"]], f.get("span") is not None,
                                 (f.get("span") or {}).get("start", 0)))
    per_cat: Counter = Counter()
    top = []
    for f in cand:
        if per_cat[f["category"]] < CONFIG["per_category_cap"]:
            top.append(f)
            per_cat[f["category"]] += 1
        if len(top) == CONFIG["top_per_gate"]:
            break
    return top


# ---------------------------------------------------------------- the card

def build_card(outputs: list[dict], loops: int = 0) -> dict:
    if not 0 <= loops <= CONFIG["max_loops"]:
        raise ValueError(f"--loops must be 0..{CONFIG['max_loops']}, got {loops}")
    flags, by_gate = merge(outputs)
    rows, cost = [], {"model_calls": 0, "input_tokens": 0, "output_tokens": 0}
    for g, o in by_gate.items():
        for k in cost:
            cost[k] += int((o.get("cost") or {}).get(k, 0))
        if o.get("error"):
            rows.append({"gate": g, "status": "error", "error": str(o["error"]),
                         "counts": {"info": 0, "minor": 0, "major": 0}, "top": [],
                         "guidestones": [], "fixed": 0})
            continue
        gflags = o.get("flags") or []
        live = [f for f in gflags if _live(f)]
        counts = {s: sum(f["severity"] == s for f in live) for s in ("info", "minor", "major")}
        freq = Counter(f["guidestone"] for f in live)
        status = ("not_calibrated" if o.get("pass") is None
                  else "pass" if o["pass"] else "flag")
        rows.append({"gate": g, "status": status, "counts": counts, "top": _top(gflags),
                     "guidestones": sorted(freq, key=lambda n: (-freq[n], n)),
                     "fixed": sum(f.get("status") == "fixed" for f in gflags)})
    changes = [{"flag_id": f["id"], "kind": "applied" if f["status"] == "fixed" else "reverted",
                "span": f.get("span"), "before": (f.get("span") or {}).get("quote", ""),
                "note": f["message"]}
               for f in flags if f.get("status") in ("fixed", "reverted")]
    first = next((o for o in by_gate.values() if o.get("run_id")), {})
    return {"run_id": first.get("run_id"), "draft_id": first.get("draft_id"), "rows": rows,
            "legal_notes": [{**f, "message": _legal_text(f)} for f in flags if f["category"] == "legal"],
            # every ask_user flag reaches the user; the loop never retries them (E2E c03/c06)
            "questions": [f for f in flags if (f.get("fix") or {}).get("action") == "ask_user"
                          and f["category"] != "legal" and f.get("status", "open") == "open"
                          and not f.get("superseded_by")],
            "loops_used": loops, "changes": changes, "cost": cost}


def _legal_text(f: dict) -> str:
    msg = (f.get("message") or "").strip()
    return msg if msg.endswith(LEGAL_TAIL) else f"{msg} {LEGAL_TAIL}".strip()


def render_markdown(card: dict) -> str:
    L = [f"## Grade card   (loops used: {card['loops_used']} of {CONFIG['max_loops']})", ""]
    good = [f"{LABELS.get(r['gate'], r['gate'])}: no flags" for r in card["rows"]
            if r["status"] == "pass" and not any(r["counts"].values())]
    if good:
        L += ["**Worked well:** " + ". ".join(good) + ".", ""]
    L += ["**Still to look at** (highest severity first, three per row at most):", ""]
    for r in card["rows"]:
        label = LABELS.get(r["gate"], r["gate"])
        c = r["counts"]
        tally = ", ".join(f"{c[s]} {s}" for s in ("major", "minor", "info") if c[s]) or "no flags"
        L.append(f"### {label} ({r['gate']}): {STATUS_TEXT[r['status']]}"
                 + ("" if r["status"] == "error" else f", {tally}"))
        if r["status"] == "error":
            L += [f"This check could not run, so it says nothing about the draft. ({r['error']})", ""]
            continue
        for i, f in enumerate(r["top"], 1):
            where = f"\"{f['span']['quote']}\"" if f.get("span") else "Whole piece"
            mark = {"protected_by_user": " (you chose to keep this)",
                    "reverted": " (tried, did not hold)"}.get(f.get("status"), "")
            belief, gloss = GUIDES.get(f["guidestone"], ("", ""))
            fix = f.get("fix") or {}
            tip = fix.get("suggestion") or TRY.get(fix.get("action"), "See the note above.")
            L += [f"{i}. {where} ({f['severity']}){mark}: {f['message']}",
                  f"   - Why: Guidestone {f['guidestone']}, \"{belief}\": {gloss}",
                  f"   - Try: {tip}",
                  f"   - Ask yourself next time: {ASK[f['category']]}"]
        shown = sum(c.values())
        if shown > len(r["top"]):
            L.append(f"   See all {shown} flags.")
        if r["fixed"]:
            L.append(f"   Fixed in the loop: {r['fixed']}.")
        L.append("")
    if card["changes"]:
        L.append("**What the loop changed:**")
        for ch in card["changes"]:
            verb = "changed" if ch["kind"] == "applied" else "tried to change, kept your wording"
            L.append(f"- {verb}: \"{ch['before']}\" ({ch['note']})")
        L.append("")
    if card.get("questions"):
        L.append("**Questions for you** (the loop leaves these alone):")
        for f in card["questions"]:
            q = (f.get("span") or {}).get("quote")
            L.append(f"- {f['gate']}: {f['message']}" + (f" (\"{q}\")" if q else ""))
        L.append("")
    L.append("**Legal notes** (shown, never blocking):")
    L += [f"- {_legal_text(f)}" for f in card["legal_notes"]] or ["- none"]
    cc = card["cost"]
    L += ["", f"Cost this run: {cc['model_calls']} model calls, about "
              f"{(cc['input_tokens'] + cc['output_tokens']) / 1000:.1f}k tokens.",
          "What you can do: keep any span, ask for a different angle, or edit by hand."]
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- revision targets

def _overlaps(a: dict | None, b: dict | None) -> bool:
    return bool(a and b and a["start"] < b["end"] and b["start"] < a["end"])


def targets(outputs: list[dict], origin: str = "model", mode: str = "write",
            skill_spans: list[dict] | None = None) -> list[dict]:
    """RevisionTarget[] (grade-card.md F5 shape, origin "flag"): severity >= minor, not legal,
    with a span and an automatic fix action, not fixed/reverted/superseded, not on a kept span.
    The user's own text and comedy coach mode get no automatic rewrites."""
    if origin not in ("user", "model", "mixed") or mode not in ("coach", "write"):
        raise ValueError(f"bad --origin {origin!r} or --mode {mode!r}")
    if origin == "user" or mode == "coach" or (origin == "mixed" and not skill_spans):
        return []
    flags, _ = merge(outputs)
    kept = [f["span"] for f in flags if f.get("status") == "protected_by_user" and f.get("span")]
    out = []
    for f in flags:
        if (SEVERITY_RANK[f["severity"]] < SEVERITY_RANK["minor"] or not f.get("span")
                or f["category"] == "legal"
                or (origin == "mixed" and not any(s["start"] <= f["span"]["start"]
                                                  and f["span"]["end"] <= s["end"] for s in skill_spans))
                or f.get("superseded_by")
                or f.get("status") in ("fixed", "reverted", "protected_by_user")
                or (f.get("fix") or {}).get("action") not in AUTO_ACTIONS
                or any(_overlaps(f["span"], k) for k in kept)):
            continue
        out.append({
            "id": f"tgt_{f['id']}", "origin": "flag", "flag_id": f["id"], "span": f["span"],
            "intent": "cut" if f["fix"]["action"] == "cut" else "fix", "scope": "span",
            "gate": f["gate"], "severity": f["severity"], "guidestone": f["guidestone"],
            "message": f["message"], "fix": f["fix"], "status": f.get("status", "open"),
            "also_keep_in_mind": [g["message"] for g in flags if g.get("superseded_by") == f["id"]],
        })
    out.sort(key=lambda t: (-SEVERITY_RANK[t["severity"]], GATE_ORDER.index(t["gate"]),
                            t["span"]["start"]))
    return out


# ---------------------------------------------------------------- CLI

def main(argv: list[str]) -> int:
    args = argv[1:]
    mode = "card"
    if args and args[0] == "targets":
        mode, args = "targets", args[1:]
    loops, lang, origin, cmode, spans, paths = 0, "en", "model", "write", None, []
    it = iter(args)
    for a in it:
        if a == "--loops":
            raw_loops = next(it, "0")
            try:
                loops = int(raw_loops)
            except ValueError:
                sys.exit(f"error: --loops must be an integer, got {raw_loops!r}")
        elif a == "--lang":
            lang = next(it, "en")
        elif a == "--origin":
            origin = next(it, "model")
        elif a == "--mode":
            cmode = next(it, "write")
        elif a == "--skill-spans":
            spans = read_json(next(it))
        else:
            paths.append(a)
    if not paths:
        print(__doc__, file=sys.stderr)
        return 2
    outputs = load_outputs(paths)
    if mode == "targets":
        try:
            emit(targets(outputs, origin, cmode, spans))
        except ValueError as e:
            print(json.dumps({"error": str(e)}), file=sys.stderr)
            return 2
        return 0
    try:
        card = build_card(outputs, loops)
    except ValueError as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2
    # Step T1 (translation) is an M step: the host translates the markdown when lang != "en".
    emit({"card": card, "markdown": render_markdown(card), "ui_language": lang,
          "translate": lang != "en"})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
