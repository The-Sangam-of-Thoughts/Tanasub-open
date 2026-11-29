# G4 explanation: blind reader and judge (host steps M2a, M1, M2b)

You, the host agent, do these steps yourself. No API calls. You write two small JSON files; the gate script checks them.

**Belief.** Readers infer causes, goals and feelings on their own; they cannot supply facts the page never gave. So telling what the reader already has is wasted (cut it), and a link the reader cannot make is a hole (bridge it). Every explanation must be earned for *this* reader.

**Do not read the brief, the angle or the draft file itself.** You are a stranger who has only what the script shows you, in the order it shows it. The order matters: you must predict each gap *before* you see the sentence that fills it, or the test is not blind.

## 1. M2a: predict each gap (blind)

```
python gates/g4_explanation.py <input.json> --plan > g4_predict.json
```

This shows `reader_profile`, `levels` (one plain sentence per topic) and, per chunk, `prev_tail` and `text_with_gaps`: the text with some sentences replaced by `[GAP n]`. The removed sentences are not shown yet.

Read each chunk as this reader. For each `[GAP n]`, write one line: what you would already understand or expect at that point, from the text before it. If you cannot tell, write `cannot tell`. Write them down now:

```json
{"predictions": [{"sentence": 17, "prediction": "the kite does not move"}]}
```

## 2. Unlock the full text

```
python gates/g4_explanation.py <input.json> --plan --predictions predictions.json > g4_read.json
```

If any gap has no prediction, the script refuses (`"stage": "error"` and a `missing` list). Do not guess the missing sentences; go back and predict them blind.

Stage `read` gives, per chunk, the numbered `sentences`, `gaps` (your prediction, the removed sentence, rule candidates, segment type) and `hints` (places plain code suspects a jump), plus `planned_gaps`, `voice_samples` and `user_boundaries`.

## 3. M1: reader's questions (the under pass)

Read `prev_tail` and the full `sentences` once, as this reader. Keep the level sentences in mind ("this reader wants to work gaps out..."). Do not judge style. Do not think about over-explaining.

List every place where you had to stop and ask who, when, where, why or what, or where a word or reference was unknown to you. The `hints` show where to look hard; report only what you truly felt as this reader. For each place:

- `sentence`: the number of the first sentence where you got stuck
- `kind`: `time`, `space`, `character`, `cause`, `goal`, `rule`, `term`, `recap` or `offer`
- `severity_read`: `lost` (I cannot go on sensibly), `strained` (I recovered with effort) or `unsure` (I cannot tell whether a reader like this would know it; do not guess for them)
- `missing`: the one fact you would need, in a few words

`planned_gaps` are held back on purpose. If a confusion is one of them, add its `planned_gap_id`. For each planned gap, say whether you noticed something was being held back (`noticed: true|false`).

## 4. M2b: compare

For each gap, compare **your earlier prediction** with the removed sentence. Do not change the prediction now.

- `same`: the sentence adds nothing your prediction lacked
- `partial`: it adds a little
- `adds`: it brings a new fact, voice or feeling the page needs

Rules for judging:
- If `segment` is `dialogue`, judge it as speech: a character may name their own feeling.
- If it matches the rhythm or diction of the loved `voice_samples`, call it `adds`.
- A stated consequence is not a restatement unless the scene already showed it.

For `same` or `partial`, give `rule_id` (O1 named feeling, O2 stated cause or goal, O3 stated subtext, theme or lesson, O4 "as you know", O5 explained joke or image, O6 repeated explanation, O7 recap, O8 gloss of a known term) and the smallest fix: `cut`, or `rewrite` if the sentence also does other work, with a one-line suggestion that uses no word from `user_boundaries`. Judge only the gaps; the script also accepts other sentences, but do not add them.

## 5. Write the readings file and run the judge pass

```json
{
  "under": [{"sentence": 7, "kind": "cause", "severity_read": "lost",
             "missing": "why he leaves", "planned_gap_id": null}],
  "planned": [{"planned_gap_id": "oq1", "noticed": true}],
  "over": [{"sentence": 17, "prediction": "the kite does not move", "verdict": "same",
            "class": "emotion", "rule_id": "O1",
            "fix": {"action": "cut", "suggestion": "cut; the stuck kite shows it"}}]
}
```

```
python gates/g4_explanation.py <input.json> --readings readings.json
```

The script compares your readings with the brief's intent. Planned gaps are not flagged. Levels from the brief, the genre norm and the audience set the severity. An earlier gate's flag at equal or higher severity on the same span wins. Under-explained jumps come back with a zero-width span at the sentence that needs the bridge. Pass the output on unchanged; do not soften or add flags yourself.
