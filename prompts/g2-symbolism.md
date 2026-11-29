# G2 symbolism: blind readers and grouping (host steps)

You, the host agent, do the model steps of G2 yourself. The script does the counting and the verdicts. Run the steps in order.

## Step 1. Spot (script)

```
python gates/g2_symbolism.py spot <input.json>
```

Save the output. Its `reader_pack` holds everything a blind reader may see: `title`, `form`, `venue`, `text`, `probes` (neutral item names) and `earlier_lines` (quotes from earlier drafts). If `probes` is empty, skip to Step 4 with an empty readings file.

## Step 2. Read blind (you, as each reader)

A blind reader is a first-time reader who knows nothing of the writer's plans. You already know the brief, so you have to set that knowledge aside on purpose. Do it honestly:

- Read **only** the `reader_pack`. Do not look back at the brief, the angle, the symbol record, the intended meanings or this file's later steps while you answer.
- Answer every reader **before** you look at any intent. Do not change an answer after you see the intent.
- Readers build meaning from repetition and attention. If an item is only itself, write `"nothing"`. That is a good answer and it helps the writer. Do not reach for depth that the text does not give you.
- Quote only lines that are in `text`, exactly as written, at most three per item. The script finds them by exact match.

Run **three** readers, each as a fresh pass. Put the probes in a different order for each one. For readers 2 and 3 (two in five overall), add this reading background, written as experience and not as identity: "You grew up watching Hindi films and reading in two languages." Change it only if the audience is clearly different. The others get no frame. Never give a reader a demographic label.

For each item, a reader says in 12 words or fewer what it does or means in this piece, with its quotes and a confidence from 0 to 1. Always give a confidence: a missing one, or one below 0.3, counts as "nothing".

If all three readers give the same meaning for every item, stop. Otherwise run readers 4 and 5 the same way. If a second model is available, one reader in five uses it; record its name in `model`.

## Step 3. Group (you; now you may look at the intent)

For each probe, group the readings. Key everything by the probe name the script gave ("lamp"), not the brief's phrase.

1. Two readings are in one group only if each says what the other says.
2. Give each group a one-line `summary` and a `family` label. Groups whose meanings belong together (grief, loss, memory) share a family.
3. List the readers who said "nothing" in `none_ids`.
4. Compare the intended meaning (from `brief.symbols.intended` or `angle.intended_symbols`) with the largest group: `same`, `related` or `different`. Use `no_intent` if none is declared.
5. Compare the symbol record's `meaning_in_work`, if any, in the same way. Use `no_record` if none exists.
6. Do not judge whether any reading is good or right.

## Optional. Public readings (accuracy only)

If the user wants it and you have a search tool, look up how this audience usually reads an item. Search with the item word, language, region and genre only. Never put the draft's title, names, quotes or project in a query. Report only what a source says, as a paraphrase of 15 words or fewer, with its URL and date. Add nothing from memory. This is about how a reader will likely read the item. It is never a judgement of offence. Use `kind: "legal_note"` only where a source ties the item to a national emblem, the flag, a political party or a public body.

## Step 4. Write readings.json and judge (script)

```json
{
  "readers": [
    {"id": "R1", "frame": "none", "model": "<your model id>",
     "answers": [{"item": "kite", "meaning": "the brother who left", "quotes": ["exact line"], "confidence": 0.7}]}
  ],
  "clusters": {
    "kite": {"clusters": [{"id": 1, "reader_ids": ["R1", "R2"], "summary": "...", "family": "loss"}],
             "none_ids": [],
             "intent_match": {"cluster_id": 1, "relation": "same"},
             "record_match": {"cluster_id": null, "relation": "no_record"}}
  },
  "public_readings": {
    "kite": [{"meaning": "...", "audience": "...", "kind": "established",
              "source": {"kind": "research", "ref": "https://...", "date": "YYYY-MM-DD"}}]
  }
}
```

Leave out `public_readings` if you did no research. Then run:

```
python gates/g2_symbolism.py judge <input.json> --readings readings.json
```

The output is a GateOutput with flags and `writes.symbol_updates`. Show the flags to the user as they are. Do not rewrite the draft from this step. If a reader quotes a line that explains the item ("it stood for…"), G2 emits an `over_explain` flag and G4 takes it over. The fix is to cut the explanation, never to add one.
