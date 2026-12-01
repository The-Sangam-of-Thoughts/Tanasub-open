# Changelog

All notable changes to Tanasub are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions use [Semantic Versioning](https://semver.org/).

## [0.3.0] - 2026-12-01

Plain-language intake quiz rewrite, clearer brief helper messages, and MIT licensing.

### Changed

- **Plain-language intake quiz (`prompts/quiz.md`):**
  - Rewrote all quiz rounds, genre core questions (`P01`–`P15`), intensity prompts, and brief-card guidance in everyday English with concrete examples, removing craft jargon (such as *rasa*, *POV*, *lean*, *code-mix*, and internal field/key names) from user-facing text while preserving exact mapping to the `brief.json` schema.
  - Instructed hosts to keep craft jargon and internal codes hidden from the user across questions, options, and the summary card.
- **Clearer brief helper labels & validation messages (`tools/brief.py`):**
  - Replaced raw type/checklist tags with plain labels (`must-have (genre core)`, `cliche to avoid/twist (genre core)`, etc.) and clearer validation hints.
- **Host workflow alignment (`SKILL.md`):**
  - Clarified that the grade card is built internally and shown only if the user asks, matching §Grade card and revision.
  - Added a §P1 reminder to keep internal codes (`B1`, `B2`, `GenreRef`, `x.0`) hidden from the user and follow the plain-language wording in `prompts/quiz.md`.
- **Documentation & licensing (`README.md`):**
  - Updated version (`0.3.0`) and test (`214 passing`) badges, added the MIT License badge and `LICENSE` / `README.md` entries in the repository layout, documented the plain-language interactive quiz and clean draft delivery, and updated the licence section to link `LICENSE`.

### Tests

- Test suite expanded to **214** passing standard-library `unittest` tests.

## [0.2.1] - 2026-12-01

Quiz UX improvements and cleaner end-of-generation delivery.

### Added

- Added MIT `LICENSE` file.

### Changed

- **Native pop-up quiz & plain-language options (`SKILL.md`, `prompts/quiz.md`):**
  - Instructed host agents to use their harness's native interactive quiz/question pop-up UI first, falling back to plain-text numbered rounds only when no interactive pop-up tool is available.
  - Added plain-English explanations for every quiz option so beginners and non-writers understand what each choice means.
- **Clean draft delivery (`SKILL.md`, `prompts/revision.md`):**
  - Hid the end-of-generation grade card from user output by default (delivering the finished piece cleanly, while keeping `tools/grade_card.py` and `targets.json` active internally for the revision loop and on explicit user request).
- `README.md` restructured: benchmark charts, a gate overview table, a repository layout and a known-limits table.

### Fixed

- `README.md` per-case benchmark scores now match the benchmark results. The 0.2.0 README showed incorrect absolute scores for seven cases; the deltas, win count and headline figures were already correct.

## [0.2.0] - 2026-11-30

Layered workflow, content-aware slop detection, and calibrated ending guidance.

### Changed

- **Layered execution flow (`SKILL.md`, `prompts/context.md`, `prompts/revision.md`):**
  - Separated **Layer 0** (brief confirmation, angle ranking, contract & beats), **Layer 1** (pure creative drafting with minimal context: brief, contract, top 3 strictest dials, and guidestones — zero gate clutter), and **Layer 2+** (sequential single-gate rewrite passes: Pass A `G1 + G5`, Pass B `G3 + G4`, Pass C `G2 + G6`).
- **Content-aware G1 slop detection (`gates/g1_slop.py`, `gates/g1_config.json`, `tests/test_g1_slop.py`):**
  - Improved `rule_of_three` detection to filter content-bearing enumerations, dialogue cadence, and technical lists, reducing false-positive flags while preserving rhetorical AI-slop detection.
- **Calibrated ending & climax guidance (`prompts/guidestones.md`, `prompts/angles.md`):**
  - Added distinct ending examples pairing punchy climactic beats for thriller/comedy/ad tracks with quiet perceptual resonance for memoir/literary pieces.
- **Documentation & RTK (`README.md`):**
  - Documented optional host-side `rtk` CLI stdout compression, unified MVP gate profile limit, and 12-case paired blind benchmark highlights (`8/12` wins, `100%` length adherence).

### Tests

- Test suite expanded to **212** passing standard-library `unittest` tests.

## [0.1.0] - 2026-11-29

First public release.

### Added

- `SKILL.md` entry point: rules, the 12 guidestones, and the full flow from intake quiz to checkpoint.
- Intake quiz and brief-card validation (`prompts/quiz.md`, `tools/brief.py`).
- Angle generation and ranking, angle contract and beats (`prompts/angles.md`, `tools/angles.py`).
- Drafting context layout with guidestones placement and dial resolution (`prompts/guidestones.md`, `tools/dials.py`, `tools/budget.py`).
- Six review gates:
  - G1 AI-slop patterns
  - G2 symbolism
  - G3 continuity
  - G4 explanation
  - G5 word fit
  - G6 genre fit
- Grade card and revision targets, with at most two automatic revision loops (`tools/grade_card.py`, `prompts/revision.md`).
- Per-project checkpoint store for continuing a piece across sessions (`tools/checkpoint.py`).
- 15 genre packages' data compiled into `data/`: patterns, norms, checklists and dials, plus hand-built word lists for English, Hindi and Hinglish.
- Test suite: 210 standard-library `unittest` tests with fixtures.

### Notes

- No thresholds are calibrated yet. Every config is marked `"calibrate": "pending"` and no gate returns pass or fail.
- Python 3.10+, standard library only. No network or model calls from any script.
