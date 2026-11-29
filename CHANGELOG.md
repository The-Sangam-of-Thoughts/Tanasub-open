# Changelog

All notable changes to Tanasub are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions use [Semantic Versioning](https://semver.org/).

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
