# CLAUDE.md – mini-graphics

Read this file before you start a task. It contains the rules for agents in this repository.

## Overview
mini-graphics is a jelk package: Mini Graphics Designer, a vector graphics editor in one HTML file. The page stores one drawing (an item tree with groups, gradients and effects) and the comments for Claude in the project database of a claude.ai artifact. The skill `/mini-graphics` publishes, lists and updates the pages and works on the comments.

## Structure
- `skill/mini-graphics/`: the skill folder. Put no other files into it.
  - `assets/index.html`: the full page (HTML, CSS and JavaScript).
  - `references/integration.md`: data model and procedures for Claude in a project. `references/data-notes.md`: changes of the data format.
  - `SKILL.md`: the skill `/mini-graphics` (commands `new`, `open`, `list`, `update`, `review`).
  - `scripts/page_check.py`: the page script. It is the same file in all jelk packages. Do not change it here.
- `tests/`: browser tests (`test_*.py`), the database mock (`helpers.py`) and the package checks (`test_package.py`: skill folder, versions, skill file, README).
- `docs/specification.md`: the specification. `docs/make_screenshots.py`: the screenshot script. `docs/screenshots/`: the pictures in the README.

## Hardware
None.

## Commands
- Run: open `skill/mini-graphics/assets/index.html` in a browser (browser-only mode, no database).
- Browser tests: `python3 -m unittest discover -s tests`, or one file with `-p test_<name>.py` (need Playwright for Python 1.63.0 and its Chromium). The full run takes several minutes.
- Package checks (no browser): `python3 tests/test_package.py`.
- Screenshots: `python3 docs/make_screenshots.py`.
- Build: none. The skill file `mini-graphics.skill` is a ZIP file of the folder `skill/mini-graphics`, with the folder `mini-graphics/` at the top level. The installer prompt in the README makes it from the newest release tag. Do not put it into the repository.

## Tools
- Languages: HTML, CSS, JavaScript (no framework, no build step), Python 3 for tests (standard library and Playwright only).
- Formatter and linter: none at this time.
- Tests: the Python unittest files in `tests/`.
- Branch model: `main` plus `dev`. Work on `dev`.
- Version scheme: Semantic Versioning (MAJOR.MINOR.PATCH), tags `vX.Y.Z`.

## Project rules
- Keep the page in one file. Do not add external code, fonts or images.
- Write all data from the database as text or attributes, never as HTML. The SVG export serializes SVG elements.
- Keep the items that the page cannot read: each save writes them back.
- After a change of the page, run `python3 docs/make_screenshots.py` and examine the pictures before you commit them.
- Do not put artifact IDs, links or personal data into the repository.
- Change `references/integration.md` and `docs/specification.md` when you change the data model or the behaviour of the page. Add an entry to `references/data-notes.md` for each change of the data format.
- Write the documents in ASD-STE100 English. Each document starts with the AI note.

## Release
The version number is in these locations. Change all of them for each release.

| File | Location | Example |
|------|----------|---------|
| `skill/mini-graphics/assets/index.html` | `<meta name="jelk-package" content="mini-graphics@…">` (line 6), `<meta name="mini-graphics-version">` (line 7), the header comment (line 10) and `const APP_VERSION` | `mini-graphics@0.2.0` |
| `skill/mini-graphics/SKILL.md` | Line `Jelk-package: mini-graphics@…`. Change it for each release, also if the skill did not change. | `Jelk-package: mini-graphics@0.2.0` |
| `skill/mini-graphics/references/integration.md` | Line `Version: …` | `Version: 0.2.0.` |
| `skill/mini-graphics/references/data-notes.md` | Heading of the version | `## 0.2.0` |
| `CHANGELOG.md` | New heading at the top | `## 0.2.0 – 2026-12-06` |
| `README.md` | Line `Status: version …` | `version 0.2.0` |
| `docs/specification.md` | Line `Version: …` | `Version: 0.2.0.` |

On the `dev` branch, the versions can have the suffix `-dev` (for example `0.2.0-dev`). For a release, remove the suffix before you merge into `main`. The installer prompt uses only release tags, so it never installs a branch.

The installer prompt in the README has no version number: it takes the newest release tag.

Procedure:

1. Change the version in all locations in the table.
2. Make sure that the commands in `skill/mini-graphics/SKILL.md` and in the section "Skill commands" of `README.md` agree. `tests/test_package.py` checks this and the versions.
3. To find old version numbers, run `grep -rn "0\.1\.0" README.md skill docs` (use the old version).
4. Run all tests (`python3 -m unittest discover -s tests`). Update the line "Last run" in the README. Commit. Get approval, then push.
5. The owner creates the release and the tag on GitHub, with the target `main`. The tag must point to the commit that contains the new version numbers. The git proxy of Claude sessions blocks tag pushes.

## Deviations
- This repository has no GLOBAL_AGENTS.md and no separate AGENTS.md. All agent rules are in this file, as in Mini UI Designer, Mini Code and mini-spice.
- `docs/screenshots/*.png` are generated binary files in the repository (7 files, about 1.8 MB together). Reason: the owner wants screenshots in the README. Mini UI Designer keeps each file under 250 KB. Here some files are larger (up to about 285 KB), because the gradients of the sample drawing compress badly in PNG.
- `skill/mini-graphics/assets/index.html` is above 100 KB (about 360 KB). The publish tool makes Claude read the full file. Mini UI Designer and Mini Code have the same limit.
- The page contains the URL `www.w3.org`: the SVG namespace `http://www.w3.org/2000/svg`. It is an identifier for `createElementNS` and the exported SVG; the page loads nothing from it.
