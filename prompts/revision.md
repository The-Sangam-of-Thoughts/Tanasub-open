# Revision loop and iteration flow

You (the host) do the M steps; scripts check. Load only the current layer/pass context (`prompts/context.md` §3).

## 1. Iteration flow: angle → opening → draft

Pick the track from `brief.form`; the user may move up or down one.

| Track | Pieces | Fork 1 | Fork 2 | Fork 3 |
|---|---|---|---|---|
| A, short | tagline, post, short poem | 5 full variants, each on a different angle | user picks one; 3 variations of it | gates → card |
| B, medium | ad script, short story, essay | 3 angles, one line plus one sample paragraph each | 2–3 openings in the chosen angle | full draft → gates → loop → card → notes |
| C, long | chapter, episode, campaign instalment | 3 angles, or "continue the saved contract?" if continuing | beat outline for approval | full draft → gates → loop → card → notes |

Fork rules:
- Options at a fork differ in `operator` (angles) or first image or move (openings); retry a clash once, then show what you have and say so.
- At most five options, shown whole, each with one line on how it differs from the obvious take. Keep rejected ones so going back is free.
- The user may pick, mix, ask for more or go back. "You decide" counts only if typed; the card then says "chosen by the model at your request".
- Forks 1 and 2 run only G1 and G5; all gates run on the full draft.

## 2. Sequential gate passes and the automatic loop (at most 2 loops)

Never dump all six gates' diagnostics into one prompt. After Layer 1 produces `draft_v1.md`, run gates and rewrite **sequentially** across three focused passes:

- **Pass A (Slop & Register — G1 + G5):** `run.py init` on `draft_v1.md` → `run.py gates` → complete G1 + G5 host steps → target and rewrite only G1/G5 flagged spans → `draft_v2.md`.
- **Pass B (Continuity & Explanation — G3 + G4):** `run.py init --prior <run_A>` on `draft_v2.md` → `run.py gates` → complete G3 + G4 host steps (G4 blind) → target and rewrite only G3/G4 flagged spans → `draft_v3.md`.
- **Pass C (Symbolism & Genre/Climax Fit — G2 + G6):** `run.py init --prior <run_B>` on `draft_v3.md` → `run.py gates` → complete G2 + G6 host steps (G2 blind) → target and rewrite only G2/G6 flagged spans → `draft_v4.md` → `run.py finish <run_C> [--lang <lang>]` to save `card.json`, `card.md`, and `targets.json` internally.

Within each pass (or any follow-up loop, capped at 2 loops total per user-approved draft version):

1. Save each gate's output (`out_G1.json` …) and run `python tools/grade_card.py targets out_G1.json … --origin <draft.origin> --mode <coach|write>` (add `--skill-spans spans.json` for a mixed draft). Targets are flagged spans only: minor or major, an automatic fix action, not superseded, fixed, reverted or on a kept span. `info`, `legal`, `ask_user` and whole-piece flags go to the card, never the loop.
   **No automatic loop on the user's own text or in comedy coach mode; those flags go on the card as coaching notes.** For a mixed draft, only spans the skill wrote are looped.
2. **Cluster.** Overlapping targets form one cluster, widened to sentence boundaries (full stop or danda ।). Nearby but separate spans stay apart. A G3 `related_span` joins its cluster, so both ends of a contradiction are fixed together.
3. **Winner.** Inside a cluster: a user note beats any flag, then higher severity, then the earlier gate (G1, G5, G3, G2, G4, G6). The winner's fix drives the rewrite; the others (`also_keep_in_mind`) are constraints.
4. **Rewrite one cluster at a time.** Read the cluster, one paragraph either side (read only), the winner's message and belief, the constraints, the angle contract, `brief.pov`, `tense`, `explain_level`, three love samples and graph facts first seen in the span. Change only what fixes the problem; keep facts, POV, tense, voice and length (a cut is always fine). Do not swap a banned phrase for its nearest cousin. Write:
   ```json
   { "cluster_id": "…", "replacement": "…", "kind": "replace | delete | needs_user",
     "needs_user": "what you would need to know", "changed_note": "one line for the card" }
   ```
   A `needs_user` result is not applied; its question goes on the card.
5. **Apply** patches end to start; re-anchor other spans by `quote`, and re-run a gate rather than guess if a quote changed.
6. **Check (R5).** Re-run G1 and G5 every loop; a model gate only if it had a flag in this loop or a patch touched a graph node's `first_seen` or a symbol arc (then G3 and G2 on the whole piece). Accept a patch only if:
   1. the winner flag is gone from the patch window (cluster plus one sentence each side);
   2. no new minor or major flag appears in the window;
   3. no new major flag appears anywhere;
   4. the length stays close and every fact first seen in the span is still there;
   5. the memoir guard passes (section 4).
7. **Mark the flags.** In the gate outputs you will pass to the card:
   - accepted → copy the old flag in with `"status": "fixed"`;
   - failed → restore the old text and set `"status": "reverted"` (the card says "tried, did not hold");
   - user said "keep this" → `"status": "protected_by_user"`. The flag stays on the card and is never sent to a loop again.
   Reverted flags are not returned as targets again. In loop 2 only, you may re-add one by hand if its patch failed because it caused a lower-severity flag from an earlier gate, with that flag as a constraint.
8. **Stop** at the first of: no targets left; 2 loops used; no progress (nothing accepted, or fewer fixes than new flags; if this happens in loop 1, skip loop 2); the cost or time budget is reached; every remaining target sits in a cluster that was already reverted once. Never ask yourself "is this better now?". The gates decide.

Then run `python tools/grade_card.py out_G1.json … --loops N --lang <language the user types in>` (or `python tools/run.py finish <run> --loops N --lang <lang> --card-only` after marking flags in `out_G*.json`) to drive `targets.json` and save `card.md`/`card.json` internally. **Do not** display or print the grade card to the user at the end of generation. Instead, deliver the finished piece cleanly; only surface `ask_user` or `legal` notes briefly in plain text if needed, and show the grade card only if the user explicitly asks for it (if `translate` is true when showing it, translate it while keeping quoted spans and the ⚖️ line exact). Every applied change is recorded in the card; the user can undo any one if they ask.

## 3. After the user's notes

- User notes start a **new run**: a new `run_id` and draft version (`python tools/run.py init --brief ... --draft ... --prior <prev>`). The 2-loop budget **resets** for each new draft version made from user notes.
- Turn each note into a `RevisionTarget` with `origin: "user_note"`, the exact quote it is about, `intent` (`fix`, `cut`, `expand`, `change_tone`, `keep`, `question`, `direction`) and `scope` (`span`, `scene`, `piece`). Do not add notes the user did not write. If a note matches no sentence, ask which one; never guess.
- `keep` → protect the span (step 7). `question` → answer, no edit. Span-scope notes join the loop as clusters and beat any flag.
- **Scene and piece rewrites happen only on user notes, never in the automatic loop.** For a piece-scope note or `direction` ("make it sadder"), check it against `angle.rasa`, `banned_moves` and `pov`; on a clash, ask whether to change the angle. Otherwise write a change plan and wait for the user to confirm it:
  ```json
  { "target_id": "…", "scenes": [{ "span": {…}, "change": "one line", "keeps": ["…"] }],
    "risks": ["…"], "questions_for_user": ["…"], "est_clusters": 0 }
  ```
  Then rewrite scene by scene as clusters (step 4) and re-run the gates; say this costs more.
- Text the user typed is their own words: it goes to `checkpoint.voice_samples.user`; flags on it are shown, never looped.

## 4. Memoir guard (R5.6) and the decision record

Applies when `brief.form` is memoir, autofiction, personal essay, or the brief marks first-person real events.

- Never invent a memory of the user's life. New proper nouns, dates, numbers, relationships ("my uncle"), quoted speech or first-person events in a replacement that appear nowhere in the draft, `brief.context.facts` or `brief.context.uploads` are **candidate inventions**.
- `permissions.parts_allowed` lists the **kinds** of invention the user picked in the quiz: small details (a colour, a street, a smell), changed names or merged people, reordered or compressed events, an invented memory or conversation, exaggeration. A candidate passes only if `invent_personal_detail` is true **and** its kind is one the user picked. An empty list allows nothing. An invented conversation needs that exact choice, not "small details".
- When unsure, reject and ask. If a fix needs a new personal detail, return `needs_user`.
- Write one decision record per patch to `revision_log.json`:
  ```json
  { "run_id": "…", "loop": 1, "cluster_id": "…", "flag_ids": ["…"],
    "kind": "replace | delete | needs_user", "accepted": true, "reason": "R5 check that failed, or ok",
    "memoir": { "applies": true, "candidates": ["my uncle", "1998"],
                "invent_personal_detail": false, "kinds": ["new memory"], "kind_allowed": false,
                "decision": "rejected | accepted | not_applicable" } }
  ```

No check here looks at religion, caste, community or minors' content. Legal notes are shown, never block and never cause a revert.
