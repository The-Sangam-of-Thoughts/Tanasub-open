"""Tanasub run driver: one CLI over the gate scripts, with all state in a run folder.

    python tools/run.py init --brief brief.json --draft draft.md [--angle contract.json]
                        [--checkpoint checkpoint.json] [--origin model|user|mixed]
                        [--prior <earlier run folder>] [--run-dir DIR] [--run-id ID]
        Builds the GateInput (segments, dials, genre_refs, checkpoint_view) into
        <run>/input.json and prints the run folder (default ./.tanasub/<project_id>/runs/<run_id>/).
        --prior carries the earlier run's G1 families (a revision loop), version + 1.
    python tools/run.py gates <run>
        Plain-code passes G1 -> G5 -> G3 -> G2 -> G4 -> G6. Writes <run>/todo.json: each host
        step still needed, with the prompt to follow, the files to read and the answer file to write.
    python tools/run.py subgenres P02
        Lists a package's subgenres for quiz question B1, skipping the x.0 notes
        ("What the genre is").
    python tools/run.py finish <run> [--loops N] [--lang en] [--card-only]
        Re-runs every gate with the answer files now present, then prints the grade card and the
        revision targets (also saved as card.md, card.json, targets.json). --card-only skips the
        re-run and builds the card from the out_G*.json files as they are (after you mark flags
        fixed, reverted or protected_by_user, prompts/revision.md step 7).

Thin glue only: gate logic stays in gates/*.py and tools/grade_card.py. Standard library only.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "gates"), str(ROOT / "tools")]
from common import read_json, CATEGORIES, GATE_ORDER, SEVERITY_RANK, segments  # noqa: E402
import dials  # noqa: E402
import grade_card  # noqa: E402

PROMPTS = ROOT / "prompts"
PROMPT = {"G1": "g1-slop.md", "G5": "g5-word-fit.md", "G3": "g3-continuity.md",
          "G2": "g2-symbolism.md", "G4": "g4-explanation.md", "G6": "g6-genre-fit.md"}
ANSWER = {"G1": "g1_host_flags.json", "G5": "g5_verdicts.json", "G3": "g3_claims.json",
          "G2": "g2_readings.json", "G4": "g4_readings.json", "G6": "g6_answers.json"}
S2_NOTE = ("Not calibrated yet: every threshold is a placeholder, so read each flag "
           "as a hint, not a verdict.")
_PID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")


def _load(p) -> dict | list:
    return read_json(p)


def _save(p: Path, obj) -> None:
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- init

def cmd_init(a) -> int:
    brief = _load(a.brief)
    if brief.get("confirmed") is not True:
        sys.exit("The brief card is not confirmed. Finish prompts/quiz.md first (guidestone 11).")
    ck = _load(a.checkpoint) if a.checkpoint else {}
    pid = brief.get("project_id") or ck.get("project_id") or "default"
    if not _PID.fullmatch(pid):
        sys.exit(f"project_id must be letters, digits, _ or - (got {pid!r})")
    if a.angle:
        angle = _load(a.angle)
        angle = angle.get("contract", angle)  # tools/angles.py contract prints {"contract": ...}
    else:  # coach mode or no P5 yet: the brief's own symbols and boundaries
        angle = ck.get("angle") or {"intended_symbols": (brief.get("symbols") or {}).get("intended") or [],
                                    "open_questions": [], "banned_moves": brief.get("user_boundaries") or []}
    try:
        resolved = dials.resolve(brief)
    except ValueError as e:
        sys.exit(str(e))

    version, prior = 1, []
    if a.prior:
        prev = Path(a.prior)
        version = int(_load(prev / "input.json")["draft"].get("version", 1)) + 1
        g1 = prev / "out_G1.json"
        # G1 needs only the family (subtype); old offsets mean nothing in the new draft.
        prior = [{**f, "span": None} for f in (_load(g1).get("flags") or [])] if g1.exists() else []

    text = Path(a.draft).read_text(encoding="utf-8")
    run_id = a.run_id or "run_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    genre = brief.get("genre") or {}
    gi = {
        "run_id": run_id,
        "draft": {"id": Path(a.draft).stem, "text": text, "version": version, "origin": a.origin,
                  "position": {"part_of_work": "part" if ck else "whole"}},
        "brief": brief, "angle": angle,
        "graph": ck.get("graph") or {"nodes": [], "edges": []},
        "symbol_record": ck.get("symbol_record") or [],
        "genre_refs": [r for r in [genre.get("primary"), *(genre.get("blend") or [])] if r],
        "segments": segments(text),
        "dials": resolved,
        "checkpoint_view": {k: ck[k] for k in ("model", "graph_meta", "continuity_summary") if k in ck},
        "g1_user_patterns": ck.get("g1_user_patterns") or [],
        "keep_decisions": ck.get("keep_decisions") or [],
        "prior_flags": prior,
    }
    run = Path(a.run_dir) if a.run_dir else Path(".tanasub") / pid / "runs" / run_id
    run.mkdir(parents=True, exist_ok=True)
    _save(run / "input.json", gi)
    print(run.resolve())
    return 0


# ---------------------------------------------------------------- calling the gate scripts

def _call(gate: str, args: list) -> dict:
    script = ROOT / "gates" / {"G1": "g1_slop.py", "G2": "g2_symbolism.py", "G3": "g3_continuity.py",
                               "G4": "g4_explanation.py", "G5": "g5_word_fit.py",
                               "G6": "g6_genre_fit.py"}[gate]
    r = subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True,
                       encoding="utf-8", errors="replace")
    if r.returncode:
        return {"gate": gate, "error": (r.stderr.strip().splitlines() or ["failed"])[-1]}
    return json.loads(r.stdout)


def _input_for(run: Path, gate: str, outs: dict) -> Path:
    """input.json plus prior_flags = flags of the gates already run in this run (G5 skips G1's
    spans, G4 skips G2's, G6 skips G1/G5's)."""
    gi = _load(run / "input.json")
    gi["gate"] = gate
    gi["prior_flags"] = (gi.get("prior_flags") or []) + [
        f for g in GATE_ORDER if g in outs for f in outs[g].get("flags") or []]
    p = run / f"in_{gate}.json"
    _save(p, gi)
    return p


def _step(run: Path, gate: str, read: list[str], note: str, write: str | None = None, **extra) -> dict:
    return {"gate": gate, "prompt": str(PROMPTS / PROMPT[gate]),
            "read": [str(run / r) for r in read], "write": str(run / (write or ANSWER[gate])),
            "note": note, **extra}


# ---------------------------------------------------------------- gates (pass 1)

def cmd_gates(run: Path) -> int:
    outs, todo = {}, []
    for gate in GATE_ORDER:
        inp = _input_for(run, gate, outs)
        if gate == "G1":
            o = outs[gate] = _call(gate, [inp])
            m = o.get("metrics") or {}
            if m.get("host_checks"):
                todo.append(_step(run, gate, ["out_G1.json", "input.json"],
                                  "Section B: scan the draft for each record in metrics.host_checks. Write "
                                  '{"flags": [...]} in the G1 flag shape, or {"flags": []} if none.'))
            if m.get("hate_needs_m1"):
                todo.append(_step(run, gate, ["input.json"], "Section A, once per project: turn long hate "
                                  "samples into patterns, then run the --check-m1 command and ask the user "
                                  "which to keep (store them in checkpoint.g1_user_patterns).",
                                  write="g1_m1.json", optional=True,
                                  command=f"python {ROOT / 'gates' / 'g1_slop.py'} --check-m1 "
                                          f"{run / 'input.json'} {run / 'g1_m1.json'}"))
        elif gate == "G5":
            o = outs[gate] = _call(gate, [inp])
            if ((o.get("metrics") or {}).get("m1") or {}).get("needed"):
                todo.append(_step(run, gate, ["out_G5.json", "input.json"],
                                  "Judge each candidate flag per chunk in metrics.m1.chunks."))
        elif gate == "G3":
            todo.append(_step(run, gate, ["input.json"],
                              "Extract what the draft states (quote every item); reuse input.graph ids."))
            continue
        elif gate == "G2":
            o = _call(gate, ["spot", inp])
            _save(run / "g2_spot.json", o)
            if (o.get("reader_pack") or {}).get("probes"):
                todo.append(_step(run, gate, ["g2_spot.json"],
                                  "Blind readers read only reader_pack, then group (steps 2-4)."))
            elif not o.get("error"):
                _save(run / ANSWER[gate], {"readers": [], "clusters": {}})  # no probes: prompt step 1
            continue  # spot is not a verdict
        elif gate == "G4":
            plan = _call(gate, [inp, "--plan"])
            _save(run / "g4_plan.json", plan)
            outs[gate] = _call(gate, [inp])
            if plan.get("chunks"):
                # blind order is enforced: predictions first, then the reveal command, then M1/M2b
                todo.append(_step(run, gate, ["g4_plan.json"],
                                  "M2a: write g4_predictions.json from g4_plan.json only (do not read the "
                                  "brief, angle or draft). Then run the command to reveal the sentences into "
                                  "g4_read.json, do M1 and M2b from it, and write g4_readings.json.",
                                  command=f"python {ROOT / 'gates' / 'g4_explanation.py'} {inp} --plan "
                                          f"--predictions {run / 'g4_predictions.json'} > {run / 'g4_read.json'}"))
        else:  # G6
            o = _call(gate, [inp])
            _save(run / "g6_questions.json", o)
            if (o.get("metrics") or {}).get("host_questions"):
                todo.append(_step(run, gate, ["g6_questions.json", "input.json"],
                                  "Answer every question in metrics.host_questions; quotes word for word."))
            elif not o.get("error"):
                _save(run / ANSWER[gate], {"answers": []})
            continue
        _save(run / f"out_{gate}.json", outs[gate])
    todo.sort(key=lambda t: t["gate"] not in ("G2", "G4"))  # blind readings before you study the draft
    _save(run / "todo.json", {"run": str(run), "steps": todo,
                              "then": f"python {ROOT / 'tools' / 'run.py'} finish {run}"})
    print(f"{len(todo)} host step(s) in {run / 'todo.json'}")
    for t in todo:
        print(f"- {t['gate']}: follow {t['prompt']}, write {t['write']}")
    return 0


# ---------------------------------------------------------------- finish

def _host_g1(out: dict, path: Path, text: str) -> dict:
    """Append the host's G1 host-check flags, keeping only ones inside the contract whose
    quote is really in the draft (prompts/g1-slop.md section B)."""
    raw = _load(path)
    kept, rejected = [], 0
    items = raw.get("flags", []) if isinstance(raw, dict) else raw if isinstance(raw, list) else None
    if not isinstance(items, list):
        rejected = 1
        items = []
    for i, f in enumerate(items, 1):
        q = ((f.get("span") or {}).get("quote") or "") if isinstance(f, dict) else ""
        start = text.find(q) if q else -1
        gs = f.get("guidestone") if isinstance(f, dict) else None
        if (start < 0 or f.get("category") not in CATEGORIES or f.get("severity") not in SEVERITY_RANK
                or not isinstance(gs, int) or isinstance(gs, bool) or not 1 <= gs <= 12
                or not isinstance(f.get("message"), str)):
            rejected += 1
            continue
        kept.append({**f, "id": f"flg_g1_host_{i}", "gate": "G1", "method": "M", "status": "open",
                     "span": {"start": start, "end": start + len(q), "quote": q},
                     "fix": f.get("fix") or {"action": "rewrite"},
                     "evidence": f.get("evidence") or {"kind": "pattern", "refs": []}})
    out["flags"] = (out.get("flags") or []) + kept
    out.setdefault("metrics", {}).update(host_flags_kept=len(kept), host_flags_rejected=rejected)
    return out


def _final(run: Path, gate: str, inp: Path) -> tuple[dict, bool]:
    """(GateOutput, host step done?). G1, G5 and G4 have a plain-code result of their own when
    the host step is missing (their docs); G3, G2 and G6 do not, so they become error rows."""
    ans = run / ANSWER[gate]
    have = ans.exists()
    if gate == "G1":
        o = _call(gate, [inp])
        return (_host_g1(o, ans, _load(inp)["draft"]["text"]) if have and not o.get("error") else o), have
    if gate == "G5":
        return _call(gate, [inp, "--m1", ans] if have else [inp]), have
    if gate == "G4":
        return _call(gate, [inp, "--readings", ans] if have else [inp]), have
    if not have:
        return {"gate": gate, "error": f"host step not done: follow prompts/{PROMPT[gate]} "
                                       f"and write {ans.name}"}, False
    args = {"G3": [inp, "--claims", ans], "G2": ["judge", inp, "--readings", ans],
            "G6": ["--answers", ans, inp]}[gate]
    return _call(gate, args), True


def cmd_finish(run: Path, loops: int, lang: str, card_only: bool) -> int:
    todo = run / "todo.json"
    asked = {t["gate"] for t in _load(todo)["steps"] if not t.get("optional")} if todo.exists() else set()
    outs, pending = {}, []
    for gate in GATE_ORDER:
        if card_only:
            p = run / f"out_{gate}.json"
            outs[gate] = _load(p) if p.exists() else {"gate": gate, "error": f"{p.name} missing"}
            continue
        outs[gate], done = _final(run, gate, _input_for(run, gate, outs))
        _save(run / f"out_{gate}.json", outs[gate])
        if gate in asked and not done:
            pending.append(gate)
    outputs = [outs[g] for g in GATE_ORDER]
    try:
        card = grade_card.build_card(outputs, loops)
    except ValueError as e:
        sys.exit(str(e))
    md = grade_card.render_markdown(card) + "\n" + S2_NOTE + "\n"
    if pending:
        md += ("Host steps not done for " + ", ".join(pending) + ": those rows are plain-code only "
               "or could not run (see todo.json).\n")
    # coach mode arrives as draft.origin "user": no automatic rewrites
    origin = (_load(run / "input.json").get("draft") or {}).get("origin") or "model"
    tg = grade_card.targets(outputs, origin=origin)
    _save(run / "card.json", {"card": card, "ui_language": lang, "translate": lang != "en"})
    (run / "card.md").write_text(md, encoding="utf-8")
    _save(run / "targets.json", tg)
    sys.stdout.reconfigure(encoding="utf-8")
    if lang != "en":
        print(f"(translate this card into {lang}; keep quoted spans and the ⚖️ line exact)\n")
    print(md)
    print(f"## Revision targets ({len(tg)}; at most 2 automatic loops, prompts/revision.md)\n")
    print(json.dumps(tg, ensure_ascii=False, indent=2))
    return 0


# ---------------------------------------------------------------- CLI

def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="run.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("--brief", required=True)
    i.add_argument("--draft", required=True)
    i.add_argument("--angle")
    i.add_argument("--checkpoint")
    i.add_argument("--origin", choices=["model", "user", "mixed"], default="model")
    i.add_argument("--prior")
    i.add_argument("--run-dir")
    i.add_argument("--run-id")
    g = sub.add_parser("gates")
    g.add_argument("run")
    f = sub.add_parser("finish")
    f.add_argument("run")
    f.add_argument("--loops", type=int, default=0)
    f.add_argument("--lang", default="en")
    f.add_argument("--card-only", action="store_true")
    s = sub.add_parser("subgenres")
    s.add_argument("package")
    a = ap.parse_args(argv)
    if a.cmd == "init":
        return cmd_init(a)
    if a.cmd == "subgenres":
        sys.stdout.reconfigure(encoding="utf-8")
        pkg = a.package.strip().upper().split("/")[0]
        for n in _load(ROOT / "data" / "genre_norms.json")["norms"]:
            if n["ref"].split("/")[0] == pkg and not n["ref"].endswith(".0"):
                print(f"{n['ref']}  {n['title']}")
        return 0
    run = Path(a.run)
    if not (run / "input.json").exists():
        sys.exit(f"no input.json in {run}: run `run.py init` first")
    if a.cmd == "gates":
        return cmd_gates(run)
    return cmd_finish(run, a.loops, a.lang, a.card_only)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
