"""Angles and beats, the plain-code half (host prompt prompts/angles.md).

    python tools/angles.py check <step.json> [--brief b.json] [--p2 p2.json] [--track A|B|C]
    python tools/angles.py rank --brief b.json [--p2 p2.json] [--track A|B|C] p3.json p4.json
    python tools/angles.py contract --brief b.json p2.json p5.json
    python tools/angles.py beats --brief b.json --contract contract.json p6.json

`check` and `beats` print "ok" or one "error: ..." line each (exit 1 on errors).
`rank` and `contract` print JSON. Plain code, no model call; numbers in angles_config.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gates"))
from common import emit, load_data, read_json  # noqa: E402

CONFIG = json.loads(Path(__file__).with_name("angles_config.json").read_text(encoding="utf-8"))

OPERATORS = {"bisociation", "blend", "defamiliarise", "invert", "pov_shift"}
LEVELS = {"word", "sentence", "scene", "whole"}
FIT_ITEMS = list(CONFIG["fit_weights"])
SHAPES = {"rising", "four_part", "ad", "argument"}
OPEN_ON_PURPOSE = "open on purpose"
# shortcut: a tiny English + Hindi stopword list; widen after overlap tests.
STOP = set("""a an the and or but of to in on at for with by from as is are was were be been it its
this that these those his her their our your my he she they we you i not no so if then than into
over who what when where which how all one ek aur ka ki ke ko se mein hai hain tha thi the ye wo
yeh woh bhi par na""".split())
_WORD = re.compile(r"[\wऀ-ॿ]+")


def _load(path: str):
    return read_json(path)


def words(text: str) -> set[str]:
    return {w for w in _WORD.findall((text or "").lower()) if w not in STOP and not w.isdigit()}


def overlap(a: str, b: str) -> float:
    """Jaccard overlap of content words."""
    wa, wb = words(a), words(b)
    return len(wa & wb) / len(wa | wb) if wa and wb else 0.0


def boundary_hits(texts: list[str], boundaries: list[str]) -> list[str]:
    """Literal, case-insensitive hits, script as typed (synonyms are G1's job)."""
    blob = "\n".join(t for t in texts if isinstance(t, str)).casefold()
    return [b for b in boundaries if isinstance(b, str) and b.strip() and b.strip().casefold() in blob]


def _str(x) -> bool:
    return isinstance(x, str) and x.strip() != ""


def _track(args, brief: dict) -> str:
    t = (getattr(args, "track", None) or brief.get("track") or "B").upper()
    if t not in ("A", "B", "C"):
        raise SystemExit(f"error: unknown track {t!r}")
    return t


def _fill_allowed(field: str, answered: list[str]) -> str | None:
    """Reason a brief_fill is rejected, or None (never permissions or form)."""
    if not _str(field):
        return "brief_fill has no field"
    if field == "form" or field.startswith(("form.", "permissions")):
        return f"brief_fill for {field!r} is never allowed"
    if not any(field == a or field.startswith(a + ".") for a in answered or []):
        return f"brief_fill for {field!r} is not in answered_by_user"
    return None


# ---------------------------------------------------------------- check (A2, A4, P4-P6 shapes)

def check_p2(d: dict, **_) -> list[str]:
    errs = []
    if not _str(d.get("obvious_take")):
        errs.append("obvious_take is empty")
    ct = d.get("common_takes")
    if not isinstance(ct, list) or len([c for c in ct if _str(c)]) < 2:
        errs.append("common_takes needs two non-empty takes")
    if not isinstance(d.get("cliches_in_it", []), list):
        errs.append("cliches_in_it must be a list")
    return errs


def check_p3(d: dict, brief: dict | None = None, p2: dict | None = None, track: str = "B") -> list[str]:
    errs, angles = [], d.get("angles")
    if not isinstance(angles, list) or len(angles) != 5:
        return ["angles must be a list of 5"]
    ops = [a.get("operator") for a in angles]
    if set(ops) != OPERATORS:
        errs.append(f"operators must be the five distinct ones {sorted(OPERATORS)}; got {ops}")
    ids = [a.get("id") for a in angles]
    if len(set(ids)) != 5 or not all(_str(i) for i in ids):
        errs.append("angle ids must be 5 distinct non-empty strings")
    brief = brief or {}
    bounds = brief.get("user_boundaries") or []
    for a in angles:
        aid = a.get("id")
        if not _str(a.get("line")):
            errs.append(f"{aid}: line is empty")
        w = a.get("working") or ""
        if len(words(w)) < CONFIG["min_working_words"] or w.strip().lower() == str(a.get("operator")).lower():
            errs.append(f"{aid}: working is empty or generic; name what the operator does here")
        if a.get("level") not in LEVELS:
            errs.append(f"{aid}: level must be one of {sorted(LEVELS)}")
        p = a.get("p_typical")
        if not isinstance(p, (int, float)) or isinstance(p, bool) or not 0 <= p <= 1:
            errs.append(f"{aid}: p_typical must be a number 0-1")
        if not isinstance(a.get("from_seed", False), bool):
            errs.append(f"{aid}: from_seed must be true or false")
        s = a.get("sample")
        if not isinstance(s, str):
            errs.append(f"{aid}: sample must be a string")
        elif track == "C" and s.strip():
            errs.append(f"{aid}: Track C sample must be empty")
        elif track in ("A", "B") and not s.strip():
            errs.append(f"{aid}: Track {track} needs a sample")
        elif track == "B" and (re.search(r"\n\s*\n", s.strip())
                               or len(s.split()) > CONFIG["track_b_sample_max_words"]):
            errs.append(f"{aid}: Track B sample must be one paragraph")
        hits = boundary_hits([a.get("line"), w, a.get("controlling_image"), s], bounds)
        if hits:
            errs.append(f"{aid}: matches user_boundaries {hits}")
        if p2 and overlap(a.get("line", ""), p2.get("obvious_take", "")) > CONFIG["p3_obvious_overlap_max"]:
            errs.append(f"{aid}: line reuses the obvious take's words; move away from it")
    if brief.get("angle_seed") and not any(a.get("from_seed") is True for a in angles):
        errs.append("angle_seed is set but no angle has from_seed true")
    for i, a in enumerate(angles):
        for b in angles[i + 1:]:
            if overlap(a.get("line", ""), b.get("line", "")) > CONFIG["p3_pair_overlap_max"]:
                errs.append(f"{a.get('id')} and {b.get('id')}: lines too alike")
    return errs


def check_p4(d: dict, **_) -> list[str]:
    errs, scores = [], d.get("scores")
    if not isinstance(scores, list) or not scores:
        return ["scores must be a non-empty list"]
    for s in scores:
        sid = s.get("id")
        if not _str(sid):
            errs.append("a score has no id")
        n = s.get("new")
        if not isinstance(n, (int, float)) or isinstance(n, bool) or not 0 <= n <= 1:
            errs.append(f"{sid}: new must be a number 0-1")
        fit = s.get("fitting")
        if not isinstance(fit, dict) or set(fit) != set(FIT_ITEMS):
            errs.append(f"{sid}: fitting must have exactly {FIT_ITEMS}")
        elif any(v not in CONFIG["fit_values"] for v in fit.values()):
            errs.append(f"{sid}: fitting values must be pass, partial or fail")
        hf = s.get("hard_fail")
        if hf is not None and not _str(hf):
            errs.append(f"{sid}: hard_fail must be null or name the limit")
    return errs


def check_p5(d: dict, brief: dict | None = None, **_) -> list[str]:
    errs, c = [], d.get("contract")
    if not isinstance(c, dict):
        return ["contract is missing"]
    for k in ("angle", "operator", "working", "controlling_image"):
        if not _str(c.get(k)):
            errs.append(f"contract.{k} is empty")
    if c.get("level") not in LEVELS:
        errs.append(f"contract.level must be one of {sorted(LEVELS)}")
    sc = c.get("scores") or {}
    if (not all(isinstance(sc.get(k), (int, float)) and not isinstance(sc.get(k), bool)
                for k in ("new", "fitting")) or sc.get("calibrate") != "pending"):
        errs.append('contract.scores needs new, fitting and "calibrate": "pending"')
    oq = c.get("open_questions")
    if not isinstance(oq, list) or not 1 <= len(oq) <= 3:
        errs.append("open_questions must hold 1-3 items")
    else:
        for q in oq:
            if not _str(q.get("question")) or not _str(q.get("payoff_at")):
                errs.append("each open question needs question and payoff_at")
    if not isinstance(c.get("intended_symbols", []), list):
        errs.append("intended_symbols must be a list")
    if not isinstance(d.get("hate_moves", []), list):
        errs.append("hate_moves must be a list")
    fills = d.get("brief_fills", [])
    if not isinstance(fills, list):
        errs.append("brief_fills must be a list")
    else:
        answered = (brief.get("answered_by_user") or []) if brief is not None else []
        for f in fills:
            if not isinstance(f, dict) or "value" not in f:
                errs.append("each brief_fills item must be an object with value")
            elif brief is not None and (r := _fill_allowed(f.get("field"), answered)):
                errs.append(r)
    return errs


def check_p6(d: dict, brief: dict | None = None, **_) -> list[str]:
    errs = []
    if d.get("structure") not in SHAPES:
        errs.append(f"structure must be one of {sorted(SHAPES)}")
    beats = d.get("beats")
    if not isinstance(beats, list) or not beats:
        return errs + ["beats must be a non-empty list"]
    for i, b in enumerate(beats, 1):
        if b.get("n") != i:
            errs.append(f"beat {i}: n must be {i}")
        w = b.get("words")
        if not isinstance(w, int) or isinstance(w, bool) or w < 0:
            errs.append(f"beat {i}: words must be a whole number")
        if b.get("question") not in ("open", "close", None):
            errs.append(f"beat {i}: question must be open, close or null")
        if not all(isinstance(b.get(k, False), bool) for k in ("setback", "turn")):
            errs.append(f"beat {i}: setback and turn must be true or false")
        if not isinstance(b.get("covers", []), list):
            errs.append(f"beat {i}: covers must be a list")
        if not _str(b.get("emotion")):
            errs.append(f"beat {i}: emotion is empty")
    primary = ((brief or {}).get("genre") or {}).get("primary") or ""
    if primary.startswith("P02") and not _str(d.get("solution_note")):
        errs.append("mystery (P02) needs a private solution_note")
    return errs


CHECKS = {"P2": check_p2, "P3": check_p3, "P4": check_p4, "P5": check_p5, "P6": check_p6}


def check(d: dict, brief: dict | None = None, p2: dict | None = None, track: str = "B") -> list[str]:
    fn = CHECKS.get(d.get("step"))
    if not fn:
        return [f"unknown step {d.get('step')!r}; expected one of {sorted(CHECKS)}"]
    return fn(d, brief=brief, p2=p2, track=track)


# ---------------------------------------------------------------- rank (A5)

def band(x: float) -> str:
    b = CONFIG["bands"]
    return "high" if x >= b["high"] else "medium" if x >= b["medium"] else "low"


def fitting_score(fit: dict) -> float:
    w, v = CONFIG["fit_weights"], CONFIG["fit_values"]
    return sum(w[k] * v[fit[k]] for k in w) / sum(w.values())


def rank(brief: dict, p3: dict, p4: dict, p2: dict | None = None, track: str = "B") -> dict:
    scores = {s["id"]: s for s in p4.get("scores", []) if isinstance(s, dict) and s.get("id")}
    bounds = brief.get("user_boundaries") or []
    takes = [p2.get("obvious_take", ""), *(p2.get("common_takes") or [])] if p2 else []
    ok, options = [], []
    for a in p3.get("angles", []):
        aid = a.get("id")
        s = scores.get(aid) if aid is not None else None
        opt = {"id": aid, "summary": a.get("line", ""), "operator": a.get("operator"),
               "sample": a.get("sample", ""), "angle": dict(a)}
        options.append(opt)
        if s is None:
            opt["status"], opt["reason"] = "dropped", "no P4 score"
            continue
        fit = s.get("fitting") or {}
        new = float(s.get("new") or 0)
        ov = max((overlap(a.get("line", ""), t) for t in takes), default=0.0)
        if ov > CONFIG["new_cap_overlap"]:
            new = min(new, CONFIG["new_cap"])
        hf = s.get("hard_fail")
        legal = None
        if hf and ("claims_allowed" in hf or hf.rstrip().endswith("Verify with CA/lawyer")):
            # a claim outside claims_allowed is a note, never a drop.
            legal, hf = hf if hf.rstrip().endswith("Verify with CA/lawyer") else \
                f"{hf}. ⚖️ Verify with CA/lawyer", None
        hits = boundary_hits([a.get("line"), a.get("working"), a.get("controlling_image"), a.get("sample")], bounds)
        fails = [k for k in FIT_ITEMS if fit.get(k) == "fail"]
        f = fitting_score(fit) if set(fit) >= set(FIT_ITEMS) else 0.0
        opt["scores"] = {"new": round(new, 3), "fitting": round(f, 3), "p_typical": a.get("p_typical"),
                         "fitting_checks": fit, "calibrate": "pending"}
        reason = (f"hard fail: {hf}" if hf else f"matches user_boundaries {hits}" if hits
                  else f"fails fitting on {fails}" if fails
                  else f"fitting {f:.2f} below floor" if f < CONFIG["fit_floor"] else None)
        if reason:
            opt["status"], opt["reason"] = "dropped", reason
            continue
        opt["status"] = "not_shown"
        opt["bands"] = {"new": band(new), "fit": band(f), "note": "not yet calibrated"}
        if legal:
            opt["legal_note"] = legal
        if a.get("from_seed"):
            opt["label"] = "your seed"
        ok.append(opt)
    ok.sort(key=lambda o: (-o["scores"]["new"], o["scores"]["p_typical"] if
                           isinstance(o["scores"]["p_typical"], (int, float)) else 1.0))
    n, shown, seen_ops = CONFIG["show"][track], [], set()
    for o in ok:
        if len(shown) < n and o["operator"] not in seen_ops:
            shown.append(o)
            seen_ops.add(o["operator"])
    seed = next((o for o in ok if o.get("label") == "your seed"), None)
    if seed and seed not in shown:
        if len(shown) >= n:
            shown.pop()
        shown.append(seed)
    for o in shown:
        o["status"] = "shown"
    out = {"track": track, "shown": shown,
           "dropped": [{"id": o["id"], "reason": o["reason"]} for o in options if o["status"] == "dropped"],
           "iteration_state": {"track": track, "stage": "angle", "options": options,
                               "rejected": [], "decided_by": "user"}}
    if p2:
        out["obvious_take"] = p2.get("obvious_take", "")
    return out


# ---------------------------------------------------------------- contract (A6)

def genre_cliches(brief: dict, records: list[dict] | None = None) -> list[str]:
    """Cliché texts for genre.primary + blend that the user did not keep (by key or text)."""
    records = records if records is not None else load_data("g6_checklist.json")["records"]
    g = brief.get("genre") or {}
    refs = [r for r in [g.get("primary"), *(g.get("blend") or [])] if r]
    keep = {str(k).casefold() for k in g.get("keep") or []}
    out = []
    for r in records:
        if (r.get("kind") == "cliche" and not r.get("dropped")
                and any(ref in r.get("applies_to", [r["key"].split("#")[0]]) for ref in refs)
                and r["key"].casefold() not in keep and r["text"].casefold() not in keep):
            out.append(r["text"])
    return out


_MARKER = re.compile(r"\s*[*_(\[]*\b(?:hypothesis|snippet|not opened|opened|sourced|"
                     r"calibrate:?\s*pending)\b[*_)\]]*", re.I)
_EMPH = re.compile(r"[*_`]+(\S(?:.*?\S)?)[*_`]+")


def clean(text: str) -> str:
    """Strip evidence markers (*hypothesis*, (snippet), calibrate: pending) and markdown emphasis."""
    return re.sub(r"\s{2,}", " ", _EMPH.sub(r"\1", _MARKER.sub("", text))).strip(" ,;")


def _union(*lists) -> list[str]:
    seen, out = set(), []
    for lst in lists:
        for x in lst or []:
            if _str(x) and x.strip().casefold() not in seen:
                seen.add(x.strip().casefold())
                out.append(x.strip())
    return out


def build_contract(brief: dict, p2: dict, p5: dict, records: list[dict] | None = None) -> tuple[dict | None, list[str]]:
    errs = check_p2(p2) + check_p5(p5, brief=brief)
    if errs:
        return None, errs
    c, fills = p5["contract"], p5.get("brief_fills") or []
    filled = {f["field"]: f["value"] for f in fills}
    rasa = (brief.get("effect") or {}).get("rasa") or filled.get("effect.rasa")
    pov = brief.get("pov") or filled.get("pov")
    errs = [f"{n} is not in the brief and no brief_fill proposes it"
            for n, v in (("rasa", rasa), ("pov", pov)) if not _str(v)]
    if errs:
        return None, errs
    brief_symbols = (brief.get("symbols") or {}).get("intended") or []
    known = {s.get("symbol") for s in brief_symbols}
    version = int(brief.get("version", 1)) + (1 if fills else 0)
    contract = {
        "id": "ang_" + hashlib.sha1(f"{brief.get('id')}|{c['angle']}".encode("utf-8")).hexdigest()[:10],
        "brief_id": brief.get("id"), "brief_version": version,
        "angle": c["angle"], "obvious_take": p2["obvious_take"],
        "common_takes": [t for t in p2.get("common_takes", []) if _str(t)],
        "operator": c["operator"], "working": c["working"], "level": c["level"],
        "from_seed": bool(c.get("from_seed")),
        "scores": {**c["scores"], "calibrate": "pending"},
        "controlling_image": c["controlling_image"], "rasa": rasa, "pov": pov,
        "intended_symbols": list(brief_symbols),
        "open_questions": c["open_questions"],
        # user_boundaries stay verbatim; everything else is cleaned of markers.
        "banned_moves": _union(brief.get("user_boundaries"), [clean(x) for x in [
            *(p5.get("hate_moves") or []), *genre_cliches(brief, records), p2["obvious_take"],
            *(p2.get("common_takes") or [])] if isinstance(x, str)]),
    }
    out = {"contract": contract}
    if fills:
        out["brief_update"] = {"id": brief.get("id"), "version": version, "confirmed": False,
                               "fills": fills}
    extra = [s for s in c.get("intended_symbols") or [] if s.get("symbol") not in known]
    if extra:
        out["symbols_to_confirm"] = extra  # never added silently
    return out, []


# ---------------------------------------------------------------- beats (A8)

def check_beats(brief: dict, contract: dict, p6: dict) -> list[str]:
    errs = check_p6(p6, brief=brief)
    if errs:
        return errs
    beats = p6["beats"]
    # 1. open questions close at a beat, or are open on purpose
    closes = [b["n"] for b in beats if b.get("question") == "close"]
    needed = 0
    for q in contract.get("open_questions") or []:
        if OPEN_ON_PURPOSE in str(q.get("payoff_at", "")).lower():
            if brief.get("ending") != "open":
                errs.append(f"question {q.get('question')!r} is open on purpose but the ending is not open")
        elif q.get("payoff_beat") is not None:
            if q["payoff_beat"] not in closes:
                errs.append(f"question {q.get('question')!r}: beat {q['payoff_beat']} does not close a question")
        else:
            needed += 1
    if needed and not closes:  # several questions may pay off at one reveal
        errs.append(f"{needed} open questions but no beat closes a question")
    # 2. must_include covered
    covers = [str(c).casefold() for b in beats for c in b.get("covers") or [] if _str(c)]
    for item in (brief.get("context") or {}).get("must_include") or []:
        if not any(item.strip().casefold() in c for c in covers):
            errs.append(f"must_include {item!r} is in no beat's covers")
    # 3. shape: rising setback + late turn; four_part one turn in part 3 (by word position)
    total = sum(b["words"] for b in beats) or 1
    mids, run = [], 0
    for b in beats:
        mids.append((run + b["words"] / 2) / total)
        run += b["words"]
    turns = [i for i, b in enumerate(beats) if b.get("turn")]
    shape = p6["structure"]
    if shape == "rising":
        if not any(b.get("setback") for b in beats):
            errs.append("rising shape has no setback")
        if not turns:
            errs.append("rising shape has no turn beat")
        elif mids[turns[-1]] < CONFIG["rising_turn_from"]:
            errs.append(f"turn at beat {turns[-1] + 1} comes early; put the main turn in the last third")
    elif shape == "four_part":
        lo, hi = CONFIG["four_part_turn"]
        if len(turns) != 1:
            errs.append("four_part shape needs exactly one turn")
        elif not lo <= mids[turns[0]] < hi:
            errs.append(f"turn at beat {turns[0] + 1} is not in part 3")
    # 4 and 6. word counts sum to length; about 1 beat per 150-300 words
    length = brief.get("length") or {}
    target = length.get("target_words")
    if length.get("unit", "words") == "words" and isinstance(target, int) and target > 0:
        if abs(total - target) > CONFIG["beat_words_tolerance"] * target:
            errs.append(f"beat words add to {total}, length is {target}")
        lo, hi = CONFIG["words_per_beat"]
        if not target / hi <= len(beats) <= max(1, target / lo):
            errs.append(f"{len(beats)} beats for {target} words; aim for one per {lo}-{hi} words")
    # 5. no beat matches user_boundaries
    for b in beats:
        hits = boundary_hits([b.get("new_info"), b.get("withheld"), b.get("emotion"), *(b.get("covers") or [])],
                             brief.get("user_boundaries") or [])
        if hits:
            errs.append(f"beat {b['n']}: matches user_boundaries {hits}")
    return errs


# ---------------------------------------------------------------- CLI

def _report(errs: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(f"error: {e}" for e in errs) if errs else "ok")
    return 1 if errs else 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="angles.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("step")
    r = sub.add_parser("rank")
    r.add_argument("p3")
    r.add_argument("p4")
    c.add_argument("--brief")
    r.add_argument("--brief", required=True)
    for p in (c, r):
        p.add_argument("--p2")
        p.add_argument("--track", choices=["A", "B", "C"])
    k = sub.add_parser("contract")
    k.add_argument("--brief", required=True)
    k.add_argument("p2")
    k.add_argument("p5")
    b = sub.add_parser("beats")
    b.add_argument("--brief", required=True)
    b.add_argument("--contract", required=True)
    b.add_argument("p6")
    a = ap.parse_args(argv)

    brief = _load(a.brief) if a.brief else None
    if a.cmd == "check":
        return _report(check(_load(a.step), brief, _load(a.p2) if a.p2 else None, _track(a, brief or {})))
    if a.cmd == "rank":
        emit(rank(brief, _load(a.p3), _load(a.p4), _load(a.p2) if a.p2 else None, _track(a, brief)))
        return 0
    if a.cmd == "contract":
        out, errs = build_contract(brief, _load(a.p2), _load(a.p5))
        if errs:
            return _report(errs)
        emit(out)
        return 0
    contract = _load(a.contract)
    return _report(check_beats(brief, contract.get("contract", contract), _load(a.p6)))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
