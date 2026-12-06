# Mini Graphics Designer

> This content was generated with AI support (Claude, Anthropic) and subsequently checked and, where necessary, revised by a human. Examine it before use.

Mini Graphics Designer is a vector graphics editor in one HTML file. It runs as a claude.ai artifact with a project database, as Mini UI Designer, Mini Code and mini-spice do. The page keeps one drawing in the database: rectangles, ellipses, triangles, polygons, lines, paths, text and nested groups, with gradients, glow and shadow. You draw and edit the items on a canvas, export the drawing as one SVG file, and comment on items for Claude. Claude reads the drawing and the comments, changes the drawing and answers. Mini Graphics Designer is a jelk package (`mini-graphics`).

You can use Mini Graphics Designer in two modes:

- **Browser-only mode.** Open `skill/mini-graphics/assets/index.html` in a browser. The drawing stays in the storage of your browser (`localStorage`), and Claude cannot read it. This mode works now.
- **Claude artifact mode.** Install the skill `/mini-graphics` (see "Install or update"), then type `/mini-graphics new`. The skill publishes the page as an artifact on claude.ai with a project database. Then you and Claude work on the same drawing: Claude reads and writes it, and replies to your comments.

Status: version 0.1.0. The specification is in [docs/specification.md](docs/specification.md). Claude follows [skill/mini-graphics/references/integration.md](skill/mini-graphics/references/integration.md).

## Install or update

Send this prompt to Claude in a chat on claude.ai. The chat must have a shell that can reach GitHub. Use the same prompt for an update of the skill.

```text
Install or update the Claude skill mini-graphics from https://github.com/canotir/mini-graphics-designer.
1. Find the newest release tag vX.Y.Z (no suffix) with git ls-remote. Clone this tag into a new, empty folder. Do not use a branch.
2. Check that skill/mini-graphics/SKILL.md exists and has the line "Jelk-package: mini-graphics@X.Y.Z" with the version of the tag. If not, tell me and stop.
3. Make the file mini-graphics.skill: a ZIP file of the folder skill/mini-graphics, with the folder mini-graphics/ at the top level.
4. Send me the file. Tell me the version and the files in it.
```

Then do these steps:

1. Save the skill from the file card. If the card cannot save skills, download the file and upload it in **Customize > Skills**. If the upload refuses the extension `.skill`, rename the file to `mini-graphics.zip`.
2. Type `/mini-graphics new` to publish a new Mini Graphics Designer page, or `/mini-graphics update` to update your pages. Your drawings stay.

Read `CHANGELOG.md` before an update. A prompt cannot save a skill for you. You always save it yourself.

The skill [jelk](https://github.com/canotir/jelk) shows all your jelk packages and their versions on one page.

## Skill commands

The skill folder is `skill/mini-graphics/`. It contains the skill (`SKILL.md`), the page (`assets/index.html`), the rules for Claude (`references/`) and the page script (`scripts/page_check.py`).

| Command | Function |
|---|---|
| `/mini-graphics new` | Publish a new Mini Graphics Designer page with its database, and write a first draft if you want one |
| `/mini-graphics open` | Show the status of one drawing and continue the work |
| `/mini-graphics list` | List your Mini Graphics Designer pages and their versions, compared with the skill. Changes nothing |
| `/mini-graphics update` | Update your Mini Graphics Designer pages to the version of the skill. Asks before each page. Your drawings stay |
| `/mini-graphics review` | Work on the open comments that wait for Claude, and reply to each |
| `/mini-graphics` | Ask which of the commands above you want |

The skill publishes only its own page, without changes. It updates only pages that are older than the skill, and it asks before each page. The update replaces the page file: changes that you made to the page file yourself are lost. After each publish, the skill compares the page on claude.ai with its own file. `references/integration.md` tells Claude how to read and change a drawing. The skill has no export command: **Export** in the page writes the SVG file.

## Use

Press `?` on the page for the keyboard shortcuts. `Ctrl` is `⌘` on a Mac.

| Keys | Action |
|---|---|
| V R E Y N L P B T | Select, rectangle, ellipse, triangle, polygon, line, path, pencil, text |
| Shift+drag | Square, circle, 45° line; keep the ratio of a resize |
| Enter, double-click | Finish a path; edit a text |
| Backspace (path) | Remove the last point of the path |
| Esc | Cancel a drag (also a draw drag), a path or a stroke; in a group: go up one level; else clear the selection |
| Click the selection again | Rotate handles and rotation center (again: resize handles) |
| Shift+drag a rotate handle | Rotate in steps of 15° |
| Ctrl+A | Select all (of the current level) |
| Ctrl+G, Ctrl+Shift+G | Group, ungroup |
| Del, Backspace | Delete the selection |
| Ctrl+D | Duplicate |
| Ctrl+] Ctrl+[ (with Shift: front, back), Alt+Up, Alt+Down | Forward, backward in the stack |
| Arrows, Shift+arrows | Move a small step, a large step (1 px, 10 px as a round value in the unit) |
| Ctrl+Z; Ctrl+Shift+Z, Ctrl+Y | Undo; redo |
| Space+drag, middle drag | Pan |
| Ctrl+wheel, Ctrl+ + / − | Zoom |
| Ctrl+0 | Zoom 100% |
| G | Show or hide the grid |
| ? | The list of shortcuts |
| Up, Down, Home, End, Right, Left, Enter, Space, F2 (Layers) | Another row; open, close a group row; select; rename |
| Ctrl+Enter (comment field) | Add a comment, send a reply |
| Esc (number field) | Put the old value back and leave the field |

- **Draw tools and swatches** are in the right bar. A new item goes into the group that you are in.
- **Inspect** edits the selection or, with no selection, the drawing: size, unit, ratio, paper size and background. For the selection: position and size with the 3×3 reference point, Rotate by, paint (color, linear or radial gradient), effects (glow, shadow), outline position, corner radius and joins, opacity, Combine and Actions.
- **Layers:** a tree. Drag a row to change the stack order or to move an item into a group. Double-click or `F2` to rename. The eye and lock buttons hide and lock.
- **Groups:** `Ctrl+G` groups, `Ctrl+Shift+G` ungroups. Double-click a group to go into it; `Esc` goes up one level. A bar at the top left of the canvas shows the level.
- **Lock:** a locked item does not change. In Inspect, the check boxes Hidden and Locked unlock it.
- **Guides:** drag from a ruler to add a guide. The Guides panel lists them with position and color. The toolbar shows or hides the grid and the guides, sets the grid step and selects the snap targets (page, objects, grid, guides).
- **Combine** (2 or more closed shapes): Union, Intersect, Front − back, Back − front. **Convex hull** and **Close path** are in Actions.
- **Comments:** **Comment** in the toolbar. Click an item, drag over an area, or click the background for the whole drawing. `Ctrl+Enter` sends. A pin on the canvas shows each open comment. A new comment waits for Claude.
- **Export** writes `drawing.svg`: Copy or Download. In claude.ai, Download can be blocked: then use Copy.
- **Load sample drawing** (Inspect, empty drawing) loads the example poster in mm and fits the view.
- **Problems** lists all data that the page did not accept. A read-only page (an unknown data model version, or a load error) turns off the draw tools and the swatches.
- The editor follows the light or dark setting of your system. The drawing keeps its colors.

## Screenshots

> AI-generated images: Claude made these screenshots with a script, of a page that Claude (AI) made. They show the built-in sample drawing ("Load sample drawing" in Inspect on an empty drawing).

| | |
|---|---|
| ![The sample poster on an A4 landscape page in mm, with guides, in the light theme](docs/screenshots/overview-light.png) | ![The same view in the dark theme](docs/screenshots/overview-dark.png) |
| **Overview, light.** The sample poster: A4 landscape in mm with the ratio √2, guides, gradients, glow, a drop shadow. | **Overview, dark.** The editor follows the dark system setting; the drawing keeps its colors. |
| ![The turned badge selected, with round rotate handles and the rotation center](docs/screenshots/rotate-mode.png) | ![The Comments tab with two comments and their pins on the canvas](docs/screenshots/comments.png) |
| **Rotate mode.** A second click on the selected badge shows the rotate handles and the rotation center. | **Comments.** A comment on an item and a comment on an area, with their pins. |
| ![The Layers tree with the open groups Lighthouse and Lamp room](docs/screenshots/layers.png) | ![The Guides tab with three vertical guides and one horizontal guide](docs/screenshots/guides.png) |
| **Layers.** The lamp in the nested group Lighthouse › Lamp room; the level bar shows where the user is. | **Guides.** The guide lines of the drawing, with position and color. |
| ![The Inspector of the sky with the linear gradient and its stop editor](docs/screenshots/inspector-gradient.png) | |
| **Inspector, gradient.** The linear gradient of the sky with its color stops. | |

To make the screenshots again (Playwright, as for the tests): `python3 docs/make_screenshots.py`. The script opens the page from `file://` in a new browser profile (localStorage mode). It loads the sample and adds two comments through the functions of the page. Then it writes the PNG files to `docs/screenshots/` (1440 × 900).

## Limits

- One drawing for each page. No Bézier curves with editable handles, no SVG import, no Claude changesets.
- At most 5000 items (groups and the items in groups too) and 8 levels of groups. Practical size: up to about 2000 items, all work is smooth. Up to 5000 items, some steps take up to a second.
- Glow and shadow are SVG filters. Some SVG programs do not show them, or show only a part of them.
- Two people who edit the same drawing at the same time: the last write wins.
- Browser-only mode keeps the drawing in the local storage of one browser. Other devices cannot see it. Export the drawing to keep a copy.
- The publish tool makes Claude read the full page file (about 360 KB). A publish uses a large part of the chat context. Start a publish in a new chat.

## Tests

Headless Chromium tests with Playwright (`pip install playwright==1.63.0`, then `playwright install chromium`):

```sh
python3 -m unittest discover -s tests          # all tests
python3 -m unittest discover -s tests -p test_shapes.py   # one file of tests/test_*.py
```

The browser tests use a mock of the artifact database (`tests/helpers.py`). `tests/test_package.py` checks the skill folder, the versions, the skill file and this README without a browser (`python3 tests/test_package.py`).

Last run (2026-12-06, UTC, version 0.1.0): 427 of 427 tests passed. Not tested: the real claude.ai database, touch input, browsers other than Chrome.

## Disclaimer

Mini Graphics Designer is an independent hobby project. It is not affiliated with, sponsored by or endorsed by Anthropic.

## License

MIT. Refer to [LICENSE](LICENSE). The page uses no external code, fonts or images. Refer to [NOTICE.md](NOTICE.md).

## AI disclosure

This content was generated with AI support (Claude, Anthropic) and subsequently checked and, where necessary, revised by a human.

- Claude (Anthropic) wrote most of the specification, the code, the tests and the documentation.
- A human specified the requirements, tested the editor and examined the result.
- Claude made the screenshots automatically with a headless browser. They show the sample drawing. They are not edited.
- Commits with AI support have the trailer `Assisted-by: Claude (Anthropic)`.
- Examine the code and the exported drawings before you use them for important work.
