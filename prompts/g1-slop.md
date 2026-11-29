# G1 AI-slop: host instructions

G1 is plain code. Run it on every draft:

```
python gates/g1_slop.py <gate_input.json | draft.md>
```

It prints one GateOutput JSON and makes no model calls. You (the host) do three things the script cannot.

## A. M1: turn long hate samples into patterns (once per project, at quiz confirm)

Short hate samples (6 words or fewer) and `brief.user_boundaries` become patterns without you. When `metrics.hate_needs_m1` is above 0, some hate samples are passages; read them and write candidates.

For each passage:
1. List up to 8 patterns the writer seems to dislike, at the level of **pattern**, not topic.
2. Each pattern is a literal phrase (`kind: "phrase"`) or a Python regex (`kind: "regex"`). Keep regexes anchored to real words from the passage.
3. Quote the exact words in the passage that show it.
4. Say whether it is about `wording`, `shape` or `topic`.
5. Do not guess a reason the user did not give. Do not add patterns of your own taste.

Write JSON only, to a file such as `m1.json` (use `g1_m1.json` in the run folder when using `tools/run.py`):

```json
{"candidates": [
  {"kind": "phrase", "literal_or_regex": "dear reader",
   "evidence_quote": "And so, dear reader, the lesson was clear.",
   "level": "wording", "note": "direct address before a moral"}
]}
```

Then check it:

```
python gates/g1_slop.py --check-m1 <gate_input.json> m1.json
```

It returns `kept` and `rejected` (with a reason). Rejected reasons: the regex does not compile; it does not match the hate sample; it also matches a love sample (ask the user which wins); it is a `topic` (G1 cannot test topics; pass it to G6).

Show each kept pattern to the user in plain words ("You dislike endings that state a lesson. I will flag 'dear reader'."). Store only the ones the user accepts, in `checkpoint.g1_user_patterns`, and pass them to later runs as `GateInput.g1_user_patterns`. Do not re-run M1 next session.

## B. Scan the host-check list

`metrics.host_checks` lists patterns code cannot match (meaning or judgement, not wording). For each record that applies to this draft's genre:
- The list covers the whole genre package. Skip a record written for another subgenre, form or age group (an early-reader check on a campus story, a jingle check on a ghazal).
- Read the draft for it yourself.
- If you find it, report it as a G1 flag in the same shape: `gate: "G1"`, `category: "slop"`, `guidestone`: `1..12` (integer, required by `tools/run.py`), `method: "M"`, `evidence: {kind: "pattern", refs: [<record id>]}`, a span whose `quote` is the exact text, severity no higher than the record's, and a one-sentence neutral message.
- If you are not sure, do not flag it.
- When using `tools/run.py`, write `{"flags": [...]}` to `g1_host_flags.json` in the run folder (or `{"flags": []}` if none).

## C. Reading G1 flags

- `subtype` is the pattern family. Fix the habit, not the word: swapping a phrase for its nearest cousin is caught on the next run ("This family was flagged before the last revision...").
- `severity`: `info` is shown, not revised. `minor` and `major` go into the revision loop (at most 2 automatic loops, flagged spans only).
- `subtype: "cluster"` means several different stock patterns sit close together; rewrite that stretch, not each word.
- `evidence.kind: "rate"` means a family is above its baseline per 1,000 words (drafts of 300 words or more). Until calibration the baseline is a placeholder (`metrics.baseline_name: "default_placeholder"`), so treat rate flags as hints.
- `user_boundary` and `user_hate` flags come from the user's own lists. They win over the skill's lists.
- `metrics.love_exempted`: families the user's love samples use. G1 does not flag them; do not "fix" them.
- If `draft.origin` is `"user"` (coach mode), never rewrite the user's text; suggest (`sharpen`) or ask.
- Never tell the user a text "sounds AI-written". A flag names a habit, not an author.
- Store `metrics.ledger_entry` in `checkpoint.g1_ledger` for each accepted draft.

`pass` is always `null` until calibration. Every number G1 uses is in `gates/g1_config.json`.
