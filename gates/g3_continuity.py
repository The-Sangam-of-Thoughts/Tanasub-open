"""G3 continuity: plain-code checks over the story graph.

The host agent first reads the draft by following prompts/g3-continuity.md and writes a
claims JSON. This script re-anchors every item by its quote, runs the D checks and prints
one GateOutput with flags and staged writes.graph_updates. Zero model calls.

    python gates/g3_continuity.py <input.json | draft.md> --claims claims.json

Checks built: C1 time-scoped attribute clash, C4 dead then active, C5 impossible
knowledge, C6 world-rule drift, C9a claim without proof, C10 dropped open question,
plus an ask_user flag for unresolved possible-same names (step 5).
"""

from __future__ import annotations

import argparse
import copy
import datetime
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import read_json, emit, flag, gate_output, read_input  # noqa: E402

VERSION = "g3-0.1"
CFG = json.loads(Path(__file__).with_name("g3_config.json").read_text(encoding="utf-8"))
SEV = CFG["severity"]
KINDS = ("entities", "events", "facts", "knowledge", "rules", "rule_uses",
         "questions_planted", "questions_paid", "claims")
LEGAL_TAIL = "⚖️ Verify with CA/lawyer"

# ---------------------------------------------------------------- quote anchoring (step 3)

_QMAP = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'"})


def _norm_index(text: str) -> tuple[str, list[int]]:
    """Text with curly quotes straightened and whitespace runs collapsed, plus a map
    from each kept character back to its offset in the original."""
    chars, idx, prev_space = [], [], False
    for i, c in enumerate(text.translate(_QMAP)):
        if c.isspace():
            if prev_space:
                continue
            c, prev_space = " ", True
        else:
            prev_space = False
        chars.append(c)
        idx.append(i)
    return "".join(chars), idx


def anchor(text: str, norm: str, idx: list[int], quote: str) -> dict | None:
    # shortcut: first occurrence wins when a quote repeats; upgrade if calibration shows mis-anchors.
    q = _norm_index(quote.strip())[0]
    i = norm.find(q) if q else -1
    if i < 0:
        return None
    s, e = idx[i], idx[i + len(q) - 1] + 1
    return {"start": s, "end": e, "quote": text[s:e]}


# ---------------------------------------------------------------- value normalising (C1)

_WORDNUM = {w: n for n, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen "
    "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_WORDNUM.update({w: 10 * n for n, w in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)})
_SCALE = {"hundred": 100, "thousand": 1_000, "lakh": 100_000, "lakhs": 100_000,
          "crore": 10_000_000, "crores": 10_000_000}


def as_number(value: str) -> float | None:
    """'28', '28 years', 'twenty-eight', '2.5 lakh', '1,20,000' -> number; else None."""
    toks = re.sub(r"[-,]", lambda m: " " if m.group() == "-" else "", value.lower()).split()
    toks = [t for t in toks if t not in {"years", "year", "old", "rs", "rs.", "₹", "and"}]
    if not toks:
        return None
    total, cur, seen = 0.0, 0.0, False
    for t in toks:
        if re.fullmatch(r"\d+(\.\d+)?", t):
            cur += float(t)
        elif t in _WORDNUM:
            cur += _WORDNUM[t]
        elif t in _SCALE and seen:
            if _SCALE[t] == 100:
                cur *= 100
            else:
                total, cur = total + cur * _SCALE[t], 0.0
        else:
            return None
        seen = True
    return total + cur


def norm_text(value: str) -> str:
    toks = re.sub(r"[^\w\s]", " ", str(value).lower()).split()
    return " ".join(t for t in toks if t not in CFG["honorifics"])


def clash(a: str, b: str) -> str | None:
    """'number' or 'text' if the two values disagree, else None. A value whose words
    are a subset of the other's ('brown' vs 'dark brown') is not a clash."""
    na, nb = as_number(str(a)), as_number(str(b))
    if na is not None and nb is not None:
        return "number" if na != nb else None
    ta, tb = set(norm_text(a).split()), set(norm_text(b).split())
    if not ta or not tb or ta <= tb or tb <= ta:
        return None
    # one word swapped with the rest shared ("left hand" vs "right hand") is a real clash;
    # anything else may be the same fact in other words, so it goes to the user, not the loop
    return "swap" if len(ta - tb) == 1 and len(tb - ta) == 1 and ta & tb else "text"


# ---------------------------------------------------------------- the gate

def run(gi: dict, ext: dict) -> dict:
    draft = gi["draft"]
    text, did, ver = draft["text"], draft["id"], draft.get("version", 1)
    brief = gi.get("brief") or {}
    graph = gi.get("graph") or {}
    gnodes, gedges = graph.get("nodes", []), graph.get("edges", [])
    nodes = {n["id"]: n for n in gnodes}
    today = datetime.date.today().isoformat()
    norm, idx = _norm_index(text)

    # step 3: keep only items whose quote is found in the draft
    failed, it = 0, {}
    for kind in KINDS:
        kept = []
        for item in ext.get(kind) or []:
            sp = anchor(text, norm, idx, str(item.get("quote") or ""))
            if sp is None:
                failed += 1
            else:
                kept.append({**item, "_span": sp})
        it[kind] = kept
    bfacts = []
    for item in ext.get("brief_facts") or []:
        q = _norm_index(str(item.get("quote") or "").strip())[0]
        for j, bf in enumerate((brief.get("context") or {}).get("facts") or []):
            bn, bi = _norm_index(bf)
            sp = anchor(bf, bn, bi, q) if q else None
            if sp:
                bfacts.append({**item, "_span": {**sp, "source": f"brief.context.facts[{j}]"}})
                break
        else:
            failed += 1
    brief_ids = {b.get("ref") or f"b{i}": f"nod_brief_{b.get('ref') or f'b{i}'}" for i, b in enumerate(bfacts)}

    ents = {e["ref"]: e for e in it["entities"] if e.get("ref")}

    def nid(ref):
        if not ref:
            return None
        if ref in nodes or str(ref).startswith("angle:"):
            return ref
        if ref in brief_ids:
            return brief_ids[ref]
        e = ents.get(ref)
        if e and e.get("resolves_to"):
            return e["resolves_to"]
        return f"nod_{did}_{ref}"

    def label(node_id):
        if node_id in nodes:
            return nodes[node_id].get("label", node_id)
        for e in ents.values():
            if nid(e["ref"]) == node_id:
                return e.get("name_as_written") or node_id
        return str(node_id)

    def here(sp):
        return {**sp, "draft_id": did, "draft_version": ver}

    def seen(node):
        fs = node.get("first_seen")
        return dict(fs) if fs else None

    flags, writes = [], []
    m = dict.fromkeys(("contradictions_d", "contradictions_m", "knowledge_gaps", "rule_breaks",
                       "open_questions_open", "open_questions_dropped", "claims_total",
                       "claims_without_proof", "merge_unsure"), 0)
    m.update(extraction_items=sum(len(v) for v in it.values()) + len(bfacts), quote_check_failed=failed)

    def node(nid_, kind, lbl, attrs, sp):
        writes.append({"id": nid_, "kind": kind, "label": lbl, "attrs": attrs,
                       "first_seen": here(sp), "sources": [{"kind": "draft", "ref": did, "date": today}],
                       "status": "active"})

    # ---- entities: new nodes; possible-same with no decision -> ask the user (step 5)
    for e in it["entities"]:
        if e.get("resolves_to"):
            continue
        node(nid(e["ref"]), e.get("kind", "character"), e.get("name_as_written", e["ref"]),
             {"aliases": []}, e["_span"])
        if e.get("possible_same_as"):
            m["merge_unsure"] += 1
            flags.append(flag("G3", span_=e["_span"], guidestone=6, category="continuity",
                              severity=SEV["merge_unsure"], action="ask_user", evidence_kind="graph",
                              refs=list(e["possible_same_as"]),
                              message=f"'{e.get('name_as_written', e['ref'])}' may be the same person as "
                                      f"{', '.join(label(x) for x in e['possible_same_as'])}."))

    # ---- one ordered record per fact; graph first (committed earlier), then the draft by offset
    events = {nid(v.get("ref") or f"v{i}"): v for i, v in enumerate(it["events"])}
    recs = []
    for i, n in enumerate(gnodes):
        if n.get("kind") == "fact" and n.get("status", "active") == "active":
            a = n.get("attrs", {})
            recs.append({"id": n["id"], "order": (0, i), "subject": a.get("subject"), "slot": a.get("slot"),
                         "value": a.get("value"), "stance": a.get("stance", "narrated"), "by": a.get("by"),
                         "frame": a.get("frame", "present"), "change": bool(a.get("change")),
                         "span": seen(n), "draft_side": False, "sv": a.get("single_valued")})
    for i, b in enumerate(bfacts):  # the user's declared facts come before everything
        bid = nid(b.get("ref") or f"b{i}")
        recs.append({"id": bid, "order": (0, -1), "subject": nid(b.get("subject")), "slot": b.get("slot"),
                     "value": b.get("value"), "stance": "narrated", "by": None, "frame": "present",
                     "change": False, "span": b["_span"], "draft_side": False, "sv": b.get("single_valued")})
        writes.append({"id": bid, "kind": "fact", "label": b["_span"]["quote"][:60],
                       "attrs": {"subject": nid(b.get("subject")), "slot": b.get("slot"), "value": b.get("value"),
                                 "stance": "narrated", "frame": "present", "change": False,
                                 "single_valued": _single(b.get("slot"), b.get("single_valued"))},
                       "first_seen": b["_span"],
                       "sources": [{"kind": "user", "ref": b["_span"]["source"], "date": today}],
                       "status": "active"})
    for i, f in enumerate(it["facts"]):
        fid = nid(f.get("ref") or f"f{i}")
        recs.append({"id": fid, "order": (1, f["_span"]["start"]), "subject": nid(f.get("subject")),
                     "slot": f.get("slot"), "value": f.get("value"), "stance": f.get("stance", "narrated"),
                     "by": nid(f.get("by")), "frame": f.get("frame", "present"), "change": False,
                     "span": here(f["_span"]), "draft_side": True, "holds_from": nid(f.get("holds_from")),
                     "sv": f.get("single_valued")})
    for vid, v in events.items():
        for j, ch in enumerate(v.get("changes") or []):
            recs.append({"id": f"{vid}_c{j}", "order": (1, v["_span"]["start"]), "subject": nid(ch.get("subject")),
                         "slot": ch.get("slot"), "value": ch.get("to"), "stance": "narrated", "by": None,
                         "frame": v.get("frame", "present"), "change": True, "span": here(v["_span"]),
                         "draft_side": True, "event": vid, "sv": ch.get("single_valued")})
    fact_by_id = {r["id"]: r for r in recs}
    for r in recs:
        if not r["draft_side"]:
            continue
        a = {k: r[k] for k in ("subject", "slot", "value", "stance", "by", "frame", "change")}
        a["single_valued"] = _single(r["slot"], r["sv"])
        if r.get("event"):
            a["event"] = r["event"]
        node(r["id"], "fact", f"{label(r['subject'])} {r['slot']}", a, r["span"])

    # ---- C1 attribute clash on single-valued slots; a change event closes the old value
    seqs = defaultdict(list)
    for r in recs:
        if _single(r["slot"], r["sv"]) and r["frame"] == "present":
            seqs[(r["subject"], r["slot"])].append(r)
    for (subj, slot), seq in seqs.items():
        seq.sort(key=lambda r: r["order"])
        cur = None
        for r in seq:
            if r["change"]:
                cur = r
                continue
            if r["stance"] != "narrated":
                continue  # a character may lie or be wrong
            kind = clash(cur["value"], r["value"]) if cur else None
            if kind and r["draft_side"]:
                same_draft = cur["draft_side"]
                m["contradictions_d"] += 1
                flags.append(flag(
                    "G3", span_=_plain(r["span"]), related_span=cur["span"], guidestone=6,
                    category="continuity", severity=SEV[f"c1_{kind}"],
                    action="ask_user" if same_draft or kind == "text" else "rewrite", evidence_kind="graph",
                    refs=[cur["id"], r["id"]], subtype="C1",
                    message=f"{label(subj)}'s {slot} is '{r['value']}' here but '{cur['value']}' earlier, "
                            f"with no change in between.",
                    suggestion=None if same_draft else
                    f"Earlier text is already committed; change this line to '{cur['value']}' or add the change."))
            if cur is None:
                cur = r

    # ---- C4 dead then active (flashback, dream, vision and told frames are exempt)
    alive_seq = defaultdict(list)
    for r in recs:
        if r["slot"] == "alive" and r["frame"] == "present" and r["stance"] == "narrated":
            alive_seq[r["subject"]].append(r)

    def dead_at(char, order):
        last = None
        for r in sorted(alive_seq.get(char, []), key=lambda r: r["order"]):
            if r["order"] < order:
                last = r
        return last if last and norm_text(last["value"]) in CFG["dead_values"] else None

    acts = []  # (character, span, what)
    for vid, v in events.items():
        if v.get("frame", "present") == "present":
            for p in v.get("participants") or []:
                acts.append((nid(p), v["_span"], "acts"))
    for f in it["facts"]:
        if f.get("stance") == "said_by" and f.get("by") and f.get("frame", "present") == "present":
            acts.append((nid(f["by"]), f["_span"], "speaks"))
    for k in it["knowledge"]:
        if k.get("kind") in ("uses", "states"):
            acts.append((nid(k.get("character")), k["_span"], "acts"))
    flagged = set()
    for char, sp, what in acts:
        death = dead_at(char, (1, sp["start"]))
        if death and (char, sp["start"]) not in flagged:
            flagged.add((char, sp["start"]))
            m["contradictions_d"] += 1
            flags.append(flag("G3", span_=sp, related_span=death["span"], guidestone=6, category="continuity",
                              severity=SEV["c4_dead_active"], action="rewrite", evidence_kind="graph",
                              refs=[death["id"], char], subtype="C4",
                              message=f"{label(char)} {what} here after the story says they died.",
                              suggestion="Mark this as a flashback, dream or memory, or move it before the death."))

    # ---- C5 impossible knowledge: walk the chain the extraction recorded
    knows = {(e["from"], e["to"]) for e in gedges
             if e.get("rel") == "knows" and (e.get("attrs") or {}).get("value", True) is not False}
    learned = defaultdict(list)
    for k in it["knowledge"]:
        if k.get("kind") == "learns":
            learned[(nid(k.get("character")), _fact_key(k.get("fact"), nid))].append(k["_span"]["start"])

    participants = defaultdict(set)
    for n in gnodes:
        if n.get("kind") == "event":
            participants[n["id"]] = set(n.get("attrs", {}).get("participants", []))
    for vid, v in events.items():
        participants[vid] = {nid(p) for p in v.get("participants") or []}

    def knew(char, fkey, before):
        f = fact_by_id.get(fkey)
        earlier = f is not None and f["order"] < (1, before)
        return ((char, fkey) in knows or any(o < before for o in learned.get((char, fkey), []))
                or (earlier and char in (f["subject"], f["by"])))

    for k in it["knowledge"]:
        if k.get("kind") not in ("uses", "states"):
            continue
        char, fkey, pos = nid(k.get("character")), _fact_key(k.get("fact"), nid), k["_span"]["start"]
        if knew(char, fkey, pos):
            continue
        how, f = k.get("how", "unknown"), fact_by_id.get(fkey)
        if how == "inferred":
            continue
        if how == "witnessed" and f and char in participants.get(f.get("holds_from") or f.get("event"), set()):
            continue
        if how == "told_by" and k.get("via") and knew(nid(k["via"]), fkey, pos):
            continue
        m["knowledge_gaps"] += 1
        flags.append(flag("G3", span_=k["_span"], related_span=f["span"] if f else None, guidestone=6,
                          category="continuity", severity=SEV["c5_knowledge"], action="bridge",
                          evidence_kind="graph", refs=[x for x in (char, fkey) if x], subtype="C5",
                          message=f"{label(char)} uses something the story has not shown them learning.",
                          suggestion="Add the scene or line where they learn it."))

    # ---- C6 world-rule drift
    rules = {}
    for n in gnodes:
        if n.get("kind") == "world_rule":
            a = n.get("attrs", {})
            rules[n["id"]] = {**a, "text": a.get("text") or n.get("label") or n["id"], "span": seen(n)}
    for i, r in enumerate(it["rules"]):
        rid = nid(r.get("ref") or f"r{i}")
        rules[rid] = {"text": r.get("text"), "forbids": r.get("forbids") or [], "budget": r.get("budget"),
                      "scope": r.get("scope"), "span": here(r["_span"])}
        node(rid, "world_rule", (r.get("text") or rid)[:60], {k: v for k, v in rules[rid].items() if k != "span"},
             r["_span"])
    used = defaultdict(float)
    for u in it["rule_uses"]:
        rid = nid(u.get("rule"))
        rule = rules.get(rid)
        if not rule:
            continue
        ev = events.get(nid(u.get("event")), {})
        tags = set(u.get("tags") or []) | set(ev.get("tags") or [])
        used[rid] += float(u.get("amount") or 1)
        b = rule.get("budget")
        budget = b.get("n") if isinstance(b, dict) else None
        why = None
        if tags & set(rule.get("forbids") or []):
            why, sev = "does something the rule forbids", SEV["c6_rule_forbidden"]
        elif budget is not None and used[rid] > float(budget):
            why, sev = f"uses the rule more than its limit of {budget}", SEV["c6_rule_budget"]
        elif u.get("direction") == "against":
            why, sev = "goes against the rule", SEV["c6_rule_against"]
        elif u.get("direction") == "unclear":
            why, sev = "may not fit the rule", SEV["c6_rule_unclear"]
        if why:
            m["rule_breaks"] += 1
            flags.append(flag("G3", span_=u["_span"], related_span=rule["span"], guidestone=6,
                              category="continuity", severity=sev, action="rewrite", evidence_kind="graph",
                              refs=[rid], subtype="C6",
                              message=f"This {why}: '{rule.get('text') or rid}'.",
                              suggestion="Keep the rule, or state the exception and its cost on the page."))

    # ---- C10 open questions: dropped only when this draft is the end of the work
    qs = {}
    for n in gnodes:
        if n.get("kind") == "open_question" and n.get("attrs", {}).get("state", "open") == "open":
            qs[n["id"]] = {"text": n["attrs"].get("text", n.get("label")), "span": None,
                           "related": seen(n), "node": n}
    for i, q in enumerate((gi.get("angle") or {}).get("open_questions") or [], start=1):
        qs[f"angle:{i}"] = {"text": q.get("question"), "span": None, "related": None, "node": None}
    for i, q in enumerate(it["questions_planted"]):
        qid = nid(q.get("ref") or f"q{i}")
        qs[qid] = {"text": q.get("text"), "span": q["_span"], "related": None, "node": None}
        node(qid, "open_question", (q.get("text") or qid)[:60],
             {"text": q.get("text"), "qkind": q.get("qkind", "setup"),
              "planted_at": {"quote": q["_span"]["quote"]}, "state": "open"}, q["_span"])
    paid = {nid(p.get("question")): p for p in it["questions_paid"]}
    for qid, p in paid.items():
        upd = next((w for w in writes if w["id"] == qid), None) or (
            copy.deepcopy(qs[qid]["node"]) if qid in qs and qs[qid]["node"] else None)
        if upd is not None:
            upd["attrs"].update(state="paid", paid_at={"quote": p["_span"]["quote"], "draft_id": did})
            if upd not in writes:
                writes.append(upd)
    pos = draft.get("position") or {}
    last = (pos.get("part_of_work") == "whole" and CFG["last_part_counts_whole"]) or (
        pos.get("part_of_work") == "part" and pos.get("index") is not None and pos.get("index") == pos.get("total"))
    open_ids = [q for q in qs if q not in paid]
    m["open_questions_open"] = len(open_ids)
    if last:
        on_purpose = brief.get("ending") == "open"
        for qid in open_ids:
            q = qs[qid]
            m["open_questions_dropped"] += 1
            flags.append(flag("G3", span_=q["span"], related_span=q["related"], guidestone=6,
                              category="continuity",
                              severity=SEV["c10_left_open" if on_purpose else "c10_dropped"],
                              action="ask_user" if on_purpose else "rewrite", evidence_kind="graph",
                              refs=[qid], subtype="C10",
                              message=(f"The question '{q['text']}' is still open at the end. Is that on purpose?"
                                       if on_purpose else
                                       f"The question '{q['text']}' is raised but never answered by the end."),
                              suggestion=None if on_purpose else "Pay it off, or cut the set-up."))

    # ---- C9a claims register: a claim needs proof on file (brief or graph)
    allowed = [(norm_text(c.get("claim", "")), c.get("proof")) for c in brief.get("claims_allowed") or []]
    proved_topics = {n.get("attrs", {}).get("topic_key") for n in gnodes
                     if n.get("kind") == "claim" and n.get("attrs", {}).get("proof")}
    proved_topics |= {nodes[e["from"]].get("attrs", {}).get("topic_key") for e in gedges
                      if e.get("rel") == "proved_by" and e.get("from") in nodes}
    for i, c in enumerate(it["claims"]):
        cid, ct = nid(c.get("ref") or f"c{i}"), norm_text(c.get("text", ""))
        proof = next((p for a, p in allowed if a and ct and (a in ct or ct in a)), None)
        if proof is None and c.get("topic_key") in proved_topics - {None}:
            proof = "on file in checkpoint"
        m["claims_total"] += 1
        attrs = {k: c.get(k) for k in ("text", "ctype", "value", "modality", "topic_key", "valid_until")}
        if proof:
            attrs["proof"] = proof
        node(cid, "claim", (c.get("text") or cid)[:60], attrs, c["_span"])
        if not proof:
            m["claims_without_proof"] += 1
            flags.append(flag("G3", span_=c["_span"], guidestone=6, category="legal",
                              severity=SEV["c9_no_proof"], action="ask_user", evidence_kind="graph",
                              refs=[cid], subtype="C9a",
                              message=f"This claim has no proof on file in the brief. {LEGAL_TAIL}"))

    # ---- staged writes for events and knows edges
    for vid, v in events.items():
        node(vid, "event", (v.get("summary") or vid)[:60],
             {"frame": v.get("frame", "present"), "participants": sorted(participants[vid] - {None}),
              "tags": v.get("tags") or [], "position": {"chunk": ext.get("chunk", 1),
                                                         "order": v["_span"]["start"]}}, v["_span"])
    for j, k in enumerate(it["knowledge"]):
        if k.get("kind") == "learns":
            writes.append({"id": f"edg_{did}_k{j}", "from": nid(k.get("character")),
                           "to": _fact_key(k.get("fact"), nid), "rel": "knows",
                           "attrs": {"how": k.get("how", "unknown"), "via": nid(k.get("via"))},
                           "evidence": here(k["_span"]),
                           "sources": [{"kind": "draft", "ref": did, "date": today}]})

    for f in flags:
        if f.get("related_span") is None:
            f.pop("related_span", None)
    out = gate_output(gi, "G3", VERSION, flags, m,
                      {"graph_updates": writes, "staged": True} if writes else None)
    return out


def _single(slot, declared) -> bool:
    """The host may mark any fact single-valued; else the config list decides."""
    return bool(declared) if declared is not None else slot in CFG["single_valued_slots"]


def _fact_key(fact, nid):
    """A knowledge item names a fact by ref/id, or by free text when there is no node."""
    if isinstance(fact, str) and re.fullmatch(r"[\w:.-]+", fact):
        return nid(fact)
    return fact


def _plain(sp: dict) -> dict:
    return {"start": sp["start"], "end": sp["end"], "quote": sp["quote"]}


def main(argv: list[str]) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="GateInput JSON, a .md/.txt draft, or - for stdin")
    ap.add_argument("--claims", required=True, help="claims JSON written by the host from prompts/g3-continuity.md")
    args = ap.parse_args(argv[1:])
    gi = read_input([argv[0], args.input])
    ext = read_json(args.claims)
    emit(run(gi, ext))


if __name__ == "__main__":
    main(sys.argv)
