# Mini Graphics Designer

> This content was generated with AI support (Claude, Anthropic) and subsequently checked and, where necessary, revised by a human.

A vector graphics editor in one HTML file. It runs as a claude.ai artifact with a project database, like Mini UI Designer, Mini Code and mini-spice. Package name: `mini-graphics`. Status: **0.1.0-dev, first draft**. Not released.

## Objective

Approved by the owner on 2026-12-05.

- **Problem:** The jelk packages have no tool for simple vector graphics (icons, diagrams, illustrations) that Claude and the user can edit together.
- **Minimal result:** One page `skill/mini-graphics/assets/index.html` in the Mini UI style. The user draws rectangles, ellipses, lines, paths and text (also multi-line); selects, moves, resizes, restacks, duplicates, aligns, hides, locks and deletes them; moves them with the arrow keys; edits their properties and colors (also from swatches); uses a grid with snap; sets the drawing size and background; loads a sample drawing; and exports one SVG file. The data is in the project database (`gfx/drawing`), so Claude can read and write it.
- **Extension (approved by the owner on 2026-12-05), one milestone each, each with Playwright tests:**
  - M2: drawing units (px, mm, cm, m, in, ft), ratio presets with a ratio lock, paper sizes.
  - M3: a 3×3 reference point; snapping to the page, objects, grid or guides, or no snapping; grid view on and off with an adjustable step; rulers and guide lines (as in Mini UI Designer).
  - M4: triangle, regular polygon, freehand pencil.
  - M4b: UI parity with Mini UI Designer: resizable left and right panels, and controls, cursors and usability as in Mini UI. A dedicated UI/UX reviewer agent checks it.
  - M4c: rotation. A second click on the selection switches its handles from resize to rotate (as in CorelDRAW). The rotation center is a handle that the user drags; it is a view aid and is not saved. Items store the angle as `rot`.
  - M5: stack order by drag in Layers.
  - M6: outline and opacity: fill and stroke opacity; outline on the border, outside or inside (closed shapes); round or spiked (miter) corners.
  - M7: comments for Claude (as in the other mini-* pages).
  - M8: union, intersection, front minus back, back minus front, convex hull, close path (own implementation, no library).
- **Out of scope:** the skill `/mini-graphics` (a later milestone), Claude changesets, several drawings, groups, Bézier curves, gradients, SVG import.

## Use

- Open `skill/mini-graphics/assets/index.html` in a browser. Without the artifact database, the page keeps the drawing in `localStorage`.
- Press `?` on the page for the keyboard shortcuts.

## Data model (version 2, draft)

| Path | Content |
|---|---|
| `meta/schema` | `{ "version": 2 }`. The page reads version 1 and writes version 2 at the first save. A higher version opens the page read-only. |
| `gfx/drawing` | `{ "unit": "mm", "ratio": "A", "w": 297, "h": 210, "bg": "#ffffff" or null, "items": [...], "rev": 1, "by": "user" or "claude", "at": "<ISO 8601 UTC>" }` |

- `unit`: `px`, `mm`, `cm`, `m`, `in` or `ft` (default `px`, as in version 1). All lengths of the drawing and its items are in this unit (1 SVG user unit = 1 drawing unit). CSS defines 1 in = 96 px.
- `guides` (optional): guide lines, part of undo: `{ "x": [{ "pos": 400, "color": "cyan" }], "y": [...] }`. `x` guides are vertical lines at `pos` from the left; `y` guides are horizontal lines from the top. `pos` is in the drawing unit. `color` (optional): `cyan` (default), `magenta`, `green`, `orange`, `purple`, `red`. Maximum 50 on each axis; doubles are left out. New guides take the six colors in turn (as in Mini UI Designer).
- `view` (optional): view settings, not part of undo: `{ "grid": true, "guides": true, "grid_px": 37.8, "snap": { "page": true, "objects": true, "grid": false, "guides": true } }`. `grid` and `guides` show the grid and the guides (hidden guides do not snap). `grid_px` is the grid step in CSS px (real size); a unit change sets a round step in the new unit. `snap` selects the snap targets. Page and item lines snap at 8 screen px or less, and they win over the grid; without such a line, grid snapping rounds to the grid. A write without `view` (for example by Claude) keeps the view of the page. The view is shared by all who edit the drawing. An older 0.1.0-dev page shows `view` and `guides` as unknown fields and drops them at its next save (⚠️ the guides are then lost) (the data model is not released yet, so the version stays 2).
- `ratio`: the lock of long side to short side: `free`, `1:1`, `4:3`, `3:2`, `16:9` or `A` (√2, ISO 216).
- The SVG export writes `width` and `height` with the unit; SVG has no m and ft, so the export uses mm and in for them.
- Limits are in real size, so they are the same in all units: drawing width and height 0.1 to 400 000 px (about 105 m), coordinates up to 4 000 000 px. Numbers keep 14 significant digits.
- ⚠️ A page of version 0.1.0-dev with data model 1 that is still open does not know `unit`. If it saves after a newer page, it drops `unit`, and a mm drawing is then read as px. Reload old pages after an update.
- The first item in `items` is at the back.

| Type | Fields |
|---|---|
| `rect` | `x`, `y`, `w`, `h`, `rx` (optional) |
| `ellipse` | `x`, `y`, `w`, `h` (the bounding box) |
| `triangle` | `x`, `y`, `w`, `h` (the box; the tip is at the top center) |
| `polygon` | `x`, `y`, `w`, `h` (the box), `n`: 3 to 64 sides. A regular polygon in the ellipse of the box; the first corner is at the top. |
| `line` | `x1`, `y1`, `x2`, `y2` |
| `path` | `pts`: 2 to 2000 points `[x, y]`, `closed`: boolean. The pencil makes a path: the Ramer-Douglas-Peucker method keeps the points that are more than 1.5 screen px from the segment between kept points. A long stroke that ends near its start is closed and filled. The polygon box is the box of its ellipse: for an odd `n` the visible shape does not reach the bottom of the box. |
| `text` | `x`, `y` (anchor point on the base line; `anchor` sets if it is the start, middle or end of the text), `text`, `size`, `font` (`sans`, `serif`, `mono`), `weight` (`normal`, `bold`), `anchor` (`start`, `middle`, `end`) |

Fields of all items: `id` (`^[a-z0-9_-]{1,40}$`, unique), `type`, `name` (optional), `hidden`, `locked`, `fill` and `stroke` (hex color or `"none"`), `sw` (stroke width, drawing units), `opacity` (0 to 1), `rot` (optional, degrees from -360 to 360, stored from -180 to below 180 in steps of 0.01; clockwise on the screen, as in SVG; 0 is left out). The center of the turn is the anchor point `x`, `y` for `text` and the center of the box for the other types. Lines and paths have no `rot`: a turn changes their points (a `rot` in the data is moved into the points). The SVG export writes `rot` as `transform="rotate(rot cx cy)"`. The page shows angles counter-clockwise (as vector editors do). For one turned item, X, Y, W and H in Inspect are of its own (unturned) box. ⚠️ An older 0.1.0-dev page drops `rot` at its next save. Hex colors can have an alpha (`#rrggbbaa`). The color picker of the page has no alpha: a color from the picker keeps the alpha of the current color.

Outline and opacity fields (optional, all items unless stated):

- `fill_op` and `stroke_op`: the opacity of the fill and of the outline, 0 to 1 (SVG `fill-opacity` and `stroke-opacity`). 1 is the default and is left out. `opacity` applies to the full item on top of them.
- `align`: the position of the outline on closed shapes (`rect`, `ellipse`, `triangle`, `polygon`, `path` with `closed: true`): `center` (default, left out; half inside and half outside the edge), `inside` or `outside`. SVG has no outline position. The page draws the outline at double width and cuts it with a clip path. In the export, the item is then a group with the item id; the clip path has the id `<item id>.clip`. `inside` keeps the part in the shape. `outside` keeps the part out of the shape (a large rectangle with the shape as a hole, `clip-rule="evenodd"`); the outline is under the fill, so the full fill shows, and it goes 0.5 screen px under the filled shape (0.5 px at 100 % in the export), so that a sloped edge has no light seam. The clip path also cuts the hit area. Item ids have no `.`, so these ids are unique in one file. ⚠️ If two exported SVG files go inline in one HTML page, the same ids can occur two times. On lines, open paths and text, `align` is a problem and is left out. An open path loses its `align`. The box of the item (selection, snapping, alignment) is the box of the shape: an outline extends past it (half the width at `center`, the full width at `outside`).
- `join`: the corners of the outline, `round` or `miter` (the page shows "Spiked"). Only for `rect`, `triangle`, `polygon`, `path` and `text`: an ellipse and a line have no corners, so `join` on them is a problem and is left out. If `join` is not there, each type keeps its corners from before: `rect` and `text` have `miter`, `triangle`, `polygon` and `path` have `round`. The default of the type is left out. `miter` writes `stroke-miterlimit="4"`: corners sharper than about 29° get a flat end. At `inside`, `join` changes only the corners that point into the shape (of a closed path): a corner that points out is always sharp at the inner edge of the outline.
- ⚠️ An older 0.1.0-dev page drops these fields at its next save.

The page validates all data. It leaves out data that it does not know and shows it in the Problems panel.

## Tests

Headless Chromium tests with Playwright (dev dependency `playwright==1.63.0`, then `playwright install chromium`):

```
python3 -m unittest discover -s tests
```

`tests/helpers.py` has a mock of the artifact database. Not tested: the real claude.ai database, touch input, Firefox and Safari.

## License

MIT. See `LICENSE`. Outside resources and their licenses: see `NOTICE.md` (the page uses none; the tests use Playwright, Apache-2.0).

## AI disclosure

Claude (Anthropic) wrote the code and the documents. The owner examines and approves all changes.
