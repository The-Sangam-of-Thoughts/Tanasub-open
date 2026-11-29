"""G6 genre fit, plain-code half.

Pass 1:  python gates/g6_genre_fit.py input.json
         Runs R1, R2, J1, J2 and the D parts of J4-J6. Checks that need
         judgement go to metrics.host_questions (metrics.stage = "questions").
Pass 2:  python gates/g6_genre_fit.py --answers answers.json input.json
         Re-runs pass 1 and merges the host's answers (prompts/g6-genre-fit.md)
         into the final GateOutput (metrics.stage = "final").
"""

from __future__ import annotations

import json
import operator
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import emit, flag, gate_output, load_data, read_input, span  # noqa: E402

CFG = json.loads(Path(__file__).with_name("g6_config.json").read_text(encoding="utf-8"))
SEV = ["info", "minor", "major"]
OPS = {">=": operator.ge, "<=": operator.le, "==": operator.eq, ">": operator.gt, "<": operator.lt}
LEGAL_TAIL = " ⚖️ Verify with CA/lawyer"
_PARA = re.compile(r"[^\n]*\S[^\n]*(?:\n[^\n]*\S[^\n]*)*")


def _norm(s: str) -> str:
    return re.sub(r"[^\w\s]", "", s.lower()).strip()


def _paragraphs(text: str) -> list[tuple[int, int]]:
    return [m.span() for m in _PARA.finditer(text)]


def _find(text: str, quote) -> tuple[int, int] | None:
    """J3 D check: a host quote counts only if it appears verbatim in the draft."""
    if not isinstance(quote, str) or not quote.strip():
        return None
    i = text.find(quote)
    return (i, i + len(quote)) if i >= 0 else None


# ---------------------------------------------------------------- R1 resolve + blend merge

def resolve(gi: dict, records: list[dict]):
    g = gi["brief"].get("genre") or {}
    refs = gi.get("genre_refs") or []
    primary = g.get("primary") or (refs[0] if refs else None)
    blends = [b for b in (g.get("blend") or refs[1:]) if b != primary]
    keep = set(g.get("keep") or [])

    wanted = [x for x in [primary, *blends] if x]
    pkgs = {x.split("/")[0] for x in wanted}
    skipped = {"other_subgenre": 0, "dropped": 0, "duplicate": 0}

    def applies(r, ref):  # this subgenre's own records, or package-wide ones ("Pxx" or "Pxx/*")
        at, pkg = r.get("applies_to") or [r["key"].split("#")[0]], ref.split("/")[0]
        return ref in at or pkg in at or f"{pkg}/*" in at

    def load(ref):
        return [r for r in records if applies(r, ref) and not r.get("dropped")]

    for r in records:
        if r["key"].split("/")[0] in pkgs:
            if r.get("dropped"):
                skipped["dropped"] += 1
            elif not any(applies(r, x) for x in wanted):
                skipped["other_subgenre"] += 1

    chosen, seen, concepts, axes, texts = [], set(), set(), {}, set()
    for ref in wanted:
        for r in load(ref):
            c, ax = r.get("concept"), r.get("axis")
            if r["key"] in seen or (c and (r["kind"], c) in concepts):
                continue  # rule 2: same concept twice, first (primary) wins
            if (r["kind"], _norm(r["text"])) in texts:
                skipped["duplicate"] += 1  # same line compiled twice (e.g. C1 and C11)
                continue
            texts.add((r["kind"], _norm(r["text"])))
            r = dict(r, _from=ref)
            if r["kind"] == "must" and ax:
                prev = axes.get(ax["name"])
                if prev and prev["axis"]["value"] != ax["value"]:  # rule 3: axis conflict
                    loser = prev if r["key"] in keep and prev["key"] not in keep else r
                    loser["_advisory"] = True
                else:
                    axes[ax["name"]] = r
            seen.add(r["key"])
            if c:
                concepts.add((r["kind"], c))
            chosen.append(r)
    must_c = {c for k, c in concepts if k == "must"}
    chosen = [r for r in chosen if not (r["kind"] == "cliche" and r.get("concept") in must_c)]  # rule 4
    return primary, blends, chosen, skipped


# ---------------------------------------------------------------- J2 D detectors

def _count(text: str, unit: str) -> int:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return {"word": len(text.split()), "line": len(lines), "paragraph": len(_paragraphs(text)),
            # shortcut: a couplet is two non-blank lines; upgrade if a form needs stanza parsing
            "couplet": len(lines) // 2}[unit]


def detect(r: dict, text: str, graph: dict):
    """Returns (result, hit spans) or None when the record needs the host."""
    t, s = r["detector"]["type"], r["detector"].get("spec") or {}
    if t == "regex":
        fl = (re.I if "i" in s.get("flags", "") else 0) | (re.M if s.get("multiline") else 0)
        hits = [m.span() for m in re.finditer(s["pattern"], text, fl) if m.end() > m.start()]
        return ("present" if len(hits) >= s.get("min_hits", 1) else "absent"), hits
    if t == "lexicon":
        terms = sorted(s.get("terms") or [], key=len, reverse=True)
        if not terms:  # Hindi/Hinglish lists are empty for now
            return None
        pat = "|".join(map(re.escape, terms))
        pat = rf"\b(?:{pat})\b" if s.get("match", "word") == "word" else pat
        hits = [m.span() for m in re.finditer(pat, text, re.I)]
        return ("present" if len(hits) >= s.get("min_hits", 1) else "absent"), hits
    if t == "count":
        return ("present" if OPS[s["op"]](_count(text, s["unit"]), s["n"]) else "absent"), []
    if t == "graph":
        nodes, edges = graph.get("nodes") or [], graph.get("edges") or []
        if not nodes:
            return None  # empty graph: fall back to the record's question
        if "node_kind" in s:
            n = sum(1 for x in nodes if x.get("kind") == s["node_kind"] and x.get("status", "active") == "active"
                    and all((x.get("attrs") or {}).get(k) == v for k, v in (s.get("attr_match") or {}).items()))
            return ("present" if n >= s.get("min_nodes", 1) else "absent"), []
        kind = {x["id"]: x.get("kind") for x in nodes}
        b = s.get("between")
        n = sum(1 for e in edges if e.get("rel") == s.get("edge_rel")
                and (not b or kind.get(e.get("from")) == b == kind.get(e.get("to"))))
        return ("present" if n >= s.get("min_edges", 1) else "absent"), []
    return None  # model_q, structure (needs a host quote)


def _position_ok(r: dict, text: str, start: int) -> bool:
    s = r["detector"].get("spec") or {}
    if s.get("position_unit") == "paragraph" and "max_index" in s:
        return sum(1 for a, _ in _paragraphs(text) if a <= start) <= s["max_index"]  # 1-based
    return start / max(len(text), 1) <= s.get("max_fraction", CFG["early_fraction"])


# ---------------------------------------------------------------- pass 1 state

def _position(gi: dict, words: int):
    """J1: (is_part, is_last, index) from draft.position, else guessed from length."""
    pos, brief = gi["draft"].get("position") or {}, gi["brief"]
    later = 2 if brief.get("continuation_of") else 1
    if pos.get("part_of_work") == "part":
        idx, total = pos.get("index") or later, pos.get("total")
        return True, total is not None and idx >= total, idx
    if pos.get("part_of_work") == "whole":
        return False, True, 1
    target = (brief.get("length") or {}).get("target_words")
    part = bool(target) and words < CFG["part_fraction"] * target
    return part, not part, later


def _question(r: dict) -> str:
    q = (r.get("question") or r["text"]).strip()
    if q.endswith("?"):
        return q
    return f"Does the draft use this move: {q}?" if r["kind"] == "cliche" else f"Does the draft have this: {q}?"


def build_state(gi: dict, records: list[dict]):
    text, brief = gi["draft"]["text"], gi["brief"]
    graph = gi.get("graph") or {}
    primary, blends, chosen, skipped = resolve(gi, records)
    g = brief.get("genre") or {}
    keep, brk = set(g.get("keep") or []), set(g.get("break_on_purpose") or [])
    invent = bool((brief.get("permissions") or {}).get("invent_personal_detail"))
    is_part, is_last, index = _position(gi, len(text.split()))
    form = (brief.get("form") or "").lower()
    user_form = _form_groups(" ".join([form, *keep, *((brief.get("context") or {}).get("facts") or []),
                                       *((brief.get("context") or {}).get("must_include") or [])]))
    memoir_loaded = any(ref and ref.startswith(m) for ref in [primary, *blends] for m in CFG["memoir_refs"])

    states, questions = [], []
    for r in chosen:
        st = {"rec": r, "in_keep": r["key"] in keep, "in_break": r["key"] in brk, "hits": [], "method": "D"}
        states.append(st)
        d = r["detector"]
        forms = (d.get("spec") or {}).get("form")
        forms = [forms] if isinstance(forms, str) else forms
        rec_form = _form_groups(r["text"])
        st["is_form"] = bool(rec_form or forms)
        st["user_form"] = bool(rec_form & user_form)  # touches a form choice the user stated
        xref = _XREF.search(r["text"])
        if r.get("owner_gate", "G6") != "G6" or d["type"] == "handoff" or xref:
            st["result"] = "handoff"
            st["covered_by"] = (f"G{xref.group(1)}" if xref and r.get("owner_gate", "G6") == "G6"
                                else r.get("owner_gate") if r.get("owner_gate", "G6") != "G6"
                                else (d.get("spec") or {}).get("gate"))
        elif d["type"] == "none":
            st["result"] = "not_checked"
        elif invent and r["key"].startswith("P14/") and re.search(r"\binvent", r["text"], re.I):
            st["result"] = "skipped_by_permission"
        elif forms and not any(f.lower() in form for f in forms):
            st["result"] = "not_applicable"
        elif r["when"] == "opening" and index > 1:
            st["result"] = "not_applicable"
        elif r["when"] in ("by_end", "ending") and is_part and not is_last:
            st["result"] = "not_yet"
        else:
            got = detect(r, text, graph)
            if got:
                st["result"], st["hits"] = got
                if r["kind"] == "cliche" and st["result"] == "present" and _cliche_needs_turn(st, gi):
                    st["result"], st["qtype"] = "pending", "turned"
                    questions.append(_turn_q(st, text))
                elif r["kind"] == "must" and st["result"] == "absent" and st["in_break"]:
                    st["result"], st["qtype"] = "pending", "break_intent"
                    questions.append({"key": r["key"], "type": "break_intent", "kind": "must",
                                      "question": f"The draft leaves this out: {r['text']}. "
                                                  "Does it use a clear alternative in its place?"})
            else:
                st["result"], st["method"], st["qtype"] = "pending", "M", "presence"
                q = {"key": r["key"], "type": "locate" if d["type"] == "structure" else "presence",
                     "kind": r["kind"], "family": (d.get("spec") or {}).get("family", "genre"),
                     "question": _question(r)}
                if r["kind"] == "must" and (r["tier"] == "core" or st["in_keep"]):
                    q["second_look"] = True
                if r["kind"] == "must" and st["in_break"]:
                    q["break_check"] = True
                rank = (0 if st["in_keep"] else 5 if r["kind"] == "cliche"
                        else {"core": 1, "mode": 3}.get(r["tier"], 3) + (r["_from"] != primary))
                questions.append(dict(q, _rank=rank))
    # R1 rule 6: truncate model questions to the budget, in priority order
    model_q = sorted([q for q in questions if "_rank" in q], key=lambda q: q["_rank"])
    over = {q["key"] for q in model_q[CFG["max_host_questions"]:]}
    for st in states:
        if st["rec"]["key"] in over:
            st["result"] = "not_run"
    questions = [{k: v for k, v in q.items() if k != "_rank"} for q in questions if q["key"] not in over]
    if memoir_loaded and not invent:
        questions.append({"key": "memoir", "type": "memoir", "kind": "must",
                          "question": "List each concrete personal detail in the draft (a named person, place, "
                                      "date, quoted line or event) that you cannot find in the user's material."})
    return primary, blends, states, questions, skipped


_XREF = re.compile(r"\bG([1-5])\b")  # a line that points at another gate's list ("G1(b)", "G2 above")


def _form_groups(s: str) -> set[str]:
    return {g for g, terms in CFG["form_terms"].items()
            if any(re.search(rf"\b{re.escape(t)}", s, re.I) for t in terms)}


def _cliche_needs_turn(st: dict, gi: dict) -> bool:
    """J4 rows 11-12 are D; only row 13 needs the host's 'turned?' answer."""
    return _cliche_class(st, gi) is None


def _cliche_class(st: dict, gi: dict) -> str | None:
    brief, text, r = gi["brief"], gi["draft"]["text"], st["rec"]
    quotes = [_norm(text[a:b]) for a, b in st["hits"]]
    loved = [_norm(x) for x in (brief.get("voice_samples") or {}).get("love") or []]
    bounds = [_norm(x) for x in brief.get("user_boundaries") or []]
    banned = {_norm(x) for x in (gi.get("angle") or {}).get("banned_moves") or []}
    if st["in_break"] or st.get("user_form") or any(q and q in lv for q in quotes for lv in loved):
        return "chosen"
    if (_norm(r["key"]) in banned or _norm(r["text"]) in banned
            or any(q and q in b for q in quotes for b in bounds)):
        return "used_banned"
    return None


def _turn_q(st: dict, text: str) -> dict:
    c = CFG["context_chars"] // 2
    return {"key": st["rec"]["key"], "type": "turned", "kind": "cliche", "question":
            f"The draft uses this stock move: {st['rec']['text']}. Does it knowingly turn, question, "
            "joke about or play with it?",
            "quotes": [text[a:b] for a, b in st["hits"]],
            "context": [text[max(0, a - c):b + c] for a, b in st["hits"][:3]]}


# ---------------------------------------------------------------- pass 2 merge

def apply_answers(states: list[dict], answers, text: str):
    items = answers.get("answers", []) if isinstance(answers, dict) else answers
    by_key = {a["key"]: a for a in items if isinstance(a, dict) and "key" in a}
    used = set()
    for st in states:
        if st["result"] != "pending":
            continue
        r, a = st["rec"], by_key.get(st["rec"]["key"], {})
        used.add(r["key"])
        st["method"] = "M"
        if a.get("answer") == "not_applicable":  # e.g. a conditional must whose condition does not hold
            st["result"] = "not_applicable"
            continue
        if st["qtype"] == "turned":  # D hit awaiting "turned?"
            st["result"] = "present"
            st["turned"] = a.get("turned") == "yes" and _find(text, a.get("turned_quote")) is not None
            continue
        if st["qtype"] == "break_intent":  # D found it absent; host checks for an alternative
            st["result"] = "absent"
        else:
            ans = a.get("answer", "cannot_tell")
            loc = _find(text, a.get("quote"))
            if ans in ("yes", "partly") and not loc:
                ans = "cannot_tell"
            if r["detector"]["type"] == "structure" and ans in ("yes", "partly"):
                ans = "yes" if ans == "yes" and _position_ok(r, text, loc[0]) else "partly"
            st["result"] = {"yes": "present", "partly": "partly", "no": "absent"}.get(ans, "cannot_tell")
            if loc:
                st["hits"] = [loc]
            if r["kind"] == "cliche" and st["result"] == "partly":
                st["result"] = "present"
            if r["kind"] == "cliche" and st["result"] == "present":
                st["turned"] = a.get("turned") == "yes" and _find(text, a.get("turned_quote")) is not None
        if r["kind"] == "must" and st["result"] == "absent" and st["in_break"]:
            st["alternative"] = a.get("alternative") == "yes" and _find(text, a.get("alternative_quote")) is not None
    memoir = []
    for d in (answers.get("memoir", []) if isinstance(answers, dict) else []):
        loc = _find(text, d.get("quote") if isinstance(d, dict) else None)
        if loc:
            memoir.append((loc, d.get("kind", "other")))
    ignored = sorted(set(by_key) - used)
    return memoir, ignored


# ---------------------------------------------------------------- J4-J6 verdicts and flags

def _sev_up(s: str) -> str:
    return SEV[min(SEV.index(s) + 1, 2)]


def judge(st: dict, gi: dict, prior: list[dict]):
    """Returns (verdict, flag or None). J4 table, top to bottom."""
    r, res, text = st["rec"], st["result"], gi["draft"]["text"]
    hyp = r["evidence"]["status"] == "hypothesis"
    note = ", a hypothesis" if hyp else ""
    user_comedy = (r["key"].startswith(CFG["comedy_package"] + "/")
                   and (gi["draft"].get("origin") or gi["draft"].get("authored_by")) == "user")
    if res == "pending":  # pass 1 only; apply_answers resolves every pending record
        return "pending", None
    if res in ("handoff", "not_checked", "not_yet", "not_applicable", "not_run",
               "skipped_by_permission", "cannot_tell"):
        return res, None
    if r["kind"] == "must":
        if res == "present":
            return "present", None
        if res == "absent" and st["in_break"]:
            if st.get("alternative"):
                return "deliberately_broken", None
            sev, action, verdict = "info", "ask_user", "absent_unexplained"
            msg = f"You chose to break this convention; the draft leaves it out without a clear replacement: {r['text']} ({r['key']})."
            sugg = "What takes its place?"
        elif res == "absent":
            sev = ("major" if st["in_keep"] or (r["tier"] == "core" and not hyp)
                   else "info" if hyp else "minor")
            action, verdict = ("ask_user" if user_comedy else "rewrite"), "absent"
            msg = f"The draft does not show this genre convention: {r['text']} (convention: {r['key']}{note})."
            sugg = f"Add: {r['text']}."
        else:  # partly
            sev, action, verdict = ("info" if hyp else "minor"), ("ask_user" if user_comedy else "sharpen"), "partly"
            msg = f"This genre convention is only faintly present: {r['text']} (convention: {r['key']}{note})."
            sugg = f"Make it clearer: {r['text']}."
        cat = "genre_missing"
    else:
        if res == "absent":
            return "clean", None
        cls = _cliche_class(st, gi) or ("chosen" if st.get("turned") else None)
        if cls == "chosen":
            return "chosen", None
        quote = text[st["hits"][0][0]:st["hits"][0][1]] if st["hits"] else r["text"]
        if cls == "used_banned":
            sev, action, verdict = "major", "cut", "used_banned"
            msg = f"'{quote}' is a move this piece set out to avoid ({r['key']})."
        else:
            sev = "info" if hyp else "minor"
            if len(st["hits"]) >= CFG["cliche_repeat_hits"]:
                sev = _sev_up(sev)
            action, verdict = ("sharpen" if user_comedy else "rewrite"), "cliche"
            msg = f"'{quote}' is a stock move readers of this genre may find stale: {r['text']} ({r['key']}{note})."
        sugg = None
        cat = "genre_cliche"
    if st.get("is_form") and action != "ask_user":
        # never cut or rewrite a form-defining element (matla, volta, refrain...); the writer decides
        action, sugg = "ask_user", f"Ask the writer how the form should handle this: {r['text']}."
    if r.get("_advisory"):
        sev, msg = "info", f"From your blend, {r['_from']}: {msg}"
    if r.get("legal"):
        cat, sev = "legal", "info"
        msg += "" if "Verify with CA/lawyer" in msg else LEGAL_TAIL
    sp = span(text, *st["hits"][0]) if st["hits"] and verdict != "absent" else None
    extra = {}
    if len(st["hits"]) > 1 and r["kind"] == "cliche":
        extra["spans"] = [span(text, a, b) for a, b in st["hits"]]
    f = flag("G6", span_=sp, guidestone=r.get("guidestone") or 2, category=cat, severity=sev,
             message=msg, action=action, evidence_kind="genre_rule", refs=[r["key"]],
             method=st["method"], suggestion=sugg, **extra)
    if sp is None and r["kind"] == "must":
        paras = _paragraphs(text)
        early = r["when"] == "opening" or r["detector"]["type"] == "structure"
        if paras and (early or r["when"] in ("ending", "by_end")):
            a, b = paras[0] if early else paras[-1]
            f["fix"]["anchor"] = span(text, a, b)
    if sp and cat == "genre_cliche" and _dup(sp, sev, prior):
        return "deduped", None
    return verdict, f


def _dup(sp: dict, sev: str, prior: list[dict]) -> bool:
    """J5: a G1/G5 flag on the same span with equal or higher severity already covers it."""
    return any(p.get("gate") in ("G1", "G5") and p.get("span")
               and p["span"]["start"] < sp["end"] and sp["start"] < p["span"]["end"]
               and SEV.index(p.get("severity", "info")) >= SEV.index(sev) for p in prior)


# ---------------------------------------------------------------- R2 notices

def notices(gi: dict, primary: str | None, blends: list[str], norms: list[dict]) -> tuple[list, list]:
    brief = gi["brief"]
    brk = set((brief.get("genre") or {}).get("break_on_purpose") or [])
    norm = next((n for n in norms if n["ref"] == primary), None)
    bvn, other = [], []
    if norm:
        levels = sorted({e["level"] for e in norm.get("explain") or []})
        el = brief.get("explain_level")
        if el and levels and el not in levels and "explain_level" not in brk:
            bvn.append(f"Your genre usually reads {' or '.join(levels)}; you chose {el}. G4 will follow your choice.")
        pace, bp = norm.get("pace"), brief.get("pace")
        if pace and bp and pace != "varied" and pace != bp and "pace" not in brk:
            bvn.append(f"Your genre usually moves at a {pace} pace; you chose {bp}. Your choice stands.")
    if 1 + len(blends) > CFG["max_genres_in_blend"]:
        other.append(f"A blend of {1 + len(blends)} genres gives a long checklist; some checks may not run.")
    lang = (brief.get("audience") or {}).get("language")
    if lang and lang != "en":
        other.append("Cliché list not available for this language; only the host's checks apply.")
    return bvn, other


# ---------------------------------------------------------------- run

def run(gi: dict, answers=None, records=None, norms=None) -> dict:
    data = load_data("g6_checklist.json") if records is None else {"records": records}
    norms = load_data("genre_norms.json")["norms"] if norms is None else norms
    text = gi["draft"]["text"]
    primary, blends, states, questions, skipped = build_state(gi, data["records"])
    final = answers is not None or not questions
    memoir, ignored = apply_answers(states, answers or {}, text) if final else ([], [])
    prior = gi.get("prior_flags") or []
    flags, counts = [], {}
    for st in states:
        verdict, f = judge(st, gi, prior)
        st["verdict"] = verdict
        counts[verdict] = counts.get(verdict, 0) + 1
        if f:
            flags.append(f)
    for (a, b), kind in memoir:
        flags.append(flag("G6", span_=span(text, a, b), guidestone=6, category="genre_missing",
                          severity="info", message=f"'{text[a:b]}' is a personal {kind} detail not found in your material.",
                          action="ask_user", evidence_kind="genre_rule", refs=["memoir"], method="M",
                          suggestion="Is this true?"))
    bvn, other = notices(gi, primary, blends, norms)
    g = gi["brief"].get("genre") or {}
    keys = {st["rec"]["key"] for st in states}
    by = lambda v, kind: sum(1 for st in states if st["verdict"] == v and st["rec"]["kind"] == kind)  # noqa: E731
    metrics = {
        "stage": "final" if final else "questions",
        "checklist_version": data.get("list_version"),
        "genre": {"primary": primary, "blend": blends},
        "must_present": by("present", "must"), "must_absent": by("absent", "must"),
        "must_partly": by("partly", "must"), "must_broken_on_purpose": by("deliberately_broken", "must"),
        "must_absent_unexplained": by("absent_unexplained", "must"),
        "must_not_yet": by("not_yet", "must"), "must_not_applicable": by("not_applicable", "must"),
        "must_cannot_tell": by("cannot_tell", "must"),
        "cliche_hits": sum(1 for st in states if st["verdict"] in ("cliche", "used_banned", "chosen", "deduped")),
        "cliche_chosen": by("chosen", "cliche"), "cliche_deduped": by("deduped", "cliche"),
        "handoff_to_other_gates": [{"key": st["rec"]["key"], "covered_by": st.get("covered_by")}
                                   for st in states if st["verdict"] == "handoff"],
        "records_skipped": skipped,
        "not_checked": [st["rec"]["key"] for st in states if st["verdict"] == "not_checked"],
        "not_run": [st["rec"]["key"] for st in states if st["verdict"] == "not_run"],
        "cannot_tell": [st["rec"]["key"] for st in states if st["verdict"] == "cannot_tell"],
        "keep_break_unmapped": [k for k in [*(g.get("keep") or []), *(g.get("break_on_purpose") or [])]
                                if k not in keys and k not in ("explain_level", "pace")],
        "brief_vs_norm": bvn, "notices": other,
        "host_questions": [] if final else questions,
    }
    if final:
        metrics["answers_ignored"] = ignored
    return gate_output(gi, "G6", CFG["gate_version"], flags, metrics)


def main(argv: list[str]) -> None:
    args, answers = argv[1:], None
    if "--answers" in args:
        i = args.index("--answers")
        if i + 1 >= len(args):
            sys.exit("usage: g6_genre_fit.py [--answers answers.json] <input.json | draft.md>")
        answers = json.loads(Path(args[i + 1]).read_text(encoding="utf-8-sig"))  # tolerate a Windows BOM
        del args[i:i + 2]
    emit(run(read_input([argv[0], *args]), answers))


if __name__ == "__main__":
    main(sys.argv)
