# Data notes

> This content was generated with AI support (Claude, Anthropic) and subsequently checked and, where necessary, revised by a human. Examine it before use.

## 0.1.0

First version. Data model version 4. The page reads drawings of data model versions 1, 2 and 3 (development versions) and writes version 4 at the first save. No data is deleted.

- Documents: `meta/schema` `{version: 4}`, `gfx/drawing` (unit, ratio, size, background, guides, view, items, `rev`, `by`, `at`), `comments/<comment id>` (see `references/integration.md`, sections 2 to 10).
- Version 1 has no `unit`: the page reads its lengths as px.
- Version 3 adds the item type `group`. Version 4 adds gradient paint for `fill` and `stroke`, and the field `fx` (glow and shadow).
- A page with a higher data model version, or with a `meta/schema` that is not valid, opens read-only. It writes nothing.
- The page writes whole documents. The last write wins.

Pages of development versions (before 0.1.0) that are still open do not see a newer data model version. At their next save, they can drop data that they do not know. Reload such pages, or update them, before you edit the drawing:

- Pages with data model 1 drop `unit`: a mm drawing is then read as px.
- Pages with data model 2 drop the fields that were added after them, for example `view`, `guides`, `rot`, `fill_op`, `stroke_op`, `align`, `join`, `smooth`, `rings` and the `rx` of triangles, polygons and paths.
- In development versions, a `rect` with `rx` more than half its height had elliptical corners. In 0.1.0, the corners are circular, with a radius of at most half of the shorter side.
