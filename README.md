# Mini Graphics Designer

> This content was generated with AI support (Claude, Anthropic) and subsequently checked and, where necessary, revised by a human.

A vector graphics editor in one HTML file. It runs as a claude.ai artifact with a project database, like Mini UI Designer, Mini Code and mini-spice. Package name: `mini-graphics`. Status: **0.1.0-dev, first draft**. Not released.

## Objective

Draft, not yet approved by the owner.

- **Problem:** The jelk packages have no tool for simple vector graphics (icons, diagrams, illustrations) that Claude and the user can edit together.
- **Minimal result:** One page `skill/mini-graphics/assets/index.html` in the Mini UI style. The user draws rectangles, ellipses, lines, paths and text (also multi-line); selects, moves, resizes, restacks, duplicates, aligns, hides, locks and deletes them; moves them with the arrow keys; edits their properties and colors (also from swatches); uses a grid with snap; sets the drawing size and background; loads a sample drawing; and exports one SVG file. The data is in the project database (`gfx/drawing`), so Claude can read and write it.
- **Out of scope (first milestone):** the skill `/mini-graphics`, comments, Claude changesets, several drawings, groups, rotation, Bézier curves, gradients, SVG import, tests.

## Use

- Open `skill/mini-graphics/assets/index.html` in a browser. Without the artifact database, the page keeps the drawing in `localStorage`.
- Press `?` on the page for the keyboard shortcuts.

## Data model (version 1, draft)

| Path | Content |
|---|---|
| `meta/schema` | `{ "version": 1 }` |
| `gfx/drawing` | `{ "w": 800, "h": 600, "bg": "#ffffff" or null, "items": [...], "rev": 1, "by": "user" or "claude", "at": "<ISO 8601 UTC>" }` |

All lengths are in px (SVG user units). The first item in `items` is at the back.

| Type | Fields |
|---|---|
| `rect` | `x`, `y`, `w`, `h`, `rx` (optional) |
| `ellipse` | `x`, `y`, `w`, `h` (the bounding box) |
| `line` | `x1`, `y1`, `x2`, `y2` |
| `path` | `pts`: 2 to 2000 points `[x, y]`, `closed`: boolean |
| `text` | `x`, `y` (anchor point on the base line; `anchor` sets if it is the start, middle or end of the text), `text`, `size`, `font` (`sans`, `serif`, `mono`), `weight` (`normal`, `bold`), `anchor` (`start`, `middle`, `end`) |

Fields of all items: `id` (`^[a-z0-9_-]{1,40}$`, unique), `type`, `name` (optional), `hidden`, `locked`, `fill` and `stroke` (hex color or `"none"`), `sw` (stroke width, px), `opacity` (0 to 1). The page validates all data. It leaves out data that it does not know and shows it in the Problems panel.

## Tests

None yet. A manual headless smoke test (draw, move, undo, save, export) ran on 2026-12-05 in Chromium.

## License

MIT. See `LICENSE`.

## AI disclosure

Claude (Anthropic) wrote the code and the documents. The owner examines and approves all changes.
