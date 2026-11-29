# G6 genre fit: host questions

You (the host) answer G6's judgement questions. The script builds every flag; you never write flags.

## Steps

1. Run `python gates/g6_genre_fit.py input.json`.
2. If `metrics.stage` is `"final"`, stop.
3. Otherwise read the draft, answer every question as below, and write `answers.json`.
4. Run `python gates/g6_genre_fit.py --answers answers.json input.json`. Its output is the final G6 GateOutput.

## Rules for every answer

- Judge presence only: no quality verdicts, fixes or rewrites.
- Every quote must be copied **word for word** from the draft (one short stretch). A quote the script cannot find becomes `cannot_tell`.
- Answer questions in draft order where you can, not list order.
- If unsure, answer `cannot_tell` (or leave it out). Do not guess.
- Any question, of any type, may be answered `{"key": ..., "answer": "not_applicable"}` when it does not apply here (a conditional check whose condition fails, such as "only if the piece is for school"). No flag.

## Question types

Each question has `key`, `type`, `kind` (`must` or `cliche`) and `question`.

**`presence`** (yes/no about the whole draft)
- `answer`: `yes`, `no`, `partly`, `cannot_tell` or `not_applicable`.
- If `yes` or `partly`: `quote` that proves it.
- If `no`: `looked`, one line on where you looked.
- If the question has `second_look: true` and your answer is `no`: read the whole draft again for the nearest thing that does this, even if weak. If you find it, answer `partly` with its quote.
- If the question has `break_check: true` and your answer is `no`: also give `alternative` (`yes` if the draft uses a clear alternative in its place, else `no`) and, if `yes`, `alternative_quote`.
- If `kind` is `cliche` and your answer is `yes` or `partly`: also give `turned` (below).

**`locate`**: same as `presence`, but the quote must be the first place the thing appears. The script works out whether that place is early enough. Do not say "early" or "late" yourself.

**`turned`**: the script found a stock move; the hits are in `quotes`, with surrounding text in `context`. Give `turned`: `yes` if the draft knowingly turns, questions, jokes about or plays with the move, `no` if it uses it straight. If `yes`, give `turned_quote`, the words that show it.

**`break_intent`**: the writer chose to break a convention and the draft leaves it out. Give `alternative`: `yes` if the draft uses a clear alternative in its place, `no` if it is simply left out. If `yes`, give `alternative_quote`.

**`memoir`** (key `"memoir"`): list each concrete personal detail in the draft (a named person, place, date, quoted line or event) that you cannot find in the user's material (`brief.context.facts`, `brief.context.must_include`, the uploads). Do not judge truth. Put these in the top-level `memoir` list, not in `answers`.

## answers.json shape

```json
{
  "answers": [
    {"key": "P02/1.2#M12", "answer": "no", "looked": "last two paragraphs"},
    {"key": "P02/1.2#M1", "answer": "yes", "quote": "The body was found behind the bakery"},
    {"key": "P02/1.2#C3", "turned": "no"},
    {"key": "P02/1.2#C8", "answer": "yes", "quote": "everyone gathered in the hall", "turned": "yes",
     "turned_quote": "nobody, for once, confessed"},
    {"key": "P02/1.2#M7", "alternative": "yes", "alternative_quote": "the letter she never opened"},
    {"key": "P09/1.2#M40", "answer": "not_applicable"}
  ],
  "memoir": [{"quote": "my uncle Ravi", "kind": "person"}]
}
```

`memoir[].kind` is one of `person`, `place`, `date`, `quote`, `event`, `other`.

## How answers become flags (done by the script)

| Your answer | Must-have | Cliché |
|---|---|---|
| `yes` + real quote | present | flagged unless `turned: yes` (real quote) or user-chosen |
| `partly` + real quote | `genre_missing` on that span | as `yes` |
| `no` | `genre_missing`, `span: null`, maybe `fix.anchor`; a deliberate break with `alternative: yes` is not flagged | clean |
| `cannot_tell` or bad quote | listed in `metrics.cannot_tell` | no flag |
| `not_applicable` | no flag | no flag |

A check about form (rhyme, refrain, matla, maqta, volta, metre) is never fixed by cutting: its fix is `ask_user`, and a cliché matching a form choice the user stated (for example their qafiya) is treated as chosen. Severity and the user's `keep` and `break_on_purpose` choices are applied by the script, not by you. Never add a check of your own, and never skip the second run.
