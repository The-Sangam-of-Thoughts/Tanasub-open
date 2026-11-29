# Tanasub

Tanasub is a writing-craft skill for AI agents. It does not check grammar. It helps a writer find an angle that is fresh and fits the brief, draft toward one effect, then reviews the draft with six gates and returns a grade card that explains every flag.

It is built with Indian readers, Indian languages and Hinglish in mind, and it works for stories, chapters, poems and songs, scripts, ads, social posts, essays and memoir.

## What it does

1. **Asks before writing.** A short intake quiz builds a brief card: form, genre, audience, language, length, things to keep and things to avoid. Nothing is drafted until the writer confirms the card.
2. **Finds an angle.** It generates candidate angles, ranks them for freshness and fit, then turns the chosen one into a contract: the controlling image, the intended feeling, the point of view, the symbols, the moves it must not make.
3. **Drafts toward one effect.** Guidance is placed at the top and bottom of the drafting context, where a model reads best.
4. **Checks the draft.** Six gates look at AI-slop patterns, symbolism, continuity, explanation, word fit and genre fit. Deterministic checks run in plain Python; judgement steps are done by the host agent from short prompt files.
5. **Shows a grade card.** Each flag names what was seen, why it matters and what to try, and the writer can keep or undo any change. At most two automatic revision loops follow.
6. **Remembers the project.** A checkpoint stores the brief, the angle, the story graph and the writer's own edits, so a later session continues instead of starting over.

## Requirements

- Python 3.10 or newer
- Standard library only
- No API keys, no network calls. Every model step is done by the host agent.

## Install

Copy this folder into your agent's skills directory.

- **Claude Code:** `.claude/skills/tanasub/` (project) or `~/.claude/skills/tanasub/` (personal)
- **Other harnesses:** any folder the agent can read; point the agent at `SKILL.md`

Run every command from the skill folder.

## Quickstart

Ask the agent to write or revise something, for example:

> Use Tanasub to write a 900-word literary short story about a bus conductor in Kochi who finds a letter that is not for him.

The agent reads `SKILL.md` and follows the flow:

```
python tools/run.py subgenres P02          # list subgenres for a genre
python tools/brief.py new                  # start a brief card
python tools/brief.py validate brief.json  # check it before showing it
python tools/angles.py rank --brief brief.json --p2 p2.json --track B p3.json p4.json
python tools/run.py init --brief brief.json --draft draft.md --angle contract.json
python tools/run.py gates <run>            # plain-code passes + the host's todo list
python tools/run.py finish <run>           # grade card and revision targets
python tools/checkpoint.py save <project_id> checkpoint.json
```

Project state is written to `./.tanasub/<project_id>/` in the writer's working folder. `python tools/checkpoint.py delete <project_id>` removes it.

## Architecture

| Path | What it holds |
|---|---|
| `SKILL.md` | The entry point the host agent reads: rules, flow, and which prompt and command to use at each step |
| `prompts/` | One file per host step: context, quiz, angles, guidestones, the six gate prompts, revision |
| `gates/` | The six plain-code gate passes (G1–G6), one `g*_config.json` each, plus shared helpers in `common.py` |
| `tools/` | `run.py` (driver), `brief.py` (brief card), `angles.py` (angle checks), `dials.py`, `budget.py`, `grade_card.py`, `checkpoint.py` |
| `data/` | Genre patterns, norms, checklists, dials and word lists used by the gates |
| `tests/` | Standard-library `unittest` suite with fixtures |

The design is deliberately split: **scripts do the counting**, **the host does the reading**. A gate script never calls a model. Where judgement is needed, the script writes a `todo.json` naming the prompt to read, the files to read, and the JSON file to write.

## Tests

```
python -m unittest discover -s tests
```

## Known limits

- **Thresholds are not calibrated.** Every number in a config is a starting value marked `"calibrate": "pending"`, and no gate returns pass or fail (`pass: null`). Flags are hints to look at, not grades.
- **G1** ships four structural detectors (closing line, orientation opener, negative parallel, rule of three). Patterns without a quoted phrase are host checks. Rate flags compare against a placeholder baseline. Mostly-Devanagari drafts are marked `unsupported_script`.
- **G2** counts candidate symbols and checks the host's blind readings. Public-reading research, the removal test and graph updates are not built. Candidate counting is English-only.
- **G3** covers a subset of continuity checks; a repeated quote anchors to its first occurrence.
- **G4** splits sentences with a heuristic that breaks on abbreviations such as "Mr."; over- and under-explanation verdicts depend on the host's blind readings.
- **G5** uses small hand-built word lists, so rare-word and dated-word checks miss a lot.
- **G6** needs a host answer for nearly every must-have and cliché; questions past the host-question cap are reported as not run. Stanza parsing is a couplet shortcut.
- **Segments.** British single quotes are not read as dialogue.
- **Skipped host steps.** If a host step is skipped, G3, G2 and G6 report "could not run"; G1, G5 and G4 report their plain-code result only.

## Licence

No licence has been chosen yet. Until one is added, all rights are reserved.
