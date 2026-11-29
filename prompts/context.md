# Model and context (P0): run-time steps for the host

Run at every session start. No model or network calls.

## 1. Find the model id and window

First answer that works:

1. **The user told you** (setting or chat). Source `user`.
2. **Your host text.** Your system prompt or environment often names your model, sometimes its context window. Use only what it states; never guess a window from a family name. Source `host`.
3. **Ask once:** "Which model is this, and do you know its context size? Say 'don't know' if unsure." A firm number is `user`; "I think…" is `asked`.
4. **Nothing known:** leave the window out. The tool uses 32,000 tokens (source `default`) and adds a note telling the user.

No id found: use `"unknown"`. Never download a model list.

## 2. Run the budget tool

```
python tools/budget.py [--model-window N] [--source user|host|asked|learned]
    [--model-id ID] [--text FILE] [--language en|hi|hinglish]
    [--target-words N] [--brief brief.json] [--angle angle.json] [--summary]
```

- At session start there is no draft: leave out `--text`. Before each call on a draft or span, run again with `--text`.
- With `--brief`, the length target and language come from the brief unless given; otherwise the language is guessed from the script. Hindi costs more tokens per word than English.
- Copy `checkpoint_model` from the output into `Checkpoint.model`.
- Show each line in `notes` to the user once; they never block.
- `ok: false` means the piece is too long for one call: split at scene or chapter breaks and run per part.
- Count tokens only with `estimate_tokens(text, language)` from `tools/budget.py`.

## 3. Lay out every prompt

Top: guidestones in full, angle contract, brief card. Middle: continuity summary, graph slice, symbol slice, voice samples, genre rules. Bottom: the draft or span under work, then the guidestones' short restatement and the exact task. Keep each part within its budget.

## 4. When to write a checkpoint summary

Only when the story so far will not fit: the graph slice cannot hold the open questions, claims, world rules and characters the draft touches. Then:

- Summarise the oldest uncovered chapters from their stored text, never from an earlier summary.
- Keep open questions and payoffs, claims and proof, promises to the reader, each symbol's meaning and stage, event order, and who knows what. Drop description and mood. Invent nothing ("unknown" if unsure); add no morals.
- Output `{chapters_covered, events, who_knows_what, open_threads, tone_so_far}`. Every pinned node id must appear; if one is missing, redo once naming it.
- Tell the user in one line what was loaded in full, as short notes, and left out (still checked by code).

## 5. Wrong window or new model

- On "prompt is too long": rerun the tool with a window 25% lower, source `learned`; retry once, then ask the user for the model name.
- If the checkpoint's model id differs from today's, rerun the tool and say: "Last session used X; this one uses Y."
