"""M8: union, intersection, front minus back, back minus front, convex hull, close path; paths with rings."""
import json
import math
import unittest
import xml.etree.ElementTree as ET

from helpers import PageTest
from test_outline import RED, BLUE, WHITE, SVG, png_pixels

CURVE_TOL_PX = 0.05   # CURVE_TOL_PX of the page: the largest distance between a sampled curve and the true curve
PAINT = "fill: '#0000ff', stroke: 'none', sw: 0, opacity: 1"
RANDOM_PAIRS = 200
SAMPLES = 40          # random sample points for each random pair
AREA_TOL = 1e-6       # relative: areas of polygons with grid coordinates are exact up to float noise
# Points that are not on the snap grid (turned shapes) move by up to half a grid step (about 1e-4 px here): the area of
# a shape with a border of about 1000 px can change by 1000 x 0.5e-4 px².
SNAP_AREA_TOL = 0.05


# The winding number of a point for a list of rings (a ring counter-clockwise in math orientation counts +1), for checks
# in the page. It is part of the tests, not of the page.
WINDING_JS = r"""(() => { window.windingAt = (rings, x, y) => {
  let w = 0;
  for (const r of rings) for (let i = 0; i < r.length; i++) {
    const a = r[i], b = r[(i + 1) % r.length], s = (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0]);
    if (a[1] <= y) { if (b[1] > y && s > 0) w++; } else if (b[1] <= y && s < 0) w--;
  }
  return w;
}; })()"""
BUDGET_S = 2          # a too complex operation stops within this time


def rect(id, x, y, w, h, extra=''):
    return "{id: '%s', type: 'rect', x: %r, y: %r, w: %r, h: %r, %s%s}" % (id, x, y, w, h, PAINT, extra)


def shoelace(ring):
    return sum(ring[i][0] * ring[(i + 1) % len(ring)][1] - ring[(i + 1) % len(ring)][0] * ring[i][1] for i in range(len(ring))) / 2


def area_of(item):
    """The area of a path with rings under the even-odd rule: rings that are holes have the opposite turn."""
    return sum(shoelace(r) for r in [item['pts']] + item.get('rings', []))


def lens(r, d):
    """The overlap area of two circles with radius r at distance d."""
    return 2 * r * r * math.acos(d / (2 * r)) - d / 2 * math.sqrt(4 * r * r - d * d)


class Boolean(PageTest):
    def setUp(self):
        self.open()
        self.js("setZoom(1)")
        self.js(WINDING_JS)

    def put(self, *items, sel=None):
        self.js("change(() => { D.items = [%s]; sel = %s; })" % (', '.join(items), json.dumps(sel or [])))

    def items(self):
        return self.js("D.items")

    def run_op(self, op, ids):
        self.js("sel = %s; render(); combine(%r)" % (json.dumps(ids), op))
        return self.items()

    def op_area(self, items, op, ids=None):
        """Puts the items, runs op on them (all items by default) and returns (result items, area of the result path)."""
        self.put(*items)
        ids = ids or self.js("D.items.map(it => it.id)")
        out = self.run_op(op, ids)
        self.assertEqual(len([it for it in out if it['type'] == 'path' and it['id'] not in ids]), 1, op)
        res = [it for it in out if it['id'] not in ids][0]
        return out, res, area_of(res)

    def btn(self, act):
        return self.page.locator('#pane-inspect [data-act=%s]' % act)

    # ---------------------------------------------------------------- exact areas

    def test_rects_four_operations(self):
        A, B = rect('a', 0, 0, 100, 100), rect('b', 50, 50, 100, 100)
        for op, want in [('union', 17500), ('intersect', 2500), ('front', 7500), ('back', 7500)]:
            _, res, a = self.op_area([A, B], op)
            self.assertAlmostEqual(a, want, delta=want * AREA_TOL, msg=op)
            self.assertNotIn('rings', res, op)
            self.assertTrue(all(isinstance(v, (int, float)) and v == round(v) for p in res['pts'] for v in p), 'grid values stay round: %r' % res['pts'])
        # back minus front is an L shape in the back rect; front minus back is in the front rect
        _, res, _ = self.op_area([A, B], 'back')
        self.assertTrue(all(0 <= x <= 100 and 0 <= y <= 100 for x, y in res['pts']))
        _, res, _ = self.op_area([A, B], 'front')
        self.assertTrue(all(50 <= x <= 150 and 50 <= y <= 150 for x, y in res['pts']))

    def test_circles_within_the_sampling_tolerance(self):
        r, d = 50, 60
        C1 = "{id: 'c1', type: 'ellipse', x: 0, y: 0, w: 100, h: 100, %s}" % PAINT
        C2 = "{id: 'c2', type: 'ellipse', x: 60, y: 0, w: 100, h: 100, %s}" % PAINT
        full, ov = math.pi * r * r, lens(r, d)
        for op, want, perim in [('union', 2 * full - ov, 4 * math.pi * r), ('intersect', ov, 2 * math.pi * r), ('back', full - ov, 4 * math.pi * r)]:
            _, res, a = self.op_area([C1, C2], op)
            # Each border point is at most CURVE_TOL_PX from the true border: the area differs by at most border length x tolerance.
            self.assertLess(abs(a - want), perim * CURVE_TOL_PX, op)
            for x, y in res['pts']:
                dist = min(abs(math.hypot(x - 50, y - 50) - r), abs(math.hypot(x - 110, y - 50) - r))
                self.assertLessEqual(dist, CURVE_TOL_PX + 1e-6, '%s: point (%r, %r) is far from both circles' % (op, x, y))

    def test_hole_inside(self):
        _, res, a = self.op_area([rect('a', 100, 100, 300, 200), rect('b', 200, 150, 100, 80)], 'back')
        self.assertEqual(len(res['rings']), 1)
        self.assertAlmostEqual(a, 300 * 200 - 100 * 80)
        self.assertLess(shoelace(res['pts']) * shoelace(res['rings'][0]), 0, 'the hole turns the other way')

    def test_disjoint_shapes_make_two_parts(self):
        out, res, a = self.op_area([rect('a', 0, 0, 100, 100), rect('b', 300, 0, 50, 50)], 'union')
        self.assertEqual(len(res['rings']), 1)
        self.assertAlmostEqual(a, 10000 + 2500)
        self.assertAlmostEqual(abs(shoelace(res['pts'])), 10000, msg='pts is the largest part')

    def test_empty_result_changes_nothing(self):
        self.put(rect('a', 0, 0, 100, 100), rect('b', 300, 0, 50, 50))
        n = self.js("undoStack.length")
        before = self.items()
        self.run_op('intersect', ['a', 'b'])
        self.assertEqual(self.items(), before)
        self.assertEqual(self.js("undoStack.length"), n)
        self.assertIn('empty', self.page.inner_text('#toast'))

    def test_shared_edge_and_collinear_overlap(self):
        _, res, a = self.op_area([rect('a', 0, 0, 100, 100), rect('b', 100, 0, 100, 100)], 'union')
        self.assertAlmostEqual(a, 20000)
        self.assertEqual(len(res['pts']), 4, 'points on the shared edge go')
        self.assertNotIn('rings', res)
        _, res, a = self.op_area([rect('a', 0, 0, 100, 100), rect('b', 100, 50, 100, 100)], 'union')
        self.assertAlmostEqual(a, 20000)
        self.assertEqual(len(res['pts']), 8)
        _, res, a = self.op_area([rect('a', 0, 0, 100, 100), rect('b', 100, 50, 100, 100)], 'back')
        self.assertAlmostEqual(a, 10000)
        # a shared edge only: the intersection is empty
        self.put(rect('a', 0, 0, 100, 100), rect('b', 100, 0, 100, 100))
        self.run_op('intersect', ['a', 'b'])
        self.assertEqual(len(self.items()), 2)
        # collinear overlap inside one edge: a thin rect on the top edge
        _, res, a = self.op_area([rect('a', 0, 0, 100, 100), rect('b', 20, 0, 30, 10)], 'back')
        self.assertAlmostEqual(a, 10000 - 300)
        self.assertNotIn('rings', res, 'a notch, not a hole')

    def test_identical_and_nested_shapes(self):
        for op, want in [('union', 10000), ('intersect', 10000)]:
            _, res, a = self.op_area([rect('a', 0, 0, 100, 100), rect('b', 0, 0, 100, 100)], op)
            self.assertAlmostEqual(a, want)
            self.assertEqual(len(res['pts']), 4)
        for op in ('front', 'back'):
            self.put(rect('a', 0, 0, 100, 100), rect('b', 0, 0, 100, 100))
            self.run_op(op, ['a', 'b'])
            self.assertEqual(len(self.items()), 2, 'empty result: nothing changes')
        _, res, a = self.op_area([rect('a', 0, 0, 100, 100), rect('b', 20, 20, 10, 10)], 'union')
        self.assertAlmostEqual(a, 10000)
        _, res, a = self.op_area([rect('a', 0, 0, 100, 100), rect('b', 20, 20, 10, 10)], 'intersect')
        self.assertAlmostEqual(a, 100)

    def test_touching_vertices(self):
        _, res, a = self.op_area([rect('a', 0, 0, 100, 100), rect('b', 100, 100, 100, 100)], 'union')
        self.assertAlmostEqual(a, 20000)
        self.assertEqual(len(res['rings']), 1)
        self.assertEqual((len(res['pts']), len(res['rings'][0])), (4, 4), 'two separate rings that touch at one point')

    def test_rotated_inputs(self):
        # A square and the same square turned by 45° (UI 45° = data -45°): the intersection is a regular octagon.
        s = 100
        _, res, a = self.op_area([rect('a', 50, 50, s, s), rect('b', 50, 50, s, s, ", rot: -45")], 'intersect')
        self.assertAlmostEqual(a, 2 * s * s * (math.sqrt(2) - 1), delta=1e-3)
        self.assertEqual(len(res['pts']), 8)
        self.assertNotIn('rot', res, 'the turn is in the points')
        # a turned rect with round corners and a rect: (A - B) + (A and B) = A
        A, B = rect('a', 0, 0, 200, 100, ", rx: 20, rot: 30"), rect('b', 100, -100, 300, 400)
        _, _, diff = self.op_area([A, B], 'back')
        _, _, both = self.op_area([A, B], 'intersect')
        _, _, whole = self.op_area([A, rect('c', 900, 900, 10, 10)], 'union')
        self.assertAlmostEqual(diff + both, whole - 100, delta=SNAP_AREA_TOL)
        self.assertTrue(0 < diff < whole - 100)

    def test_self_intersecting_input_is_nonzero(self):
        # A pentagram path: under the SVG default rule (nonzero), its center is filled, as on the screen.
        star = [[100 + 80 * math.sin(i * 4 * math.pi / 5), 100 - 80 * math.cos(i * 4 * math.pi / 5)] for i in range(5)]
        P = "{id: 'p', type: 'path', pts: %s, closed: true, %s}" % (json.dumps(star), PAINT)
        out, res, a = self.op_area([P, rect('b', 300, 300, 10, 10)], 'union')
        self.assertTrue(self.js("windingAt(%s, 100, 100) === 1" % json.dumps([res['pts']] + res.get('rings', []))), 'the center is in the result')
        # the area of the outline of the star: 10 triangles (center, tip, inner corner) with the inner radius R cos 72° / cos 36°
        R = 80
        ri = R * math.cos(2 * math.pi / 5) / math.cos(math.pi / 5)
        self.assertAlmostEqual(a - 100, 10 * 0.5 * R * ri * math.sin(math.pi / 5), delta=SNAP_AREA_TOL)
        # with rings, the even-odd rule applies (as on the screen): the center of a doubled ring is empty
        EO = "{id: 'q', type: 'path', pts: %s, closed: true, rings: [%s], %s}" % (json.dumps([[0, 0], [100, 0], [100, 100], [0, 100]]), json.dumps([[10, 10], [90, 10], [90, 90], [10, 90]]), PAINT)
        _, res, a = self.op_area([EO, rect('b', 300, 300, 10, 10)], 'union')
        self.assertAlmostEqual(a, 10000 - 6400 + 100)

    def test_smooth_and_round_paths_are_close_to_the_curve(self):
        P = "{id: 'p', type: 'path', pts: [[0, 0], [200, 0], [200, 120], [0, 120]], closed: true, smooth: true, %s}" % PAINT
        _, res, _ = self.op_area([P, rect('b', -100, 60, 400, 200)], 'back')
        # each result point and each edge center on the curve part is within the tolerance of the drawn curve
        # (sampled every 0.0125 px or less)
        far = self.js("""(() => { const segs = smoothSegs(%s, true), fine = [], r = %s, test = [];
          for (const s of segs) for (let i = 0; i <= 20000; i++) fine.push([bezPt(s, i / 20000, 0), bezPt(s, i / 20000, 1)]);
          r.forEach((p, i) => { const q = r[(i + 1) %% r.length]; if (p[1] < 59.999 && q[1] < 59.999) test.push(p, [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2]); });
          return test.map(([x, y]) => Math.min(...fine.map(f => Math.hypot(f[0] - x, f[1] - y)))).reduce((a, b) => Math.max(a, b), 0); })()"""
                          % (json.dumps([[0, 0], [200, 0], [200, 120], [0, 120]]), json.dumps(res['pts'])))
        self.assertLess(far, CURVE_TOL_PX + 0.01)
        # a triangle with round corners: area near the exact area of the rounded shape
        T = "{id: 't', type: 'triangle', x: 0, y: 0, w: 100, h: 100, rx: 10, %s}" % PAINT
        _, res, a = self.op_area([T, rect('b', 500, 500, 10, 10)], 'union')
        exact = self.js("(() => { const r = worldRings(%s, 1e-5); return ringArea(r[0]); })()" % T)
        self.assertAlmostEqual(a - 100, exact, delta=0.5 * CURVE_TOL_PX * 400)

    # ---------------------------------------------------------------- random property tests

    def test_random_pairs(self):
        fails = self.js(r"""(() => {
          let s = 12345; const R = () => { s = (s * 1103515245 + 12345) %% 2147483648; return s / 2147483648; };
          // Half of the pairs on a coarse grid: many shared edges, collinear overlaps and touching vertices. Self-crossing rings are allowed.
          const poly = grid => { const n = 3 + Math.floor(R() * 7), p = []; for (let i = 0; i < n; i++) p.push(grid ? [Math.floor(R() * 6) * 20, Math.floor(R() * 6) * 20] : [R() * 100, R() * 100]); return [p]; };
          const area = rs => rs.reduce((a, r) => a + ringArea(r), 0);
          const fails = [];
          for (let t = 0; t < %d; t++) {
            const grid = t %% 2 === 1, evenodd = t %% 4 >= 2, A = poly(grid), B = poly(grid);
            const ops = [{ rings: A, evenodd }, { rings: B, evenodd }];
            const ins = (rs, x, y) => { const w = windingAt(rs, x, y); return evenodd ? Math.abs(w) %% 2 === 1 : w !== 0; };
            const keep = { u: q => q.size > 0, i: q => q.size === 2, f: q => q.has(1) && q.size === 1, b: q => q.has(0) && q.size === 1 };
            const res = {}; for (const k in keep) res[k] = clipRings(ops, keep[k]);
            const aA = area(clipRings([ops[0]], q => q.size > 0)), aB = area(clipRings([ops[1]], q => q.size > 0));
            const u = area(res.u), i = area(res.i), tol = %r * 10000;
            if (Math.abs(u - (aA + aB - i)) > tol) fails.push(['union area', t]);
            if (Math.abs(area(res.b) - (aA - i)) > tol) fails.push(['A - B area', t]);
            if (Math.abs(area(res.f) - (aB - i)) > tol) fails.push(['B - A area', t]);
            for (let p = 0; p < %d; p++) {
              const x = R() * 120 - 10 + 1.234e-4, y = R() * 120 - 10 + 4.321e-4, a = ins(A, x, y), b = ins(B, x, y);
              const want = { u: a || b, i: a && b, f: b && !a, b: a && !b };
              for (const k in want) { const w = windingAt(res[k], x, y); if (w !== (want[k] ? 1 : 0)) fails.push(['point', t, k, x, y, w]); }
            }
          }
          return fails.slice(0, 5);
        })()""" % (RANDOM_PAIRS, AREA_TOL, SAMPLES))
        self.assertEqual(fails, [])

    def test_random_items_with_three_operands(self):
        """The fold over the stack: three overlapping random closed paths, through the real operation."""
        for seed in range(5):
            res = self.js(r"""(() => {
              let s = %d + 7; const R = () => { s = (s * 1103515245 + 12345) %% 2147483648; return s / 2147483648; };
              const mk = id => ({ id, type: 'path', closed: true, pts: Array.from({ length: 6 }, () => [Math.round(R() * 100), Math.round(R() * 100)]), fill: '#0000ff', stroke: 'none', sw: 0, opacity: 1 });
              const src = [mk('a'), mk('b'), mk('c')];
              const out = {};
              for (const op of ['union', 'intersect', 'front', 'back']) {
                D.items = JSON.parse(JSON.stringify(src)); sel = ['a', 'b', 'c']; combine(op);
                const r = D.items.find(it => !['a', 'b', 'c'].includes(it.id));
                out[op] = r ? [r.pts, ...(r.rings || [])] : [];
              }
              const bad = [];
              for (let p = 0; p < 300; p++) {
                const x = R() * 100 + 1.1e-4, y = R() * 100 + 2.3e-4, v = src.map(it => windingAt([it.pts], x, y) !== 0), n = v.filter(Boolean).length;
                const want = { union: n > 0, intersect: n === 3, front: v[2] && n === 1, back: v[0] && n === 1 };
                for (const op in want) if ((Math.abs(windingAt(out[op], x, y)) %% 2 === 1) !== want[op]) bad.push([op, x, y]);
              }
              return bad.slice(0, 3);
            })()""" % seed)
            self.assertEqual(res, [], 'seed %d' % seed)

    # ---------------------------------------------------------------- stack, paint, selection, undo

    def test_result_takes_place_and_paint_and_is_selected(self):
        self.put("{id: 'a', type: 'rect', x: 0, y: 0, w: 100, h: 100, fill: '#ff0000', stroke: '#000000', sw: 4, opacity: 0.5, fill_op: 0.7, align: 'inside', join: 'miter'}",
                 rect('mid', 500, 500, 10, 10),
                 "{id: 'b', type: 'ellipse', x: 50, y: 50, w: 100, h: 100, fill: '#00ff00', stroke: 'none', sw: 0, opacity: 1}",
                 rect('top', 600, 500, 10, 10))
        out = self.run_op('union', ['b', 'a'])
        self.assertEqual([it['id'] for it in out][1:], ['mid', 'top'])
        res = out[0]
        self.assertEqual((res['fill'], res['stroke'], res['sw'], res['opacity'], res['fill_op'], res['align'], res['join']), ('#ff0000', '#000000', 4, 0.5, 0.7, 'inside', 'miter'))
        self.assertTrue(res['closed'])
        self.assertEqual(self.js("sel"), [res['id']])
        # front minus back: the paint and the place of the front item
        self.js("undo()")
        out = self.run_op('front', ['a', 'b'])
        self.assertEqual([it['id'] for it in out][:2], ['mid', out[1]['id']])
        self.assertEqual(out[1]['fill'], '#00ff00')
        self.assertNotIn('join', out[1], 'an ellipse has no corners: the path default (round)')

    def test_one_undo_step(self):
        self.put(rect('a', 0, 0, 100, 100), rect('b', 50, 50, 100, 100), sel=['a', 'b'])
        before = self.items()
        n = self.js("undoStack.length")
        self.run_op('union', ['a', 'b'])
        self.assertEqual(self.js("undoStack.length"), n + 1)
        after = self.items()
        self.page.keyboard.press('Control+z')
        self.assertEqual(self.items(), before)
        self.page.keyboard.press('Control+Shift+z')
        self.assertEqual(self.items(), after)

    # ---------------------------------------------------------------- UI

    def test_buttons_enabled_and_disabled(self):
        self.put(rect('a', 0, 0, 100, 100), rect('b', 50, 50, 100, 100),
                 "{id: 't', type: 'text', x: 10, y: 300, text: 'Hi', size: 20, font: 'sans', weight: 'normal', anchor: 'start', fill: '#000000', stroke: 'none', sw: 0, opacity: 1}",
                 "{id: 'l', type: 'line', x1: 0, y1: 400, x2: 100, y2: 400, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}",
                 "{id: 'o', type: 'path', pts: [[0, 500], [50, 450], [100, 500]], closed: false, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}",
                 rect('h', 0, 0, 10, 10, ", hidden: true"), rect('k', 0, 0, 10, 10, ", locked: true"))
        cases = [(['a', 'b'], None), (['a', 't'], 'Text cannot'), (['a', 'l'], 'open paths cannot'), (['a', 'o'], 'open paths cannot'),
                 (['a', 'h'], 'Hidden'), (['a', 'k'], 'Locked')]
        for ids, why in cases:
            self.js("sel = %s; render()" % json.dumps(ids))
            for op in ('union', 'intersect', 'front', 'back'):
                b = self.btn(op)
                self.assertEqual(b.is_disabled(), why is not None, '%s %s' % (ids, op))
                if why:
                    self.assertIn(why, b.get_attribute('title'))
        # one item: no Combine group; Convex hull is there, Close path only for open paths and lines
        self.js("sel = ['a']; render()")
        self.assertEqual(self.btn('union').count(), 0)
        self.assertTrue(self.btn('hull').is_enabled())
        self.assertEqual(self.btn('close').count(), 0)
        self.js("sel = ['l']; render()")
        self.assertTrue(self.btn('close').is_disabled())
        self.assertIn('line has 2 points', self.btn('close').get_attribute('title'))
        self.js("sel = ['o']; render()")
        self.assertTrue(self.btn('close').is_enabled())
        # the button style of Mini UI Designer
        self.js("sel = ['a', 'b']; render()")
        self.assertIn('btn sm', self.btn('union').get_attribute('class'))

    def test_union_with_the_mouse(self):
        self.put(rect('a', 100, 100, 100, 100), rect('b', 150, 150, 100, 100))
        self.click_at(120, 120)
        self.page.keyboard.down('Shift'); self.click_at(240, 240); self.page.keyboard.up('Shift')
        self.assertEqual(sorted(self.js("sel")), ['a', 'b'])
        self.btn('union').click()
        items = self.items()
        self.assertEqual(len(items), 1)
        self.assertAlmostEqual(area_of(items[0]), 17500)
        self.assertEqual(self.page.inner_text('#pane-inspect .insp-name'), items[0]['id'])

    def test_read_only_disables(self):
        self.put(rect('a', 0, 0, 100, 100), rect('b', 50, 50, 100, 100), sel=['a', 'b'])
        self.js("readOnly = true; render()")
        self.assertTrue(self.btn('union').is_disabled())
        self.assertTrue(self.btn('hull').is_disabled())

    # ---------------------------------------------------------------- rings: rendering, hit, export, outline

    def hole_drawing(self, extra=''):
        self.put("{id: 'a', type: 'rect', x: 100, y: 100, w: 300, h: 200, fill: '#0000ff', stroke: '#ff0000', sw: 16, opacity: 1%s}" % extra,
                 rect('b', 200, 150, 100, 100))
        self.run_op('back', ['a', 'b'])
        self.js("sel = []; render()")
        self.page.mouse.move(1, 1)
        return self.items()[0]

    def pixel(self, rows, bpp, x, y):
        sx, sy = self.screen(x, y)
        return tuple(rows[int(sy)][int(sx) * bpp:int(sx) * bpp + 3])

    def test_hole_shows_and_does_not_take_clicks(self):
        res = self.hole_drawing()
        rows, bpp = png_pixels(self.page.screenshot())
        self.assertEqual(self.pixel(rows, bpp, 250, 200), WHITE, 'the hole')
        self.assertEqual(self.pixel(rows, bpp, 150, 200), BLUE)
        self.assertEqual(self.pixel(rows, bpp, 250, 250 - 4), RED, 'the outline of the hole (center)')
        self.click_at(250, 200)
        self.assertEqual(self.js("sel"), [])
        self.click_at(150, 200)
        self.assertEqual(self.js("sel"), [res['id']])

    def test_outline_inside_and_outside_with_rings(self):
        # x = 200 is the left edge of the hole; probes on y = 200
        for align, want in [('inside', {192: RED, 196: RED, 204: WHITE, 216: WHITE, 180: BLUE}),
                            ('outside', {192: BLUE, 196: BLUE, 204: RED, 212: RED, 220: WHITE})]:
            self.hole_drawing(", align: '%s'" % align)
            rows, bpp = png_pixels(self.page.screenshot())
            for x, c in want.items():
                self.assertEqual(self.pixel(rows, bpp, x, 200), c, '%s at x %d' % (align, x))
            # the outer edge too
            outer = {'inside': {104: RED, 96: WHITE}, 'outside': {96: RED, 104: BLUE}}[align]
            for x, c in outer.items():
                self.assertEqual(self.pixel(rows, bpp, x, 200), c, '%s outer at x %d' % (align, x))

    def test_export_of_rings(self):
        res = self.hole_drawing()
        svg = self.js("exportSvg(D)")
        root = ET.fromstring(svg)
        el = root.find(SVG + 'path')
        self.assertEqual(el.get('id'), res['id'])
        self.assertEqual(el.get('fill-rule'), 'evenodd')
        self.assertEqual(el.get('d').count('M'), 2)
        self.assertEqual(el.get('d').count('z'), 2)
        # the exported file shows the hole
        px = self.page.evaluate("""async () => {
          const img = new Image(); img.src = 'data:image/svg+xml,' + encodeURIComponent(exportSvg(D)); await img.decode();
          const c = document.createElement('canvas'); c.width = D.w; c.height = D.h; const cx = c.getContext('2d'); cx.drawImage(img, 0, 0);
          return [[...cx.getImageData(250, 200, 1, 1).data.slice(0, 3)], [...cx.getImageData(150, 200, 1, 1).data.slice(0, 3)]]; }""")
        self.assertEqual([tuple(p) for p in px], [WHITE, BLUE])

    def test_rings_round_corners_and_smooth(self):
        res = self.hole_drawing()
        self.js("change(() => { byId(%r).rx = 10; })" % res['id'])
        d = self.js("shapeEls.get(%r).getAttribute('d')" % res['id'])
        self.assertEqual(d.count('A'), 8, 'the corners of both rings are round')
        self.js("change(() => { delete byId(%r).rx; byId(%r).smooth = true; })" % (res['id'], res['id']))
        d = self.js("shapeEls.get(%r).getAttribute('d')" % res['id'])
        self.assertEqual(d.count('M'), 2)
        self.assertEqual(d.count('C'), 8)

    # ---------------------------------------------------------------- rings: data model

    def clean(self, *items):
        return self.js("(() => { const r = cleanDrawing({ w: 800, h: 600, items: [%s] }); return { items: r.drawing.items, problems: r.problems }; })()" % ', '.join(items))

    def test_rings_validation(self):
        sq = [[0, 0], [10, 0], [10, 10], [0, 10]]
        P = "{id: 'p', type: 'path', pts: %s, closed: %s, rings: %s}"
        r = self.clean(P % (json.dumps(sq), 'true', json.dumps([[[2, 2], [4, 2], [4, 4]]])))
        self.assertEqual(r['items'][0]['rings'], [[[2, 2], [4, 2], [4, 4]]])
        self.assertEqual(r['problems'], [])
        for rings, word in [('[[[2, 2], [4, 2]]]', '3 or more'), ('[[[2, 2], [4, "x"], [4, 4]]]', '3 or more'), ('5', '3 or more'),
                            (json.dumps([[[i, 0] for i in range(1997)]]), 'more than 2000')]:
            r = self.clean(P % (json.dumps(sq), 'true', rings))
            self.assertNotIn('rings', r['items'][0])
            self.assertTrue(any(word in p for p in r['problems']), r['problems'])
        r = self.clean(P % (json.dumps(sq), 'false', json.dumps([[[2, 2], [4, 2], [4, 4]]])))
        self.assertNotIn('rings', r['items'][0])
        self.assertTrue(any('only for a closed path' in p for p in r['problems']))
        r = self.clean(P % (json.dumps(sq), 'true', '[]'))
        self.assertNotIn('rings', r['items'][0])
        self.assertEqual(r['problems'], [])
        r = self.clean("{id: 'r', type: 'rect', x: 0, y: 0, w: 1, h: 1, rings: []}")
        self.assertTrue(any('unknown field "rings"' in p for p in r['problems']))

    def test_rings_follow_move_scale_turn_and_unit(self):
        res = self.hole_drawing()
        rid = res['id']
        self.assertEqual(self.js("bboxOf(byId(%r))" % rid), {'x': 100, 'y': 100, 'w': 300, 'h': 200})
        self.js("sel = [%r]; render()" % rid)
        self.page.keyboard.press('ArrowRight')
        self.assertEqual(self.items()[0]['rings'][0], [[x + 1, y] for x, y in res['rings'][0]])
        # W in Inspect scales the rings with the box (reference point top left)
        self.js("change(() => { const it = byId(%r), o = JSON.parse(JSON.stringify(it)); scaleItem(it, o, bboxOf(o), { x: 101, y: 100, w: 600, h: 200 }); })" % rid)
        ring = self.items()[0]['rings'][0]
        self.assertEqual(sorted(set(x for x, _ in ring)), [301, 501])
        # a turn of 90° changes the points of the rings
        self.js("rotateSel(90)")
        b = self.js("bboxOf(byId(%r))" % rid)
        self.assertAlmostEqual(b['w'], 200); self.assertAlmostEqual(b['h'], 600)
        hole = self.js("boxOfPts(byId(%r).rings[0])" % rid)
        self.assertAlmostEqual(hole['w'], 100); self.assertAlmostEqual(hole['h'], 200)
        # a unit change converts the rings
        before = self.items()[0]['rings'][0]
        self.js("change(() => setUnit('in'))")
        after = self.items()[0]['rings'][0]
        for (x0, y0), (x1, y1) in zip(before, after):
            self.assertAlmostEqual(x1 * 96, x0, places=6); self.assertAlmostEqual(y1 * 96, y0, places=6)

    def test_closed_checkbox_keeps_rings(self):
        res = self.hole_drawing()
        self.js("sel = [%r]; render()" % res['id'])
        cb = self.page.locator('#pane-inspect label:has-text("Closed") input')
        self.assertTrue(cb.is_disabled())
        self.assertIn('2 rings', self.page.inner_text('#pane-inspect'))

    def test_comments_on_removed_items(self):
        self.page.close()
        self.open({'gfx/drawing': {'unit': 'px', 'w': 400, 'h': 300, 'bg': '#ffffff', 'rev': 1, 'by': 'claude',
                                   'items': [{'id': 'a', 'type': 'rect', 'x': 20, 'y': 20, 'w': 60, 'h': 40},
                                             {'id': 'b', 'type': 'rect', 'x': 50, 'y': 30, 'w': 60, 'h': 40}]},
                   'meta/schema': {'version': 2},
                   'comments/c_one': {'n': 1, 'item': 'b', 'area': None, 'kind': 'note', 'text': 'On b', 'status': 'open', 'waiting': 'claude', 'by': 'user', 'at': '2026-12-05T18:00:00Z', 'replies': []}})
        self.page.wait_for_function('cmLoaded')
        self.assertEqual(self.page.locator('.cpin').count(), 1)
        self.js("sel = ['a', 'b']; render(); combine('union')")
        self.page.click('#tab-comments')
        self.assertIn('item removed', self.page.inner_text('#pane-comments .cm'))
        self.assertEqual(self.page.locator('.cpin').count(), 0)

    # ---------------------------------------------------------------- convex hull

    def test_convex_hull(self):
        self.put(rect('a', 0, 0, 100, 50, ", rot: 20"),
                 "{id: 'e', type: 'ellipse', x: 200, y: 0, w: 80, h: 80, %s}" % PAINT,
                 "{id: 'l', type: 'line', x1: 0, y1: 300, x2: 50, y2: 320, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}",
                 "{id: 't', type: 'text', x: 300, y: 300, text: 'Hello', size: 20, font: 'sans', weight: 'normal', anchor: 'start', fill: '#000000', stroke: 'none', sw: 0, opacity: 1}")
        self.js("sel = ['e', 'l', 't', 'a']; render()")
        self.btn('hull').click()
        items = self.items()
        self.assertEqual([it['id'] for it in items][1:], ['a', 'e', 'l', 't'], 'the items stay; the hull is behind the backmost item')
        hull = items[0]
        self.assertEqual(self.js("sel"), [hull['id']])
        self.assertTrue(hull['closed'])
        self.assertEqual((hull['fill'], hull['stroke']), ('#0000ff', 'none'), 'the paint of the backmost item (a closed shape)')
        ok = self.js("""(() => { const h = byId(%r).pts, n = h.length;
          // convex: all turns have the same sign
          const turns = h.map((p, i) => { const a = h[(i + n - 1) %% n], b = h[(i + 1) %% n]; return Math.sign((p[0] - a[0]) * (b[1] - p[1]) - (p[1] - a[1]) * (b[0] - p[0])); });
          const convex = turns.every(t => t === turns[0] && t !== 0);
          // all points of all items are in the hull (or on its edge)
          const pts = ['a', 'e', 'l', 't'].flatMap(id => worldRings(byId(id), lim(CURVE_TOL_PX)).flat());
          const inside = pts.every(([x, y]) => h.every((p, i) => { const q = h[(i + 1) %% n]; return turns[0] * ((q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0])) >= -1e-6; }));
          return { convex, inside }; })()""" % hull['id'])
        self.assertEqual(ok, {'convex': True, 'inside': True})
        self.page.keyboard.press('Control+z')
        self.assertEqual(len(self.items()), 4)

    def test_hull_of_a_star_and_of_a_line(self):
        star = [[100 + (80 if i % 2 == 0 else 30) * math.sin(i * math.pi / 5), 100 - (80 if i % 2 == 0 else 30) * math.cos(i * math.pi / 5)] for i in range(10)]
        self.put("{id: 'p', type: 'path', pts: %s, closed: false, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}" % json.dumps(star))
        self.js("sel = ['p']; hullSel()")
        hull = self.items()[0]
        self.assertEqual(len(hull['pts']), 5, 'the 5 tips')
        self.assertEqual((hull['fill'], hull['stroke']), ('#4f8cf7', 'none'), 'an open path: the paint of a new shape')
        self.put("{id: 'l', type: 'line', x1: 0, y1: 0, x2: 100, y2: 100, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}", sel=['l'])
        self.js("hullSel()")
        self.assertEqual(len(self.items()), 1)
        self.assertIn('one line', self.page.inner_text('#toast'))

    # ---------------------------------------------------------------- close path

    def test_close_path(self):
        self.put("{id: 'o', type: 'path', pts: [[0, 0], [50, 50], [100, 0]], closed: false, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}",
                 "{id: 'q', type: 'path', pts: [[0, 100], [50, 150], [100, 100]], closed: false, smooth: true, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}",
                 "{id: 'l', type: 'line', x1: 0, y1: 300, x2: 100, y2: 300, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}")
        self.js("sel = ['o', 'q', 'l']; render()")
        n = self.js("undoStack.length")
        self.btn('close').click()
        items = {it['id']: it for it in self.items()}
        self.assertTrue(items['o']['closed'] and items['q']['closed'])
        self.assertEqual(items['l']['type'], 'line')
        self.assertEqual(self.js("undoStack.length"), n + 1)
        self.assertEqual(self.btn('close').count(), 1, 'the line is still selected')
        self.assertTrue(self.btn('close').is_disabled())
        self.page.keyboard.press('Control+z')
        self.assertFalse(any(it.get('closed') for it in self.items()))
        # a closed path can then take part in a union
        self.js("redo(); sel = ['o', 'q']; render()")
        self.assertTrue(self.btn('union').is_enabled())


    # ---------------------------------------------------------------- review fixes: budget, slivers, touching points

    def test_too_complex_stops_quickly(self):
        # A self-crossing closed path of 1000 random points has about 10^5 crossings: far above any result in the limits.
        self.js("""(() => { let s = 3; const R = () => { s = (s * 1103515245 + 12345) % 2147483648; return s / 2147483648; };
          change(() => { D.items = [{ id: 'p', type: 'path', closed: true, pts: Array.from({ length: 1000 }, () => [Math.round(R() * 700), Math.round(R() * 500)]), fill: '#0000ff', stroke: 'none', sw: 0, opacity: 1 },
            { id: 'r', type: 'rect', x: 10, y: 10, w: 100, h: 100, fill: '#0000ff', stroke: 'none', sw: 0, opacity: 1 }]; sel = []; }); })()""")
        before, n = self.items(), self.js("undoStack.length")
        t = self.js("(() => { sel = ['p', 'r']; const t0 = performance.now(); combine('union'); return performance.now() - t0; })()")
        self.assertLess(t, BUDGET_S * 1000)
        self.assertIn('too complex', self.page.inner_text('#toast'))
        self.assertEqual(self.items(), before)
        self.assertEqual(self.js("undoStack.length"), n)

    def test_result_above_the_point_limit(self):
        ring = lambda x0: json.dumps([[x0 + 100 * math.cos(i * 2 * math.pi / 1100), 300 + 100 * math.sin(i * 2 * math.pi / 1100)] for i in range(1100)])
        self.put("{id: 'p', type: 'path', closed: true, pts: %s, %s}" % (ring(150), PAINT), "{id: 'q', type: 'path', closed: true, pts: %s, %s}" % (ring(500), PAINT))
        before = self.items()
        self.run_op('union', ['p', 'q'])
        self.assertIn('at most 2000', self.page.inner_text('#toast'))
        self.assertEqual(self.items(), before)

    def test_circle_minus_its_turned_copy_is_empty(self):
        C = "{id: '%s', type: 'ellipse', x: 0, y: 0, w: 200, h: 200, %s%s}"
        self.put(C % ('a', PAINT, ''), C % ('b', PAINT, ', rot: 45'))
        before = self.items()
        for op in ('back', 'front'):
            self.run_op(op, ['a', 'b'])
            self.assertIn('empty', self.page.inner_text('#toast'))
            self.assertEqual(self.items(), before)
        # union with turned copies: about the point count of one circle
        one = self.js("worldRings(%s, lim(CURVE_TOL_PX))[0].length" % (C % ('a', PAINT, '')))
        self.put(*[C % ('c%d' % k, PAINT, ', rot: %d' % (k * 17)) for k in range(5)])
        out = self.run_op('union', ['c%d' % k for k in range(5)])
        self.assertNotIn('rings', out[0])
        self.assertLessEqual(len(out[0]['pts']), one * 1.1)

    def test_slivers_go(self):
        # two samplings of the same arc with a different phase: the rest is thinner than 2 x the tolerance
        rings = self.js("""(() => {
          const a = [], b = []; arcTo(a, [0, 0], 100, 0, 2 * Math.PI, 0.05); arcTo(b, [0, 0], 100, 0.0123, 2 * Math.PI, 0.05);
          return clipRings([{ rings: [a] }, { rings: [b] }], s => s.has(0) && s.size === 1, 0.05); })()""")
        self.assertEqual(rings, [])
        # a thin but real shape stays: 100 x 1 px
        self.assertEqual(len(self.js("clipRings([{ rings: [[[0, 0], [100, 0], [100, 1], [0, 1]]] }, { rings: [[[50, 50], [60, 50], [60, 60]]] }], s => s.size > 0, 0.05)")), 2)

    def test_vertex_visited_twice_stays(self):
        # A square, a triangle through its right edge, and a triangle whose tip touches that edge from outside.
        S, T1 = rect('s', 0, 0, 100, 100), "{id: 't1', type: 'path', closed: true, pts: [[90, 10], [130, 25], [90, 40]], %s}" % PAINT
        T2 = "{id: 't2', type: 'path', closed: true, pts: [[100, 50], [150, 20], [150, 80]], %s}" % PAINT
        _, res, a = self.op_area([S, T1, T2], 'union')
        rings = [res['pts']] + res.get('rings', [])
        self.assertGreaterEqual(sum(r.count([100, 50]) for r in rings), 2, 'both visits of the touching point stay')
        # T1 outside the square: the tip part right of x = 100, a similar triangle at scale 30 / 40 of 600
        self.assertAlmostEqual(a, 10000 + 600 * (30 / 40) ** 2 + 0.5 * 60 * 50)
        bad = self.js("""(() => { const rs = %s, ins = [[[0, 0], [100, 0], [100, 100], [0, 100]], [[90, 10], [130, 25], [90, 40]], [[100, 50], [150, 20], [150, 80]]];
          const out = []; for (let x = -5.03; x < 160; x += 1.7) for (let y = -5.07; y < 110; y += 1.3) {
            const want = ins.some(r => windingAt([r], x, y) !== 0); if ((windingAt(rs, x, y) === 1) !== want) out.push([x, y]); }
          return out.slice(0, 3); })()""" % json.dumps(rings))
        self.assertEqual(bad, [])

    def test_hole_depth_with_a_touching_point(self):
        # The first point of the hole touches the outer ring: the depth comes from a point strictly inside the hole.
        P = "{id: 'p', type: 'path', closed: true, pts: [[100, 100], [400, 100], [400, 300], [100, 300]], rings: [[[400, 200], [250, 150], [250, 250]]], fill: '#0000ff', stroke: '#ff0000', sw: 16, opacity: 1, align: 'outside'}"
        self.put(P)
        self.page.mouse.move(1, 1)
        rows, bpp = png_pixels(self.page.screenshot())
        # outside outline: the hole edge x = 250 gets red on the hole side (right), blue stays left of it
        self.assertEqual(self.pixel(rows, bpp, 254, 200), RED)
        self.assertEqual(self.pixel(rows, bpp, 246, 200), BLUE)
        self.assertEqual(self.pixel(rows, bpp, 320, 200), WHITE)
        # the shape 10 px smaller: the hole ring grows (it moves into the filled area), the outer ring shrinks
        d = self.js("holeD(byId('p'), 10)")
        outer, hole = [[tuple(map(float, q.split())) for q in part.rstrip('z').split('L')] for part in d.split('M')[1:]]
        self.assertEqual(max(x for x, _ in outer), 390)
        self.assertLess(min(x for x, _ in hole), 250)
        self.assertGreater(max(x for x, _ in hole), 400)

    def test_close_path_degenerate_and_locked(self):
        self.put("{id: 'd', type: 'path', pts: [[0, 0], [10, 0], [10, 0]], closed: false, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}",
                 "{id: 'c', type: 'path', pts: [[0, 50], [10, 50], [30, 50]], closed: false, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}",
                 "{id: 'k', type: 'path', pts: [[0, 100], [50, 150], [100, 100]], closed: false, locked: true, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}",
                 "{id: 'o', type: 'path', pts: [[0, 200], [50, 250], [100, 200]], closed: false, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}")
        for ids in (['d'], ['c'], ['d', 'c']):
            self.js("sel = %s; render()" % json.dumps(ids))
            self.assertTrue(self.btn('close').is_disabled(), ids)
            self.assertIn('not on one line', self.btn('close').get_attribute('title'))
        self.js("sel = ['k']; render()")
        self.assertTrue(self.btn('close').is_disabled())
        self.assertIn('Locked', self.btn('close').get_attribute('title'))
        self.js("sel = ['k', 'o']; render()")
        self.btn('close').click()
        items = {it['id']: it for it in self.items()}
        self.assertTrue(items['o']['closed'])
        self.assertFalse(items['k']['closed'])
        self.assertIn('1 locked path was not closed', self.page.inner_text('#toast'))

    def test_hull_with_duplicates_and_collinear_points(self):
        self.put("{id: 'p', type: 'path', pts: [[0, 0], [50, 0], [100, 0], [100, 0], [100, 100], [50, 50], [0, 100], [0, 0]], closed: false, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}",
                 rect('r', 0, 0, 100, 100))
        self.js("sel = ['p', 'r']; hullSel()")
        hull = self.items()[0]
        self.assertEqual(sorted(map(tuple, hull['pts'])), [(0, 0), (0, 100), (100, 0), (100, 100)], 'no double and no collinear points')

    def test_resize_rings_with_a_handle_drag(self):
        res = self.hole_drawing()
        self.js("sel = [%r]; render()" % res['id'])
        self.drag((400, 300), (500, 400))   # the se handle: box 300 x 200 -> 400 x 300, top left stays
        b = self.js("bboxOf(byId(%r))" % res['id'])
        self.assertEqual((round(b['x']), round(b['y']), round(b['w']), round(b['h'])), (100, 100, 400, 300))
        hole = self.js("boxOfPts(byId(%r).rings[0])" % res['id'])
        self.assertAlmostEqual(hole['x'], 100 + 100 * 4 / 3, places=4)
        self.assertAlmostEqual(hole['w'], 100 * 4 / 3, places=4)
        self.assertAlmostEqual(hole['h'], 100 * 1.5, places=4)


if __name__ == '__main__':
    unittest.main()
