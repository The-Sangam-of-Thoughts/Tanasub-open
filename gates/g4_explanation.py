"""G4 explanation gate.

D steps run here. The M steps (M1 blind reader, M2a gap prediction, M2b compare) make no
API calls: the host follows prompts/g4-explanation.md and writes a readings JSON.

    python gates/g4_explanation.py <input.json | draft.md>                  D flags only
    python gates/g4_explanation.py <input.json> --plan                      reading plan for the host
    python gates/g4_explanation.py <input.json> --readings readings.json    D + M flags
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

from common import read_json, SEVERITY_RANK, emit, flag, gate_output, load_data, read_input, segment_kind_at, segments, span

VERSION = "g4-0.1"
CFG = json.loads(Path(__file__).with_name("g4_config.json").read_text(encoding="utf-8"))
SCALE = CFG["level_scale"]
TOPICS = ("feeling", "plot", "rules", "knowledge")
RULES = set(CFG["rule_topic"])

_PARA = re.compile(r"\S(?:.|\n(?![ \t]*\n))*")
_HON = "|".join(r"(?<=\b%s)" % h for h in CFG["honorifics"])  # "Mr." does not end a sentence
_SENT = re.compile(r"[^\s.!?।](?:[^.!?।\n]|(?:%s)\.)*(?:[.!?।]+[\"”’')]*)?" % _HON)
_BREAK = re.compile(CFG["scene_break_regex"], re.I)
_WORD = re.compile(r"[\wऀ-ॣ०-ॿ']+")  # keeps Devanagari vowel signs, drops the danda
_EMO = re.compile(
    r"\b(?:%s)\s+(?:\w+ly\s+|so\s+|very\s+|too\s+|suddenly\s+)?(?:%s)\b|\b(?:%s)\b" % (
        "|".join(CFG["emotion_frames"]), "|".join(CFG["emotion_words"]),
        "|".join(CFG["emotion_phrases"])), re.I)
_CUE = re.compile(r"\b(?:%s)\b" % "|".join(CFG["shown_cues"]), re.I)
_TIME = re.compile(r"\b(?:%s)\b" % "|".join(CFG["time_cues"]), re.I)
_ACRO = re.compile(CFG["acronym_regex"])
_PATTERNS = [(p["rule"], re.compile(p["regex"], re.I)) for p in CFG["patterns"]]

MESSAGES = {
    "O1": ("This sentence names a feeling the scene already shows.", "cut; the action already shows it"),
    "O2": ("This sentence states a cause or goal the reader may already infer.", "cut, or keep only the new part"),
    "O3": ("This sentence states the subtext or the theme in words.", "cut; let the scene carry it"),
    "O4": ("A character tells others what they already know.", "rewrite so the fact comes out in action or conflict"),
    "O5": ("This sentence explains an image or joke.", "cut the gloss"),
    "O6": ("This repeats an explanation given just before.", "cut the second telling"),
    "O7": ("This recaps what the reader has just read.", "cut the recap"),
    "O8": ("This glosses a term the stated reader already knows.", "cut the gloss"),
}


# ---------------------------------------------------------------- D1 levels

def _lvl(word, default=None):
    return SCALE.get(word, default) if word else default


def _band(e: int) -> str:
    c = CFG["band_cutoffs"]
    return "lean" if e <= c["lean_max"] else "balanced" if e <= c["balanced_max"] else "guided"


def _norm_for(ref: str | None):
    """Exact GenreNorm for the subgenre; else the package's commonest base level."""
    if not ref:
        return None, "none"
    ref = ref.split("#")[0]
    norms = load_data("genre_norms.json")["norms"]
    for n in norms:
        if n["ref"] == ref:
            return n["explain"], "exact"
    pkg = ref.split("/")[0] + "/"
    levels = [e["level"] for n in norms if n["ref"].startswith(pkg)
              for e in n["explain"] if e["aspect"] == "all"]
    if levels:
        return [{"aspect": "all", "level": Counter(levels).most_common(1)[0][0]}], "package"
    return None, "none"


def resolve_levels(brief: dict) -> dict:
    genre = brief.get("genre") or {}
    ref = genre.get("primary")
    entry, fallback = _norm_for(ref)
    default = SCALE[CFG["default_level"]]
    base, offsets, unmapped = default, {}, []
    if entry:
        base_e = next((e for a in CFG["base_aspects"] for e in entry if e["aspect"] == a), None)
        # no base aspect: the genre's own floor, not "balanced"
        base = _lvl(base_e["level"], default) if base_e else min(_lvl(e["level"], default) for e in entry)
        for e in entry:
            topic = CFG["aspect_topics"].get(e["aspect"])
            if topic:
                offsets[topic] = _lvl(e["level"], base) - base
            elif e is not base_e:
                unmapped.append(e["aspect"])
    user = brief.get("explain_level")
    chose = user in SCALE and "explain_level" not in (brief.get("answered_by_user") or [])
    base_user = SCALE[user] if chose else base
    levels = {t: max(0, min(6, base_user + offsets.get(t, 0))) for t in TOPICS}
    awareness = (brief.get("audience") or {}).get("awareness")
    aware_driven = bool(ref) and any(ref.startswith(p) for p in CFG["awareness_driven_refs"])
    if aware_driven and awareness in CFG["awareness_knowledge_level"]:
        levels["knowledge"] = SCALE[CFG["awareness_knowledge_level"][awareness]]
    return {"levels": levels, "source": "user" if chose else "genre", "ref": ref,
            "norm": fallback, "gap": abs(base_user - base) if entry else 0,
            "unmapped": unmapped, "awareness_driven": aware_driven}


def break_caps(brief: dict) -> tuple[set, list]:
    """D1 step 7: free-text break_on_purpose -> capped rule ids, plus unmatched explain-words."""
    capped, unmatched = set(), []
    for entry in (brief.get("genre") or {}).get("break_on_purpose") or []:
        low = str(entry).lower()
        hits = [r for k, rs in CFG["break_keywords"].items() if k in low for r in rs]
        if hits:
            capped.update(hits)
        elif any(w in low for w in CFG["break_explain_words"]):
            unmatched.append(str(entry))
    return capped, unmatched


# ---------------------------------------------------------------- D2 sentences and chunks

def split(text: str):
    """Sentences (1-based n) with paragraph index, and chunks of paragraphs."""
    sents, paras, breaks_before = [], [], set()
    pending_break = False
    for pm in _PARA.finditer(text):
        if _BREAK.match(pm.group().strip()):
            pending_break = True
            continue
        pi = len(paras)
        if pending_break:
            breaks_before.add(pi)
            pending_break = False
        first = len(sents)
        for sm in _SENT.finditer(pm.group()):
            s, e = pm.start() + sm.start(), pm.start() + sm.end()
            while e > s and text[e - 1].isspace():
                e -= 1
            sents.append({"n": len(sents) + 1, "start": s, "end": e, "para": pi, "text": text[s:e]})
        paras.append((first, len(sents), len(_WORD.findall(pm.group()))))
    chunks, cur, words = [], [], 0
    for pi, (a, b, w) in enumerate(paras):
        if cur and (words >= CFG["chunk_words"] or pi in breaks_before):
            chunks.append(cur)
            cur, words = [], 0
        cur.extend(range(a, b))
        words += w
    if cur:
        chunks.append(cur)
    return sents, chunks, breaks_before


# ---------------------------------------------------------------- D3-D6 candidates

def _content(t: str) -> set:
    return {w.lower() for w in _WORD.findall(t) if len(w) >= CFG["restatement"]["min_word_len"]}


def candidates(sents, breaks, gi):
    """Over candidates {idx: {rules, score, near_shown}} and under hints for M1."""
    cand, hints, emo_count = {}, [], 0
    rs = CFG["restatement"]
    for i, s in enumerate(sents):
        found = {}
        if _EMO.search(s["text"]):
            emo_count += 1
            prev = " ".join(x["text"] for x in sents[max(0, i - CFG["near_shown_prev_sentences"]):i + 1])
            found["O1"] = 2.0 if _CUE.search(prev) else 0.5
        for rule, rx in _PATTERNS:
            if rx.search(s["text"]):
                found[rule] = 1.0
        mine = _content(s["text"])
        for p in sents[max(0, i - rs["window_sentences"]):i]:
            shared = mine & _content(p["text"])
            if mine and len(shared) >= rs["min_shared_words"] and len(shared) / len(mine) >= rs["min_share"]:
                found.setdefault("O6", 0)
                found["O6"] = max(found["O6"], len(shared) / len(mine))
        if found:
            cand[i] = {"rules": sorted(found), "score": max(found.values()),
                       "near_shown": found.get("O1") == 2.0, "pattern": set(found)}
    # D7: the closing paragraph is always judged (O3 closers). The paragraphs before it stay
    # visible; a one-paragraph piece gaps only its last sentence so the reader has text to infer from.
    if sents:
        last = sents[-1]["para"]
        close = [i for i, s in enumerate(sents) if s["para"] == last] if last > 0 else [len(sents) - 1]
        for i in close:
            c = cand.setdefault(i, {"rules": [], "score": 0.1, "near_shown": False, "pattern": set()})
            c["rules"] = sorted(set(c["rules"]) | {"O3"})
    # under hints (D4, D6): unmarked breaks, unexplained acronyms, rules used before setup
    for pi in breaks:
        head = [s for s in sents if s["para"] >= pi][:CFG["hint_time_cue_sentences"]]
        if head and not any(_TIME.search(s["text"]) for s in head):
            hints.append({"sentence": head[0]["n"], "rule": "U1", "note": "scene break with no time cue"})
    seen = set()
    for s in sents:
        for m in _ACRO.finditer(s["text"]):
            a = m.group().rstrip("s")
            if a not in seen and a not in CFG["acronym_ignore"] and "(" not in s["text"][m.end():m.end() + 3]:
                hints.append({"sentence": s["n"], "rule": "U7", "note": f"'{a}' first used with no expansion"})
            seen.add(a)
    graph = gi.get("graph") or {}
    for node in graph.get("nodes", []):
        fs = (node.get("first_seen") or {}).get("start")
        if node.get("kind") not in ("world_rule", "object", "character", "place") or fs is None:
            continue
        for e in graph.get("edges", []):
            ev = (e.get("evidence") or {}).get("start")
            if node["id"] in (e.get("from"), e.get("to")) and ev is not None and ev < fs:
                s = next((x for x in sents if x["start"] <= ev < max(x["end"], x["start"] + 1)), None)
                if s:
                    hints.append({"sentence": s["n"], "rule": "U3" if node["kind"] == "character" else "U6",
                                  "note": f"'{node.get('label')}' used before it is introduced"})
    return cand, hints, emo_count


def _prior_rank(s, prior) -> int:
    """Highest severity rank of an earlier over_explain flag on this sentence, -1 if none."""
    return max((SEVERITY_RANK.get(f.get("severity"), -1) for f in prior
                if isinstance(f, dict) and f.get("category") == "over_explain" and f.get("span")
                and f["span"]["start"] < s["end"] and s["start"] < f["span"]["end"]), default=-1)


def _select(cand, chunks, sents, prior):
    """D7 cap per chunk, highest score first. A span an earlier gate already flagged
    over_explain at major is not sent: G4 cannot outrank it."""
    chosen, skipped = {}, set()
    for ch in chunks:
        pool = []
        for i in ch:
            if i in cand:
                if _prior_rank(sents[i], prior) >= SEVERITY_RANK["major"]:
                    skipped.add(i)
                else:
                    pool.append(i)
        pool.sort(key=lambda i: -cand[i]["score"])
        for i in pool[:CFG["max_candidates_per_chunk"]]:
            chosen[i] = cand[i]
    return chosen, skipped


# ---------------------------------------------------------------- D8 flags

def _over_flag(text, s, rule, verdict, ctx, method, fix=None):
    sev = CFG["over_severity"][verdict][_band(ctx["levels"][CFG["rule_topic"][rule]])]
    if sev is None:
        return None
    if method == "D" and SEVERITY_RANK[sev] > SEVERITY_RANK[CFG["d_flag_max"]]:
        sev = CFG["d_flag_max"]  # code alone never says major; only an M2b verdict can
    action = (fix or {}).get("action", "cut")
    msg, sugg = MESSAGES[rule]
    sugg = (fix or {}).get("suggestion") or sugg
    if rule == "O1" and segment_kind_at(ctx["segments"], s["start"]) == "dialogue" \
            and SEVERITY_RANK[sev] > SEVERITY_RANK[CFG["dialogue_o1_max"]]:
        sev = CFG["dialogue_o1_max"]  # a character may name their own feeling
    if rule in ctx["capped"]:
        sev, action = "info", "keep"
    refs = [rule] + ([ctx["ref"]] if ctx["ref"] else [])
    return flag("G4", span_=span(text, s["start"], s["end"]), guidestone=CFG["rule_guidestone"][rule],
                category="over_explain", severity=sev, message=msg,
                action=action if action in ("cut", "rewrite", "keep", "ask_user") else "cut",
                evidence_kind="pattern" if method == "D" else "reading", refs=refs,
                method=method, suggestion=sugg, subtype=rule)


def _under_flag(s, rule, read, missing, ctx):
    sev = CFG["under_severity"][read][_band(ctx["levels"][CFG["rule_topic"][rule]])]
    if rule in ctx["capped"]:
        sev = "info"
    # zero-width span before the sentence that needs the bridge
    zero = {"start": s["start"], "end": s["start"], "quote": s["text"]}
    return flag("G4", span_=zero, guidestone=CFG["rule_guidestone"][rule], category="under_explain",
                severity=sev, message=f"A reader may stop here; missing: {missing or 'a link'}.",
                action="bridge", evidence_kind="reading", refs=[rule], method="M",
                suggestion=f"add {missing}" if missing else None, subtype=rule)


def _entries(readings: dict, key: str) -> list[dict]:
    v = readings.get(key) or []
    return [r for r in v if isinstance(r, dict)] if isinstance(v, list) else []


def _sent_idx(r: dict) -> int:
    try:
        return int(r.get("sentence") or 0) - 1
    except (TypeError, ValueError):
        return -1


def planned_gaps(angle: dict) -> list[dict]:
    out = [{"id": f"beat{b.get('n', i + 1)}", "text": b["withheld"]}
           for i, b in enumerate(angle.get("beats") or []) if b.get("withheld")]
    out += [{"id": f"oq{i + 1}", "text": q.get("question", "")}
            for i, q in enumerate(angle.get("open_questions") or [])]
    return out


def run(gi: dict, readings: dict | None = None, plan: bool = False, predictions=None) -> dict:
    text = gi["draft"]["text"]
    brief, angle = gi.get("brief") or {}, gi.get("angle") or {}
    prior = gi.get("prior_flags") or []
    lv = resolve_levels(brief)
    capped, unmatched = break_caps(brief)
    segs = gi.get("segments") or segments(text)
    ctx = {**lv, "capped": capped, "segments": segs}
    sents, chunks, breaks = split(text)
    cand, hints, emo = candidates(sents, breaks, gi)
    chosen, skipped = _select(cand, chunks, sents, prior)
    gaps = planned_gaps(angle)

    if plan:
        return reading_plan(gi, lv, sents, chunks, chosen, hints, gaps, predictions)

    over = {}  # sentence idx -> flag; M readings replace D flags on the same sentence
    for i, c in chosen.items():
        for rule in c["rules"]:
            if rule in CFG["d_flag_rules"] and rule in c["pattern"] and (rule != "O1" or c["near_shown"]):
                f = _over_flag(text, sents[i], rule, "same", ctx, "D")
                if f:
                    over[i] = f
                    break
    under, ignored, seen_gaps, not_visible = [], 0, 0, 0
    if readings is not None and not isinstance(readings, dict):
        readings, ignored = {}, 1
    if readings:
        gap_ids = {g["id"] for g in gaps}
        for r in _entries(readings, "over"):
            i = _sent_idx(r)
            rule = r.get("rule_id") or (cand.get(i, {}).get("rules") or [None])[0]
            if not (0 <= i < len(sents)) or rule not in MESSAGES or r.get("verdict") not in CFG["over_severity"]:
                ignored += 1
                continue
            fix = r.get("fix") if isinstance(r.get("fix"), dict) else None
            f = _over_flag(text, sents[i], rule, r["verdict"], ctx, "M", fix)
            over.pop(i, None)
            if f:
                over[i] = f
        for r in _entries(readings, "under"):
            i = _sent_idx(r)
            if r.get("planned_gap_id") in gap_ids:
                seen_gaps += 1
                continue
            rule = CFG["under_kind_rule"].get(r.get("kind"))
            if not (0 <= i < len(sents)) or not rule or r.get("severity_read") not in CFG["under_severity"]:
                ignored += 1
                continue
            under.append(_under_flag(sents[i], rule, r["severity_read"], r.get("missing"), ctx))
        for r in _entries(readings, "planned"):
            if r.get("planned_gap_id") in gap_ids and r.get("noticed") is False:
                not_visible += 1
                under.append(flag("G4", span_=None, guidestone=4, category="under_explain", severity="info",
                                  message=f"The reader did not notice that something is held back: "
                                          f"{next(g['text'] for g in gaps if g['id'] == r['planned_gap_id'])}.",
                                  action="bridge", evidence_kind="reading", refs=[r["planned_gap_id"]],
                                  method="M", suggestion="suggest the gap; keep the answer hidden",
                                  subtype="hidden_gap"))
    for i, f in list(over.items()):  # an earlier flag at equal or higher severity wins
        if _prior_rank(sents[i], prior) >= SEVERITY_RANK[f["severity"]]:
            del over[i]
            skipped.add(i)
    flags = list(over.values()) + under
    for e in unmatched:
        flags.append(flag("G4", span_=None, guidestone=4, category="over_explain", severity="info",
                          message=f"The brief says to break an explaining rule ('{e}'), and it is not clear which one.",
                          action="ask_user", evidence_kind="genre_rule", refs=["D1.7"],
                          suggestion="name the rule to break: feelings, moral, jokes, exposition, recaps, glosses or jumps"))
    flags.sort(key=lambda f: (-SEVERITY_RANK[f["severity"]], f["span"]["start"] if f["span"] else -1))
    words = max(1, len(_WORD.findall(text)))
    metrics = {
        "effective_levels": lv["levels"], "level_source": lv["source"], "genre_ref": lv["ref"],
        "norm_match": lv["norm"], "unmapped_aspects": lv["unmapped"], "awareness_driven": lv["awareness_driven"],
        "brief_vs_norm_gap": lv["gap"], "named_emotions": emo,
        "named_emotions_per_1000": round(emo * 1000 / words, 2),
        "restatement_candidates": sum("O6" in c["rules"] for c in cand.values()),
        "chunks": len(chunks), "candidates_sent_to_model": len(chosen), "under_hints": len(hints),
        "prior_over_explain_skipped": len(skipped),
        "over_flags": sum(f["category"] == "over_explain" for f in flags),
        "under_flags": sum(f["category"] == "under_explain" for f in flags),
        "planned_gaps_seen": seen_gaps, "gaps_not_visible": not_visible,
        "readings_used": readings is not None, "readings_ignored": ignored,
    }
    return gate_output(gi, "G4", VERSION, flags, metrics)


def reading_plan(gi, lv, sents, chunks, chosen, hints, gaps, predictions=None) -> dict:
    """Two stages, so M2a stays blind (prompts/g4-explanation.md).
    Stage "predict" (no predictions): only the gapped text; no removed sentence is shown.
    Stage "read" (every gap predicted): full sentences, removed sentences, hints, planned gaps."""
    text, aud = gi["draft"]["text"], (gi.get("brief") or {}).get("audience") or {}
    segs = gi.get("segments") or segments(text)
    profile = "; ".join(f"{k}: {aud[k]}" for k in ("age_band", "background", "region", "language", "formality")
                        if aud.get(k)) or "a general adult reader"
    head = {"gate": "G4", "gate_version": VERSION, "prompt": "prompts/g4-explanation.md",
            "reader_profile": profile,
            "levels": {t: CFG["level_words"][_band(e)] for t, e in lv["levels"].items()}}
    gap_ns = [sents[i]["n"] for i in sorted(chosen)]
    preds = {}
    if predictions is not None:
        for p in _entries(predictions if isinstance(predictions, dict) else {}, "predictions"):
            n = _sent_idx(p) + 1
            if n in gap_ns and str(p.get("prediction") or "").strip():
                preds[n] = p["prediction"]
        missing = [n for n in gap_ns if n not in preds]
        if missing:
            return {**head, "stage": "error", "error": "predict every gap before reading", "missing": missing}
    stage = "predict" if predictions is None else "read"
    out_chunks, tail, gtail = [], "", ""
    for ci, ch in enumerate(chunks):
        a, b = sents[ch[0]]["start"], sents[ch[-1]]["end"]
        gapped = text[a:b]
        for i in sorted((i for i in ch if i in chosen), reverse=True):
            s = sents[i]
            gapped = gapped[:s["start"] - a] + f"[GAP {s['n']}]" + gapped[s["end"] - a:]
        nums = {sents[i]["n"] for i in ch}
        if stage == "predict":
            out_chunks.append({"index": ci, "prev_tail": gtail, "text_with_gaps": gapped,
                               "gaps": [sents[i]["n"] for i in ch if i in chosen]})
        else:
            out_chunks.append({
                "index": ci, "prev_tail": tail,
                "sentences": [{"n": sents[i]["n"], "text": sents[i]["text"]} for i in ch],
                "gaps": [{"sentence": sents[i]["n"], "prediction": preds[sents[i]["n"]],
                          "removed": sents[i]["text"], "rule_candidates": chosen[i]["rules"],
                          "segment": segment_kind_at(segs, sents[i]["start"])} for i in ch if i in chosen],
                "hints": [h for h in hints if h["sentence"] in nums],
            })
        tail = " ".join(text[a:b].split()[-CFG["tail_words"]:])
        gtail = " ".join(gapped.split()[-CFG["tail_words"]:])
    if stage == "predict":
        return {**head, "stage": "predict", "chunks": out_chunks}
    return {**head, "stage": "read", "planned_gaps": gaps,
            "voice_samples": (gi.get("brief") or {}).get("voice_samples") or {},
            "user_boundaries": (gi.get("brief") or {}).get("user_boundaries") or [], "chunks": out_chunks}


def _load_json(path: str):
    return read_json(path)  # Windows tools write a BOM


def _take(args: list[str], opt: str):
    if opt not in args:
        return None
    k = args.index(opt)
    if k + 1 >= len(args):
        sys.exit("usage: g4_explanation.py <input.json | draft.md> "
                 "[--plan [--predictions p.json] | --readings readings.json]")
    val = _load_json(args[k + 1])
    del args[k:k + 2]
    return val


def main(argv: list[str]) -> None:
    args = [a for a in argv if a != "--plan"]
    readings, predictions = _take(args, "--readings"), _take(args, "--predictions")
    out = run(read_input(args), readings, plan="--plan" in argv, predictions=predictions)
    emit(out)
    if out.get("stage") == "error":
        sys.exit(2)


if __name__ == "__main__":
    main(sys.argv)
