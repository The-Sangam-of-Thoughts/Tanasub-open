"""G5 word fit: the plain-code steps of the register and fit judgement.

CLI:
    python gates/g5_word_fit.py <input.json | draft.md>                  D candidates
    python gates/g5_word_fit.py <input.json | draft.md> --m1 verdicts.json  D + host verdicts

Without --m1 it prints the D candidates; metrics.m1 says whether the host should
follow prompts/g5-word-fit.md (M1 with M2 folded in). With --m1 it re-runs the D
steps (flag ids are deterministic) and applies the host's verdicts: each candidate
is confirmed, re-graded or dropped, and up to 3 new spans per chunk are added.

shortcut: no word-frequency list (no downloads); hand-built lists in data/g5_*.json
stand in for wordfreq Zipf values. Upgrade when a frequency list is allowed (D2).
"""

from __future__ import annotations

import json
import math
import re
import sys
from bisect import bisect_right
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import read_json, emit, flag, gate_output, is_indian_audience, load_data, read_input, segments, span  # noqa: E402

GATE = "G5"
CFG = json.loads(Path(__file__).with_name("g5_config.json").read_text(encoding="utf-8"))
REG = load_data("g5_register_en.json")
HI = load_data("g5_hindi.json")
STALE = load_data("g5_stale.json")
SPELL = load_data("g5_spelling.json")

_L = r"(?:[^\W\d_]|[ऀ-ॣ०-ॿ])"  # letters incl. Devanagari matras, not dandas
TOKEN = re.compile(rf"{_L}+(?:['’\-]{_L}+)*")
SENT = re.compile(r"[^.!?।\n]+[.!?।]*[\"”’]?")
DEVA = re.compile(r"[ऀ-ॿ]")
STOP = set(REG["stopwords"]["words"])
FORMALITY = ["low", "mid", "high"]
SEV = {"info": 0, "minor": 1, "major": 2}
HI_WORDS = {v: e["word"] for e in HI["lists"]["romanised"]["entries"] for v in [e["word"], *e["variants"]]}
TAGS = [t.split() for t in HI["lists"]["tag_words"]["entries"]]
ENGLISH_LIST_WORDS = {e["text"] for lst in REG["lists"].values() for e in lst["entries"]}


def stem(w: str) -> str:
    """Cheap stemmer (D3 step 1): a missed stem only misses a repeat, never adds a flag."""
    w = w.lower().replace("’", "'")
    for suf in ("ingly", "ings", "ing", "edly", "ed", "es", "ly", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3 and not (suf == "s" and w.endswith("ss")):
            w = w[: -len(suf)]
            break
    return w[:-1] if w.endswith("e") and len(w) > 3 else w


def lev(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def words_of(texts) -> set[str]:
    return {m.group().lower().replace("’", "'") for t in texts for m in TOKEN.finditer(str(t or ""))}


def form_in(form: str, names: list[str]) -> bool:
    toks = words_of([form])
    return any((" " in n and n in form) or n in toks for n in names)


# ---------------------------------------------------------------- D1 prepare

class Doc:
    """Sentences, tokens, segments, script, exempt set and language mode (D1)."""

    def __init__(self, gi: dict):
        self.gi, self.text = gi, gi["draft"]["text"]
        b = gi.setdefault("brief", {})
        gi.setdefault("segments", segments(self.text))
        aud = b.get("audience") or {}
        self.aud, self.genre = aud, b.get("genre") or {}
        lang = str(aud.get("language") or "").lower()
        self.mode = {"en": "en", "english": "en", "hi": "hi", "hindi": "hi", "hinglish": "hinglish"}.get(lang, lang or "unset")
        self.indian = is_indian_audience(b)
        f = aud.get("formality")
        self.formality = f if f in FORMALITY else CFG["default_formality"]
        step = int((CFG["fast_pace_lowers_formality"] and b.get("pace") == "fast")
                   or str(aud.get("age_band") or "").lower() in CFG["young_age_bands"])
        self.eff = FORMALITY[max(0, FORMALITY.index(self.formality) - step)]
        self.form = str(b.get("form") or "").lower()
        self.refrain = form_in(self.form, CFG["refrain_forms"]) or any(
            str(g or "").startswith(tuple(CFG["refrain_genres"]))
            for g in [self.genre.get("primary"), *(self.genre.get("blend") or [])])
        keep = [*(self.genre.get("keep") or []), *(self.genre.get("break_on_purpose") or [])]
        self.keep_texts = [str(k).lower() for k in keep]
        self.period = form_in(" ".join([self.form, *self.keep_texts]), CFG["period_markers"])
        self.chars = {}
        names = []
        for n in (gi.get("graph") or {}).get("nodes") or []:
            attrs = n.get("attrs") or {}
            forms = [n.get("label") or ""] + [a.get("form", "") if isinstance(a, dict) else str(a)
                                               for a in attrs.get("aliases") or []]
            names += forms
            if n.get("kind") == "character":
                role = attrs.get("role") or (attrs.get("other") or {}).get("role") or ""
                for f in forms:
                    self.chars[f.lower()] = str(role).lower()
        self.exempt = words_of([*keep, *((b.get("context") or {}).get("must_include") or []), *names])

        self.segs = gi["segments"]
        self.seg_starts = [s["span"]["start"] for s in self.segs]
        t = self.text
        self.sents, self.toks = [], []
        line_pos: dict[int, int] = {}
        para = -1
        for m in SENT.finditer(t):
            a, e = m.start(), m.end()
            while a < e and t[a].isspace():
                a += 1
            if a == e or not TOKEN.search(t, a, e):
                continue
            before = t[:a]
            seg = self.seg_at(a)
            s = {"start": a, "end": e, "toks": [], "seg": seg,
                 "line_start": not before.strip() or before.rstrip(" \t").endswith("\n"),
                 "para": not before.strip() or bool(re.search(r"\n[ \t]*\n[ \t]*$", before))
                 or bool(self.sents and self.sents[-1]["seg"] and self.sents[-1]["seg"]["kind"] == "heading")}
            para += s["para"]
            line = t.count("\n", 0, a)
            for tm in TOKEN.finditer(t, a, e):
                w = tm.group()
                tok = {"start": tm.start(), "end": tm.end(), "w": w, "low": w.lower().replace("’", "'"),
                       "stem": stem(w), "sent": len(self.sents), "seg": self.seg_at(tm.start()),
                       "deva": bool(DEVA.search(w)), "line_pos": line_pos.get(line, 0), "line": line,
                       "para": para}
                line_pos[line] = tok["line_pos"] + 1
                s["toks"].append(len(self.toks))
                self.toks.append(tok)
            self.sents.append(s)
        self.sent_starts = [s["start"] for s in self.sents]

        homographs = set() if self.mode in ("hi", "hinglish") else set(HI["lists"]["english_homographs"]["entries"])
        for tok in self.toks:  # an all-caps Latin token (VO, OK) is a marker, not Hindi
            tok["hi"] = tok["deva"] or (tok["low"] in HI_WORDS and tok["low"] not in STOP and tok["low"] not in homographs
                                        and not (len(tok["w"]) > 1 and tok["w"].isupper()))
        # names: capitalised mid-sentence, or capitalised and never seen in lower case (D1)
        caps = {self.toks[i]["low"] for s in self.sents for i in s["toks"][1:]
                if self.toks[i]["w"][0].isupper() and self.toks[i]["low"] != "i"}
        lower_seen = {t["low"] for t in self.toks if t["w"][0].islower()}
        list_stems = {stem(w) for w in ENGLISH_LIST_WORDS} | {stem(e["text"]) for e in STALE["entries"]}
        for tok in self.toks:
            cap = tok["w"][0].isupper()
            tok["exempt"] = tok["low"] in self.exempt or (cap and tok["low"] in caps) or (
                cap and not tok["hi"] and tok["low"] not in lower_seen and tok["low"] not in STOP
                and tok["stem"] not in list_stems)
            tok["hi"] = tok["hi"] and not tok["exempt"]  # D1: exempt tokens are skipped by every check
        cm = CFG["codemix"]
        long_keys = [k for k in HI_WORDS if len(k) >= cm["edit_distance_min_len"] - 1]
        # spelling fallback: Hindi briefs only, in sentences that already hold an exact Hindi hit
        for s in (self.sents if self.mode in ("hi", "hinglish") else []):
            if any(self.toks[i]["hi"] for i in s["toks"]):
                for i in s["toks"]:
                    tok = self.toks[i]
                    if (not tok["hi"] and not tok["exempt"] and len(tok["low"]) >= cm["edit_distance_min_len"]
                            and tok["low"] not in STOP and tok["low"] not in ENGLISH_LIST_WORDS
                            and any(lev(tok["low"], k) <= cm["edit_distance_max"] for k in long_keys)):
                        tok["hi"] = tok["hi_fuzzy"] = True
        self.words = len(self.toks)

    def seg_at(self, off: int):
        i = bisect_right(self.seg_starts, off) - 1
        return self.segs[i] if i >= 0 and off < self.segs[i]["span"]["end"] else None

    def kind_at(self, off: int) -> str:
        s = self.seg_at(off)
        return s["kind"] if s else "narration"

    def sent_at(self, off: int) -> int:
        return max(0, bisect_right(self.sent_starts, off) - 1)

    def role_of(self, off: int):
        """(speaker name, role) for a dialogue offset; role is '' when unknown."""
        seg = self.seg_at(off) or {}
        name = seg.get("speaker")
        return name, self.chars.get((name or "").lower(), "")

    def sp(self, a: int, b: int) -> dict:
        return span(self.text, a, b)


# ---------------------------------------------------------------- shared helpers

def pick_swap(swaps, gi: dict) -> str | None:
    """D8: never suggest a word from the user's boundaries, hate samples or banned moves."""
    b = gi.get("brief") or {}
    banned = [str(x).lower() for x in [*(b.get("user_boundaries") or []),
                                         *((gi.get("angle") or {}).get("banned_moves") or [])] if x]
    hate = words_of((b.get("voice_samples") or {}).get("hate") or []) - STOP
    for s in swaps or []:
        low = str(s).lower()
        if not any(x in low or low in x for x in banned) and not (words_of([s]) & hate):
            return s
    return None


def mk(doc: Doc, a: int, b: int, *, severity: str, message: str, action: str, kind: str,
       refs: list[str], subtype: str, swaps=None, related=None) -> dict:
    sug = pick_swap(swaps, doc.gi)
    if action == "swap" and not sug:
        action = "rewrite"
    extra = {"related_span": doc.sp(*related)} if related else {}
    return flag(GATE, span_=doc.sp(a, b), guidestone=9, category="word_fit", severity=severity,
                message=message, action=action, evidence_kind=kind, refs=refs, suggestion=sug,
                subtype=subtype, **extra)


def tag_check(tags: list[str], doc: Doc, off: int, role: str) -> bool:
    """True when an ok_in tag licenses this span (D4)."""
    dialogue = doc.kind_at(off) == "dialogue"
    for t in tags:
        if (t == "dialogue" and dialogue) or (t == "period_piece" and doc.period) \
                or (t == "formality_high" and doc.formality == "high") \
                or (t.startswith("dialogue_") and dialogue and role and t[9:] in role):
            return True
    return False


# ---------------------------------------------------------------- D2 + D5 register

def register_hits(doc: Doc, toks: list[dict], text: str) -> list[tuple]:
    lists = [(lv, e) for lv in ("formal", "archaic", "informal") for e in REG["lists"][lv]["entries"]]
    if doc.mode in ("hi", "hinglish"):
        lists += [("formal", e) for e in HI["lists"]["tatsama"]["entries"]]
    single = {stem(e["text"]): (lv, e) for lv, e in lists if " " not in e["text"]}
    hits = [(t["start"], t["end"], *single[t["stem"]]) for t in toks
            if t["stem"] in single and not t["exempt"]]
    for lv, e in lists:
        if " " in e["text"]:
            rx = r"\b" + r"\s+".join(map(re.escape, e["text"].split())) + r"\b"
            hits += [(m.start(), m.end(), lv, e) for m in re.finditer(rx, text, re.I)]
    return sorted(hits, key=lambda h: h[0])


def check_register(doc: Doc) -> tuple[list[dict], dict]:
    hits = register_hits(doc, doc.toks, doc.text)
    rare = [h for h in hits if h[2] != "informal"]
    per_sent: dict[int, int] = {}
    for h in rare:
        per_sent[doc.sent_at(h[0])] = per_sent.get(doc.sent_at(h[0]), 0) + 1
    love = (doc.gi["brief"].get("voice_samples") or {}).get("love") or []
    love_toks = [{"start": 0, "end": 0, "stem": stem(m.group()), "exempt": False}
                 for t in love for m in TOKEN.finditer(str(t))]
    love_stems = {t["stem"] for t in love_toks}
    rare_stems = {stem(e["text"]) for lv in ("formal", "archaic") for e in REG["lists"][lv]["entries"]}
    love_rate = sum(t["stem"] in rare_stems for t in love_toks) / max(1, len(love_toks)) * 1000
    voice_formal = len(love_toks) >= CFG["voice_sample_min_words"] and love_rate >= CFG["voice_formal_per_1000_keep"]
    levels = set(CFG["register_flag_levels"][doc.eff])
    if doc.formality in CFG["informal_flag_formalities"]:
        levels.add("informal")
    fits_roles = REG["fits_roles"]
    out, mismatch = [], 0
    for a, b, lv, e in hits:
        kind = doc.kind_at(a)
        q = doc.text[a:b]
        if kind == "heading":
            continue
        if kind == "dialogue":
            if lv == "informal" and doc.formality not in CFG["informal_flag_formalities"]:
                continue  # chat words are normal speech, except in a formal piece (a slang slip in a myth)
            name, role = doc.role_of(a)
            if role and any(r in role for r in fits_roles.get(lv, [])):
                continue  # the speaker's profile fits this register
            out.append(mk(doc, a, b, severity="info", action="swap", kind="pattern", refs=[e["id"]],
                          subtype="speaker_fit", swaps=e["swap"],
                          message=f"'{q}' reads as {lv}; check that {name or 'this speaker'} would say it."))
            continue
        if lv not in levels:
            continue
        mismatch += 1
        if stem(e["text"]) in love_stems or voice_formal:
            out.append(mk(doc, a, b, severity="info", action="keep", kind="pattern", refs=[e["id"]],
                          subtype="register", message=f"'{q}' reads as {lv}, but your own samples use words like it."))
            continue
        sev = "minor" if per_sent.get(doc.sent_at(a), 0) >= CFG["rare_words_per_sentence_minor"] else "info"
        out.append(mk(doc, a, b, severity=sev, action="swap", kind="pattern", refs=[e["id"]], subtype="register",
                      swaps=e["swap"], message=f"'{q}' reads as {lv} for a reader at {doc.eff} formality."))
    return out, {"rare_per_1000": round(len(rare) / max(1, doc.words) * 1000, 2),
                 "register_mismatch_spans": mismatch, "voice_formal_profile": voice_formal}


# ---------------------------------------------------------------- D4 stale and dated

def check_stale(doc: Doc) -> list[dict]:
    out = []
    region_words = words_of([doc.aud.get("region") or ""])
    for e in STALE["entries"]:
        if e["region"] == "in" and doc.indian:
            continue  # Indian-English list is an exemption for Indian readers (D7)
        if e["region"] not in ("any", "in") and e["region"] not in region_words:
            continue
        if e["match"] == "stem":
            st = stem(e["text"])
            spans = [(t["start"], t["end"]) for t in doc.toks if t["stem"] == st and not t["exempt"]]
        else:
            rx = e.get("pattern") or (r"\b" + r"\s+".join(re.escape(w).replace("'", "['’]")
                                                         for w in e["text"].split()) + r"\b")
            spans = [(m.start(), m.end()) for m in re.finditer(rx, doc.text, re.I)]
        for a, b in spans:
            name, role = doc.role_of(a)
            if doc.kind_at(a) == "heading" or tag_check(e["ok_in"], doc, a, role):
                continue
            dialogue = doc.kind_at(a) == "dialogue"
            sev = "info" if dialogue or e["region"] == "in" else CFG["stale_severity"].get(e["kind"], "info")
            msg = e["note"] + (f" Check that {name or 'this speaker'} would say it." if dialogue else "")
            out.append(mk(doc, a, b, severity=sev, action="swap", kind="pattern", refs=[e["id"]],
                          subtype="speaker_fit" if dialogue else e["kind"], swaps=e["swap"], message=msg))
    return out


# ---------------------------------------------------------------- D3 repeats

def refrain_stems(doc: Doc) -> set[str]:
    """Stems that close several lines: a radif, a chorus tail, a refrain (D3 step 4)."""
    k = CFG["refrain_head_words"]
    need = CFG["refrain_line_end_min_refrain_form"] if doc.refrain else CFG["refrain_line_end_min"]
    lines: dict[int, list[dict]] = {}
    for t in doc.toks:
        lines.setdefault(t["line"], []).append(t)
    count: dict[str, int] = {}
    for ts in lines.values():
        for st in {t["stem"] for t in ts[-k:]}:
            count[st] = count.get(st, 0) + 1
    return {st for st, n in count.items() if n >= need}


def is_echo(ts: list[dict]) -> bool:
    """People echo each other: all uses in dialogue, spread over speakers that may differ."""
    segs = [t["seg"] for t in ts]
    if not all(s and s["kind"] == "dialogue" for s in segs):
        return False
    speakers = {s.get("speaker") for s in segs}
    return len({id(s) for s in segs}) > 1 and not (len(speakers) == 1 and None not in speakers)


def check_repeats(doc: Doc) -> tuple[list[dict], dict]:
    if doc.mode in ("hi", "hinglish"):
        # shortcut: no Hindi stopword list or stemmer, so unlisted Hindi function words read as repeats;
        # upgrade with a Hindi function-word list
        return [], {"repeats_per_1000": None}
    head, win, uses = CFG["refrain_head_words"], CFG["repeat_window_content_words"], CFG["repeat_min_uses"]
    skip = refrain_stems(doc)
    content = [t for t in doc.toks if not t["exempt"] and not t["hi"] and t["low"] not in STOP
               and len(t["low"]) >= CFG["repeat_min_length"] and t["stem"] not in skip
               and not (doc.refrain and t["line_pos"] < head)]
    by_stem: dict[str, list[tuple[int, dict]]] = {}
    for ci, t in enumerate(content):
        by_stem.setdefault(t["stem"], []).append((ci, t))
    out = []
    for occ in by_stem.values():
        if len({t["para"] for _, t in occ}) >= CFG["repeat_anchor_paragraphs"]:
            continue  # the piece's anchor noun (D3 step 4): used across the piece, not a slip
        for i in range(len(occ) - uses + 1):
            cluster = [t for ci, t in occ[i:] if ci - occ[i][0] <= win]
            if len(cluster) >= uses and not is_echo(cluster):
                first, t = cluster[0], cluster[uses - 1]
                out.append(mk(doc, t["start"], t["end"], severity=CFG["repeat_severity"], action="swap",
                              kind="rate", refs=[f"repeat_window:{win}"], subtype="repeat",
                              related=(first["start"], first["end"]),
                              message=f"'{t['w']}' comes {len(cluster)} times within {win} content words."))
                break
    # repeated sentence openers
    if not doc.refrain:
        run = []
        for s in doc.sents:
            if not s["toks"] or (s["seg"] and s["seg"]["kind"] == "heading"):
                run = []
                continue
            first = doc.toks[s["toks"][0]]
            if first["exempt"] or (run and doc.toks[run[-1]["toks"][0]]["low"] != first["low"]):
                run = []
            if not first["exempt"]:
                run.append(s)
            if len(run) == CFG["opener_run_min"]:
                f0 = doc.toks[run[0]["toks"][0]]
                out.append(mk(doc, first["start"], first["end"], severity="info", action="rewrite", kind="rate",
                              refs=["opener_run"], subtype="repeat_opener", related=(f0["start"], f0["end"]),
                              message=f"{len(run)} sentences in a row open with '{first['w']}'."))
    reps = sum(f["subtype"] == "repeat" for f in out)
    return out, {"repeats_per_1000": round(reps / max(1, doc.words) * 1000, 2)}


# ---------------------------------------------------------------- D5 code-mix

def check_codemix(doc: Doc) -> tuple[list[dict], dict | None]:
    hi_toks = [t for t in doc.toks if t["hi"] and not t["exempt"]]
    if doc.mode not in ("hi", "hinglish") and not hi_toks:
        return [], None
    cm, out = CFG["codemix"], []
    if doc.mode == "en" and hi_toks:
        t = next((x for x in hi_toks if not x.get("hi_fuzzy")), hi_toks[0])
        out.append(mk(doc, t["start"], t["end"], severity="info", action="ask_user", kind="pattern",
                      refs=["hindi_closed_list"], subtype="language_mismatch",
                      message="The brief says English, but Hindi words appear here."))
    counted = [t for t in doc.toks if not t["exempt"]]
    switches, sent_lang, tags = [], [], []
    for s in doc.sents:
        ts = [doc.toks[i] for i in s["toks"] if not doc.toks[i]["exempt"]]
        langs = ["hi" if t["hi"] else "en" for t in ts]
        switches.append(sum(1 for x, y in zip(langs, langs[1:]) if x != y))
        if langs:
            share = langs.count("hi") / len(langs)
            sent_lang.append((s, "hi" if share >= cm["sentence_hi_share"] else
                              "en" if share <= cm["sentence_en_share"] else "mixed"))
        low = [doc.toks[i]["low"] for i in s["toks"]]
        for k in range(len(low)):
            for tag in TAGS:
                if low[k:k + len(tag)] == tag:
                    pos = "first" if k == 0 else "last" if k + len(tag) == len(low) else "middle"
                    a, b = doc.toks[s["toks"][k]]["start"], doc.toks[s["toks"][k + len(tag) - 1]]["end"]
                    tags.append({"tag": " ".join(tag), "pos": pos, "start": a, "end": b})
    n_sent = max(1, len(doc.sents))
    edge = [t for t in tags if t["pos"] != "middle"]
    speakers: dict[str, list[int]] = {}
    for t in counted:
        who = (t["seg"] or {}).get("speaker") if (t["seg"] or {}).get("kind") == "dialogue" else None
        if who:
            speakers.setdefault(who, [0, 0])
            speakers[who][0] += t["hi"]
            speakers[who][1] += 1
    metrics = {"hi_token_share": round(sum(t["hi"] for t in counted) / max(1, len(counted)), 3),
               "switches_per_sentence": round(sum(switches) / n_sent, 2), "tag_words": len(tags),
               "edge_tag_share": round(len(edge) / n_sent, 2),
               "speaker_hi_share": {k: round(v[0] / v[1], 3) for k, v in speakers.items()}}
    if doc.mode not in ("hi", "hinglish"):
        return out, metrics
    if len(doc.sents) >= cm["edge_min_sentences"] and len(edge) / n_sent >= cm["edge_tag_share"]:
        for t in edge:
            out.append(mk(doc, t["start"], t["end"], severity="info", action="cut", kind="rate",
                          refs=["edge_tag_share"], subtype="tag_edge",
                          message=f"Tag word '{t['tag']}' sits at the edge of a sentence, as it does in "
                                  f"{len(edge)} of {n_sent} sentences."))
    by_tag: dict[str, list[dict]] = {}
    for t in tags:
        by_tag.setdefault(t["tag"], []).append(t)
    for tag, occ in by_tag.items():
        if len(occ) >= cm["tag_reuse_min_count"] and len(occ) / max(1, doc.words) * 1000 >= cm["tag_reuse_per_1000"]:
            t = occ[cm["tag_reuse_min_count"] - 1]
            out.append(mk(doc, t["start"], t["end"], severity="info", action="cut", kind="rate",
                          refs=["tag_reuse_per_1000"], subtype="tag_reuse", related=(occ[0]["start"], occ[0]["end"]),
                          message=f"Tag word '{tag}' is used {len(occ)} times."))
    run = 1
    native = doc.aud.get("code_mix") == "native"  # the brief chose native mixing: swaps are its voice
    for (s0, l0), (s1, l1) in zip(sent_lang, sent_lang[1:]) if not native else []:
        run = run + 1 if l0 != l1 and "mixed" not in (l0, l1) else 1
        if run == cm["alternation_run"]:
            out.append(mk(doc, s1["start"], s1["end"], severity="info", action="rewrite", kind="rate",
                          refs=["alternation_run"], subtype="alternation",
                          message=f"The language swaps every sentence for {run} sentences in a row."))
    return out, metrics


# ---------------------------------------------------------------- D6 flow

def check_flow(doc: Doc) -> tuple[list[dict], dict]:
    fc = CFG["flow"]
    if form_in(doc.form, fc["off_forms"]) or doc.mode in ("hi", "hinglish"):
        return [], {"flow_overlap_gaps": 0, "flow_checks_run": []}  # English openers and stopwords only
    strong = form_in(doc.form, fc["strong_forms"])
    sev = "minor" if strong else "info"
    # awareness is an ad-copy idea (Schwartz): it tightens the run only for strong forms
    need = fc["gap_run_unaware"] if strong and doc.aud.get("awareness") == "unaware" else fc["gap_run"]
    out, gaps, run, prev = [], 0, [], None
    for s in doc.sents:
        if s["seg"] and s["seg"]["kind"] != "narration":
            prev, run = None, []
            continue
        toks = [doc.toks[i] for i in s["toks"]]
        comma = doc.text.find(",", s["start"], s["end"])
        opening = [t for t in toks[: fc["opening_words"]] if comma < 0 or t["start"] < comma]
        content = [t for t in opening if t["low"] not in STOP and not t["exempt"]]
        prev_stems = {t["stem"] for t in prev} if prev else set()
        link = (opening and opening[0]["low"] in fc["pronoun_openers"]) or not content \
            or any(t["stem"] in prev_stems for t in content)
        if s["para"] or prev is None or link:
            run = []
        else:
            gaps += 1
            run.append((s, opening))
            if len(run) == need:
                s0, op0 = run[0]
                out.append(mk(doc, op0[0]["start"], op0[-1]["end"], severity=sev, action="rewrite", kind="pattern",
                              refs=["g5_flow_link_back"], subtype="flow_gap", related=(s0["start"], s0["end"]),
                              message=f"{need} sentences in a row open on something new, with no link back "
                                      "to the sentence before."))
        if fc["stress_check"]:
            tail = doc.text[s["start"]:s["end"]].rstrip(" .!?\"”’").lower()
            for w in fc["weak_tails"]:
                if tail.endswith(w):
                    b = s["start"] + len(tail)
                    out.append(mk(doc, b - len(w), b, severity="info", action="rewrite", kind="pattern",
                                  refs=["g5_flow_stress"], subtype="flow_stress",
                                  message="The sentence ends on a weak tail, not on its new point."))
        prev = toks
    checks = ["link_back"] + (["stress"] if fc["stress_check"] else [])
    return out, {"flow_overlap_gaps": gaps, "flow_checks_run": checks}  # subject-verb distance: no parser


# ---------------------------------------------------------------- D7 spelling variety

def check_spelling(doc: Doc) -> tuple[list[dict], int]:
    if not CFG["spelling_check"] or doc.mode == "hi":
        return [], 0
    forms = {}
    for p in SPELL["pairs"]:
        for suf in p.get("suffixes", SPELL["suffixes"]):
            forms[p["uk"] + suf] = ("uk", p["us"] + suf)
            forms[p["us"] + suf] = ("us", p["uk"] + suf)
    hits = [(t, *forms[t["low"]]) for t in doc.toks if t["low"] in forms and not t["exempt"]]
    uk = sum(1 for h in hits if h[1] == "uk")
    us = len(hits) - uk
    if not uk or not us:
        return [], 0
    minority = "us" if uk >= us else "uk"  # tie goes to British, the likely Indian print default (D7)
    out = [mk(doc, t["start"], t["end"], severity="info", action="swap", kind="pattern", refs=["g5_spelling"],
              subtype="spelling_mix", swaps=[other],
              message=f"The draft mixes British and American spelling; most of it is {('American', 'British')[minority == 'us']}.")
           for t, side, other in hits if side == minority]
    return out, len(out)


# ---------------------------------------------------------------- D8 + D9 user side, merge, cap

def honour_and_merge(doc: Doc, flags: list[dict]) -> tuple[list[dict], int]:
    keeps = [(d.get("quote") or "").lower() for d in
             (doc.gi.get("keep_decisions") or (doc.gi.get("checkpoint") or {}).get("keep_decisions") or [])
             if d.get("decision") == "keep" and d.get("gate", GATE) == GATE]
    seen, out = set(), []
    for f in flags:
        s, q = f["span"], f["span"]["quote"].lower()
        if any(q in k for k in doc.keep_texts) or q in keeps:
            continue
        if (s["start"], s["end"]) in seen:
            continue
        seen.add((s["start"], s["end"]))
        out.append(f)
    limit = max(CFG["cap_min"], math.ceil(doc.words / 1000 * CFG["cap_flags_per_1000"]))
    prio = {st: i for i, st in enumerate(CFG["cap_priority"])}  # real findings before repeats
    ranked = sorted(out, key=lambda f: (prio.get(f["subtype"], len(prio)), -SEV[f["severity"]], f["span"]["start"]))
    kept = sorted(ranked[:limit], key=lambda f: f["span"]["start"])
    return kept, len(ranked) - len(kept)


def m1_plan(doc: Doc, flags: list[dict]) -> dict:
    dlg = sum(s["span"]["end"] - s["span"]["start"] for s in doc.segs if s["kind"] == "dialogue")
    judged = [f for f in flags if f["subtype"] not in CFG["m1_skip_subtypes"]]
    reasons = [r for r, ok in (("candidates", bool(judged)), ("language", doc.mode in ("hi", "hinglish")),
                               ("dialogue_heavy", dlg / max(1, len(doc.text)) >= CFG["dialogue_heavy_share"])) if ok]
    chunks, start, n = [], 0, 0
    for s in doc.sents:
        if n and n + len(s["toks"]) > CFG["m1_chunk_words"]:
            chunks.append({"start": start, "end": s["start"]})
            start, n = s["start"], 0
        n += len(s["toks"])
    if doc.text.strip():
        chunks.append({"start": start, "end": len(doc.text)})
    return {"needed": bool(reasons), "reasons": reasons, "chunks": chunks, "prompt": "prompts/g5-word-fit.md"}


def run(gi: dict) -> dict:
    doc = Doc(gi)
    reg, reg_m = check_register(doc)
    stale = check_stale(doc)
    rep, rep_m = check_repeats(doc)
    mix, mix_m = check_codemix(doc)
    flow, flow_m = check_flow(doc)
    spell, spell_n = check_spelling(doc)
    flags, more = honour_and_merge(doc, [*stale, *reg, *mix, *rep, *spell, *flow])
    metrics = {"words": doc.words, **reg_m, "dated_idioms": len(stale), **rep_m, "code_mix": mix_m, **flow_m,
               "spelling_mix": spell_n, "language_mode": doc.mode, "effective_formality": doc.eff,
               "more_flags": more, "m1": m1_plan(doc, flags)}
    rates = (gi.get("baseline") or {}).get("rates") or {}
    shared = {k: round(metrics[k] - rates[k], 2) for k in rates if isinstance(metrics.get(k), (int, float))}
    if shared:
        metrics["vs_baseline"] = shared
    return gate_output(gi, GATE, CFG["gate_version"], flags, metrics)


# ---------------------------------------------------------------- M1 verdicts from the host

def apply_m1(gi: dict, out: dict, m1: dict) -> dict:
    """Confirm, re-grade or drop each candidate from the host's JSON (prompts/g5-word-fit.md)."""
    text, sevmap, drop = gi["draft"]["text"], CFG["m1_severity_by_label"], set(CFG["m1_drop_labels"])
    byid = {f["id"]: f for f in out["flags"]}
    chunks = out["metrics"]["m1"]["chunks"] or [{"start": 0, "end": len(text)}]
    new_per_chunk = [0] * len(chunks)
    stats = {"applied": True, "confirmed": 0, "dropped": 0, "new": 0, "invalid": 0}
    for v in m1.get("verdicts") or []:
        lab, q = v.get("label"), v.get("quote") or ""
        if lab not in sevmap and lab not in drop:
            stats["invalid"] += 1
            continue
        f = byid.get(v.get("flag_id")) or next((x for x in out["flags"] if q and x["span"]["quote"] == q), None)
        if f is None:
            hint = v.get("start")  # optional offset, so a repeated quote anchors to the right place
            i = hint if isinstance(hint, int) and q and text[hint:hint + len(q)] == q else (text.find(q) if q else -1)
            if i < 0:
                stats["invalid"] += 1
                continue
            c = next(k for k, ch in enumerate(chunks) if i < ch["end"] or k == len(chunks) - 1)
            if lab in drop or new_per_chunk[c] >= CFG["m1_new_spans_per_chunk"]:
                continue
            new_per_chunk[c] += 1
            f = flag(GATE, span_=span(text, i, i + len(q)), guidestone=9, category="word_fit", severity="info",
                     message=f"'{q}' may not fit this reader ({lab}).", action="rewrite", evidence_kind="reading", refs=[], method="M", subtype="m1_scan")
            out["flags"].append(f)
            byid[f["id"]] = f
            stats["new"] += 1
        if lab in drop:
            f["_drop"] = True
            stats["dropped"] += 1
            continue
        stats["confirmed"] += 1
        f["severity"] = sevmap[lab] or f["severity"]
        f["method"] = "M"
        f["evidence"] = {"kind": "reading", "refs": [*f["evidence"]["refs"], f"m1:{lab}"]}
        if v.get("reason"):
            f["message"] = str(v["reason"])
        sug = pick_swap(v.get("swaps") or ([v["swap"]] if v.get("swap") else []), gi) or f["fix"].get("suggestion")
        action = v.get("action") if v.get("action") in ("bridge", "rewrite", "cut", "swap") else f["fix"]["action"]
        if lab == "uncertain" or v.get("confidence") == "low":
            action = "ask_user"
        if action == "swap" and not sug:
            action = "rewrite"
        f["fix"] = {"action": action, **({"suggestion": sug} if sug else {})}
    out["flags"] = [f for f in out["flags"] if not f.pop("_drop", False)]
    out["flags"].sort(key=lambda f: f["span"]["start"])
    out["metrics"]["m1"].update(stats)
    return out


def main(argv: list[str]) -> None:
    args, m1_path = list(argv), None
    if "--m1" in args:
        i = args.index("--m1")
        if i + 1 >= len(args):
            sys.exit("usage: g5_word_fit.py <input.json | draft.md> [--m1 verdicts.json]")
        m1_path = args[i + 1]
        del args[i:i + 2]
    gi = read_input(args)
    out = run(gi)
    if m1_path:
        out = apply_m1(gi, out, read_json(m1_path))
    emit(out)


if __name__ == "__main__":
    main(sys.argv)
