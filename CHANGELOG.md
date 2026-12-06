# Changelog

> This content was generated with AI support (Claude, Anthropic) and subsequently checked and, where necessary, revised by a human. Examine it before use.

## 0.1.0 – 2026-12-06

The first release. It contains the milestones M1 to M10, the example drawing and the fixes of the final review, and the skill `/mini-graphics`.

### Added

- The skill `/mini-graphics` (`skill/mini-graphics/SKILL.md`) with the commands `new`, `open`, `list`, `update` and `review`, the page script `scripts/page_check.py` (the same file as in the other jelk packages), and the installer prompt in the README. Package checks in `tests/test_package.py`.
- Vector graphics editor in one HTML file (`skill/mini-graphics/assets/index.html`). Runs as a claude.ai artifact with a project database, or in a browser with `localStorage`.
- Data model version 4 (`skill/mini-graphics/references/integration.md`): `meta/schema`, `gfx/drawing`, `comments/<id>`. The page reads versions 1 to 3 and writes version 4 at the first save. Whitelist validation of all data, a Problems panel, and items that cannot be read stay in the data. Read-only mode for an unknown data model version.
- Draw tools: rectangle, ellipse, triangle, regular polygon, line, path, freehand pencil (smooth paths) and text (also multi-line).
- Editing: select, move, resize, restack, duplicate, align, hide, lock and delete, also with the keyboard. Undo and redo. One lock rule for all edits.
- Rotation: rotate handles on a second click, a rotation center handle, Rotate by. Angles show counter-clockwise.
- Drawing: units (px, mm, cm, m, in, ft), ratio presets with a ratio lock, paper sizes, background. One number format for all fields and messages.
- View: zoom and pan, grid with an adjustable step, rulers, guide lines with colors and a Guides panel, a 3×3 reference point, snapping to the page, objects, grid or guides.
- Appearance: fill, outline and item opacity; outline on the border, inside or outside; corner radius on rectangles, triangles, polygons and paths; Round or Spiked joins; smooth paths.
- Gradients and effects: linear and radial gradients for fill and outline with a stop editor; glow and drop shadow (SVG filters).
- Combine (own code, no library): union, intersection, front minus back, back minus front, convex hull, close path. Paths with holes (`rings`).
- Groups: nested groups (up to 8 levels), `Ctrl+G` and `Ctrl+Shift+G`, double-click into a group, a level bar. Layers as an ARIA tree with drag, rename, hide and lock.
- Comments for Claude on items, areas and the whole drawing: pins, replies, Resolve, Reopen, "waiting for", comment mode.
- Editor layout as in Mini UI Designer: resizable bars, a vertical icon bar, light and dark mode that follow the system setting, a shortcut list (`?`).
- SVG export (`drawing.svg`) with Copy and Download.
- The example drawing "Lighthouse Point" ("Load sample drawing") and the README screenshots (`docs/make_screenshots.py`).
- Save 400 ms after the last edit and when the page goes to the background. A render builds only the items that changed.
- Browser tests with Playwright and a database mock (`tests/`).
- Documents: `README.md`, `CHANGELOG.md`, `CLAUDE.md`, `NOTICE.md`, `docs/specification.md`, `references/integration.md`, `references/data-notes.md`.
