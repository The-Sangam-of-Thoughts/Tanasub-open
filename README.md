# Tanasub (`v0.2.0`)

**A writing-craft skill for AI agents — built to turn flat, over-explained LLM prose into sharp, voice-true writing.**

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Zero Dependencies](https://img.shields.io/badge/Dependencies-Stdlib%20Only-2ea44f?style=flat-square)
![Tests](https://img.shields.io/badge/Tests-212%20Passing-2ea44f?style=flat-square)
![Benchmark](https://img.shields.io/badge/Blind%20Benchmark-8%2F12%20Wins%20(66.7%25)-6f42c1?style=flat-square)
![Length Control](https://img.shields.io/badge/Length%20Adherence-100%25%20(vs%2058.3%25)-0969da?style=flat-square)

Tanasub does not check grammar. It helps a writer or AI agent find a **fresh, brief-fitting angle**, draft **one scene at a time toward one emotional effect** without gate clutter, and then refine the piece through **sequential, single-gate craft passes** (`G1`–`G6`) with an explainable grade card.

It is built with Indian readers, Indian languages, and Hinglish in mind, and works across stories, chapters, poems and songs, scripts, ads, social posts, essays, and memoir.

---

## Why Use Tanasub?

Unguided LLMs—especially fast, low-reasoning models—typically fail in three predictable ways:
1. **Runaway bloat:** Narrative fiction overshoots target word counts by 30%–60%, padding scenes with filler.
2. **Generic framing:** Stories open with cliché orientation beats, op-eds collapse into balanced platitudes, and endings over-explain the moral.
3. **AI-slop tells:** Repetitive tricolons ("the weight of X, the shadow of Y, the promise of Z"), negative-parallel crutches, and stock closing lines.

**Tanasub fixes this at the workflow level** by separating **pure creative drafting (Layer 1)** from **targeted diagnostic & rewrite passes (Layer 2+)**—so the model writes freely first, then edits with surgical precision.

---

## Benchmark Proof: Where Tanasub Shines

> **Setup:** 12-case paired blind benchmark (`b01`–`b12`) using **Gemini 3.8 Flash (Low, temp 0.7)** for both arms (unguided Baseline vs. Layered Tanasub), scored across **72 blind dual-order judgments** by 3 isolated judge personas with **zero length penalties** (Fleiss' $\kappa = 0.723$, 91.7% position consistency).

<table>
  <tr>
    <td width="25%" align="center">
      <h3>🏆 66.7% Win Rate</h3>
      <b>8 / 12</b> cases won<br/>
      <sub>+2.33 mean · +2.83 median delta</sub>
    </td>
    <td width="25%" align="center">
      <h3>📐 100% On-Target</h3>
      <b>1.5%</b> mean length error<br/>
      <sub>vs. 22.1% error (58.3% pass) baseline</sub>
    </td>
    <td width="25%" align="center">
      <h3>💡 +0.73 Freshness</h3>
      <b>+1.17</b> median angle gain<br/>
      <sub>Largest single craft driver (31.5%)</sub>
    </td>
    <td width="25%" align="center">
      <h3>🌊 +0.61 Flow</h3>
      <b>+1.00</b> median flow gain<br/>
      <sub>57.8% of total gain from angle + flow</sub>
    </td>
  </tr>
</table>

### Standout Wins by Genre

| Domain / Case | Score (Tanasub vs. Baseline) | Delta | Length Control | Why Tanasub Shone |
|---|---:|:---:|---|---|
| **🎭 Hinglish Campus Comedy** (`b06`) | **46.67** vs. 40.67 | **+6.00** | `892w` vs. `886w` *(900w)* | Crisp comic timing and a punchy physical payoff without aftermath explanation. |
| **💌 Second-Chance Romance** (`b02`) | **46.00** vs. 40.67 | **+5.33** | `1,499w` vs. `2,361w` *(1,500w)* | Cut 862 words of baseline padding; every beat served the emotional turn. |
| **📰 Non-Fiction Op-Ed** (`b10`) | **44.33** vs. 39.00 | **+5.33** | `797w` vs. `819w` *(800w)* | Replaced generic "both sides" AI platitudes with a sharp thesis and clean flow. |
| **🚀 Young Readers** (`b11`) | **45.67** vs. 40.33 | **+5.33** | `650w` vs. `642w` *(650w)* | Age-calibrated voice and an imaginative, non-preachy ending beat. |
| **🔍 Cozy Mystery** (`b01`) | **44.00** vs. 39.33 | **+4.67** | `1,179w` vs. `1,911w` *(1,200w)* | Prevented a +59% baseline word-count runaway while tightening clue turns. |
| **🚂 Literary Memoir** (`b07`) | **42.00** vs. 39.00 | **+3.00** | `1,209w` vs. `1,219w` *(1,200w)* | Quiet perceptual resonance without over-explaining grief. |
| **📖 Chapter Continuation** (`b12`) | **41.33** vs. 38.67 | **+2.67** | `1,294w` vs. `1,996w` *(1,300w)* | Checkpoint memory kept plot threads tight across a +54% baseline bloat gap. |
| **🏹 Myth Retelling** (`b04`) | **42.67** vs. 40.33 | **+2.33** | `996w` vs. `1,044w` *(1,000w)* | Fresh maternal POV angle instead of standard textbook retelling. |

<details>
<summary><b>📊 Dimension Breakdown & Honest Limits (Where It's Still Improving)</b></summary>

| Craft Dimension | Mean Delta | Median Delta |
|---|---:|---:|
| `angle_freshness` | **+0.73** | **+1.17** |
| `flow` | **+0.61** | **+1.00** |
| `voice_tone_hold` | **+0.35** | **+0.50** |
| `slop_absence` | **+0.33** | **+0.50** |
| `show_vs_tell` | **+0.30** | **+0.17** |

**Where Baseline Still Edges Out (4/12 cases):**
- **Texture-heavy suspense/speculative (`b03` Spy Thriller `-2.67`, `b09` Cli-Fi `-1.67`):** Tightening passes can over-trim slow-burn sensory atmosphere when lingering dread is part of the genre engine.
- **Short festive ad copy (`b08` Onam Ad `-1.83`):** Pressing for a "punchy closing beat" in 200-word copy can trigger ad-slogan tropes.
- **Strict metered verse (`b05` Ghazal `-0.50`):** Late couplets can drift into abstraction under tight *qafiya/radif* constraints.

</details>

---

## How the Layered Workflow Works

```mermaid
flowchart LR
  L0["<b>Layer 0: Contract</b><br/>Brief Quiz → Angle Ranking<br/>→ Contract & Beats"] --> L1["<b>Layer 1: Pure Draft</b><br/>Brief + Angle + Top 3 Dials<br/><i>No gate clutter</i>"]
  L1 --> PA["<b>Pass A (G1 + G5)</b><br/>Content-aware slop &<br/>word-fit register"]
  PA --> PB["<b>Pass B (G3 + G4)</b><br/>Continuity claims &<br/>blind explanation check"]
  PB --> PC["<b>Pass C (G2 + G6)</b><br/>Blind symbolism, genre<br/>fit & ending beat"]
  PC --> GC["<b>Grade Card & Checkpoint</b><br/>Explainable flags +<br/>.tanasub/ state"]
```

1. **Asks before writing (`brief.py`):** Builds a confirmed brief card (form, genre, audience, language, length, keeps, avoids).
2. **Finds an angle (`angles.py`):** Generates and ranks candidate angles for freshness and fit, locking a controlling image, intended *rasa* (effect), POV, symbols, and banned moves.
3. **Drafts pure (`dials.py`, `guidestones.md`):** Loads only Layer 1 context—guidestones at the top and bottom of the prompt, brief, contract, and top 3 strictest dials—so the model writes naturally.
4. **Checks sequentially (`run.py gates`):** Runs deterministic Python detectors + blind host-agent readings across three focused passes (`G1+G5` $\to$ `G3+G4` $\to$ `G2+G6`) instead of dumping all diagnostics at once.
5. **Shows a grade card (`grade_card.py`):** Explains every flag (what was seen, why it matters, what to try) and respects the writer's keep/undo choices.
6. **Remembers the project (`checkpoint.py`):** Saves brief, contract, story graph, and user edits to `./.tanasub/<project_id>/` for seamless multi-session continuation.

---

## Requirements & Install

- **Python 3.10 or newer** (standard library only)
- **Zero API keys, zero network calls** — every model step is executed by your host agent.

Copy this repository into your agent's skills directory:
- **Claude Code:** `.claude/skills/tanasub/` (project) or `~/.claude/skills/tanasub/` (personal)
- **Other harnesses:** any readable folder; point the agent to [`SKILL.md`](SKILL.md)

Run every command from the skill folder.

---

## Quickstart

Ask your agent to write or revise something:

> Use Tanasub to write a 900-word literary short story about a bus conductor in Kochi who finds a letter that is not for him.

The agent reads [`SKILL.md`](SKILL.md) and drives the CLI tools:

```bash
python tools/run.py subgenres P02          # list subgenres for a genre
python tools/brief.py new                  # start a brief card
python tools/brief.py validate brief.json  # validate before showing it
python tools/angles.py rank --brief brief.json --p2 p2.json --track B p3.json p4.json
python tools/run.py init --brief brief.json --draft draft_v1.md --angle contract.json
python tools/run.py gates <run>            # plain-code passes + host todo list
python tools/run.py finish <run>           # grade card and revision targets
python tools/checkpoint.py save <project_id> checkpoint.json
```

Project state is stored in `./.tanasub/<project_id>/` in the writer's workspace (`python tools/checkpoint.py delete <project_id>` removes it).

---

## Repository Architecture

| Path | What it holds |
|---|---|
| [`SKILL.md`](SKILL.md) | Entry point for host agents: layered workflow, rules, and CLI commands per step |
| [`prompts/`](prompts/) | Focused host step prompts: context, quiz, angles, guidestones, G1–G6, revision |
| [`gates/`](gates/) | Six plain-code gate passes (`G1`–`G6`), per-gate configs, and shared helpers in `common.py` |
| [`tools/`](tools/) | `run.py` (driver), `brief.py`, `angles.py`, `dials.py`, `budget.py`, `grade_card.py`, `checkpoint.py` |
| [`data/`](data/) | Compiled norms, checklists, patterns, dials, and English/Hindi/Hinglish word lists for 15 genres |
| [`tests/`](tests/) | Standard-library `unittest` suite (212 tests) with fixtures |

The design is deliberately split: **scripts do the counting, the host does the reading**. Where judgement is needed, a gate script emits a `todo.json` specifying the exact prompt, read list, and output JSON path.

---

## Tests & Optional RTK Integration

Run the full test suite:
```bash
python -m unittest discover -s tests
```

If your host uses [RTK](https://github.com/rtk-ai/rtk) (`rtk-ai/rtk`) for compact CLI stdout between layers, prefix commands with `rtk`:
```bash
rtk python tools/run.py gates <run>
rtk python tools/run.py finish <run>
rtk python -m unittest discover -s tests
```

Tanasub remains zero-dependency stdlib Python; `rtk` is purely an optional host-side proxy.

---

## Known Limits

- **Thresholds are uncalibrated.** Numeric config values carry `"calibrate": "pending"`, and gates return `pass: null`—flags are diagnostic hints, not pass/fail grades.
- **G1** ships four structural detectors (closing line, orientation opener, negative parallel, content-aware rule of three); mostly-Devanagari drafts are marked `unsupported_script`.
- **G2** counts English candidate symbols and checks blind readings; public-reading research and removal tests are not yet built.
- **G3** covers a subset of continuity checks; repeated quotes anchor to their first occurrence.
- **G4** sentence splitting can break on abbreviations (e.g., `"Mr."`).
- **G5** uses compact hand-built word lists for rare/dated word checks.
- **G6** relies on host answers for most must-haves/clichés; stanza parsing uses a couplet shortcut.
- **Segments.** British single quotes are not parsed as dialogue.
- **Unified MVP gate profile.** G1–G6 use a unified profile across all forms for the MVP; genre-tiered profiles are planned for future releases.

## Licence

No licence has been chosen yet. Until one is added, all rights are reserved.
