---
name: tanasub
description: Use when writing or revising a creative, marketing or non-fiction piece (story, chapter, poem or song, script, ad, post, essay, memoir) and the user wants craft feedback, not a grammar check. Built with Indian readers, languages and Hinglish in mind.
---

# Tanasub

Tanasub is a writing-craft skill. It does not fix grammar. It helps the user find an angle that is fresh and fits, drafts toward one effect, then checks the draft with six gates (G1 to G6) and builds an internal grade card that teaches as it flags (shown only if the user asks). The skill is a set of Python scripts plus prompt files. **The scripts make no model or network calls; you, the host, do every judgement step yourself by following a file in `prompts/`.** Run every command from this folder. Python 3.10+, standard library only.

**The 12 guidestones (beliefs, not rules).** 1 The reader is a co-author. 2 One effect rules the piece. 3 Fresh first, then fitting. 4 Every explanation is earned. 5 Specific beats general. 6 Every promise is kept. 7 A symbol means one thing until the story changes it on purpose. 8 Trouble makes the story. 9 Sound like a person from this place and time. 10 The writer's voice, not the model's. 11 Ask before assuming. 12 Less, but truer. The full block with reasons and examples is in `prompts/guidestones.md`; read it before you draft.

## Rules you hold the whole time

- **The user's boundaries win.** Their `user_boundaries`, hate samples, `genre.keep` / `break_on_purpose`, and anything they say "keep this" about override every gate, dial and suggestion. Add no boundary of your own.
- **Ask about the writing, never the writer** (no name, age, school, contact or identity).
- **Memoir invents nothing without permission.** For memoir, autofiction, personal essay or the user's real life, never invent a person, date, place, quote, memory or event unless `brief.permissions.invent_personal_detail` is true, and then only in `permissions.parts_allowed`. If a fix needs a new personal detail, ask. "You decide" never grants it.
- **Comedy coaches first.** Ask "Coach your own jokes first, or write jokes now?" In coach mode the draft is the user's (`--origin user`): never rewrite their jokes or lines; suggest or ask.
- **Legal notes never block.** A legal point (ad claims, real names, emblems, privacy) is information only. Its message ends "⚖️ Verify with CA/lawyer". It never stops a run and never causes a revert.
- **No sensitivity layer.** Tanasub has no religion, caste, community or minors' content checks and routes nothing to a "community reader". Your own policies as the host apply as they always do.
- **Never apply a fix silently.** Every change is listed on the card and can be undone. Show flags as observations, not verdicts. Never tell the user a text "sounds AI-written".
- **When unsure of a word in a language** (a Hindi term, a Hinglish switch, a regional usage), say you are unsure and let the user's ear decide. Do not guess.
- **Ask before assuming.** Write nothing until the brief card is confirmed. Choose for the user only when they type "you decide".

## The flow

Keep a project folder per piece (default `./.tanasub/<project_id>/`). Save every JSON you write there. Load a prompt file only when you reach its step.

### P0. Model and context (every session)
Read `prompts/context.md`. Find your model id and window (never guess a window), then run `python tools/budget.py ...` as it says. Show its notes once. If `ok` is false, work in parts.

### P1. Intake quiz
Read `prompts/quiz.md` and follow it round by round.
- **Interactive pop-up first:** Always use your harness's native interactive quiz / multiple-choice pop-up tool (e.g., `ask_question`, `AskUserQuestion`, or equivalent) for every quiz round and the brief confirmation screen. Fall back to plain-text numbered questions **only** if no interactive pop-up tool exists.
- **Plain language only:** Keep internal codes (`B1`, `B2`, `GenreRef`, `x.0`, JSON keys, and craft jargon) hidden from the user. Always use the plain-language wording in `prompts/quiz.md` and silently map the user's picks to the schema.
- **B1 subgenre:** list choices with `python tools/run.py subgenres <Pxx>`. It skips the `x.0` entries (notes such as "What the genre is"), which are not subgenres; never offer them.
- **B2 keep / break:** `python tools/brief.py checklist <GenreRef>`.
- Build the card from `python tools/brief.py new`, check it with `python tools/brief.py validate brief.json`, fix every error, show it on one screen and wait for **Looks right**. Then set `confirmed: true`.
- If a hate sample is a long passage, the first `run.py gates` lists the G1 M1 step (`prompts/g1-slop.md` §A). Show kept patterns to the user; store only the ones they accept in the checkpoint's `g1_user_patterns`.

### P2 to P6. Angles and beats
Read `prompts/angles.md`. Pick the track from `brief.form` (`prompts/revision.md` §1: A short, B medium, C long). After each step, write its JSON and check it:
- P2, P3: `python tools/angles.py check <step.json> --brief brief.json [--p2 p2.json] [--track A|B|C]`
- P4: `python tools/angles.py rank --brief brief.json --p2 p2.json --track <T> p3.json p4.json`. Show what it returns. The user picks, mixes or asks for more.
- P5: `python tools/angles.py contract --brief brief.json p2.json p5.json > contract.json`. Any `brief_update` or `symbols_to_confirm` goes back to the user first.
### P6 to Layer 0 wrap-up
- P6 (Tracks B and C): `python tools/angles.py beats --brief brief.json --contract contract.json p6.json`. On Track C, show the beats for approval.

Fix every `error:` line and re-check. On a fork (several short variants or openings), run only G1 and G5 on each: `python gates/g1_slop.py variant.md` and `python gates/g5_word_fit.py variant.md`.

**Layer 0 (Intake & Contract) complete:** confirm `brief.json` + `contract.json` (+ `p6.json` beats for Tracks B/C), save them to `./.tanasub/<project_id>/`, and clear working clutter (quiz scratch and rejected fork notes) before drafting.

### Layer 1: Pure Draft Generation (`draft_v1.md`)
Load **only** Layer 1 context — do **not** put gate prompts, gate diagnostics, or all 12 guidestones into the generation window:
1. Run `python tools/dials.py brief.json` and take only the **top 3 strictest dials** (plus their examples from `prompts/guidestones.md`).
2. Lay out the context as `prompts/context.md` §3 specifies: **top** the strictest dial lines and short guidestones reminder; **middle** `brief.json`, `contract.json` (+ `p6.json` beats if Track B/C), checkpoint facts and uploads; **bottom** `<hold>` with `angle.banned_moves`, `angle.rasa`, `brief.pov`, `brief.tense`, and the task.
3. Generate `draft_v1.md` freely in one clean pass. In coach mode, the user's text is `draft_v1.md`; do not write one.

### Layer 2+: Sequential Single-Gate Rewrite Passes (`draft_v2.md` → `draft_v4.md`)
Never dump all six gates' diagnostics into a single prompt. Run gates and rewrite **sequentially** across three focused passes (read `prompts/revision.md` before Pass A):

1. **Pass A — Slop & Register (G1 + G5):**
   - `python tools/run.py init --brief brief.json --draft draft_v1.md [--angle contract.json] [--checkpoint checkpoint.json] [--origin model|user|mixed]`
   - `python tools/run.py gates <run_A>` → complete only the G1 (`prompts/g1-slop.md` §B → `g1_host_flags.json`) and G5 (`prompts/g5-word-fit.md` → `g5_verdicts.json`) steps in `todo.json`.
   - Rewrite only the flagged G1/G5 spans → `draft_v2.md`.
2. **Pass B — Continuity & Explanation (G3 + G4):**
   - `python tools/run.py init --brief brief.json --draft draft_v2.md --prior <run_A> [--angle contract.json] [--checkpoint checkpoint.json] [--origin ...]`
   - `python tools/run.py gates <run_B>` → complete only the G3 (`prompts/g3-continuity.md` → `g3_claims.json`) and G4 (`prompts/g4-explanation.md` → `g4_readings.json`) steps in `todo.json`.
   - Rewrite only the flagged G3/G4 spans → `draft_v3.md`.
3. **Pass C — Symbolism & Genre/Climax Fit (G2 + G6):**
   - `python tools/run.py init --brief brief.json --draft draft_v3.md --prior <run_B> [--angle contract.json] [--checkpoint checkpoint.json] [--origin ...]`
   - `python tools/run.py gates <run_C>` → complete only the G2 (`prompts/g2-symbolism.md` → `g2_readings.json`) and G6 (`prompts/g6-genre-fit.md` → `g6_answers.json`) steps in `todo.json`.
   - Rewrite only the flagged G2/G6 spans → `draft_v4.md`.
   - Run `python tools/run.py finish <run_C> [--lang <the user's language>]` to save the internal grade card and any remaining revision targets.

| Pass | Gate | Prompt | You write |
|---|---|---|---|
| A | G1 host checks | `prompts/g1-slop.md` §B | `g1_host_flags.json` (`{"flags": []}` if none) |
| A | G5 register | `prompts/g5-word-fit.md` | `g5_verdicts.json` |
| B | G3 continuity | `prompts/g3-continuity.md` | `g3_claims.json` |
| B | G4 explanation | `prompts/g4-explanation.md` | `g4_readings.json` |
| C | G2 symbols | `prompts/g2-symbolism.md` | `g2_readings.json` |
| C | G6 genre fit | `prompts/g6-genre-fit.md` | `g6_answers.json` |

G2 and G4 ask you to read **blind**: do not look at the brief, angle or intent until the prompt says so. You probably wrote the draft, so you are not a fresh reader: if your host lets you start a sub-agent or a fresh context, give each G2 and G4 step to one, with only the files in `read`, and copy back its JSON. Quote the draft word for word; the scripts drop quotes they cannot find. A gate whose host step you skipped shows as plain-code only (G1, G5, G4) or "could not run" (G3, G2, G6). If the card says translate, translate it, keeping quoted spans and the ⚖️ line exact.

### Grade card and revision (at most 2 automatic loops)
Read `prompts/revision.md` before the first loop.
- Targets are flagged spans only (minor or major with an automatic fix). `info`, legal, `ask_user` and whole-piece flags go to the card, never the loop.
- Rewrite one cluster at a time, changing only what fixes it. Keep facts, POV, tense, voice and length. Apply the memoir guard (§4) to every patch and log it to `revision_log.json`.
- Each loop is a new run on the patched draft: `run.py init ... --draft <next_draft.md> --prior <last run>` (carries G1's flagged families, version + 1), then `gates`, the listed host steps, `finish --loops <n>`. Stop after 2 loops, or sooner by the stop rules in §2.
- To show what the loop changed, copy the old flags into the last run's `out_G*.json` with `status` `fixed`, `reverted` or `protected_by_user`, then `python tools/run.py finish <run> --loops <n> --card-only`.
- **Deliver the finished piece cleanly:** Do **not** display or print the grade card to the user at the end of generation. Surface `ask_user` questions or `legal` notes briefly in plain text only when needed, and show the grade card only if the user explicitly asks for it. The user may keep any span, ask for a different angle, or edit by hand. Their notes start a new draft version with a fresh 2-loop budget; scene or piece rewrites happen only on their notes, after a change plan they confirm.

### Checkpoint (end of session)
When the user accepts a draft:
- First save with `python tools/checkpoint.py save <project_id> checkpoint.json` (leave `graph` out; the store keeps the committed one): brief, angle, `symbol_record` (G2's `writes.symbol_updates`), open questions, G1's `metrics.ledger_entry` in `g1_ledger`, accepted `g1_user_patterns`, keep decisions, the user's own edits as `voice_samples.user`, and `model` from P0.
- Then `python tools/checkpoint.py commit-staged <project_id> <run>/out_G3.json` (only the accepted version's G3 output) to merge the story graph.
- Next session: `python tools/checkpoint.py load <project_id>`, re-show permissions ("Last time you said I may invent: … Still true?"), and pass `--checkpoint` to `run.py init`. The user can delete a project with `python tools/checkpoint.py delete <project_id>`: it removes the whole project folder (checkpoint, runs and your JSON files) and cannot be undone, so confirm first.

## Not calibrated yet

Every threshold, weight and severity cut-off is a placeholder (`"calibrate": "pending"` in each config). No gate returns pass or fail (`pass: null`), so every row reads "NOT YET CALIBRATED". If the user asks to see the grade card, say this: flags are hints to look at, not grades. Rate flags compare against a placeholder baseline, and the G5 word lists are small and hand-built.

---

<guidestones_reminder>
1. Leave the feeling for the reader to find.
2. Every part serves one effect.
3. New first, then right for this brief.
4. Explain only what the reader cannot work out.
5. One exact detail beats a general description.
6. Pay off what you set up, or leave it open on purpose.
7. A symbol keeps one meaning unless the story changes it.
8. Real trouble, a late turn, a felt cost.
9. Words a real person here and now would use.
10. Your voice, not the model's.
11. Ask before assuming.
12. Cut what does no job.
</guidestones_reminder>
