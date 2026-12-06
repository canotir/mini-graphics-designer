"""M6b: corner radius on triangles, polygons and paths, the outline on round corners, smooth paths, smooth pencil strokes."""
import math
import unittest
import xml.etree.ElementTree as ET

from helpers import PageTest
from test_outline import OLD_ITEMS, OLD_EXPORT_FILE, RED, BLUE, WHITE, SVG, png_pixels

PAINT = "fill: '#0000ff', stroke: '#ff0000', opacity: 1"
MARGIN = 2.5   # a probe stays this far (drawing units = px at zoom 1) from each edge: no antialiased pixels


def unit(v):
    l = math.hypot(*v)
    return (v[0] / l, v[1] / l)


def corner_frame(p, a, b, r):
    """The arc of corner p (edges to a and b) with radius r: (arc center, outward direction, inner angle)."""
    ua, ub = unit((a[0] - p[0], a[1] - p[1])), unit((b[0] - p[0], b[1] - p[1]))
    th = math.acos(ua[0] * ub[0] + ua[1] * ub[1])
    bis = unit((ua[0] + ub[0], ua[1] + ub[1]))   # into the shape
    k = r / math.sin(th / 2)
    return (p[0] + bis[0] * k, p[1] + bis[1] * k), (-bis[0], -bis[1]), th


def expected(align, d, r, sw):
    """The color at distance d from the arc center (outward) for an outline of width sw at the given position."""
    inside = d < r
    red = {'center': abs(d - r) < sw / 2, 'outside': r <= d < r + sw, 'inside': max(r - sw, 0) < d < r}[align]
    return RED if red else BLUE if inside else WHITE


def probes(align, c, u, r, sw):
    """Probe points on the bisector of a round corner, away from all edges, with their expected colors."""
    edges = [r, r - sw / 2, r + sw / 2, r + sw, r - sw]
    out = []
    for d in [x * 0.5 for x in range(int(2 * max(r - sw - 6, 1)), int(2 * (r + sw + 8)))]:
        if min(abs(d - e) for e in edges) >= MARGIN:
            out.append((c[0] + u[0] * d, c[1] + u[1] * d, expected(align, d, r, sw)))
    return out


def pentagon(x, y, w, h):
    cx, cy = x + w / 2, y + h / 2
    return [(cx + w / 2 * math.cos(-math.pi / 2 + i * 2 * math.pi / 5), cy + h / 2 * math.sin(-math.pi / 2 + i * 2 * math.pi / 5)) for i in range(5)]


class Corners(PageTest):
    def setUp(self):
        self.open()
        self.js("setZoom(1)")

    def put(self, *items):
        self.js("change(() => { D.items = [%s]; sel = []; })" % ', '.join(items))

    def clean(self, *items):
        return self.js("(() => { const r = cleanDrawing({ w: 800, h: 600, items: [%s] }); return { items: r.drawing.items, problems: r.problems }; })()" % ', '.join(items))

    def export_px(self, pts):
        return [tuple(p) for p in self.page.evaluate("""async (pts) => {
          const img = new Image(); img.src = 'data:image/svg+xml,' + encodeURIComponent(exportSvg(D)); await img.decode();
          const k = upx(), c = document.createElement('canvas'); c.width = Math.round(D.w * k); c.height = Math.round(D.h * k);
          const cx = c.getContext('2d'); cx.drawImage(img, 0, 0, c.width, c.height);
          return pts.map(([x, y]) => [...cx.getImageData(Math.floor(x * k), Math.floor(y * k), 1, 1).data.slice(0, 3)]); }""", pts)]

    def near(self, got, want, msg):
        self.assertTrue(all(abs(g - w) <= 8 for g, w in zip(got, want)), '%s: %r is not %r' % (msg, got, want))

    def probe_both(self, pts, msg):
        """pts: [(x, y, color)] in drawing units. Checks the canvas screenshot and the exported SVG."""
        self.page.mouse.move(1, 1)   # no hover outline
        exported = self.export_px([[x, y] for x, y, _ in pts])
        rows, bpp = png_pixels(self.page.screenshot())
        for (x, y, want), ex in zip(pts, exported):
            sx, sy = self.screen(x, y)
            self.near(tuple(rows[int(sy)][int(sx) * bpp:int(sx) * bpp + 3]), want, '%s canvas (%.1f, %.1f)' % (msg, x, y))
            self.near(ex, want, '%s export (%.1f, %.1f)' % (msg, x, y))

    # ---------------------------------------------------------------- geometry

    def test_tangent_points_and_radius(self):
        # A square corner: t = r / tan(45°) = r. An equilateral triangle: t = r / tan(30°).
        cs = self.js("roundCorners([[0, 0], [100, 0], [100, 100], [0, 100]], 10, true)")
        self.assertEqual([[round(v, 9) for v in cs[1]['a']], [round(v, 9) for v in cs[1]['b']]], [[90, 0], [100, 10]])
        self.assertAlmostEqual(cs[1]['r'], 10)
        self.assertEqual(cs[1]['sweep'], 1)   # clockwise on the screen
        tri = [(0, 100 * math.sqrt(3)), (100, 0), (200, 100 * math.sqrt(3))]
        cs = self.js("roundCorners(%r, 12, true)" % [list(p) for p in tri])
        t = 12 / math.tan(math.radians(30))
        for i, p in enumerate(tri):
            a, b = tri[i - 1], tri[(i + 1) % 3]
            self.assertAlmostEqual(math.dist(cs[i]['a'], p), t, places=9)
            self.assertAlmostEqual(math.dist(cs[i]['b'], p), t, places=9)
            # The arc touches both edges: its center is r from the two cut points and on the bisector.
            c, _, _ = corner_frame(p, a, b, 12)
            self.assertAlmostEqual(math.dist(c, cs[i]['a']), 12, places=9)
            self.assertAlmostEqual(math.dist(c, cs[i]['b']), 12, places=9)
        self.assertEqual({c['sweep'] for c in self.js("roundCorners([[0, 0], [0, 100], [100, 100], [100, 0]], 10, true)")}, {0})   # counter-clockwise

    def test_radius_is_clamped_to_half_the_shorter_edge(self):
        cs = self.js("roundCorners([[0, 0], [10, 0], [10, 40], [0, 40]], 30, true)")
        c = cs[1]
        self.assertAlmostEqual(math.dist(c['a'], (10, 0)), 5)   # half of the 10 edge
        self.assertAlmostEqual(math.dist(c['b'], (10, 0)), 5)
        self.assertAlmostEqual(c['r'], 5)                       # the effective radius shrinks
        d = self.js("roundD([[0, 0], [10, 0], [10, 40], [0, 40]], 30, true)")
        self.assertEqual(d.count('A'), 4)
        self.assertNotIn('L5 0', d)   # the cut points of two corners meet: no line of length 0

    def test_open_path_keeps_its_end_points(self):
        d = self.js("roundD([[0, 0], [100, 0], [100, 100]], 10, false)")
        self.assertEqual(d, 'M0 0L90 0A10 10 0 0 1 100 10L100 100')
        self.assertIsNone(self.js("curveD({ type: 'path', pts: [[0, 0], [100, 0]], closed: false, rx: 10 })"))   # no inner corner

    def test_straight_points_get_no_arc(self):
        d = self.js("roundD([[0, 0], [50, 0], [100, 0], [100, 100], [0, 100]], 10, true)")
        self.assertEqual(d.count('A'), 4)

    def test_box_of_round_shapes(self):
        self.put("{id: 't', type: 'triangle', x: 100, y: 100, w: 200, h: 150, rx: 20, %s, sw: 4}" % PAINT,
                 "{id: 'p', type: 'path', pts: [[100, 300], [300, 300], [200, 450]], closed: true, rx: 20, %s, sw: 4}" % PAINT)
        self.assertEqual(self.js("bboxOf(byId('t'))"), {'x': 100, 'y': 100, 'w': 200, 'h': 150})
        self.assertEqual(self.js("bboxOf(byId('p'))"), {'x': 100, 'y': 300, 'w': 200, 'h': 150})
        # The round shape is inside its box.
        for id_ in 'tp':
            g = self.js("(() => { const b = shapeEls.get('%s').getBBox(); return [b.x, b.y, b.width, b.height]; })()" % id_)
            b = self.js("bboxOf(byId('%s'))" % id_)
            self.assertGreaterEqual(g[0], b['x'] - 1e-6); self.assertGreaterEqual(g[1], b['y'] - 1e-6)
            self.assertLessEqual(g[0] + g[2], b['x'] + b['w'] + 1e-6); self.assertLessEqual(g[1] + g[3], b['y'] + b['h'] + 1e-6)
        self.js("change(() => { byId('t').rot = 90; })")
        self.assertEqual(self.js("worldBox(byId('t'))"), {'x': 125, 'y': 75, 'w': 150, 'h': 200})

    # ---------------------------------------------------------------- the outline on round corners: pixel probes

    def test_outline_follows_the_round_corner_in_all_positions(self):
        rect = ((100, 60), (130, 90), (-1 / math.sqrt(2), -1 / math.sqrt(2)), 30, 16)   # (box corner, arc center, out, r, sw)
        tp, ta, tb = (400, 260), (480, 60), (560, 260)
        tc, tu, _ = corner_frame(tp, ta, tb, 22)
        pg = pentagon(600, 60, 180, 180)
        pc, pu, _ = corner_frame(pg[0], pg[4], pg[1], 25)
        shapes = [
            ("{id: 'r', type: 'rect', x: 100, y: 60, w: 200, h: 100, rx: 30, %s, sw: 16%%s}" % PAINT, rect[1], rect[2], 30, 16),
            ("{id: 't', type: 'triangle', x: 400, y: 60, w: 160, h: 200, rx: 22, %s, sw: 10%%s}" % PAINT, tc, tu, 22, 10),
            ("{id: 'g', type: 'polygon', n: 5, x: 600, y: 60, w: 180, h: 180, rx: 25, %s, sw: 12%%s}" % PAINT, pc, pu, 25, 12),
        ]
        for align in ['center', 'inside', 'outside']:
            extra = '' if align == 'center' else ", align: '%s'" % align
            for join in ['round', 'miter']:   # the joins do not change a round corner
                self.put(*[s % (extra + ", join: '%s'" % join) for s, *_ in shapes])
                pts = []
                for _, c, u, r, sw in shapes:
                    pts += probes(align, c, u, r, sw)
                self.probe_both(pts, '%s %s' % (align, join))

    def test_inside_outline_with_a_radius_below_the_width_has_a_sharp_inner_corner(self):
        # rect rx 6, sw 16: the inner radius is max(6 - 16, 0) = 0. The inner corner is at (116, 116).
        self.put("{id: 'r', type: 'rect', x: 100, y: 100, w: 200, h: 100, rx: 6, %s, sw: 16, align: 'inside'}" % PAINT,
                 "{id: 'g', type: 'triangle', x: 400, y: 100, w: 200, h: 200, rx: 4, %s, sw: 14, align: 'inside'}" % PAINT)
        tp, ta, tb = (400, 300), (500, 100), (600, 300)
        _, u, th = corner_frame(tp, ta, tb, 4)
        k = 14 / math.sin(th / 2)   # the inner corner of the outline is on the bisector, k from the corner
        ic = (tp[0] - u[0] * k, tp[1] - u[1] * k)
        self.probe_both([(113, 113, RED), (119, 119, BLUE), (ic[0] + u[0] * 3, ic[1] + u[1] * 3, RED), (ic[0] - u[0] * 3, ic[1] - u[1] * 3, BLUE)], 'sharp inner')

    def test_clip_and_hit_paths_are_round(self):
        self.put("{id: 't', type: 'triangle', x: 100, y: 100, w: 200, h: 200, rx: 20, fill: 'none', stroke: '#ff0000', sw: 10, opacity: 1, align: 'outside', join: 'miter'}",
                 "{id: 'u', type: 'triangle', x: 400, y: 100, w: 200, h: 200, rx: 20, %s, sw: 10, align: 'inside'}" % PAINT)
        # The tip of the round triangle: a click on the outline above the arc hits. The join is miter (ratio 2.24, below the limit 4):
        # without the corner radius, the spike of the outline would be at the second click.
        c, u, _ = corner_frame((200, 100), (100, 300), (300, 300), 20)
        self.click_at(c[0] + u[0] * 25, c[1] + u[1] * 25)
        self.assertEqual(self.js('sel'), ['t'])
        self.js('sel = []; render()')
        self.click_at(200, 100 - 10 / math.sin(math.atan(0.5)) + 2)   # inside the miter spike, outside the round outline
        self.assertEqual(self.js('sel'), [])
        hole = self.js("document.getElementById('t.clip').firstChild.getAttribute('d').split('z')[1]")
        self.assertEqual(hole.count('A'), 3)
        self.assertEqual(self.js("document.getElementById('u.clip').firstChild.tagName"), 'path')
        self.assertIn('A', self.js("document.getElementById('u.clip').firstChild.getAttribute('d')"))
        hit = self.js("document.querySelector('#art g[data-id=t] > [pointer-events=stroke]').getAttribute('d')")
        self.assertEqual(hit, self.js("curveD(byId('t'))"))

    # ---------------------------------------------------------------- smooth paths

    SQUARE = "{id: 's', type: 'path', pts: [[300, 200], [400, 200], [400, 300], [300, 300]], closed: true, smooth: true, %s, sw: 12%%s}" % PAINT

    def test_smooth_path_renders_bezier_segments_and_box(self):
        self.put(self.SQUARE % '', "{id: 'o', type: 'path', pts: [[100, 400], [200, 500], [300, 400], [400, 520]], closed: false, smooth: true, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}")
        d = self.js("shapeEls.get('s').getAttribute('d')")
        self.assertEqual((d.count('C'), d.endswith('z'), self.js("shapeEls.get('s').tagName")), (4, True, 'path'))
        self.assertEqual(self.js("shapeEls.get('o').getAttribute('d')").count('C'), 3)
        for id_ in 'so':
            b = self.js("bboxOf(byId('%s'))" % id_)
            g = self.js("(() => { const b = shapeEls.get('%s').getBBox(); return { x: b.x, y: b.y, w: b.width, h: b.height }; })()" % id_)
            for k in 'xywh':
                self.assertAlmostEqual(b[k], g[k], delta=0.01, msg=id_ + k)
        b = self.js("bboxOf(byId('s'))")
        self.assertLess(b['y'], 200 - 5)   # the curve goes out of the box of its points
        self.assertEqual(self.js("worldBox(byId('s'))"), b)
        # A smooth path ignores rx.
        self.js("change(() => { byId('s').rx = 30; })")
        self.assertEqual(self.js("shapeEls.get('s').getAttribute('d')"), d)

    def test_outline_follows_the_smooth_curve_in_all_positions(self):
        self.put(self.SQUARE % '')
        top = self.js("bboxOf(byId('s')).y")   # the top of the curve is at x = 350 (symmetry)
        want = {'center': [(-9, WHITE), (-3, RED), (3, RED), (9, BLUE)],
                'outside': [(-15, WHITE), (-6, RED), (4, BLUE), (12, BLUE)],
                'inside': [(-4, WHITE), (6, RED), (16, BLUE)]}
        for align, probes_ in want.items():
            self.put(self.SQUARE % ('' if align == 'center' else ", align: '%s'" % align))
            self.probe_both([(350, top + dy, col) for dy, col in probes_], 'smooth ' + align)
        self.put(self.SQUARE % ", align: 'outside'")
        hole = self.js("document.getElementById('s.clip').firstChild.getAttribute('d').split('z')[1]")
        self.assertEqual(hole.count('C'), 4)

    def test_click_on_the_curve_outside_the_point_box(self):
        self.put("{id: 's', type: 'path', pts: [[300, 200], [400, 200], [400, 300], [300, 300]], closed: true, smooth: true, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}")
        top = self.js("bboxOf(byId('s')).y")
        self.click_at(350, top)
        self.assertEqual(self.js('sel'), ['s'])

    def test_smooth_after_a_turn(self):
        self.put("{id: 'o', type: 'path', pts: [[100, 400], [200, 500], [300, 400], [400, 520]], closed: false, smooth: true, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}")
        self.js("sel = ['o']; render()")
        before = self.js("smoothSegs(byId('o').pts, false)")
        c = self.js("centerOf(bboxOf(byId('o')))")
        f = self.page.get_by_label('Rotate by')
        f.fill('90'); f.press('Enter')   # counter-clockwise in the UI
        it = self.js("byId('o')")
        self.assertTrue(it['smooth'])
        self.assertNotIn('rot', it)
        after = self.js("smoothSegs(byId('o').pts, false)")
        # The curve turns with the points: each control point is the turned control point (the spline does not depend on the turn).
        for s0, s1 in zip(before, after):
            for p, q in zip(s0, s1):
                x, y = p[0] - c[0], p[1] - c[1]
                self.assertAlmostEqual(q[0], c[0] + y, places=6)
                self.assertAlmostEqual(q[1], c[1] - x, places=6)

    # ---------------------------------------------------------------- pencil

    def dist_to_curve(self, raw, it):
        """The largest distance between the raw stroke and the curve of the item in both directions (stroke points to the
        curve, curve points to the stroke polyline), from dense samples (not the page check)."""
        return self.page.evaluate("""([raw, it, n]) => {
          const segs = smoothSegs(it.pts, it.closed), s = [];
          for (const g of segs) for (let k = 0; k <= n; k++) s.push([bezPt(g, k / n, 0), bezPt(g, k / n, 1)]);
          const toLine = (x, y, l, closed) => { let b = Infinity; const m = l.length;
            for (let i = 0; i < (closed ? m : m - 1); i++) { const [ax, ay] = l[i], [bx, by] = l[(i + 1) % m], dx = bx - ax, dy = by - ay, q = dx * dx + dy * dy;
              const t = q ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / q)) : 0; b = Math.min(b, Math.hypot(x - ax - t * dx, y - ay - t * dy)); }
            return b; };
          let worst = 0;
          for (const [x, y] of raw) worst = Math.max(worst, toLine(x, y, s, false));
          for (const [x, y] of s) worst = Math.max(worst, toLine(x, y, raw, it.closed));
          return worst; }""", [raw, it, 60])

    def test_pencil_makes_a_smooth_curve_within_the_tolerance(self):
        wave = [[100 + i * 2, 300 + 60 * math.sin(i / 25)] for i in range(301)]
        circle = [[400 + 120 * math.cos(t / 120 * math.pi), 300 + 120 * math.sin(t / 120 * math.pi)] for t in range(241)]
        spiral = [[400 + (20 + t / 3) * math.cos(t / 30), 300 + (20 + t / 3) * math.sin(t / 30)] for t in range(400)]
        err = self.js('PENCIL_SMOOTH_ERR_PX')
        for name, raw, closed in [('wave', wave, False), ('circle', circle, True), ('spiral', spiral, False)]:
            self.js("change(() => { D.items = []; })")
            self.js("finishPencil(%r)" % raw)
            it = self.js('D.items[0]')
            self.assertTrue(it.get('smooth'), name)
            self.assertIs(it['closed'], closed, name)
            self.assertLessEqual(self.dist_to_curve(raw, it), err + 1e-6, name)
            old = self.js("simplify(%r, PENCIL_TOL_PX)" % raw)
            self.assertLess(len(it['pts']), len(old), name + ': the coarser tolerance keeps fewer points')

    def test_pencil_with_the_mouse(self):
        self.page.keyboard.press('b')
        m = self.page.mouse
        raw = [(100 + i * 3, 300 + 50 * math.sin(i / 15)) for i in range(150)]
        x, y = self.screen(*raw[0]); m.move(x, y); m.down()
        for p in raw[1:]:
            x, y = self.screen(*p); m.move(x, y)
        m.up()
        it = self.js('D.items[0]')
        self.assertEqual((it['type'], it.get('smooth'), it['closed']), ('path', True, False))
        # The mouse gives whole screen px: 1 px more than the tolerance.
        self.assertLessEqual(self.dist_to_curve([list(p) for p in raw], it), self.js('PENCIL_SMOOTH_ERR_PX') + 1)
        self.assertEqual(self.js("shapeEls.get(D.items[0].id).tagName"), 'path')

    def test_sharp_stroke_keeps_its_corners(self):
        vee = [[100 + i, 100 + 2 * i] for i in range(100)] + [[200 + i, 300 - 2 * i] for i in range(101)]
        self.js("finishPencil(%r)" % vee)
        it = self.js('D.items[0]')
        self.assertNotIn('smooth', it)
        self.assertEqual(it['pts'], [[100, 100], [200, 300], [300, 100]])

    def test_fast_vee_stroke_is_not_smooth(self):
        # Three points only: each stroke point is on the curve, but the curve bulges 6.6 px from the stroke at the tip.
        vee = [[100, 100], [150, 200], [200, 100]]
        self.assertGreater(self.dist_to_curve(vee, {'pts': vee, 'closed': False}), self.js('PENCIL_SMOOTH_ERR_PX'))
        self.js("finishPencil(%r)" % vee)
        it = self.js('D.items[0]')
        self.assertNotIn('smooth', it)
        self.assertEqual(it['pts'], vee)

    def test_pencil_point_limit_with_a_smooth_stroke(self):
        # A dense spiral of 75 turns keeps more than POINTS_MAX points at the coarse tolerance: the bisection cuts it.
        raw = self.js("""(() => { const r = []; for (let i = 0; i <= 15000; i++) { const a = i / 200 * 2 * Math.PI, d = 100 + i * 0.0187;
          r.push([400 + d * Math.cos(a), 300 + d * Math.sin(a)]); } return r; })()""")
        self.assertGreater(self.js("simplifyIdx(%r, PENCIL_SMOOTH_TOL_PX).length" % raw), self.js('POINTS_MAX'))
        self.js("finishPencil(%r)" % raw)
        it = self.js('D.items[0]')
        self.assertTrue(it.get('smooth'))
        self.assertLessEqual(len(it['pts']), self.js('POINTS_MAX'))
        self.assertGreater(len(it['pts']), self.js('POINTS_MAX') * 0.9)
        self.assertIn('fewer details', self.page.locator('#toast').inner_text())
        # Every 40th stroke point is near the curve (a dense check of all points is too slow for a test).
        far = self.page.evaluate("""([raw, it]) => {
          const s = []; for (const g of smoothSegs(it.pts, it.closed)) for (let k = 0; k <= 30; k++) s.push([bezPt(g, k / 30, 0), bezPt(g, k / 30, 1)]);
          let worst = 0;
          for (let i = 0; i < raw.length; i += 40) worst = Math.max(worst, distToLine(raw[i][0], raw[i][1], s, 0, s.length - 1));
          return worst; }""", [raw, it])
        self.assertLessEqual(far, self.js('PENCIL_SMOOTH_ERR_PX'))

    # ---------------------------------------------------------------- resize of a smooth path

    WAVE = "{id: 'o', type: 'path', pts: [[100, 400], [200, 500], [300, 400], [400, 520]], closed: false, smooth: true, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}"

    def assert_box(self, got, want, places=6):
        for k in 'xywh':
            self.assertAlmostEqual(got[k], want[k], places=places, msg='%s: %r is not %r' % (k, got, want))

    def test_resize_fields_hit_the_target_box(self):
        self.put(self.WAVE)
        self.js("sel = ['o']; render()")
        p = self.page
        for ref, field, value in [('top left', 'W', 400), ('middle center', 'H', 300), ('bottom right', 'W', 150), ('top center', 'H', 40)]:
            p.get_by_label('Reference point ' + ref).click()
            b0 = self.js("bboxOf(byId('o'))")
            fx, fy = {'left': 0, 'center': 0.5, 'right': 1}[ref.split()[1]], {'top': 0, 'middle': 0.5, 'bottom': 1}[ref.split()[0]]
            rx, ry = b0['x'] + b0['w'] * fx, b0['y'] + b0['h'] * fy
            f = p.get_by_label(field, exact=True); f.fill(str(value)); f.press('Enter')
            w = value if field == 'W' else b0['w']
            hh = value if field == 'H' else b0['h']
            self.assert_box(self.js("bboxOf(byId('o'))"), {'x': rx - w * fx, 'y': ry - hh * fy, 'w': w, 'h': hh})
            self.assertAlmostEqual(float(p.get_by_label(field, exact=True).input_value()), value, places=9)   # 14 digits: the last one can be off

    def test_resize_handle_hits_the_pointer(self):
        self.put(self.WAVE)
        self.js("sel = ['o']; render()")
        b = self.js("bboxOf(byId('o'))")
        self.drag((b['x'] + b['w'], b['y'] + b['h'] / 2), (650, b['y'] + b['h'] / 2))
        self.assert_box(self.js("bboxOf(byId('o'))"), {'x': b['x'], 'y': b['y'], 'w': 650 - b['x'], 'h': b['h']})
        b = self.js("bboxOf(byId('o'))")
        self.drag((b['x'], b['y']), (60, 350))   # a corner handle: both axes
        self.assert_box(self.js("bboxOf(byId('o'))"), {'x': 60, 'y': 350, 'w': b['x'] + b['w'] - 60, 'h': b['y'] + b['h'] - 350})

    def test_snapping_and_marquee_use_the_curve_box(self):
        self.put(self.SQUARE % '', "{id: 'r', type: 'rect', x: 500, y: 300, w: 50, h: 50, %s, sw: 0}" % PAINT)
        top = self.js("bboxOf(byId('s')).y")
        self.assertEqual(top, 187.5)
        self.drag((525, 325), (525, 325 - 157.5))   # the bottom of the rect to 190: 2.5 from the curve top, 10 from the point box
        self.assertEqual(self.js("byId('r').y + byId('r').h"), top)
        self.js("sel = []; render()")
        self.drag((330, 170), (370, 195))   # a frame that meets the curve box, but not the box of the points (y 200)
        self.assertEqual(self.js('sel'), ['s'])

    # ---------------------------------------------------------------- concave corners, rect corners, speed

    L_SHAPE = "{id: 'el', type: 'path', pts: [[100, 100], [300, 100], [300, 200], [200, 200], [200, 300], [100, 300]], closed: true, rx: 30, %s, sw: 12%%s}" % PAINT

    def test_concave_corner_outline_in_all_positions(self):
        c, u, r, sw = (230, 230), (-1 / math.sqrt(2), -1 / math.sqrt(2)), 30, 12   # the arc center is in the notch, u goes into the shape
        for align in ['center', 'inside', 'outside']:
            self.put(self.L_SHAPE % ('' if align == 'center' else ", align: '%s'" % align))
            pts = []
            for d in [x * 0.5 for x in range(2 * 8, 2 * (r + sw + 8))]:
                inside = d > r
                red = {'center': abs(d - r) < sw / 2, 'outside': max(r - sw, 0) < d < r, 'inside': r < d < r + sw}[align]
                if min(abs(d - e) for e in [r, r - sw / 2, r + sw / 2, r + sw, r - sw]) >= MARGIN:
                    pts.append((c[0] + u[0] * d, c[1] + u[1] * d, RED if red else BLUE if inside else WHITE))
            self.probe_both(pts, 'concave ' + align)

    def test_hole_of_an_outside_outline_stays_in_the_shape(self):
        self.put(self.L_SHAPE % ", align: 'outside'")
        out = self.js("""(() => {
          // Each point of the hole is in the shape, e from its edge (e = SEAM_PX at zoom 1): in a stroke of e + 0.1 on each
          // side of the edge, not in a stroke of e - 0.1.
          const e = SEAM_PX, hole = document.getElementById('el.clip').firstChild.getAttribute('d').split('z')[1] + 'z';
          const shape = svgEl('path', { d: curveD(byId('el')), 'stroke-width': 2 * (e + 0.1) }), thin = svgEl('path', { d: curveD(byId('el')), 'stroke-width': 2 * (e - 0.1) });
          const h = svgEl('path', { d: hole });
          gShapes.append(shape, thin, h);
          const bad = [], n = Math.ceil(h.getTotalLength() / 0.25);
          for (let i = 0; i < n; i++) { const p = h.getPointAtLength(i * 0.25);
            if (!shape.isPointInFill(p) || !shape.isPointInStroke(p) || thin.isPointInStroke(p)) bad.push([+p.x.toFixed(2), +p.y.toFixed(2)]); }
          thin.remove();
          shape.remove(); h.remove();
          return { bad, arcs: (hole.match(/A/g) || []).length }; })()""")
        self.assertEqual(out['arcs'], 6)
        self.assertEqual(out['bad'], [], 'hole points that are not e inside the edge (concave corner)')

    def test_rect_corners_are_circular(self):
        # rx 100 on a 300 x 60 rect: the radius is 30 (half the shorter side). Before M6b, SVG made the corners 100 x 30 (elliptical).
        self.put("{id: 'r', type: 'rect', x: 100, y: 100, w: 300, h: 60, rx: 100, fill: '#0000ff', stroke: 'none', sw: 0, opacity: 1}")
        self.probe_both([(150, 103, BLUE), (101, 101, WHITE), (106, 106, WHITE), (115, 115, BLUE)], 'circular rect')
        self.assertIn('rx="30"', self.js('exportSvg(D)'))
        self.assertNotIn('ry=', self.js('exportSvg(D)'))
        self.assertEqual(self.js("byId('r').rx"), 100)   # the data keeps its value
        self.put("{id: 'r', type: 'rect', x: 100, y: 100, w: 300, h: 60, rx: 100, %s, sw: 10, align: 'outside'}" % PAINT)
        self.probe_both(probes('outside', (130, 130), (-1 / math.sqrt(2), -1 / math.sqrt(2)), 30, 10), 'circular rect outside')

    def test_speed_with_many_smooth_paths(self):
        import time
        self.js("""change(() => { D.items = []; for (let j = 0; j < 300; j++) { const pts = [];
          for (let i = 0; i < 100; i++) pts.push([rnd(10 + i * 7.8), rnd(10 + (j % 30) * 19 + 8 * Math.sin(i / 3 + j))]);
          D.items.push({ id: 'p' + j, type: 'path', pts, closed: false, smooth: true, fill: 'none', stroke: '#000000', sw: 1, opacity: 1 }); } sel = []; })""")
        ms = self.js("(() => { const t = performance.now(); render(); return performance.now() - t; })()")
        self.assertLess(ms, 1500, 'first render of 300 smooth paths (ms)')
        # Again with the curve cache (about 10 ms here; about 150 ms without the cache).
        ms = self.js("(() => { const t = performance.now(); render(); return performance.now() - t; })()")
        self.assertLess(ms, 80, 'render of 300 smooth paths with the cache (ms)')
        self.js("sel = ['p299']; render()")
        b = self.js("bboxOf(byId('p299'))")
        sx, sy = self.screen(*self.js("byId('p299').pts[10]"))
        m = self.page.mouse
        m.move(sx, sy); m.down()
        t = time.perf_counter()
        m.move(sx + 40, sy + 30, steps=10)
        per_step = (time.perf_counter() - t) / 10 * 1000
        m.up()
        self.assertNotEqual(self.js("bboxOf(byId('p299'))"), b)   # it moved
        self.assertLess(per_step, 100, 'one drag step with 300 smooth paths (ms; about 45 here, about 130 without the cache)')

    # ---------------------------------------------------------------- export, data, units, Inspector

    def test_export_equals_canvas_geometry(self):
        self.put("{id: 't', type: 'triangle', x: 100, y: 100, w: 200, h: 150, rx: 20, %s, sw: 4, rot: 15}" % PAINT,
                 "{id: 'g', type: 'polygon', n: 6, x: 400, y: 100, w: 150, h: 150, rx: 10, %s, sw: 4, align: 'outside'}" % PAINT,
                 "{id: 'p', type: 'path', pts: [[100, 300], [200, 380], [300, 300]], closed: false, rx: 15, fill: 'none', stroke: '#000000', sw: 3, opacity: 1}",
                 "{id: 's', type: 'path', pts: [[400, 300], [500, 300], [450, 400]], closed: true, smooth: true, %s, sw: 4, align: 'inside'}" % PAINT)
        root = ET.fromstring(self.js('exportSvg(D)'))
        for id_ in 'tgps':
            ex = [e.get('d') for e in root.find(".//*[@id='%s']" % id_).iter(SVG + 'path')]
            cv = self.js("[...document.querySelector('#art g[data-id=%s]').firstChild.querySelectorAll('path')].map(e => e.getAttribute('d'))"
                         " .concat(document.querySelector('#art g[data-id=%s]').firstChild.tagName === 'path' ? [document.querySelector('#art g[data-id=%s]').firstChild.getAttribute('d')] : [])" % (id_, id_, id_))
            self.assertTrue(ex, id_)
            cv = self.js("%s.map(d => d.replace(DEC_NUM_RE, m => String(exportNum(Number(m), D.unit))))" % cv)   # the export rounds its numbers (final review)
            self.assertEqual(sorted(ex), sorted(cv), id_)
        self.assertEqual(root.find(SVG + "path[@id='p']").get('stroke-linecap'), 'round')

    def test_old_drawings_export_as_before(self):
        self.js("D = cleanDrawing({ w: 800, h: 600, bg: null, items: %s }).drawing; render()" % OLD_ITEMS)
        self.assertEqual(self.js('exportSvg(D)'), OLD_EXPORT_FILE)
        # rx 0 and smooth false change nothing.
        self.js("(() => { D = cleanDrawing({ w: 800, h: 600, bg: null, items: %s.map(it => ['triangle', 'polygon', 'path'].includes(it.type) ? { ...it, rx: 0, ...(it.type === 'path' ? { smooth: false } : {}) } : it) }).drawing; render(); })()" % OLD_ITEMS)
        self.assertEqual(self.js('exportSvg(D)'), OLD_EXPORT_FILE)

    def test_validation(self):
        r = self.clean(
            "{id: 't', type: 'triangle', x: 0, y: 0, w: 10, h: 10, rx: 3}",
            "{id: 'g', type: 'polygon', n: 5, x: 0, y: 0, w: 10, h: 10, rx: 2.5}",
            "{id: 'p', type: 'path', pts: [[0, 0], [10, 0], [5, 9]], closed: true, rx: 1, smooth: true}",
            "{id: 'q', type: 'path', pts: [[0, 0], [10, 0]], smooth: false}",
            "{id: 'b1', type: 'triangle', x: 0, y: 0, w: 10, h: 10, rx: -1}",
            "{id: 'b2', type: 'path', pts: [[0, 0], [10, 0]], smooth: 'yes', rx: 'x'}",
            "{id: 'b3', type: 'ellipse', x: 0, y: 0, w: 10, h: 10, rx: 3}",
            "{id: 'b4', type: 'rect', x: 0, y: 0, w: 10, h: 10, smooth: true}",
            "{id: 'b5', type: 'line', x1: 0, y1: 0, x2: 1, y2: 1, rx: 3}")
        got = {it['id']: (it.get('rx'), it.get('smooth')) for it in r['items']}
        self.assertEqual(got, {'t': (3, None), 'g': (2.5, None), 'p': (1, True), 'q': (None, None), 'b1': (None, None),
                               'b2': (None, None), 'b3': (None, None), 'b4': (None, None), 'b5': (None, None)})
        self.assertNotIn('smooth', r['items'][3])   # false is left out
        ps = r['problems']
        self.assertEqual(len(ps), 6, ps)
        self.assertTrue(any('smooth must be true or false' in p for p in ps))
        self.assertEqual(sum('unknown field' in p for p in ps), 3, ps)   # rx on an ellipse and a line, smooth on a rect

    def test_unit_change_converts_the_radius(self):
        self.put("{id: 't', type: 'triangle', x: 96, y: 96, w: 192, h: 192, rx: 48, %s, sw: 2}" % PAINT,
                 "{id: 'p', type: 'path', pts: [[0, 0], [96, 0], [96, 96]], closed: false, rx: 9.6, smooth: true, fill: 'none', stroke: '#000000', sw: 1, opacity: 1}")
        self.js("change(() => setUnit('in'))")
        t, p = self.js("byId('t')"), self.js("byId('p')")
        self.assertEqual((t['rx'], p['rx'], p['smooth']), (0.5, 0.1, True))
        self.assertEqual(self.js("cleanDrawing(D).problems"), [])
        self.js('undo()')
        self.assertEqual(self.js("byId('t').rx"), 48)

    def test_inspector_corner_radius_and_smooth(self):
        self.put("{id: 't', type: 'triangle', x: 100, y: 100, w: 200, h: 200, %s, sw: 4}" % PAINT,
                 "{id: 'p', type: 'path', pts: [[400, 100], [500, 200], [600, 100]], closed: false, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}",
                 "{id: 'e', type: 'ellipse', x: 100, y: 400, w: 100, h: 100, %s, sw: 4}" % PAINT)
        p = self.page
        self.click_at(200, 250)
        self.assertEqual(self.js('sel'), ['t'])
        f = p.get_by_label('Corner radius'); f.fill('15'); f.press('Enter')
        self.assertEqual(self.js("byId('t').rx"), 15)
        self.assertEqual(self.js("shapeEls.get('t').tagName"), 'path')
        hint = p.locator('#pane-inspect .hint', has_text='Round/Spiked')
        self.assertEqual(hint.count(), 1)
        self.assertIn('Corner radius: the shape', hint.inner_text())
        self.assertIn('a round join cannot round the outer corner: use the corner radius', hint.inner_text())
        f = p.get_by_label('Corner radius'); f.fill('0'); f.press('Enter')
        self.assertNotIn('rx', self.js("byId('t')"))   # 0 is left out
        f = p.get_by_label('Corner radius'); f.fill('15'); f.press('Enter')
        self.js("sel = ['p']; render()")
        self.assertEqual(p.get_by_label('Corner radius').count(), 1)
        p.locator('#pane-inspect label', has_text='Smooth').locator('input').check()
        self.assertTrue(self.js("byId('p').smooth"))
        self.assertEqual(p.get_by_label('Corner radius').count(), 0)   # a smooth path ignores rx
        self.assertEqual(p.locator('#pane-inspect .seg[aria-label="Corners"]').count(), 0)   # no corners: no joins
        self.assertEqual(p.locator('#pane-inspect .hint', has_text='Round/Spiked').count(), 0)
        self.assertEqual([p.locator('#pane-inspect label', has_text=t).count() for t in ['Closed', 'Smooth']], [1, 1])
        p.locator('#pane-inspect label', has_text='Smooth').locator('input').uncheck()
        self.assertNotIn('smooth', self.js("byId('p')"))   # false is left out
        self.js("sel = ['e']; render()")
        self.assertEqual(p.get_by_label('Corner radius').count(), 0)
        self.js('undo(); undo(); undo(); undo(); undo()')
        self.assertNotIn('rx', self.js("byId('t')"))


if __name__ == '__main__':
    unittest.main()
