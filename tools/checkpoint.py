"""Per-project checkpoint store.

One JSON file per project at <dir>/<project_id>/checkpoint.json. The default <dir> is
./.tanasub; the user chooses another with --dir. No user identity is stored: only the
keys of the Checkpoint shape are kept, and the tool adds nothing about who ran it.

    python tools/checkpoint.py save <project_id> <checkpoint.json> [--dir D]
    python tools/checkpoint.py load <project_id> [--dir D]
    python tools/checkpoint.py commit-staged <project_id> <g3_output.json> [--dir D]
    python tools/checkpoint.py delete <project_id> [--dir D]

commit-staged merges writes.graph_updates of the ACCEPTED draft's G3 output (upsert by
id). Outputs from earlier versions of the same draft are simply never committed.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gates"))
from common import read_json  # noqa: E402

DEFAULT_DIR = Path(".tanasub")
# anything else (an email, a name, a device id) is dropped.
ALLOWED = {
    "id", "project_id", "created", "brief", "angle", "graph", "symbol_record",
    "open_questions", "emotion_so_far", "voice_samples", "claims", "model",
    "continuity_summary", "graph_meta", "g1_ledger", "g1_user_patterns", "keep_decisions",
}
# BriefCard fields; other brief keys (author, email) are dropped.
BRIEF_KEYS = {
    "id", "version", "confirmed", "project_id", "form", "length", "venue", "continuation_of", "genre",
    "genre_answers", "effect", "purpose", "audience", "context", "pov", "tense", "voice_samples",
    "explain_level", "ending", "symbols", "pace", "user_boundaries", "claims_allowed", "angle_seed",
    "permissions", "answered_by_user", "field_source",
}
# identity-like keys dropped at any depth (voice_samples.user is contract text, not identity)
_IDENTITY = re.compile(r"(author|full_?name|user_?name|user_?id|e_?mail|phone|mobile|address)", re.I)
_PID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
MARKER = ".tanasub-checkpoint"  # only folders holding this marker may be deleted
OWN_FILES = {"checkpoint.json", "checkpoint.tmp", MARKER}


def _path(root, pid: str) -> Path:
    pid = (pid or "").lower()  # Novel and novel are one folder on Windows and macOS
    if not _PID.fullmatch(pid):
        raise ValueError(f"project_id must be letters, digits, _ or - (got {pid!r})")
    base = Path(root).resolve()
    path = (base / pid / "checkpoint.json").resolve()
    if path.parent.parent != base:
        raise ValueError(f"project folder escapes the store: {path.parent}")
    return path


def _strip_identity(obj, where: str, dropped: list[str]):
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if _IDENTITY.search(str(k)):
                dropped.append(f"{where}.{k}")
            else:
                out[k] = _strip_identity(v, f"{where}.{k}", dropped)
        return out
    if isinstance(obj, list):
        return [_strip_identity(v, f"{where}[{i}]", dropped) for i, v in enumerate(obj)]
    return obj


def save(root, pid: str, ck: dict) -> list[str]:
    """Write the checkpoint atomically; return the top-level keys that were dropped."""
    path = _path(root, pid)
    pid = path.parent.name
    dropped = sorted(k for k in ck if k not in ALLOWED)
    clean = {k: v for k, v in ck.items() if k in ALLOWED}
    if isinstance(clean.get("brief"), dict):
        dropped += sorted(f"brief.{k}" for k in clean["brief"] if k not in BRIEF_KEYS)
        clean["brief"] = {k: v for k, v in clean["brief"].items() if k in BRIEF_KEYS}
    nested: list[str] = []
    clean = _strip_identity(clean, "", nested)
    dropped += [d.lstrip(".") for d in nested]
    clean["project_id"] = pid
    if "graph" not in clean and path.exists():  # never drop a graph commit-staged already wrote
        old = json.loads(path.read_text(encoding="utf-8"))
        if old.get("graph"):
            clean["graph"] = old["graph"]
    clean.setdefault("id", f"chk_{pid}")
    clean.setdefault("created", datetime.date.today().isoformat())
    path.parent.mkdir(parents=True, exist_ok=True)
    (path.parent / MARKER).touch()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)  # a crash mid-write never leaves a half file
    return dropped


def load(root, pid: str) -> dict:
    return json.loads(_path(root, pid).read_text(encoding="utf-8"))


def delete(root, pid: str) -> bool:
    """Remove one whole project (checkpoint, runs, the host's JSON files): the user's right to
    delete. Only a folder that sits directly inside the store root (slug-checked id) and holds
    the store's marker is ours; anything else is refused, so a user folder is never touched."""
    folder = _path(root, pid).parent
    if not folder.exists():
        return False
    if not (folder / MARKER).is_file() or folder.is_symlink():
        raise ValueError(f"refusing to delete {folder}: it is not a Tanasub project folder")
    shutil.rmtree(folder)
    return True


def commit_staged(root, pid: str, gate_out: dict) -> dict:
    """Upsert the staged graph_updates into the project's graph and save."""
    try:
        ck = load(root, pid)
    except FileNotFoundError:
        ck = {}
    graph = ck.setdefault("graph", {"nodes": [], "edges": []})
    nodes, edges = graph.setdefault("nodes", []), graph.setdefault("edges", [])
    updates = (gate_out.get("writes") or {}).get("graph_updates") or []
    added = replaced = 0
    drafts = []
    for item in updates:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        bucket = edges if "rel" in item else nodes
        prov = item.get("first_seen") or item.get("evidence") or {}
        d = {"draft_id": prov.get("draft_id"), "version": prov.get("draft_version")}
        if d["draft_id"] and d not in drafts:
            drafts.append(d)
        at = next((i for i, x in enumerate(bucket) if x.get("id") == item.get("id")), None)
        if at is None:
            bucket.append(item)
            added += 1
        else:
            bucket[at] = item
            replaced += 1
    # integrity: unique ids, every edge endpoint exists
    ids = {n["id"] for n in nodes if n.get("id")}
    dangling = [e["id"] for e in edges if e.get("id") and (e.get("from") not in ids or e.get("to") not in ids)]
    dangling_set = set(dangling)
    graph["edges"] = [e for e in edges if e.get("id") and e["id"] not in dangling_set]
    ck["open_questions"] = [n["id"] for n in nodes if n.get("id") and n.get("kind") == "open_question"
                            and n.get("status", "active") == "active"
                            and (n.get("attrs") or {}).get("state", "open") == "open"]
    ck["claims"] = [n["id"] for n in nodes if n.get("id") and n.get("kind") in ("claim", "brand_fact")]
    meta = ck.setdefault("graph_meta", {"schema": "g3-v1"})
    log = meta.setdefault("committed_drafts", [])
    log.extend(d for d in drafts if d not in log)
    save(root, pid, ck)
    return {"added": added, "replaced": replaced, "dangling_edges_dropped": dangling}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Tanasub per-project checkpoint store")
    ap.add_argument("command", choices=["save", "load", "commit-staged", "delete"])
    ap.add_argument("project_id")
    ap.add_argument("file", nargs="?", help="checkpoint JSON (save) or G3 GateOutput JSON (commit-staged)")
    ap.add_argument("--dir", default=str(DEFAULT_DIR), help="store folder (default ./.tanasub)")
    a = ap.parse_args(argv[1:])
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        if a.command in ("save", "commit-staged"):
            if not a.file:
                ap.error(f"{a.command} needs a JSON file")
            data = read_json(a.file)
            res = ({"dropped_keys": save(a.dir, a.project_id, data)} if a.command == "save"
                   else commit_staged(a.dir, a.project_id, data))
        elif a.command == "load":
            res = load(a.dir, a.project_id)
        else:
            res = {"deleted": delete(a.dir, a.project_id)}
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 1
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
