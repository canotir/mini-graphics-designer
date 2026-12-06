# Mini Graphics Designer: specification

Version: 0.1.0. Date: 2026-12-06.

> This content was generated with AI support (Claude, Anthropic) and subsequently checked and, where necessary, revised by a human. Examine it before use.

Mini Graphics Designer is a jelk package (`mini-graphics`): an HTML page, a vector graphics editor, for a Claude skill. The page keeps one drawing in the artifact's project database. This document describes the objective, the design decisions, the behaviour of the page and the milestones. `skill/mini-graphics/references/integration.md` contains the data model and the rules that Claude uses in a project. If the two documents do not agree, the code and `references/integration.md` are correct.

## Objective

Approved by the owner on 2026-12-05.

- **Problem:** The jelk packages have no tool for simple vector graphics (icons, diagrams, illustrations) that Claude and the user can edit together.
- **Minimal result:** One page `skill/mini-graphics/assets/index.html` in the Mini UI style. The user draws rectangles, ellipses, lines, paths and text (also multi-line). The user selects, moves, resizes, restacks, duplicates, aligns, hides, locks and deletes them, also with the arrow keys. The user edits their properties and colors (also from swatches) and uses a grid with snap. The user sets the drawing size and background, loads a sample drawing and exports one SVG file. The data is in the project database (`gfx/drawing`), so Claude can read and write it.
- **Extension:** the milestones M2 to M10 (section 7), approved by the owner on 2026-12-05 and 2026-12-06. Each milestone has Playwright tests. Then one example drawing that shows all features.
- **Out of scope:** Claude changesets, several drawings, Bézier curves with editable handles, SVG import.

## Design decisions

Owner decisions of 2026-12-05 and 2026-12-06:

| # | Topic | Decision |
|---|---|---|
| 1 | Angles in the UI | The page shows angles counter-clockwise (as vector editors do): rotation, Rotate by and the angle of a linear gradient. The data keeps angles clockwise on the screen, as SVG. |
| 2 | Corners | A corner radius (`rx`) on rectangles, triangles, polygons and paths. Round or Spiked joins (`join`) change only the sharp corners (radius 0). The outline follows the round shape in all three outline positions. |
| 3 | Combine | Union, intersection, the two differences, convex hull and close path use own code. No library. |
| 4 | Groups | A group has no opacity, no paint, no effect and no angle of its own. These stay on its items. |
| 5 | Turned text | Text turns around its anchor point. Box types turn around the center of their box. |
| 6 | Turned lines and paths | Lines and paths have no `rot`: a turn goes into their points. |
| 7 | New shapes | The draw tools put a new item into the entered group, in front of its items. |
| 8 | Render cache | The page keeps the SVG element of each item while the item stays the same. A render builds only the items that changed. A drag builds only the moved items. |
| 9 | Glow and shadow | Glow and shadow use the whole item: fill and outline. |
| 10 | Lock | One lock rule for all edits: a locked item, or an item in a locked group, does not change. A selected group that is not locked still moves, resizes and turns its locked items (as in Figma). |
| 11 | Export name | The SVG file is always `drawing.svg`. The data model has no title of the drawing. |
| 12 | UI | The layout, controls, cursors and keys follow Mini UI Designer: resizable left and right bars, a vertical icon bar, the Layers tree, guides from the rulers. |
| 13 | Rotate handles | A second click on the selection switches the handles from resize to rotate (as in CorelDRAW). The rotation center is a view aid and is not saved. |

## 1 Goal and scope

Claude and the user edit one vector drawing together. Version 0.1.0 has these functions:

- Draw tools: rectangle, ellipse, triangle, regular polygon, line, path, freehand pencil (smooth paths) and text (also multi-line).
- Select, move, resize, turn, align, restack, duplicate, hide, lock and delete. Nested groups with a Layers tree.
- Outline position (center, inside, outside), corner radius, Round or Spiked joins, fill, outline and item opacity.
- Linear and radial gradients for fill and outline. Glow and drop shadow.
- Union, intersection, front minus back, back minus front, convex hull, close path.
- Drawing units (px, mm, cm, m, in, ft), ratio presets with a ratio lock, paper sizes.
- A grid, rulers, guide lines, a 3×3 reference point, and snapping to the page, objects, grid or guides.
- Comments for Claude on items, areas and the drawing, with replies and "waiting for".
- Undo and redo, a built-in sample drawing, and an SVG export (Copy or Download).
- Database sync, read-only mode for an unknown data model, and a browser-only mode without a database.

Not in version 0.1.0: Claude changesets, several drawings, Bézier curves with editable handles, SVG import, touch input.

## 2 Package

The skill folder is `skill/mini-graphics/`.

| Path in `skill/mini-graphics/` | Content |
|---|---|
| `SKILL.md` | The skill `/mini-graphics`. Line `Jelk-package: mini-graphics@<version>` below the top heading. |
| `assets/index.html` | The page (HTML, CSS and JavaScript in one file). |
| `references/integration.md` | Data model and procedures for Claude. |
| `references/data-notes.md` | Changes of the data format. |
| `scripts/page_check.py` | The page script (the same file in all jelk packages): package, version, SHA-256 and size of the page, a copy for the publish, and the comparison with a published page. |

No other files are in the folder. The installer prompt of the README makes `mini-graphics.skill`: a ZIP file of the folder, with `mini-graphics/` at the top level. `tests/test_package.py` checks the files, the versions, the skill file and the README. The page carries `<meta name="jelk-package" content="mini-graphics@<version>">` in line 6.

## 3 Data model

Data model version 4. The full rules are in `references/integration.md`, sections 2 to 10.

| Path | Content |
|---|---|
| `meta/schema` | `{version: 4}` |
| `gfx/drawing` | Unit, ratio, size, background, guides, view settings and the item tree, with `rev`, `by`, `at` |
| `comments/<c_id>` | One comment with replies |

Item types: `rect`, `ellipse`, `triangle`, `polygon`, `line`, `path`, `text`, `group`.

Safety rules of the page:

- It shows only the types, fields and values of the whitelist. All other data goes to the Problems panel.
- Items that it cannot read stay in the data: each save writes them back.
- Text goes into the DOM as text. The export serializes SVG elements.
- A drawing has at most 5000 items (groups and the items in groups too) and at most 8 levels of groups.

## 4 Page behaviour

### 4.1 Layout of the editor

- Top bar: name, version, mode (artifact, browser, memory), status, the shortcut list and Export.
- Left bar: a vertical icon bar with the panels Inspect, Layers, Guides, Comments and Problems.
- Middle: toolbar (zoom, grid with its step, guides, snapping, undo, redo, comment mode), rulers and the canvas.
- Right bar: the draw tools and the swatches.
- The bars are resizable. The editor follows the light or dark setting of the system; the drawing keeps its colors.

### 4.2 Editing

- A click selects the item of the current level. A double-click on a group goes into it; Esc goes up one level.
- Handles resize the selection. A second click on the selection shows the rotate handles and the rotation center.
- Inspect edits the selection or the drawing: geometry with the reference point, paint, gradients, effects, outline and corners, combine and actions.
- Layers: an ARIA tree with drag to restack and to move items into groups, rename, hide and lock.
- Undo and redo cover all changes of the drawing. The view settings and the open state of Layers rows are not in undo.

### 4.3 Comments

Comment mode: a click on an item, a drag over an area, or a click on the background (the whole drawing). Pins on the canvas. Replies, Resolve, Reopen. A new comment waits for Claude.

### 4.4 Export

Export writes one SVG file, `drawing.svg`, with Copy and Download. Width and height carry the unit (mm and in for m and ft). Groups are `g` elements; gradients, clip paths and filters have ids derived from the item id.

### 4.5 Save and sync

The page saves 400 ms after the last edit, one write at a time, and at once when the page goes to the background. It shows remote changes live. The last write wins.

## 5 Rules for Claude

`references/integration.md` (rules, data model, change of the drawing, comments).

## 6 Skill `/mini-graphics`

Since version 0.1.0. The skill publishes only its own page, without changes, and declares the capabilities `{"db": {"rules": [{"path": "", "read": "view", "write": "owner"}]}, "user": {}}` (the page uses only the database; `user` is declared as in Mini UI Designer).

| Command | Function |
|---|---|
| `/mini-graphics new` | Publish a new page with its database, and write a first draft if the user wants one. |
| `/mini-graphics open` | Show the status of one drawing (unit, size, items by type, groups, open comments for Claude) and continue the work. |
| `/mini-graphics list` | List the pages and their versions, compared with the skill. Change nothing. |
| `/mini-graphics update` | Update older pages to the version of the skill, after the approval of the user. The data stays. |
| `/mini-graphics review` | Work on the open comments that wait for Claude (section 12 of `references/integration.md`). |

The skill writes data only as `references/integration.md` tells (sections 11 and 12): one write at a time, never a lower data model version. There is no export command: the Export dialog of the page writes the SVG file.

## 7 Milestones and tests

| # | Content | State |
|---|---|---|
| M1 | First page: rectangle, ellipse, line, path and text; select, move, resize, restack, duplicate, align, hide, lock, delete; properties and swatches; grid with snap; drawing size and background; sample drawing; SVG export; database sync | done |
| M2 | Drawing units (px, mm, cm, m, in, ft), ratio presets with a ratio lock, paper sizes | done |
| M3 | 3×3 reference point; snapping to the page, objects, grid or guides, or no snapping; grid view with an adjustable step; rulers and guide lines | done |
| M4 | Triangle, regular polygon, freehand pencil | done |
| M4b | UI parity with Mini UI Designer: resizable bars, controls, cursors and usability. A UI/UX reviewer agent checked it | done |
| M4c | Rotation: rotate handles on a second click, a rotation center handle (not saved), `rot` on items; Rotate by | done |
| M5 | Stack order by drag in Layers | done |
| M6 | Fill and stroke opacity; outline on the border, outside or inside; round or spiked corners | done |
| M6b | Corner radius on triangles, polygons and paths; the outline follows the rounded shape; smooth paths; smooth pencil strokes | done |
| M7 | Comments for Claude | done |
| M8 | Union, intersection, front minus back, back minus front, convex hull, close path (own code) | done |
| M9 | Nested groups, `Ctrl+G` and `Ctrl+Shift+G`, Layers tree, double-click into a group; data model version 3 | done |
| M10 | Linear and radial gradients for fill and outline with a stop editor; glow and drop shadow; data model version 4 | done |

Tests: `python3 -m unittest discover -s tests` runs the browser tests with a mock database (Playwright, Chromium). Each milestone added its tests.

### 7.1 Example drawing

The built-in sample, "Lighthouse Point", is a poster on A4 landscape in mm (ratio √2). It shows all item types, corner radius, smooth and open paths, a path with a hole, nested groups, outline positions and joins, opacities, gradients, glow, a drop shadow, a turned item and guides. "Load sample drawing" in Inspect loads it on an empty drawing. It is the source of the README screenshots (`docs/make_screenshots.py`).

### 7.2 Final review

A review of the page in a clean context found UI and code points. All were fixed, with tests:

- UI: one number format for fields, labels and messages, and a rounded SVG export; a banner for items that cannot be read (saves keep them); Hidden and Locked in Inspect; opacity in percent; range messages, revert on blur and Esc in number fields; read-only tools and swatches.
- Code: one lock rule for all edits; a bounded list of own writes; a drag builds only the moved elements; default sizes in the drawing unit; unit changes without float noise; save when the page goes to the background.

Performance, measured in headless Chromium (one test machine; the numbers change from machine to machine). A drag of one rectangle, the time for each pointer move:

| Items in the drawing | Before the final review | After |
|---|---|---|
| 500 | 33 ms | 20 ms |
| 1000 | 47 ms | 20 ms |
| 2000 | 73 ms | 22 ms |
| 5000 | 120 ms | 35 ms |
| 5000, with 300 open comments (pins) | 141 ms | 62 ms |

- At 5000 items, some steps take 0.1 to 0.8 s. These are a full render, a new selection, undo, Select all and the Layers tab. (The Layers tab builds a row for each item.) A drag of all 5000 items takes about 0.25 s for each pointer move.
- Filters cost render time. During a drag on the canvas, the items show without glow and shadow. The effects come back at the end of the drag.
- Practical size: up to about 2000 items, all work is smooth. Up to 5000 items (the limit), the page works, but some steps take up to a second.

## 8 Design notes and open points

- The page is above 100 KB (about 360 KB). The publish tool makes Claude read the full file, so a publish uses a large part of the chat context.
- Not tested: the real claude.ai database, touch input, browsers other than Chrome.
