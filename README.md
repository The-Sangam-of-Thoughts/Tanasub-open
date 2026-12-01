<div align="center">

# Tanasub

**A writing-craft skill for AI agents.**
Turns flat, over-explained model prose into focused, voice-true writing.

![Version](https://img.shields.io/badge/version-0.3.0-1f2328?style=flat-square)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/dependencies-stdlib%20only-2ea44f?style=flat-square)
![Tests](https://img.shields.io/badge/tests-214%20passing-2ea44f?style=flat-square)
![Benchmark](https://img.shields.io/badge/blind%20benchmark-8%2F12%20wins-6f42c1?style=flat-square)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue?style=flat-square)](LICENSE)

[Overview](#overview) · [Results](#benchmark-results) · [How it works](#how-it-works) · [Install](#installation) · [Quickstart](#quickstart) · [Limits](#known-limits)

</div>

---

## Overview

Tanasub is not a grammar checker. It is a craft workflow that an AI agent follows to write or revise a piece the way an editor would:

1. **Agree the brief** through a plain-language intake quiz (using your host's native interactive pop-up UI when available) before writing a word.
2. **Find a fresh angle** that fits the brief, then lock it as a contract.
3. **Draft freely**, one scene at a time, toward a single intended effect.
4. **Revise in focused passes**, one pair of checks at a time, delivering a clean draft by default (with the internal grade card shown on request).

It covers short stories, chapters, poems and songs, scripts, advertising copy, social posts, essays and memoir. It is built with Indian readers in mind and handles English, Hindi and Hinglish.

| Property | Detail |
|---|---|
| Runtime | Python 3.10+, standard library only |
| Model calls | None. Every judgement step is performed by the host agent |
| Network access | None |
| Genres covered | 15 genre families with compiled norms, checklists and word lists |
| State | Per-project checkpoints in `./.tanasub/<project_id>/` |

---

## The Problem

Unguided language models, especially fast low-reasoning ones, fail in three predictable ways.

| Failure | What it looks like |
|---|---|
| **Length runaway** | Narrative drafts overshoot the target by 30 to 60 percent, padded with filler scenes |
| **Generic framing** | Orientation openers, "both sides" op-eds, endings that spell out the moral |
| **Stock patterns** | Rhetorical triplets, "not X, but Y" constructions, interchangeable closing lines |

Tanasub addresses these at the workflow level. It separates **drafting** (Layer 1, minimal context) from **diagnosis and revision** (Layer 2, sequential gate passes), so the model writes naturally first and edits with precision afterwards.

---

## Benchmark Results

A paired blind benchmark of 12 cases compared an unguided baseline against the same model using Tanasub.

| Setting | Value |
|---|---|
| Model (both arms) | Gemini 3.8 Flash, low reasoning, temperature 0.7 |
| Cases | 12 (`b01` to `b12`), one per genre or form |
| Judging | 3 isolated judge personas, both presentation orders (AB and BA), 72 judgements |
| Scoring | Five craft dimensions, 10 points each, total out of 50. Length is not scored |
| Agreement | Fleiss' kappa 0.723, position consistency 91.7% |

### Headline figures

| Measure | Tanasub | Baseline |
|---|---:|---:|
| Cases won | **8** | 4 |
| Mean total score (of 50) | **42.67** | 40.33 |
| Median total score (of 50) | **44.0** | 39.0 |
| Drafts within ±15% of target length | **100%** | 58.3% |
| Mean length error | **1.5%** | 22.1% |

### Score difference by case

Tanasub score minus baseline score, mean of three judges.

```mermaid
xychart-beta
  title "Score delta per case (Tanasub minus baseline, out of 50)"
  x-axis ["Comedy", "Romance", "Op-ed", "Young readers", "Mystery", "Memoir", "Chapter", "Myth", "Ghazal", "Cli-fi", "Ad copy", "Thriller"]
  y-axis "Delta" -3 --> 7
  bar [6.00, 5.33, 5.33, 5.33, 4.67, 3.00, 2.67, 2.33, -0.50, -1.67, -1.83, -2.67]
```

| Case | Form | Tanasub | Baseline | Delta | Words (Tanasub / baseline / target) |
|---|---|---:|---:|---:|---|
| `b06` | Hinglish campus comedy | 45.00 | 39.00 | **+6.00** | 892 / 886 / 900 |
| `b02` | Second-chance romance | 44.33 | 39.00 | **+5.33** | 1,499 / 2,361 / 1,500 |
| `b10` | Non-fiction op-ed | 44.33 | 39.00 | **+5.33** | 797 / 819 / 800 |
| `b11` | Young readers | 44.33 | 39.00 | **+5.33** | 650 / 642 / 650 |
| `b01` | Cozy mystery | 43.67 | 39.00 | **+4.67** | 1,179 / 1,911 / 1,200 |
| `b07` | Literary memoir | 41.67 | 38.67 | **+3.00** | 1,209 / 1,219 / 1,200 |
| `b12` | Chapter continuation | 44.67 | 42.00 | **+2.67** | 1,294 / 1,996 / 1,300 |
| `b04` | Myth retelling | 45.00 | 42.67 | **+2.33** | 996 / 1,044 / 1,000 |
| `b05` | Ghazal | 36.50 | 37.00 | -0.50 | 15 / 15 / 14 lines |
| `b09` | Climate fiction | 43.33 | 45.00 | -1.67 | 1,367 / 1,999 / 1,400 |
| `b08` | Festive ad copy | 37.17 | 39.00 | -1.83 | 199 / 199 / 200 |
| `b03` | Spy thriller | 42.00 | 44.67 | -2.67 | 1,237 / 1,602 / 1,200 |

### Where the gain comes from

```mermaid
xychart-beta
  title "Mean gain by craft dimension (out of 10)"
  x-axis ["Angle freshness", "Flow", "Voice and tone", "Slop absence", "Show vs tell"]
  y-axis "Mean delta" 0 --> 1
  bar [0.73, 0.61, 0.35, 0.33, 0.30]
```

| Dimension | Mean delta | Median delta | Share of total gain |
|---|---:|---:|---:|
| Angle freshness | +0.73 | +1.17 | 31.5% |
| Flow | +0.61 | +1.00 | 26.3% |
| Voice and tone hold | +0.35 | +0.50 | 15.1% |
| Slop absence | +0.33 | +0.50 | 14.2% |
| Show vs tell | +0.30 | +0.17 | 12.9% |

### Where the baseline still wins

| Case | Delta | Likely cause |
|---|---:|---|
| Spy thriller (`b03`) | -2.67 | Tightening passes trim slow-burn atmosphere that the genre depends on |
| Festive ad copy (`b08`) | -1.83 | Pushing for a strong closing beat in 200 words invites slogan clichés |
| Climate fiction (`b09`) | -1.67 | Same as the thriller: lingering sensory dread gets cut |
| Ghazal (`b05`) | -0.50 | Later couplets drift into abstraction under strict *qafiya* and *radif* |

These results come from one model, one harness and one date. Tanasub's thresholds are not yet calibrated, so treat the figures as an early signal, not a guarantee.

---

## How It Works

```mermaid
flowchart LR
  subgraph L0["Layer 0: Contract"]
    direction TB
    Q["Brief quiz"] --> A["Angle ranking"] --> C["Contract and beats"]
  end
  subgraph L1["Layer 1: Draft"]
    D["Pure draft<br/>brief + angle + top 3 dials"]
  end
  subgraph L2["Layer 2: Revision passes"]
    direction TB
    PA["Pass A: G1 + G5<br/>slop and word fit"] --> PB["Pass B: G3 + G4<br/>continuity and explanation"] --> PC["Pass C: G2 + G6<br/>symbolism and genre fit"]
  end
  L0 --> L1 --> L2 --> GC["Grade card<br/>and checkpoint"]
```

| Step | Tool | What happens |
|---|---|---|
| Brief | `tools/brief.py` | Runs a plain-language intake quiz (interactive pop-up first) and builds/validates a brief card: form, genre, audience, language, length, what to keep and avoid |
| Angle | `tools/angles.py` | Generates and ranks candidate angles, then locks the controlling image, intended effect (*rasa*), point of view, symbols and banned moves |
| Draft | `tools/dials.py`, `prompts/guidestones.md` | Loads only the brief, the contract, the three strictest dials and the guidestones, so the model writes without diagnostic clutter |
| Check | `tools/run.py gates` | Runs plain-code detectors plus blind host readings across three focused passes |
| Report | `tools/grade_card.py` | Builds an internal grade card explaining every flag (what was seen, why it matters, what to try); kept hidden by default for clean draft delivery, and shown on request |
| Remember | `tools/checkpoint.py` | Saves the brief, contract, story graph and edits so a piece can continue across sessions |

### The six gates

| Gate | Checks for |
|---|---|
| **G1** Slop | Stock closing lines, orientation openers, negative parallels, rhetorical triplets |
| **G2** Symbolism | Whether symbols read as intended, judged by blind readings |
| **G3** Continuity | Facts, names and threads that contradict earlier text |
| **G4** Explanation | Lines that explain what the scene has already shown |
| **G5** Word fit | Register, rare or dated words, Hindi and Hinglish usage |
| **G6** Genre fit | Genre must-haves, clichés and the ending beat |

The design principle is simple: **scripts do the counting, the host does the reading.** Where judgement is needed, a gate writes a `todo.json` naming the exact prompt, the files to read and the output path to fill.

---

## Installation

Requirements: Python 3.10 or newer. No packages, API keys or network access.

Copy this repository into your agent's skills directory.

| Host | Location |
|---|---|
| Claude Code (project) | `.claude/skills/tanasub/` |
| Claude Code (personal) | `~/.claude/skills/tanasub/` |
| Other agent harnesses | Any readable folder. Point the agent at [`SKILL.md`](SKILL.md) |

Run every command from the skill folder.

---

## Quickstart

Ask your agent to write or revise something:

> Use Tanasub to write a 900-word literary short story about a bus conductor in Kochi who finds a letter that is not for him.

The agent reads [`SKILL.md`](SKILL.md) and drives the command-line tools:

```bash
python tools/run.py subgenres P02          # list subgenres for a genre
python tools/brief.py new                  # start a brief card
python tools/brief.py validate brief.json  # validate before showing it
python tools/angles.py rank --brief brief.json --p2 p2.json --track B p3.json p4.json
python tools/run.py init --brief brief.json --draft draft_v1.md --angle contract.json
python tools/run.py gates <run>            # plain-code passes and the host to-do list
python tools/run.py finish <run>           # grade card and revision targets
python tools/checkpoint.py save <project_id> checkpoint.json
```

Project state lives in `./.tanasub/<project_id>/` in the writer's workspace. Remove it with `python tools/checkpoint.py delete <project_id>`.

---

## Repository Layout

```text
Tanasub-open/
├── SKILL.md          Entry point for host agents: workflow, rules, commands per step
├── README.md         Overview, benchmark results, installation and usage guide
├── prompts/          Host step prompts: context, quiz, angles, guidestones, G1–G6, revision
├── gates/            Six plain-code gate passes, per-gate configs, shared helpers
├── tools/            Driver (run.py), brief, angles, dials, budget, grade card, checkpoint
├── data/             Genre norms, checklists, patterns, dials, English/Hindi/Hinglish word lists
├── tests/            Standard-library unittest suite with fixtures
├── CHANGELOG.md      Release history
└── LICENSE           MIT License
```

---

## Testing

```bash
python -m unittest discover -s tests
```

The suite has 214 tests and runs in about 20 seconds.

**Optional:** if your host uses [RTK](https://github.com/rtk-ai/rtk) to compact command output, prefix any command with `rtk`, for example `rtk python tools/run.py gates <run>`. Tanasub itself stays dependency-free.

---

## Known Limits

| Area | Limit |
|---|---|
| Thresholds | Not calibrated. Configs carry `"calibrate": "pending"` and gates return `pass: null`, so flags are hints, not grades |
| Gate profile | One profile is used for every form. Genre-specific profiles are planned |
| G1 | Four structural detectors. Drafts mostly in Devanagari are marked `unsupported_script` |
| G2 | Counts English candidate symbols only. Removal tests are not built yet |
| G3 | Covers a subset of continuity checks. Repeated quotes anchor to their first occurrence |
| G4 | Sentence splitting can break on abbreviations such as "Mr." |
| G5 | Rare and dated word checks use compact hand-built lists |
| G6 | Relies on host answers for most must-haves and clichés. Stanza parsing assumes couplets |
| Dialogue | British single quotes are not parsed as dialogue |

---

## Changelog and Licence

See [`CHANGELOG.md`](CHANGELOG.md) for release history.

Licensed under the [MIT License](LICENSE).
