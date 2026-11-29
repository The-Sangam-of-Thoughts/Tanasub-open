"""G2 symbolism gate, as two plain-code passes.

    python gates/g2_symbolism.py [spot] <input.json | draft.md>
        S1 (D): find candidate symbols, score them, pick Deep / Light / Listed tiers,
        and print a GateOutput whose `reader_pack` the host's blind readers read.
    python gates/g2_symbolism.py judge <input.json> --readings readings.json
        decision table, arc check, verdict and flags over the host's readings
        and groupings (prompts/g2-symbolism.md). Prints one GateOutput.

The M steps (blind readers, grouping, optional public-readings research) are done by
the host agent; this file makes no model or network calls. Not built here: the S1c
judgement signals, S3 research fetches, the S4 judge and removal test, the worn-pairing
table, graph_updates. Their `tests` fields say "unknown".
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from statistics import median

from common import read_json, emit, flag, gate_output, read_input, span

CFG = json.loads(Path(__file__).with_name("g2_config.json").read_text(encoding="utf-8"))
VERSION = "g2-0.1"
_WCH = r"\wऀ-ॿ"  # \w alone misses Devanagari vowel signs (Mn/Mc), so a word like maala would split
_WORD = re.compile(rf"[{_WCH}]+")
_SENT = re.compile(r"[^.!?\n]+[.!?]*[\"”’']?")
_DET = re.compile(r"\b(?:the|a|an|his|her|my|their|its|our|your|this|that)\s+([a-z]{4,})\b", re.I)
_GLOSS = re.compile(r"\b(?:" + "|".join(CFG["gloss_patterns"]) + r")\b", re.I)
VERDICT_RANK = ["cut", "fix", "ask_user", "sharpen", "keep"]  # most serious first (S5)
UNKNOWN = {"result": "unknown", "reason": "not checked in this build (S4 judge not built)"}


def _slug(s: str) -> str:
    return re.sub(rf"[^{_WCH}]+", "_", s.lower()).strip("_")


def _name(label: str) -> str:
    """Label for messages, without a leading article ("the the pot")."""
    return re.sub(r"^(?:the|a|an)\s+", "", label, flags=re.I)


def _sentences(text: str) -> list[tuple[int, int]]:
    out = []
    for m in _SENT.finditer(text):
        g = m.group()
        if g.strip():
            out.append((m.start() + len(g) - len(g.lstrip()), m.end() - len(g) + len(g.rstrip())))
    return out


def _mentions(text: str, terms) -> list[dict]:
    alts = "|".join(re.escape(t) for t in sorted({t for t in terms if t}, key=len, reverse=True))
    if not alts:
        return []
    return [span(text, m.start(), m.end())
            for m in re.finditer(rf"(?<![{_WCH}])(?:{alts})(?:e?s)?(?![{_WCH}])", text, re.I)]


def _resolve(label: str, text: str) -> str:
    """Term to match for a brief or record label. Quiz labels are phrases ("the lamp Urmila
    keeps lit"): if the whole label is not in the text, use its most-mentioned content word,
    trying lower-case words first so a character's name does not win over the object."""
    if not label or _mentions(text, [label]):
        return label
    words = [w for w in _WORD.findall(label) if len(w) > 2 and w.lower() not in CFG["label_stopwords"]]
    for group in ([w for w in words if not w[:1].isupper()], words):
        best = max(group, key=lambda w: len(_mentions(text, [w])), default=None)
        if best and _mentions(text, [best]):
            return best.lower()
    return label


def _pool(gi: dict) -> dict:
    """S1a candidate pool, keyed by slug."""
    pool: dict = {}

    text = gi["draft"]["text"]

    def add(label, source, aliases=(), node_id=None, intent=None):
        k = _slug(label or "")
        if k:
            c = pool.setdefault(k, {"key": k, "label": label, "aliases": set(),
                                    "sources": set(), "node_id": None})
            c["aliases"].update(aliases or [])
            c["sources"].add(source)
            c["node_id"] = c["node_id"] or node_id
            if intent and "intent" not in c:  # the user's brief is added before the angle, so it wins
                c["intent"] = intent

    brief, angle = gi.get("brief") or {}, gi.get("angle") or {}
    for e in gi.get("symbol_record") or []:
        add(_resolve(e.get("symbol"), text), "record", node_id=e.get("node_id"))
    for src, items in (("user", (brief.get("symbols") or {}).get("intended")),
                       ("angle", angle.get("intended_symbols"))):
        for it in items or []:
            add(_resolve(it.get("symbol"), text), src, intent=(src, it.get("meaning", "")))
    for label in gi.get("deepen") or []:
        add(label, "deepen")
    for n in (gi.get("graph") or {}).get("nodes") or []:
        if n.get("kind") in ("symbol", "object", "place", "theme") and n.get("status") != "retired":
            add(n.get("label"), n["kind"], (n.get("attrs") or {}).get("aliases"), n.get("id"))
    # shortcut: step 4 counts determiner + word in English only; upgrade when a lemma tool is chosen
    if (brief.get("audience") or {}).get("language", "en") in CFG["repeat_languages"]:
        counts = Counter(m.group(1).lower() for m in _DET.finditer(text))
        for w, n in counts.items():
            if n >= CFG["repeat_min"] and w not in CFG["repeat_skip"]:
                add(w, "repeat")
    return pool


def _spot(gi: dict) -> dict:
    text = gi["draft"]["text"]
    size = len(text) or 1
    words = len(_WORD.findall(text))
    sents = _sentences(text)
    win = CFG["windows"]
    angle = gi.get("angle") or {}
    title = gi["draft"].get("title") or (text.splitlines()[0].lstrip("# ") if text.startswith("#") else "")
    echo_text = " ".join(filter(None, [title, angle.get("angle"), angle.get("controlling_image")]))

    cands, missing = [], []
    for c in _pool(gi).values():
        terms = [c["label"], *c["aliases"]]
        ms = _mentions(text, terms)
        if not ms:
            if c["sources"] & {"user", "angle"}:
                missing.append(c["label"])
            continue
        pos = [m["start"] / size for m in ms]
        beat = sum(p < win["opening"] or p >= 1 - win["ending"] or win["turn"][0] <= p < win["turn"][1]
                   for p in pos) / len(ms)
        rec = min(1.0, (len(ms) - 1) / CFG["R_cap"])
        around = {s for s in sents for m in ms if s[0] <= m["start"] < s[1]}
        gloss = next((span(text, *s) for s in sorted(around) if _GLOSS.search(text[s[0]:s[1]])), None)
        c.update(mentions=ms, s_recur=0.5 * rec + 0.5 * beat, gloss=gloss,
                 s_echo=1.0 if _mentions(echo_text, terms) else 0.0,
                 att_words=sum(len(_WORD.findall(text[a:b])) for a, b in around))
        cands.append(c)

    w = CFG["weights"]
    for c in cands:
        others = [o["att_words"] for o in cands if o is not c]
        ratio = c["att_words"] / max(1, median(others)) if others else 1.0
        s_att = min(1.0, ratio / CFG["A_cap"])
        c["score"] = round((w["recur"] * c["s_recur"] + w["echo"] * c["s_echo"]
                            + w["attention"] * s_att) / sum(w.values()), 3)

    budget = gi.get("budget") or {}
    k_deep = min(max(math.ceil(words / CFG["k_deep_per_words"]), CFG["k_deep_min"]), CFG["k_deep_max"])
    if words < CFG["short_piece_words"]:  # cap Deep symbols on short pieces
        k_deep = min(k_deep, CFG["k_deep_short_cap"])
    k_deep = budget.get("k_deep", k_deep)
    k_light = budget.get("k_light", CFG["k_light_per_deep"] * k_deep)

    def rank(c):
        tier = 0 if c["sources"] & {"user", "angle"} else 1 if "deepen" in c["sources"] else 2
        return (tier, -c["score"], c["mentions"][0]["start"])

    cands.sort(key=rank)
    deep, light, listed = cands[:k_deep], cands[k_deep:k_deep + k_light], cands[k_deep + k_light:]
    return {"text": text, "words": words, "deep": deep, "light": light, "listed": listed,
            "missing": missing, "k_deep": k_deep, "k_light": k_light, "title": title}


def _reader_pack(gi: dict, sp: dict) -> dict:
    """What a blind reader may see: title, form, venue, text, neutral probes. No intent."""
    text, probes = sp["text"], [c for c in sp["deep"] if not c["gloss"]]
    if sp["words"] > CFG["whole_text_max_words"]:  # long draft: mention paragraphs + opening + ending
        paras = [m for m in re.finditer(r"[^\n]+(?:\n(?!\n)[^\n]*)*", text) if m.group().strip()]
        hits = {0, len(paras) - 1} | {i for i, p in enumerate(paras) for c in probes
                                      for m in c["mentions"] if p.start() <= m["start"] < p.end()}
        text = "\n\n[...]\n\n".join(paras[i].group() for i in sorted(hits))
    record = {_slug(_resolve(e.get("symbol", ""), text)): e for e in gi.get("symbol_record") or []}
    earlier = {}
    for c in probes:
        arc = record.get(c["key"], {}).get("arc") or {}
        quotes = [s["quote"] for s in [arc.get("planted"), *(arc.get("developed") or []),
                                       arc.get("paid_off")] if s]
        if quotes:
            earlier[c["label"]] = quotes
    brief = gi.get("brief") or {}
    return {"title": sp["title"], "form": brief.get("form"), "venue": brief.get("venue"),
            "text": text, "probes": sorted(c["label"] for c in probes), "earlier_lines": earlier}


def _metrics(sp: dict) -> dict:
    return {"symbols_spotted": len(sp["deep"]) + len(sp["light"]) + len(sp["listed"]),
            "symbols_deep": [c["label"] for c in sp["deep"]],
            "symbols_light": [c["label"] for c in sp["light"]],
            "symbols_listed": [{"symbol": c["label"], "score": c["score"]} for c in sp["listed"]],
            "scores": {c["label"]: c["score"] for c in sp["deep"] + sp["light"]},
            "intended_missing": sp["missing"], "handed_to_G3": [],
            "k_deep": sp["k_deep"], "k_light": sp["k_light"], "calibrate": "pending"}


def spot(gi: dict) -> dict:
    sp = _spot(gi)
    out = gate_output(gi, "G2", VERSION, [], _metrics(sp))
    out["reader_pack"] = _reader_pack(gi, sp)
    return out


# ---------------------------------------------------------------- judge

def _find(text: str, quote: str):
    i = text.find(quote.strip()) if quote and quote.strip() else -1
    return span(text, i, i + len(quote.strip())) if i >= 0 else None


def _anchor(text: str, sents: list, cl: dict, answers: list):
    """Sentence most quoted by the largest group that is not the intended reading, or None."""
    im = cl.get("intent_match") or {}
    skip = im.get("cluster_id") if im.get("relation") in ("same", "related") else None
    groups = [g for g in cl.get("clusters") or [] if g.get("id") is None or g.get("id") != skip]
    if not groups:
        return None
    ids = set(max(groups, key=lambda g: len(g.get("reader_ids") or [])).get("reader_ids") or [])
    hits = Counter()
    for rid, a in answers:
        for q in (a.get("quotes") or []) if rid in ids else []:
            if s := _find(text, q):
                hits[next(((x, y) for x, y in sents if x <= s["start"] < y), (s["start"], s["end"]))] += 1
    if not hits:
        return None
    (x, y), _ = max(hits.items(), key=lambda kv: (kv[1], -kv[0][0]))
    return span(text, x, y)


def _stats(answers: list, cl: dict, readers_model: str) -> dict:
    n = len(answers)
    none = set(cl.get("none_ids") or []) | {rid for rid, a in answers
                                            if str(a.get("meaning", "")).strip().lower() in ("", "nothing")
                                            or float(a.get("confidence") or 0) < CFG["confidence_floor"]}
    valid = {rid for rid, _ in answers} - none
    clusters = [set(c.get("reader_ids") or []) & valid for c in cl.get("clusters") or []]
    top = max((len(c) for c in clusters), default=0)
    fams = {(c.get("family") or "").strip().lower() for c in cl.get("clusters") or []}
    return {"n_readers": n, "n_valid": len(valid), "none_share": round(len(none) / n, 3) if n else 1.0,
            "top_share": round(top / len(valid), 3) if valid else 0.0,
            "n_clusters": sum(1 for c in clusters if c),
            "shared_family": len(fams) == 1 and "" not in fams,
            "reader_model": readers_model, "calibrate": "pending"}


def _result(stats: dict, cl: dict, intent_src, mode: str) -> str:
    """Decision table for symbol verdicts."""
    if stats["none_share"] >= CFG["T_none"]:
        return "too_vague"
    if stats["top_share"] >= CFG["T_agree"]:
        if not intent_src:
            return "clear"  # meaning_in_work is then marked inferred
        rel = (cl.get("intent_match") or {}).get("relation")
        ok = rel in (("same", "related") if mode == "layered" else ("same",))
        return "clear" if ok else "misfire"
    return "layered" if stats["shared_family"] else "too_vague"


def _arc(c: dict, prev: dict, text: str) -> dict:
    ms, end_from = c["mentions"], len(text) * (1 - CFG["windows"]["ending"])
    paid = ms[-1] if len(ms) > 1 and ms[-1]["start"] >= end_from else None
    arc = {"planted": (prev.get("arc") or {}).get("planted") or ms[0],
           "developed": [*((prev.get("arc") or {}).get("developed") or []),
                         *[m for m in ms[1:] if m is not paid]]}
    if paid:
        arc["paid_off"] = paid
    return arc


def judge(gi: dict, readings: dict) -> dict:
    sp = _spot(gi)
    text, brief = sp["text"], gi.get("brief") or {}
    mode = (brief.get("symbols") or {}).get("mode") or "clear"
    closed = brief.get("ending") == "closed" and not brief.get("continuation_of")
    key = lambda label: _slug(_resolve(label or "", text))  # noqa: E731
    sents = _sentences(text)
    record = {key(e.get("symbol")): e for e in gi.get("symbol_record") or []}
    readers = readings.get("readers") or []
    model = ",".join(sorted({r.get("model", "unknown") for r in readers})) or "none"
    clusters = {key(k): v for k, v in (readings.get("clusters") or {}).items()}
    research = {key(k): v for k, v in (readings.get("public_readings") or {}).items()}
    flags, updates, not_read, not_symbols, agreement = [], [], [], [], {}

    for c in sp["deep"] + sp["light"]:
        k, label, first = c["key"], c["label"], c["mentions"][0]
        prev = record.get(k, {})
        src, intent = c.get("intent") or (None, None)
        deep = c in sp["deep"]
        verdicts, entry = ["keep"], dict(prev)

        def add(verdict, **kw):
            verdicts.append(verdict)
            flags.append(flag("G2", **kw))

        arc = _arc(c, prev, text)
        consistency = {"result": "pass", "reason": "no dropped promise or drift found"}
        if c["sources"] & {"user", "angle", "record"} and not arc["developed"] and "paid_off" not in arc:
            consistency = {"result": "weak", "reason": "planted once, not developed or paid off"}
            add("ask_user", span_=first, guidestone=6, category="symbol",
                severity="minor" if closed else "info", action="ask_user",
                message=f"The {_name(label)} appears once and is not picked up again.",
                suggestion="Pay it off, or cut it.", evidence_kind="graph", refs=[first["quote"]])

        if deep:
            answers = [(r.get("id"), a) for r in readers for a in r.get("answers") or []
                       if key(a.get("item")) == k]
            gloss = c["gloss"] or next((s for _, a in answers for q in a.get("quotes") or []
                                        if _GLOSS.search(q) and (s := _find(text, q))), None)
            cl = clusters.get(k)
            if gloss:
                result = "over_signposted"
                entry["readings"] = []
                # handed to G4 as over_explain; the symbol itself is kept
                flags.append(flag("G2", span_=gloss, guidestone=1, category="over_explain",
                                  severity="minor", action="cut", subtype="over_signposted",
                                  message=f"This sentence states what the {_name(label)} means.",
                                  suggestion="Cut the explanation; let the image work.",
                                  evidence_kind="reading", method="M", refs=[gloss["quote"]]))
            elif not answers or cl is None:
                result = None
                not_read.append(label)
            else:
                stats = _stats(answers, cl, model)
                result = _result(stats, cl, src, mode)
                agreement[label] = stats["top_share"]
                if result == "too_vague" and stats["none_share"] >= CFG["T_none"] and not src \
                        and not c["sources"] & {"user", "angle", "record", "deepen"}:
                    result = None  # spotter-found plain noun the readers saw as "nothing": not a symbol
                    not_symbols.append(label)
                at = _anchor(text, sents, cl, answers) or first
                ids = {rid for c2 in cl.get("clusters") or [] for rid in c2.get("reader_ids") or []}
                cid = {rid: c2.get("id") for c2 in cl.get("clusters") or [] for rid in c2.get("reader_ids") or []}
                entry["readings"] = [{"meaning": a.get("meaning", ""), "confidence": a.get("confidence", 0),
                                      "quotes": [s for q in a.get("quotes") or [] if (s := _find(text, q))],
                                      **({"cluster": cid[rid]} if rid in ids else {})} for rid, a in answers]
                entry["reading_stats"] = stats
                biggest = max(cl.get("clusters") or [{}], key=lambda c2: len(c2.get("reader_ids") or []))
                read_as = biggest.get("summary", "")
                refs = [f"{','.join(c2.get('reader_ids') or [])}: {c2.get('summary', '')}"
                        for c2 in cl.get("clusters") or []]
                if not src and result == "clear":
                    entry["meaning_in_work"], entry["meaning_source"] = read_as, "inferred"
                if result == "misfire":
                    add("fix", span_=at, guidestone=7, category="symbol", action="rewrite",
                        severity="major" if src == "user" else "minor", subtype="misfire", related_span=first,
                        message=f"Readers took the {_name(label)} to mean \"{read_as}\"; the intended meaning is \"{intent}\".",
                        suggestion="Change its placement, a specific detail, or a character's contact with it; do not add an explanation.",
                        evidence_kind="reading", method="M", refs=refs)
                elif result == "too_vague":
                    add("ask_user" if mode == "open" else "sharpen", span_=at, guidestone=7,
                        category="symbol", severity="minor", subtype="too_vague",
                        action="ask_user" if mode == "open" else "sharpen",
                        message=f"Readers did not settle on a meaning for the {_name(label)}.",
                        evidence_kind="reading", method="M", refs=refs)
                elif result == "layered" and mode == "clear":
                    add("sharpen", span_=at, guidestone=7, category="symbol", severity="minor",
                        action="sharpen", subtype="layered",
                        message=f"Readers took more than one meaning from the {_name(label)}; the brief asks for one.",
                        evidence_kind="reading", method="M", refs=refs)
                rec_rel = (cl.get("record_match") or {}).get("relation")
                if rec_rel == "different" and prev.get("meaning_in_work"):
                    consistency = {"result": "fail", "reason": "meaning differs from the record"}
                    add("fix", span_=at, guidestone=7, category="symbol", severity="minor",
                        action="rewrite", subtype="drift",
                        message=f"Readers now take the {_name(label)} as \"{read_as}\"; earlier it meant \"{prev['meaning_in_work']}\".",
                        evidence_kind="reading", method="M", refs=refs)
            if result:
                entry["reading_result"] = result

            pubs = [p for p in research.get(k) or [] if (p.get("source") or {}).get("ref")]
            if k in research:  # research ran (S3 is optional and host-driven; accuracy only)
                entry["public_readings"] = pubs
                thin = len({p["source"]["ref"] for p in pubs}) < CFG["thin_min_sources"]
                entry["research_status"] = "thin_sources" if thin else "ok"
                if thin:
                    flags.append(flag("G2", span_=first, guidestone=7, category="symbol", severity="info",
                                      action="keep", subtype="thin_sources", evidence_kind="source",
                                      refs=[p["source"]["ref"] for p in pubs],
                                      message=f"Research on how this audience reads the {_name(label)} was thin (fewer than {CFG['thin_min_sources']} independent sources); this reading is not guessed."))
                for p in pubs:
                    if p.get("kind") == "legal_note":
                        flags.append(flag("G2", span_=first, guidestone=7, category="legal", severity="info",
                                          action="keep", evidence_kind="source", refs=[p["source"]["ref"]],
                                          message=f"The {_name(label)} may be tied to a national emblem, the flag, a party or a public body. ⚖️ Verify with CA/lawyer"))

        entry.update({
            "id": prev.get("id") or f"sym_{k}", "symbol": label,
            "node_id": prev.get("node_id") or c["node_id"] or f"nod_sym_{k}",
            "intended_by_user": src == "user", "arc": arc,
            "verdict": min(verdicts, key=VERDICT_RANK.index),
            "tests": {"accuracy": UNKNOWN, "relevance": UNKNOWN, "purpose": UNKNOWN,
                      "freshness": UNKNOWN, "consistency": consistency},
        })
        if src:
            entry["meaning_in_work"], entry["meaning_source"] = intent, src
        entry.setdefault("meaning_in_work", "")
        entry.setdefault("meaning_source", "inferred")
        if not deep:
            entry["note"] = "light check only; ask to look deeper"
        updates.append(entry)

    m = _metrics(sp)
    m.update(agreement=agreement, not_read=not_read, not_symbols=not_symbols, reader_model=model,
             n_readers=len(readers), research_calls=0)
    return gate_output(gi, "G2", VERSION, flags, m, {"symbol_updates": updates})


def main(argv: list[str]) -> None:
    args = argv[1:]
    cmd = args.pop(0) if args and args[0] in ("spot", "judge") else "spot"
    if cmd == "judge":
        if "--readings" not in args or args.index("--readings") + 1 >= len(args):
            sys.exit("usage: g2_symbolism.py judge <input.json> --readings readings.json")
        i = args.index("--readings")
        path = args.pop(i + 1)
        args.pop(i)
        gi = read_input([argv[0], *args])
        emit(judge(gi, read_json(path)))
    else:
        emit(spot(read_input([argv[0], *args])))


if __name__ == "__main__":
    main(sys.argv)
