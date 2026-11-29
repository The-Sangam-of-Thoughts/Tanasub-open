# G5 M1: register and fit judgement (with M2 Hinglish folded in)

You, the host, do this step yourself; no API call.

**When.** Run `python gates/g5_word_fit.py <input>`. If `metrics.m1.needed` is true, do this once per chunk in `metrics.m1.chunks` (draft offsets); else skip it.

## What to believe

A reader trusts a voice that sounds like a person from their own place and time; a word that no one in this audience would say breaks the trust. People mix languages for a reason: the listener, the topic, an emotion, a quotation, or a word with no good equivalent. With no reason, the mix is decoration, and readers who mix naturally hear it.

## What you read

- The chunk text, and each G5 flag inside it: `id`, `span.quote`, `subtype`, `message`, `evidence.refs`, `related_span`.
- Brief: `audience`, `form`, `venue`, `pov`, `pace`; up to 3 short `voice_samples.love` excerpts (~150 words).
- The speaker of a dialogue flag (named in the message; role in the graph).
- `metrics.code_mix` when present.

## What you check

1. **Each candidate** (subtype `register`, `speaker_fit`, a stale kind, `repeat`, `spelling_mix`): does it fit this reader and this speaker? Label it `fits`, `too_formal`, `too_informal`, `dated` or `foreign_to_speaker`. A rare word that is *exactly* right is `fits`. An Indian-English phrase that fits the stated region and speaker is `fits`.
2. **Hinglish** (subtype `tag_edge`, `tag_reuse`, `alternation`, `language_mismatch`): what is the reason for the switch (listener, topic, emotion, no good equivalent, quotation, none)? Would *this speaker* say it? Is the tag word doing work, or sitting at the sentence edge out of habit? Label `natural`, `forced` or `uncertain`. If you cannot hear it with confidence, say `uncertain`: the user's own ear decides.
3. **Flow** (subtype `flow_gap`): does the flagged sentence assume something the reader does not yet know? Label `flow_gap` (give `action` `bridge` or `rewrite` and a `swaps` line) or `flow_ok`.
4. **Scan**: return at most 3 extra spans per chunk whose register clashes with this reader or speaker (a thesaurus word in a casual voice). Use the same labels and give the exact `quote`.
5. For any non-fit label, give at most two swaps with the same meaning, in the register of the text around it. Never use a word from `user_boundaries`, the hate samples or `angle.banned_moves`.

Do not flag LLM-marker words or stock phrases ("tapestry", "delve", "testament to", postcard-India shorthand): G1 owns them. Do not judge offence, religion, caste or community, and route nothing to another reader.

## What you return

One JSON object, saved as a file:

```json
{"verdicts": [
  {"flag_id": "flg_g5_3", "label": "too_formal",
   "reason": "One plain sentence, written as an observation.",
   "swaps": ["start"], "confidence": "high"},
  {"quote": "exact text from the draft", "label": "dated",
   "reason": "…", "swaps": ["…"], "confidence": "mid"}
]}
```

- `flag_id` for a candidate; `quote` (exact draft text, plus `start` if it occurs twice) for a scan span.
- `label`: one of `fits`, `too_formal`, `too_informal`, `dated`, `foreign_to_speaker`, `natural`, `forced`, `uncertain`, `flow_ok`, `flow_gap`.
- `confidence`: `low`, `mid` or `high`. `action` is optional (`bridge`, `rewrite`, `cut`, `swap`).

## How the script uses it

Run `python gates/g5_word_fit.py <input> --m1 <verdicts.json>`. The script:

- drops the flag for `fits`, `natural` and `flow_ok`;
- sets `minor` for `dated`, `foreign_to_speaker` and `forced`, and `info` for `too_formal`, `too_informal` and `uncertain` (numbers in `gates/g5_config.json`, calibrate: pending);
- turns `uncertain` or `confidence: "low"` into `fix.action: "ask_user"`;
- marks confirmed flags `method: "M"` with `evidence.kind: "reading"`;
- adds scan spans it can find in the draft, up to 3 per chunk;
- ignores unknown labels and quotes it cannot find, counting them in `metrics.m1.invalid`.

Candidates you skip stay as D flags.
