# G3 continuity: extract what the draft says (M step)

You, the host agent, do this step yourself. No API call. Then run:
`python gates/g3_continuity.py <input.json> --claims claims.json`

## Why

A ledger is useful only if it records what the text says, not what it probably means; plain code then checks it against the story graph. Write down only what the draft states or shows. Do not infer, correct, complete or judge. In memoir, never fill a gap the user left.

## Read first

- The draft text, `brief.pov`, `brief.tense`, `brief.context.facts`, `brief.genre.break_on_purpose`.
- `input.graph`: reuse its node ids for anything already in it.
- `angle.open_questions`: refer to them as `"angle:1"`, `"angle:2"` (1-based).

## Rules

1. **Quote every item.** Copy a short exact phrase from the draft (5 to 20 words). No quote, no item: code drops quotes it cannot find.
2. **Ids.** Give each new item a short `ref` (`e1`, `v1`, `f1`, `r1`, `q1`, `c1`). Point at things by `ref` or by an existing graph id.
3. **Names.** If a name is clearly a graph entity, set `resolves_to`. If it might be an existing one (nickname, honorific, kin term, other script), list the ids in `possible_same_as` and leave `resolves_to` null. Do not decide. Two people in one scene are two people.
4. **Who says it.** `stance`: `narrated` (the narrator), `said_by` (a character says it; set `by`), `believed_by`, `rumour`, `hypothetical`. Record the statement, not whether it is true.
5. **Frame.** `present`, `flashback`, `dream`, `told` or `vision`, on events and facts.
6. **Change, not a second value.** If something changes (dies, moves, ages, buys, learns), put it in the event's `changes`. A death is `{"slot": "alive", "to": "false"}`.
7. **Slots.** Set `"single_valued": true` on a fact that can hold only one value at a time (which hand is burned, how long an exile lasts). Use: `name`, `age`, `birth_year`, `alive`, `eye_colour`, `hair`, `height`, `build`, `handedness`, `injury`, `occupation`, `home`, `marital_status`, `kin:<relation>`, `owns:<object>`, `location`, `language`, `speech_habit`, `price`, `quantity`, `date`, or `other:<phrase>`.
8. **Knowledge.** When a character `learns`, `uses` or `states` information, say how they could know it: `witnessed`, `told_by` (set `via`), `inferred` or `unknown`. In `fact`, cite the fact being known (a graph fact id, a brief fact ref, or a `facts` ref), never a `said_by` fact for the line itself. If the graph or brief says they do not know it and the draft shows no learning, use `unknown`.
9. **Rules of the world.** Record limits the text states (a magic cost, a tech limit, a law of the setting) with short `forbids` tags and an optional `budget` (`{"n": 3}`). For each event that uses a rule, add a `rule_uses` item with the event's action `tags` and `direction`: `fits`, `against` or `unclear`.
10. **Open questions.** `questions_planted`: a mystery, a lingered-on object, a threat or promise. `questions_paid`: where one is answered, with its id.
11. **Claims (ads and marketing).** Any number, superlative, comparison, benefit, price, time limit or testimonial about a product. Give `topic_key` (a short stable key like `bill_saving`) and `proof_mentioned` if the text cites one.
12. **Brief facts.** For each `brief.context.facts` line about a character, place or rule, add a `brief_facts` item quoting that line (not the draft), so chapters are checked against it.
13. Empty lists are fine. Never pad.

## Output: write `claims.json`

```json
{
  "chunk": 1,
  "entities": [{"ref": "e1", "kind": "character", "name_as_written": "Asha",
                "resolves_to": "nod_asha", "possible_same_as": [], "quote": "Asha pushed the gate"}],
  "events": [{"ref": "v1", "summary": "Ravi dies", "participants": ["e2"], "frame": "present",
              "tags": ["death"], "changes": [{"subject": "e2", "slot": "alive", "to": "false"}],
              "quote": "Ravi died that winter"}],
  "facts": [{"ref": "f1", "subject": "nod_asha", "slot": "eye_colour", "value": "green",
             "stance": "narrated", "by": null, "frame": "present", "holds_from": null,
             "quote": "her green eyes"}],
  "brief_facts": [{"ref": "b1", "subject": "nod_meera", "slot": "injury", "value": "burned left hand",
                   "single_valued": true, "quote": "Meera burned her left hand"}],
  "knowledge": [{"character": "e1", "kind": "uses", "fact": "nod_fact_code", "how": "unknown",
                 "via": null, "quote": "she typed the code at once"}],
  "rules": [{"ref": "r1", "text": "No boat crosses after dark", "forbids": ["cross_river_night"],
             "budget": null, "scope": "the river", "quote": "No boat crosses after dark"}],
  "rule_uses": [{"rule": "r1", "event": "v2", "tags": ["cross_river_night"],
                 "direction": "against", "quote": "they rowed out under the stars"}],
  "questions_planted": [{"ref": "q1", "text": "Who left the letter?", "qkind": "mystery",
                         "quote": "a letter with no name on it"}],
  "questions_paid": [{"question": "q1", "how": "Meera admits it", "quote": "I left it, Meera said"}],
  "claims": [{"ref": "c1", "text": "Cuts your power bill by 40%", "ctype": "number", "value": "40%",
              "modality": "cuts", "topic_key": "bill_saving", "valid_until": null,
              "proof_mentioned": null, "quote": "cuts your power bill by 40%"}]
}
```

## After the script runs

Show the flags in plain words. A flag is an observation; the user may say a change was intended (`keep`). Legal flags are information only. The staged `graph_updates` are committed with `python tools/checkpoint.py commit-staged <project_id> <g3_output.json>` only for the draft version the user accepts.
