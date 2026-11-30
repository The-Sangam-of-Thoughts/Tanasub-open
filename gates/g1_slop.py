"""G1 AI-slop gate. Plain code, zero model calls.

    python gates/g1_slop.py <input.json | draft.md>          -> GateOutput JSON
    python gates/g1_slop.py --check-m1 <input.json> <m1.json> -> {kept, rejected}

Patterns come from data/g1_patterns.json plus the structural detectors and
numbers in gates/g1_config.json. The file's top-level "host_checks" list is not
matched here; in-scope records are returned in metrics.host_checks for the host to scan.
"""

from __future__ import annotations

import bisect
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (read_json, emit, flag, gate_output, is_indian_audience, load_data, read_input,  # noqa: E402
                    segment_kind_at, segments, span)

GATE = "G1"
CONFIG = json.loads(Path(__file__).with_name("g1_config.json").read_text(encoding="utf-8"))
SEV = ["info", "minor", "major"]
_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'})  # 1-to-1: offsets hold (S1)
_WORD = re.compile(r"\w+(?:'\w+)*")


# ---------------------------------------------------------------- text pieces

def paragraphs(text: str) -> list[tuple[int, int]]:
    # [ \t\r]: CRLF text keeps its paragraphs (offsets untouched, no normalising)
    return [(m.start(), m.end()) for m in re.finditer(r"\S(?:.*?\S)?(?=\s*\n[ \t\r]*\n|\s*\Z)", text, re.S)]


def sentences(text: str) -> list[tuple[int, int]]:
    out = []
    for m in re.finditer(r"[^.!?\n]+[.!?]*[\"')\]]*", text):
        s = m.start() + len(m.group()) - len(m.group().lstrip())
        if text[s:m.end()].strip():
            out.append((s, m.end()))
    return out


def expand(form: str) -> list[str]:
    """'the real [a / b] was' -> two forms; 'a / b / c' -> three forms."""
    m = re.search(r"\[([^\]]+)\]", form)
    if m:
        return [x for alt in m.group(1).split("/") for x in expand(form[:m.start()] + alt.strip() + form[m.end():])]
    if " / " in form:
        parts = [p.strip() for p in form.split(" / ") if p.strip()]
        # shortcut: 'the aroma of chai / jasmine' keeps only multi-word parts; fix in the compiler if calibration needs them
        return parts if len(parts[0].split()) == 1 else [p for p in parts if len(p.split()) > 1]
    return [form]


def phrase_rx(form: str) -> str:
    esc = re.escape(form.translate(_QUOTES).strip()).replace("\\ ", r"\s+")
    esc = re.sub(r"\w+(?:/\w+)+", lambda m: "(?:" + "|".join(m.group().split("/")) + ")", esc)
    return rf"(?<!\w){esc}(?!\w)"


def compile_matcher(p: dict):
    m = p.get("match") or {}
    if p["kind"] == "regex":
        return re.compile(m["pattern"], re.I)
    forms = m.get("forms") or m.get("members") or []
    if not isinstance(forms, list):
        return None  # a lexicon id: not built in v0
    alts = sorted({x for f in forms for x in expand(f) if x.strip()}, key=len, reverse=True)
    return re.compile("|".join(phrase_rx(a) for a in alts), re.I) if alts else None


# ---------------------------------------------------------------- detectors

def _alt(words) -> str:
    return "|".join(words)


def det_closer(norm: str, ctx: dict) -> list[tuple[int, int]]:
    if not ctx["paras"]:
        return []
    c = CONFIG["closer"]
    ps, pe = ctx["paras"][-1]
    sents = [x for x in ctx["sents"] if ps <= x[0] < pe]
    cue = re.compile(rf"(?<!\w)(?:{_alt(c['cues'])})(?!\w)", re.I)
    for s, e in sents:
        if cue.search(norm, s, e):
            return [(s, e)]
    if sents:
        s, e = sents[-1]
        if (re.compile(rf"\b(?:{_alt(c['generic_subjects'])})\b", re.I).search(norm, s, e)
                and re.compile(rf"\b(?:{_alt(c['teaching_verbs'])})\b", re.I).search(norm, s, e)):
            return [(s, e)]
    return []


def det_orientation(norm: str, ctx: dict) -> list[tuple[int, int]]:
    rx = re.compile(rf"(?:{_alt(CONFIG['orientation_openers'])})", re.I)
    out, want = [], True
    for s, e in ctx["sents"]:
        if segment_kind_at(ctx["segs"], s) == "heading":
            want = True
            continue
        if want and rx.match(norm, s, e):
            out.append((s, e))
        want = False
    return out


def det_neg_parallel(norm: str, ctx: dict) -> list[tuple[int, int]]:
    n = CONFIG["neg_parallel_window_words"]
    rx = re.compile(rf"\bnot\s+(?:just|only|merely)\b(?:[^\w\n]+\w+){{0,{n}}}?[^\w\n]+but\b"
                    rf"|\bnot\b(?:\s+[\w']+){{1,{n}}}?\s*[,;—–-]+\s*(?:but|it's|it is|also)\b", re.I)
    return [m.span() for m in rx.finditer(norm)]


def det_rule_of_three(norm: str, ctx: dict) -> list[tuple[int, int]]:
    k = CONFIG["rule_of_three_max_item_words"] - 1
    item = rf"\w+(?:[ \t]+\w+){{0,{k}}}"
    rx = re.compile(rf"\b(\w+),[ \t]+({item}),?[ \t]+and[ \t]+(\w+)\b", re.I)
    cfg = CONFIG.get("rule_of_three") or {}
    suffixes = tuple(cfg.get("abstract_suffixes") or ())
    slop_words = set(cfg.get("abstract_words") or ()) | set(cfg.get("promo_modifiers") or ())
    concrete_exempt = set(cfg.get("concrete_exempt_words") or ())
    brief_terms = ctx.get("brief_terms") or ()

    def _is_slop_word(w: str) -> bool:
        base = w[:-1] if w.endswith("s") and len(w) > 3 else w
        if w in concrete_exempt or base in concrete_exempt:
            return False
        if w in slop_words or base in slop_words:
            return True
        return (len(w) > 4 and w.endswith(suffixes)) or (len(base) > 4 and base.endswith(suffixes))

    out = []
    for m in rx.finditer(norm):
        x, y, z = m.group(1), m.group(2), m.group(3)
        if x[0].isupper() and y[0].isupper() and z[0].isupper():
            continue
        if brief_terms:
            parts_low = (m.group(0).lower(), x.lower(), y.lower(), z.lower())
            if any(re.search(rf"(?<!\w){re.escape(p)}(?!\w)", bt) for p in parts_low for bt in brief_terms):
                continue
        if any(_is_slop_word(w) for part in (x, y, z) for w in _WORD.findall(part.lower())):
            out.append(m.span())
    return out


DETECTORS = {"closer_last_paragraph": det_closer, "orientation_opener": det_orientation,
             "neg_parallel": det_neg_parallel, "rule_of_three": det_rule_of_three}


# ---------------------------------------------------------------- pattern set (S3)

def genre_pkgs(gi: dict) -> set[str]:
    g = gi["brief"].get("genre") or {}
    refs = list(gi.get("genre_refs") or []) + [g.get("primary")] + list(g.get("blend") or [])
    return {r.split("/")[0] for r in refs if r}


def in_scope(p: dict, pkgs: set[str]) -> bool:
    sc = p.get("scope", "all")
    return sc == "all" or any(r.startswith("craft") or r.split("/")[0] in pkgs for r in sc)


def _user_pat(pid, family, kind, body, severity, origin) -> dict:
    match = {"forms": [body]} if kind == "phrase" else {"pattern": body}
    return {"id": pid, "family": family, "kind": kind, "match": match, "scope": "all", "applies_in": "both",
            "mode": "sight", "severity": severity, "guidestone": 10, "fix": {"action": "cut"},
            "origin": origin, "user": True}


_QUOTED_TERM = re.compile(r"[\"“”]([^\"“”]+)[\"“”]|(?<!\w)['‘]([^'‘’]+)['’](?!\w)")
_BOUNDARY_VERB = re.compile(r"^(?:no|avoid|never|don't use|do not use|don't|do not|not)\s+", re.I)


def boundary_terms(s: str) -> list[str]:
    """Quiz boundaries are instructions: "no 'bhai' as filler" -> ["bhai"]; "avoid delve" -> ["delve"].
    An unquoted remainder of more than one word is a topic or trope (G6), so it returns []."""
    quoted = [a or b for a, b in _QUOTED_TERM.findall(s)]
    if quoted:
        return [q.strip() for q in quoted if q.strip()]
    rest = _BOUNDARY_VERB.sub("", s.strip(" .,!?;:")).strip()
    return [rest] if rest and len(rest.split()) == 1 else []


def user_patterns(gi: dict, metrics: dict) -> list[dict]:
    """Short hate samples and boundaries become phrases; long ones need M1."""
    b, maxw, out = gi["brief"], CONFIG["user_hate_phrase_max_words"], []
    for i, s in enumerate(b.get("user_boundaries") or []):
        terms = boundary_terms(s)
        for k, t in enumerate(terms):
            out.append(_user_pat(f"pat_user_boundary_{i:03d}_{k}", "user_boundary", "phrase", t,
                                 CONFIG["user_boundary_severity"], "user_boundary"))
        if not terms and s.strip():
            metrics["boundaries_not_matchable"].append(s)  # topics and tropes: G6, not G1
    for i, s in enumerate((b.get("voice_samples") or {}).get("hate") or []):
        s = s.strip(" .,!?;:\"'")
        if s and len(s.split()) <= maxw:
            out.append(_user_pat(f"pat_user_hate_{i:03d}", "user_hate", "phrase", s,
                                 CONFIG["user_hate_severity"], "user_hate"))
        elif s:
            metrics["hate_needs_m1"] += 1
    for i, c in enumerate(gi.get("g1_user_patterns") or []):  # user-confirmed M1 output
        if c.get("kind") in ("phrase", "regex") and c.get("level") != "topic":
            out.append(_user_pat(f"pat_user_m1_{i:03d}", "user_hate", c["kind"], c["literal_or_regex"],
                                 CONFIG["user_hate_severity"], "user_hate"))
    return out


# ---------------------------------------------------------------- scan (S4, S5)

def _opening_end(text: str, segs: list[dict], paras: list) -> int:
    """End of the opening: the first `opening_words` words of non-heading text, or the
    first non-heading paragraph if longer. Scripts start with titles and scene headings."""
    first = next((p for p in paras if segment_kind_at(segs, p[0]) != "heading"), paras[0])
    budget = CONFIG.get("opening_words", 80)
    for m in re.finditer(r"\S+", text):
        if segment_kind_at(segs, m.start()) == "heading":
            continue
        budget -= 1
        if budget == 0:
            return max(m.end(), first[1])
    return len(text)


def scan(text: str, segs: list[dict], pats: list[dict], protected=(), user_terms="", brief_terms=()) -> tuple[list, list]:
    """Returns (flag owners after the S5 merge, every hit). Rates count every hit, so a
    family that loses a span to a cousin still counts toward its rate."""
    norm = text.translate(_QUOTES)
    ctx = {"paras": paragraphs(text), "sents": sentences(text), "segs": segs, "brief_terms": brief_terms}
    paras = ctx["paras"] or [(0, len(text))]
    opening_end = _opening_end(text, segs, paras)
    hits = []
    for p in pats:
        if p["kind"] == "structural":
            found = DETECTORS[p["detector"]](norm, ctx)
        else:
            found = [m.span() for m in p["_rx"].finditer(norm)]
        for s, e in found:
            pos = p.get("position", "any")
            if (pos == "opening" and s >= opening_end) or (pos in ("closing", "chapter_end") and s < paras[-1][0]):
                continue
            kind = segment_kind_at(segs, s)
            if kind == "heading" and not p.get("user"):
                continue  # "SCENE 2." is layout, not prose
            where = "dialogue" if kind == "dialogue" else "narration"
            if p.get("applies_in", "both") not in ("both", where):
                continue
            if any(ps <= s and e <= pe for ps, pe in protected):
                continue
            if not p.get("user") and user_terms:
                term = text[s:e].lower()
                if term and re.search(rf"(?<!\w){re.escape(term)}(?!\w)", user_terms):
                    continue  # rule 5: a name or term the user supplied
            hits.append({"p": p, "family": p["family"], "start": s, "end": e, "where": where})
    # S5: overlapping matches -> user patterns first, then the longest span, then sight over rate
    kept = []
    for h in sorted(hits, key=lambda h: (not h["p"].get("user"), h["start"] - h["end"], h["p"]["mode"] != "sight")):
        if not any(h["start"] < k["end"] and k["start"] < h["end"] for k in kept):
            kept.append(h)
    return sorted(kept, key=lambda h: h["start"]), hits


# ---------------------------------------------------------------- run

def _cap(sev: str, top: str) -> str:
    return SEV[min(SEV.index(sev), SEV.index(top))]


def run(gi: dict, patterns: list[dict] | None = None, host_checks: list[dict] | None = None) -> dict:
    text, brief = gi["draft"]["text"], gi["brief"]
    segs = gi.get("segments") or segments(text)
    metrics = {"hate_needs_m1": 0, "boundaries_not_matchable": [], "exempted": [], "love_exempted": [],
               "host_checks": [], "unsupported_patterns": [], "unsupported_script": False}

    if patterns is None or host_checks is None:
        data = load_data("g1_patterns.json")
        patterns = data["patterns"] if patterns is None else patterns
        host_checks = data.get("host_checks", []) if host_checks is None else host_checks
    pkgs = genre_pkgs(gi)
    # host checks carry one genre_ref, not a scope list; code never matches them (the host scans)
    metrics["host_checks"] = [h for h in host_checks
                              if in_scope({"scope": [h["genre_ref"]] if h.get("genre_ref") else "all"}, pkgs)]
    letters = re.findall(r"[^\W\d_]", text)
    devanagari = bool(letters) and sum("ऀ" <= c <= "ॿ" for c in letters) / len(letters) > CONFIG["devanagari_share_unsupported"]
    metrics["unsupported_script"] = devanagari

    skill_pats = []
    for p in list(patterns) + CONFIG["detectors"]:
        if not in_scope(p, pkgs):
            continue
        p = dict(p)
        if p["kind"] == "structural":
            p["detector"] = p.get("detector") or (p.get("match") or {}).get("detector")
            if p["detector"] not in DETECTORS or devanagari:
                metrics["unsupported_patterns"].append(p["id"])
                continue
        else:
            p["_rx"] = compile_matcher(p) if p["kind"] in ("phrase", "regex", "rate") else None
            if p["_rx"] is None:
                metrics["unsupported_patterns"].append(p["id"])
                continue
        if p.get("evidence", {}).get("status") == "hypothesis" and p["severity"] == "major":
            p["severity"] = "minor"  # a hypothesis pattern is never major
        skill_pats.append(p)
    upats = user_patterns(gi, metrics)
    for p in upats:
        p["_rx"] = compile_matcher(p)

    ctx_b = brief.get("context") or {}
    must = [m for m in ctx_b.get("must_include") or [] if m]
    protected = [(m.start(), m.end()) for s in must for m in re.finditer(re.escape(s), text, re.I)]
    protected += [m.span() for m in re.finditer(r"^>.*$", text, re.M)]
    labels = [n.get("label", "") for n in (gi.get("graph") or {}).get("nodes", []) if n.get("kind") in ("character", "place")]
    user_terms = "\n".join(list(ctx_b.get("facts") or []) + must + labels).lower()
    claims = [c.get("claim", "") if isinstance(c, dict) else str(c) for c in (brief.get("claims_allowed") or []) if c]
    brief_terms = tuple(t.lower() for t in (must + [c for c in claims if c]))

    hits, all_hits = scan(text, segs, upats + skill_pats, protected, user_terms, brief_terms)
    words = _WORD.findall(text)
    word_starts = [m.start() for m in _WORD.finditer(text)]
    n_words = max(len(words), 1)

    def rate_of(hs, n):
        counts: dict = {}
        for h in hs:
            if not h["p"].get("user"):
                counts[h["family"]] = counts.get(h["family"], 0) + 1
        return {f: c * 1000 / n for f, c in counts.items()}

    # rule 3: a convention the user chose (genre.keep / break_on_purpose) is not flagged
    g = brief.get("genre") or {}
    keep = [str(k) for k in list(g.get("keep") or []) + list(g.get("break_on_purpose") or []) if k]
    keep_text = "\n".join(keep).lower()

    def kept_on_purpose(h):
        p = h["p"]
        ids = [p["id"], p["family"]] + (p["scope"] if isinstance(p.get("scope"), list) else [])
        return bool(keep) and (text[h["start"]:h["end"]].lower() in keep_text or any(x in keep for x in ids))

    # rule 4 (3.4 point 7): a family the love samples use at least as often as the draft is the
    # user's taste, not flagged (build decision 3); short love samples prove nothing
    love = "\n\n".join((brief.get("voice_samples") or {}).get("love") or [])
    love_words = len(_WORD.findall(love))
    love_rate = rate_of(scan(love, segments(love), skill_pats)[1], love_words) if love_words >= CONFIG["love_min_words"] else {}
    draft_rate = rate_of(all_hits, n_words)

    def exempt(h):
        if h["p"].get("user"):
            return None
        if kept_on_purpose(h):
            return "keep"
        if h["family"] in love_rate and love_rate[h["family"]] >= draft_rate.get(h["family"], 0):
            return "love_sample"
        return None

    for h in hits:
        if exempt(h):
            metrics["exempted"].append({"family": h["family"], "quote": text[h["start"]:h["end"]], "reason": exempt(h)})
    hits = [h for h in hits if not exempt(h)]
    all_hits = [h for h in all_hits if not exempt(h)]
    metrics["love_exempted"] = sorted({e["family"] for e in metrics["exempted"] if e["reason"] == "love_sample"})
    baseline = gi.get("baseline") or {}
    # the config's placeholder rates apply until calibration; GateInput.baseline overrides per family
    rates = {k: v for k, v in CONFIG["default_baseline"]["rates"].items()} | (baseline.get("rates") or {})
    india = is_indian_audience(brief)
    coach = gi["draft"].get("origin") == "user"
    prior_fams = {f.get("subtype") for f in gi.get("prior_flags") or [] if f.get("gate") == GATE}
    paras = paragraphs(text) or [(0, len(text))]
    para_of = lambda s: bisect.bisect_right([p[0] for p in paras], s) - 1  # noqa: E731

    def severity(h, rate=False):
        p, sev = h["p"], h["p"]["severity"]
        if p.get("user"):
            return sev
        if p["family"] in CONFIG["info_alone_families"] and not rate:
            sev = "info"  # rule 6: single AI-vocabulary words stay info alone
        if h["where"] == "dialogue":
            sev = _cap(sev, CONFIG["dialogue_max_severity"])
        if rate and india:
            sev = _cap(sev, CONFIG["india_rate_flag_max_severity"])  # 3.4 point 6: no Indian-English baseline yet
        return sev

    def action(p):
        a = p.get("fix", {}).get("action", "rewrite")
        return "sharpen" if coach and a == "rewrite" else a  # rule 8: coach mode never rewrites

    def refs(p):
        return [p["id"]] + (p["scope"] if isinstance(p.get("scope"), list) else [])

    def again(fam):
        return " This family was flagged before the last revision and is still here." if fam in prior_fams else ""

    flags = []
    # legal patterns (ad claims): one info note per claim, never slop, never a rewrite
    for h in [h for h in all_hits if h["p"].get("category") == "legal"]:
        p = h["p"]
        flags.append(flag(GATE, span_=span(text, h["start"], h["end"]), guidestone=p["guidestone"],
                          category="legal", severity="info", action="keep", evidence_kind="pattern",
                          refs=refs(p), subtype=h["family"],
                          message=p.get("message") or "This may be a claim that needs proof. ⚖️ Verify with CA/lawyer"))
    hits = [h for h in hits if h["p"].get("category") != "legal"]
    all_hits = [h for h in all_hits if h["p"].get("category") != "legal"]
    # sight: one flag per family per paragraph, with a count
    groups: dict = {}
    for h in hits:
        if h["p"]["mode"] == "sight":
            groups.setdefault((h["family"], para_of(h["start"])), []).append(h)
    for (fam, _), hs in groups.items():
        h, p = hs[0], hs[0]["p"]
        q = text[h["start"]:h["end"]]
        if fam == "user_boundary":
            msg = f"You asked to avoid this: \"{q}\"."
        elif fam == "user_hate":
            msg = f"This matches a shape you said you dislike: \"{q}\"."
        elif p.get("label"):
            msg = f"This sentence reads as a {p['label']}."
        else:
            msg = f"\"{q}\" is a stock pattern ({fam})" + (f"; {len(hs)} times in this paragraph" if len(hs) > 1 else "") + "."
        flags.append(flag(GATE, span_=span(text, h["start"], h["end"]), guidestone=p["guidestone"], category="slop",
                          severity=max((severity(x) for x in hs), key=SEV.index), message=msg + again(fam),
                          action=action(p), evidence_kind="pattern", refs=refs(p),
                          suggestion=p.get("fix", {}).get("hint"), subtype=fam))

    # rates per 1,000 words (S6, 3.4)
    by_family, without = {}, []
    for h in all_hits:
        if not h["p"].get("user"):
            by_family.setdefault(h["family"], []).append(h)
    metrics["by_family"] = {}
    short = len(words) < CONFIG["rates"]["min_words"]
    flagged = [(f["span"]["start"], f["span"]["end"]) for f in flags]
    for fam, hs in by_family.items():
        per = round(len(hs) * 1000 / n_words, 2)
        row = {"count": len(hs), "per_1000": per}
        rate_hs = [x for x in hs if x["p"]["mode"] == "rate"]
        if rate_hs:
            if rates.get(fam, rates.get("*")) is not None:
                b = float(rates.get(fam, rates.get("*")))
                row["baseline_per_1000"] = b
                row["exceeded"] = (per > b and len(hs) >= CONFIG["rates"]["min_count"]
                                   and len(words) >= CONFIG["rates"]["min_words"])
                if row["exceeded"]:
                    h, p = rate_hs[0], rate_hs[0]["p"]
                    flags.append(flag(GATE, span_=span(text, h["start"], h["end"]), guidestone=p["guidestone"],
                                      category="slop", severity=severity(h, rate=True),
                                      message=f"{fam}: {len(hs)} matches, {per} per 1,000 words; the human baseline is {b}." + again(fam),
                                      action=action(p), evidence_kind="rate", refs=refs(p),
                                      suggestion=p.get("fix", {}).get("hint"), subtype=fam))
            else:
                without.append(fam)
            # below the word floor a rate means nothing, but a word family should not go silent:
            # one info flag per family. List and "not X but Y" detectors stay silent (normal in poems, ads).
            words_only = [x for x in rate_hs if x["p"]["kind"] != "structural"
                          and not any(x["start"] < e and s < x["end"] for s, e in flagged)]
            if short and words_only:
                h, p = words_only[0], words_only[0]["p"]
                q = text[h["start"]:h["end"]]
                flags.append(flag(GATE, span_=span(text, h["start"], h["end"]), guidestone=p["guidestone"],
                                  category="slop", severity=CONFIG["short_draft_word_rate_severity"],
                                  message=f"\"{q}\" is a stock pattern ({fam}); {len(hs)} in this short piece." + again(fam),
                                  action=action(p), evidence_kind="pattern", refs=refs(p),
                                  suggestion=p.get("fix", {}).get("hint"), subtype=fam))
        metrics["by_family"][fam] = row

    # S7 clusters: several families close together raise one step
    win, minf = CONFIG["cluster"]["window_words"], CONFIG["cluster"]["min_families"]
    sk = [h for h in hits if not h["p"].get("user")]
    widx = [bisect.bisect_right(word_starts, h["start"]) for h in sk]
    i = 0
    while i < len(sk):
        j = i
        while j < len(sk) and widx[j] - widx[i] <= win:
            j += 1
        fams = sorted({h["family"] for h in sk[i:j]})
        if len(fams) >= minf:
            top = max((severity(h) for h in sk[i:j]), key=SEV.index)
            sev = SEV[min(SEV.index(top) + 1, 2)]
            flags.append(flag(GATE, span_=span(text, sk[i]["start"], sk[j - 1]["end"]), guidestone=12, category="slop",
                              severity=sev, message=f"{j - i} stock patterns from {len(fams)} families sit within {win} words ({', '.join(fams)}).",
                              action="sharpen" if coach else "rewrite", evidence_kind="pattern",
                              refs=["pat_cluster_s7"] + [h["p"]["id"] for h in sk[i:j]], subtype="cluster"))
            i = j
        else:
            i += 1

    # S8 cap: highest severity first
    flags.sort(key=lambda f: (-SEV.index(f["severity"]), f["span"]["start"]))
    metrics["flags_dropped_by_cap"] = max(0, len(flags) - CONFIG["max_flags"])
    flags = sorted(flags[:CONFIG["max_flags"]], key=lambda f: f["span"]["start"])

    sents = sentences(text)
    metrics.update({
        "words": len(words),
        "slop_per_1000": round(len(sk) * 1000 / n_words, 2),
        "patterns_without_baseline": sorted(set(without)),
        "baseline_name": baseline.get("name") or CONFIG["default_baseline"]["name"],
        "hate_hits": sum(1 for h in hits if h["p"].get("user")),
        "ledger_entry": {  # the host stores this in checkpoint.g1_ledger
            "draft_id": gi["draft"].get("id"), "words": len(words),
            "first_sentence": text[sents[0][0]:sents[0][1]] if sents else "",
            "last_sentence": text[sents[-1][0]:sents[-1][1]] if sents else "",
            "family_counts": {f: r["count"] for f, r in metrics["by_family"].items()},
        },
    })
    return gate_output(gi, GATE, CONFIG["gate_version"], flags, metrics)


# ---------------------------------------------------------------- M1 check

def check_m1(gi: dict, candidates: list[dict]) -> dict:
    vs = gi["brief"].get("voice_samples") or {}
    hate = "\n\n".join(vs.get("hate") or []).translate(_QUOTES)
    love = "\n\n".join(vs.get("love") or []).translate(_QUOTES)
    kept, rejected = [], []
    for c in candidates:
        body, reason = c.get("literal_or_regex", ""), None
        if c.get("level") == "topic":
            reason = "topic: G1 cannot test topics; send to G6"
        elif c.get("kind") not in ("phrase", "regex") or not body:
            reason = "G1 v0 runs phrase and regex candidates only"
        else:
            try:
                rx = re.compile(phrase_rx(body) if c["kind"] == "phrase" else body, re.I)
            except re.error as e:
                rx, reason = None, f"regex does not compile: {e}"
            if rx and not rx.search(hate):
                reason = "does not match the hate sample"
            elif rx and love and rx.search(love):
                reason = "also matches a love sample: ask the user"
        (rejected.append({"candidate": c, "reason": reason}) if reason else kept.append(c))
    return {"kept": kept, "rejected": rejected}


def main(argv: list[str]) -> int:
    if len(argv) > 3 and argv[1] == "--check-m1":
        gi = read_input([argv[0], argv[2]])
        raw = read_json(argv[3])
        emit(check_m1(gi, raw["candidates"] if isinstance(raw, dict) else raw))
    else:
        emit(run(read_input(argv)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
