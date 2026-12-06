"""M10: gradient paint (linear, radial) for fill and outline, and effects (glow, drop shadow)."""
import unittest
import xml.etree.ElementTree as ET

from helpers import PageTest
from test_outline import png_pixels

SVG = '{http://www.w3.org/2000/svg}'
RED, BLUE, WHITE, GREEN = (255, 0, 0), (0, 0, 255), (255, 255, 255), (0, 255, 0)
LIN = "{type: 'linear', angle: %s, stops: [{at: 0, color: '#ff0000'}, {at: 1, color: '#0000ff'}]}"
RAD = "{type: 'radial', cx: 0.5, cy: 0.5, r: 0.5, stops: [{at: 0, color: '#ffffff'}, {at: 1, color: '#000000'}]}"
PERF_ITEMS = 300
PERF_LIMIT_MS = 150      # a render with its next frame, 300 items with a gradient and a glow (measured: about 21 ms; slow CI machines get room)
DRAG_ITEMS = 200
DRAG_LIMIT_MS = 100      # one drag frame (move of one item, render, paint) with 200 glowing items (measured: about 20 ms)
TOL = 10                 # color tolerance of a pixel probe (antialiasing, gradient dithering)


class Paint(PageTest):
    def setUp(self):
        self.open()
        self.js("setZoom(1)")

    def put(self, *items):
        self.js("change(() => { D.items = [%s]; sel = []; })" % ', '.join(items))

    def clean(self, *items, unit='px'):
        return self.js("(() => { const r = cleanDrawing({ unit: '%s', w: 800, h: 600, items: [%s] }); return { items: r.drawing.items, problems: r.problems }; })()" % (unit, ', '.join(items)))

    def near(self, got, want, msg, tol=TOL):
        self.assertTrue(all(abs(g - w) <= tol for g, w in zip(got, want)), '%s: %r is not %r' % (msg, got, want))

    def export_px(self, pts):
        """Colors of the exported SVG at points in drawing units, drawn at real size."""
        return [tuple(p) for p in self.page.evaluate("""async (pts) => {
          const img = new Image(); img.src = 'data:image/svg+xml,' + encodeURIComponent(exportSvg(D)); await img.decode();
          const k = upx(), c = document.createElement('canvas'); c.width = Math.round(D.w * k); c.height = Math.round(D.h * k);
          const cx = c.getContext('2d'); cx.drawImage(img, 0, 0, c.width, c.height);
          return pts.map(([x, y]) => [...cx.getImageData(Math.floor(x * k), Math.floor(y * k), 1, 1).data.slice(0, 3)]); }""", pts)]

    def both_px(self, pts):
        """[(canvas color, export color)] at points in drawing units."""
        self.page.mouse.move(1, 1)   # no hover outline
        exported = self.export_px(pts)
        rows, bpp = png_pixels(self.page.screenshot())
        out = []
        for (x, y), ex in zip(pts, exported):
            sx, sy = self.screen(x, y)
            out.append((tuple(rows[int(sy)][int(sx) * bpp:int(sx) * bpp + 3]), ex))
        return out

    def probe_both(self, pts, msg, tol=TOL):
        for (x, y, want), (cv, ex) in zip(pts, self.both_px([(x, y) for x, y, _ in pts])):
            self.near(cv, want, '%s canvas (%g, %g)' % (msg, x, y), tol)
            self.near(ex, want, '%s export (%g, %g)' % (msg, x, y), tol)

    def export_root(self):
        return ET.fromstring(self.js('exportSvg(D)'))

    # ---------------------------------------------------------------- validation

    def test_gradient_validation(self):
        r = self.clean(
            "{id: 'a', type: 'rect', x: 0, y: 0, w: 10, h: 10, fill: %s}" % (LIN % 450),   # angle out of range: 0
            "{id: 'b', type: 'rect', x: 0, y: 0, w: 10, h: 10, fill: {type: 'radial', cx: 2, cy: 0.25, r: 0, q: 1, stops: [{at: 1, color: '#000000'}, {at: 0.2, color: '#ffffff', z: 1}, {at: 3, color: '#ff0000'}, {at: 0.5, color: 'red'}, 7]}}",
            "{id: 'c', type: 'rect', x: 0, y: 0, w: 10, h: 10, fill: {type: 'conic', stops: []}}",
            "{id: 'd', type: 'rect', x: 0, y: 0, w: 10, h: 10, stroke: {type: 'linear', angle: 90, stops: [{at: 0.5, color: '#00ff00'}, {at: 2, color: '#000000'}]}}",
            "{id: 'e', type: 'rect', x: 0, y: 0, w: 10, h: 10, fill: {type: 'linear', stops: 'x'}}",
            "{id: 'f', type: 'rect', x: 0, y: 0, w: 10, h: 10, fill: {type: 'linear', angle: 190, stops: [%s]}}" % ', '.join("{at: %g, color: '#00000%d'}" % (i / 10, i) for i in range(10)),
            "{id: 'g', type: 'text', x: 0, y: 20, text: 'T', size: 10, fill: %s}" % (LIN % -45))
        it = {i['id']: i for i in r['items']}
        p = r['problems']
        self.assertEqual(it['a']['fill']['angle'], 0)
        self.assertEqual(it['b']['fill'], {'type': 'radial', 'cx': 0.5, 'cy': 0.25, 'r': 0.5, 'stops': [{'at': 0.2, 'color': '#ffffff'}, {'at': 1, 'color': '#000000'}]})   # sorted by at
        self.assertEqual(it['c']['fill'], '#4f8cf7')   # unknown gradient type: the default fill
        self.assertEqual(it['d']['stroke'], '#00ff00')   # one good stop: its color
        self.assertEqual(it['e']['fill'], '#4f8cf7')   # no stops: the default fill
        self.assertEqual(len(it['f']['fill']['stops']), 8)
        self.assertEqual(it['f']['fill']['angle'], -170)   # stored from -180 to below 180
        self.assertEqual(it['g']['fill']['angle'], -45)
        for frag in ['Item 1 fill: bad angle', 'Item 2 fill: bad cx', 'Item 2 fill: bad r', 'unknown field "q"', 'stop 2: unknown field "z"',
                     'stop 3 must be', 'stop 4 must be', 'stop 5 must be', 'Item 3: fill must be a hex color, "none" or a gradient',
                     'Item 4 stroke: a gradient needs 2 to 8 good stops. The color of the stop is used.', 'Item 5 fill: stops must be a list',
                     'Item 6 fill: more than 8 stops']:
            self.assertTrue(any(frag in x for x in p), frag + ' not in ' + repr(p))

    def test_fx_validation(self):
        r = self.clean(
            "{id: 'a', type: 'rect', x: 0, y: 0, w: 10, h: 10, fx: {glow: {color: '#ff00ff', blur: 2}, shadow: {dx: 1, dy: -2, blur: 0, color: '#00000080'}}}",
            "{id: 'b', type: 'rect', x: 0, y: 0, w: 10, h: 10, fx: {glow: {color: 'x', blur: -1, on: 'fill'}, sparkle: {}}}",
            "{id: 'c', type: 'rect', x: 0, y: 0, w: 10, h: 10, fx: {}}",
            "{id: 'd', type: 'rect', x: 0, y: 0, w: 10, h: 10, fx: 5}",
            "{id: 'e', type: 'rect', x: 0, y: 0, w: 10, h: 10, fx: {shadow: {}}}",
            "{id: 'f', type: 'rect', x: 0, y: 0, w: 10, h: 10, fx: {shadow: {dx: 99999, blur: 5000}}}",
            "{id: 'g', type: 'group', fx: {glow: {}}, items: [{id: 'h', type: 'rect', x: 0, y: 0, w: 10, h: 10, fx: {glow: {}}}]}")
        it = {i['id']: i for i in r['items']}
        p = r['problems']
        self.assertEqual(it['a']['fx'], {'glow': {'color': '#ff00ff', 'blur': 2}, 'shadow': {'dx': 1, 'dy': -2, 'blur': 0, 'color': '#00000080'}})
        self.assertEqual(it['b']['fx'], {'glow': {'color': '#ffd54f', 'blur': 6}})
        self.assertNotIn('fx', it['c'])
        self.assertNotIn('fx', it['d'])
        self.assertEqual(it['e']['fx'], {'shadow': {'dx': 4, 'dy': 4, 'blur': 3, 'color': '#00000066'}})
        self.assertEqual(it['f']['fx']['shadow'], {'dx': 4, 'dy': 4, 'blur': 3, 'color': '#00000066'})
        self.assertNotIn('fx', it['g'])   # a group has no effects
        self.assertEqual(it['g']['items'][0]['fx'], {'glow': {'color': '#ffd54f', 'blur': 6}})
        for frag in ['Item 2 fx.glow: bad color', 'Item 2 fx.glow: bad blur', 'fx.glow: unknown field "on"', 'unknown effect "sparkle"',
                     'Item 4: fx must be an object', 'Item 6 fx.shadow: bad dx', 'Item 6 fx.shadow: bad blur', 'Item 7 (g): unknown field "fx"']:
            self.assertTrue(any(frag in x for x in p), frag + ' not in ' + repr(p))
        # The defaults are in the drawing unit: 6 px of glow is 6/96 in.
        r = self.clean("{id: 'a', type: 'rect', x: 0, y: 0, w: 1, h: 1, fx: {glow: {}}}", unit='in')
        self.assertEqual(r['items'][0]['fx']['glow']['blur'], self.js('fromPx(6, "in")'))

    # ---------------------------------------------------------------- canvas and export: attributes and defs

    def test_canvas_defs(self):
        self.put("{id: 'a', type: 'rect', x: 100, y: 100, w: 200, h: 100, fill: %s, fill_op: 0.5, stroke: %s, sw: 4, opacity: 1}" % (LIN % 90, RAD),
                 "{id: 'b', type: 'ellipse', x: 400, y: 100, w: 20, h: 20, fill: '#ff0000', stroke: 'none', sw: 0, opacity: 1, fx: {glow: {color: '#00ff0080', blur: 10}}}")
        a = "document.querySelector('#art g[data-id=a] > g')"
        self.assertEqual(self.js(a + ".firstChild.tagName"), 'defs')
        lg = self.js("(() => { const e = document.getElementById('a.fill'); return [e.tagName, ...['gradientUnits', 'x1', 'y1', 'x2', 'y2'].map(k => e.getAttribute(k))]; })()")
        self.assertEqual(lg, ['linearGradient', 'userSpaceOnUse', '200', '100', '200', '200'])   # 90°: top to bottom of the box
        rg = self.js("(() => { const e = document.getElementById('a.stroke'); return [e.tagName, e.getAttribute('gradientTransform')]; })()")
        self.assertEqual(rg, ['radialGradient', 'translate(200 150) scale(100 50)'])   # an ellipse in the box
        rect = self.js("(() => { const e = document.querySelector('#art g[data-id=a] rect'); return [e.getAttribute('fill'), e.getAttribute('fill-opacity'), e.getAttribute('stroke')]; })()")
        self.assertEqual(rect, ['url(#a.fill)', '0.5', 'url(#a.stroke)'])
        f = self.js("(() => { const e = document.getElementById('b.fx'); return [e.parentNode.parentNode.getAttribute('filter'), ...['filterUnits', 'x', 'y', 'width', 'height'].map(k => e.getAttribute(k)), [...e.children].map(c => c.tagName).join(' ')]; })()")
        # The region: the box, 3 blur values on each side (the default region, 10 % of the box, would cut the glow).
        self.assertEqual(f, ['url(#b.fx)', 'userSpaceOnUse', '370', '70', '80', '80', 'feGaussianBlur feFlood feComposite feMerge'])
        self.assertEqual(self.js("document.querySelector('#b\\\\.fx feFlood').getAttribute('flood-opacity')"), '0.50196078431373')

    def test_export_defs_have_unique_ids(self):
        self.put("{id: 'a', type: 'rect', x: 10, y: 10, w: 100, h: 50, fill: %s, stroke: %s, sw: 6, align: 'outside', opacity: 1, rot: 20, fx: {glow: {color: '#ff0000', blur: 3}, shadow: {dx: 5, dy: 0, blur: 2, color: '#00000066'}}}" % (LIN % 30, LIN % 0),
                 "{id: 'b', type: 'triangle', x: 200, y: 10, w: 80, h: 80, rx: 10, fill: %s, stroke: 'none', sw: 0, opacity: 1}" % RAD,
                 "{id: 'g', type: 'group', items: [{id: 'c', type: 'path', pts: [[0, 0], [50, 10], [20, 60]], closed: true, smooth: true, fill: {type: 'linear', angle: 0, stops: [{at: 0, color: '#ff000080'}, {at: 1, color: '#00ff00'}]}, stroke: 'none', sw: 0, opacity: 1},"
                 " {id: 'd', type: 'text', x: 300, y: 300, text: 'Hello', size: 30, anchor: 'middle', fill: %s, stroke: 'none', sw: 0, opacity: 1, fx: {glow: {color: '#ffff00', blur: 2}}}]}" % (LIN % 0),
                 "{id: 'e', type: 'line', x1: 0, y1: 400, x2: 300, y2: 400, fill: 'none', stroke: %s, sw: 8, opacity: 1}" % (LIN % 0))
        root = self.export_root()
        ids = [e.get('id') for e in root.iter() if e.get('id')]
        self.assertEqual(len(ids), len(set(ids)), ids)
        for want in ['a', 'a.clip', 'a.fill', 'a.stroke', 'a.fx', 'b', 'b.fill', 'g', 'c', 'c.fill', 'd', 'd.fill', 'd.fx', 'e', 'e.stroke']:
            self.assertIn(want, ids)
        # Each url(#...) has its element.
        for e in root.iter():
            for k in ('fill', 'stroke', 'filter', 'clip-path'):
                v = e.get(k)
                if v and v.startswith('url(#'):
                    self.assertIn(v[5:-1], ids, k)
        a = root.find(SVG + "g[@id='a']")
        self.assertEqual(a.get('filter'), 'url(#a.fx)')
        self.assertEqual(a.get('transform'), 'rotate(20 60 35)')
        self.assertEqual(a[0].tag, SVG + 'defs')
        self.assertEqual(a.find(SVG + "rect[@clip-path]").get('stroke'), 'url(#a.stroke)')   # the gradient on the cut outline
        # The shadow offset stays on the page axes: the item turns by 20°, so the offset in its user space turns back by 20°.
        off = a.find('.//' + SVG + 'feOffset')
        self.assertAlmostEqual(float(off.get('dx')), 5 * 0.9396926, places=3)   # the export keeps 4 significant digits (final review)
        self.assertAlmostEqual(float(off.get('dy')), -5 * 0.3420201, places=3)
        self.assertEqual(root.find(SVG + "g[@id='b']/" + SVG + 'path').get('fill'), 'url(#b.fill)')   # M6b round triangle
        g = root.find(SVG + "g[@id='g']")
        self.assertIsNone(g.find(SVG + 'defs'))   # a group g has no defs child
        stops = g.findall('.//' + SVG + "linearGradient[@id='c.fill']/" + SVG + 'stop')
        self.assertEqual([(s.get('offset'), s.get('stop-color'), s.get('stop-opacity')) for s in stops], [('0', '#ff0000', '0.502'), ('1', '#00ff00', None)])   # 0x80 / 255, rounded to 4 significant digits in the export (final review)
        # Text: the gradient spans the text box (the browser box), not the anchor point.
        d = g.find('.//' + SVG + "linearGradient[@id='d.fill']")
        x1, x2 = float(d.get('x1')), float(d.get('x2'))
        self.assertAlmostEqual(x1, self.js("shapeEls.get('d').getBBox().x"), delta=0.006)   # the export rounds to 2 decimals in px (final review)
        self.assertGreater(x2 - x1, 20)
        self.assertAlmostEqual(float(self.js("document.getElementById('d.fill').getAttribute('x1')")), x1, delta=0.006)   # the canvas too
        self.assertLess(float(self.js("document.getElementById('d.fx').getAttribute('x')")), x1)
        # A horizontal line (a box with no height) still gets its gradient along the line.
        e = root.find('.//' + SVG + "linearGradient[@id='e.stroke']")
        self.assertEqual((e.get('x1'), e.get('x2')), ('0', '300'))

    # ---------------------------------------------------------------- pixel probes

    def test_linear_gradient_pixels(self):
        self.put("{id: 'a', type: 'rect', x: 100, y: 100, w: 200, h: 100, fill: %s, stroke: 'none', sw: 0, opacity: 1}" % (LIN % 0))
        self.probe_both([(101, 150, RED), (200, 150, (128, 0, 128)), (299, 150, BLUE), (100, 99, WHITE)], 'angle 0', tol=12)
        self.put("{id: 'a', type: 'rect', x: 100, y: 100, w: 200, h: 100, fill: %s, stroke: 'none', sw: 0, opacity: 1}" % (LIN % 90))
        self.probe_both([(200, 101, RED), (200, 199, BLUE)], 'angle 90 (stored): top to bottom', tol=12)

    def test_radial_gradient_pixels(self):
        self.put("{id: 'a', type: 'rect', x: 100, y: 100, w: 200, h: 100, fill: %s, stroke: 'none', sw: 0, opacity: 1}" % RAD)
        # The center is white; the ellipse edge (r 0.5: half the width, half the height) and outside it are black.
        self.probe_both([(200, 150, WHITE), (299, 150, (0, 0, 0)), (200, 199, (0, 0, 0)), (101, 101, (0, 0, 0)), (250, 150, (128, 128, 128))], 'radial', tol=12)

    def test_glow_shows_outside_and_goes_when_off(self):
        item = "{id: 'a', type: 'rect', x: 200, y: 200, w: 100, h: 100, fill: '#0000ff', stroke: 'none', sw: 0, opacity: 1%s}"
        self.put(item % ", fx: {glow: {color: '#ff0000', blur: 6}}")
        (cv, ex), = self.both_px([(303, 250)])
        for c in (cv, ex):
            self.assertGreater(c[0] - c[1], 60, c)   # red light 3 px outside the edge
        self.probe_both([(250, 250, BLUE), (350, 250, WHITE)], 'glow on')
        self.put(item % '')
        self.probe_both([(303, 250, WHITE)], 'glow off')

    def test_shadow_offset(self):
        self.put("{id: 'a', type: 'rect', x: 200, y: 200, w: 100, h: 100, fill: '#0000ff', stroke: 'none', sw: 0, opacity: 1, fx: {shadow: {dx: 20, dy: 10, blur: 0, color: '#000000'}}}")
        self.probe_both([(310, 250, (0, 0, 0)), (250, 305, (0, 0, 0)), (190, 250, WHITE), (250, 195, WHITE), (250, 250, BLUE)], 'shadow')
        # A turned item: the shadow stays down and to the right on the page.
        self.js("change(() => { byId('a').rot = 90; })")
        self.probe_both([(310, 250, (0, 0, 0)), (190, 250, WHITE), (250, 195, WHITE)], 'turned shadow')

    def test_large_blur_on_a_small_item_is_not_cut(self):
        self.put("{id: 'a', type: 'rect', x: 350, y: 250, w: 100, h: 100, fill: '#0000ff', stroke: 'none', sw: 0, opacity: 1, fx: {glow: {color: '#ff00ff', blur: 40}}}")
        # 60 px outside the edge (1.5 standard deviations): far out of the default filter region (10 % of the box). A cut region shows white.
        for cv, ex in self.both_px([(510, 300), (400, 410), (290, 300)]):
            for c in (cv, ex):
                self.assertLess(c[1], 248, c)
                self.assertGreater(c[0] - c[1], 4, c)

    def test_inside_and_outside_outline_with_a_gradient_stroke(self):
        box = "{id: 'a', type: 'rect', x: 100, y: 100, w: 200, h: 100, fill: '#00ff00', stroke: %s, sw: 16, opacity: 1, align: '%s'}"
        self.put(box % (LIN % 0, 'inside'))
        self.probe_both([(104, 150, RED), (296, 150, BLUE), (96, 150, WHITE), (304, 150, WHITE), (200, 150, GREEN)], 'inside', tol=24)
        self.put(box % (LIN % 0, 'outside'))
        self.probe_both([(96, 150, RED), (304, 150, BLUE), (104, 150, GREEN), (296, 150, GREEN), (80, 150, WHITE)], 'outside', tol=24)

    # ---------------------------------------------------------------- edits

    def test_unit_change_converts_fx(self):
        self.put("{id: 'a', type: 'rect', x: 0, y: 0, w: 96, h: 96, fill: %s, stroke: 'none', sw: 0, opacity: 1, fx: {glow: {color: '#ff0000', blur: 96}, shadow: {dx: 48, dy: -192, blur: 9.6, color: '#000000'}}}" % (LIN % 10))
        self.js("change(() => setUnit('in'))")
        a = self.js("byId('a')")
        self.assertEqual(a['fx'], {'glow': {'color': '#ff0000', 'blur': 1}, 'shadow': {'dx': 0.5, 'dy': -2, 'blur': 0.1, 'color': '#000000'}})
        self.assertEqual(a['fill']['angle'], 10)   # gradients are relative to the box: no lengths
        self.js('undo()')
        self.assertEqual(self.js("byId('a').fx.glow.blur"), 96)

    def test_combine_keeps_the_gradient_of_its_style_source(self):
        self.put("{id: 'a', type: 'rect', x: 0, y: 0, w: 100, h: 100, fill: %s, stroke: %s, sw: 2, opacity: 1, fx: {glow: {color: '#ff0000', blur: 3}}}" % (LIN % 45, RAD),
                 "{id: 'b', type: 'ellipse', x: 50, y: 50, w: 100, h: 100, fill: '#00ff00', stroke: 'none', sw: 0, opacity: 1}")
        self.js("sel = ['a', 'b']; combine('union')")
        r = self.js("byId(sel[0])")
        self.assertEqual(r['type'], 'path')
        self.assertEqual(r['fill'], {'type': 'linear', 'angle': 45, 'stops': [{'at': 0, 'color': '#ff0000'}, {'at': 1, 'color': '#0000ff'}]})
        self.assertEqual(r['stroke']['type'], 'radial')
        self.assertEqual(r['fx'], {'glow': {'color': '#ff0000', 'blur': 3}})
        self.assertEqual(self.js("document.getElementById(sel[0] + '.fill').tagName"), 'linearGradient')
        # Front − back takes the paint of the front item: a plain color.
        self.js('undo()')
        self.js("sel = ['a', 'b']; combine('front')")
        self.assertEqual(self.js("byId(sel[0]).fill"), '#00ff00')

    def test_swatch_replaces_the_gradient(self):
        self.put("{id: 'a', type: 'rect', x: 100, y: 100, w: 100, h: 100, fill: %s, stroke: %s, sw: 2, opacity: 1}" % (LIN % 0, LIN % 0))
        self.js("sel = ['a']; render()")
        self.page.click('#swatches [aria-label="Color #c62828"]')
        self.assertEqual(self.js("byId('a').fill"), '#c62828')
        self.page.click('#swatches [aria-label="Color #2e7d32"]', modifiers=['Shift'])
        self.assertEqual(self.js("byId('a').stroke"), '#2e7d32')
        self.assertIsNone(self.js("document.getElementById('a.fill')"))   # no defs are left

    def test_paint_control_and_undo(self):
        p = self.page
        seg = '#pane-inspect .seg[aria-label="%s paint"] button[data-v=%s]'
        self.put("{id: 'a', type: 'rect', x: 100, y: 100, w: 100, h: 100, fill: '#123456', stroke: 'none', sw: 0, opacity: 1}")
        self.js("sel = ['a']; render()")
        # One visible label per paint: "Fill" on the Paint control, none on the color field below it.
        self.assertEqual(self.js("document.querySelector('#pane-inspect .seg[aria-label=\"Fill paint\"]').parentNode.firstChild.textContent"), 'Fill')
        self.assertEqual(self.js("document.querySelector('[aria-label=\"Fill hex\"]').closest('.fld').firstChild.className"), 'clr')
        two = [{'at': 0, 'color': '#123456'}, {'at': 1, 'color': '#12345600'}]   # the second stop: the same color at 0 % alpha
        p.click(seg % ('Fill', 'linear'))
        self.assertEqual(self.js("byId('a').fill"), {'type': 'linear', 'angle': 0, 'stops': two})
        p.click(seg % ('Fill', 'radial'))
        self.assertEqual(self.js("byId('a').fill"), {'type': 'radial', 'cx': 0.5, 'cy': 0.5, 'r': 0.5, 'stops': two})
        # A stroke gradient on a 0 px outline gets the default width.
        p.click(seg % ('Stroke', 'linear'))
        a = self.js("byId('a')")
        self.assertEqual((a['stroke']['stops'][0]['color'], a['sw']), ('#1f2328', 2))
        p.click(seg % ('Fill', 'color'))
        self.assertEqual(self.js("byId('a').fill"), '#123456')   # the color of the first stop
        # Undo, one step each, from the last edit back: color -> radial, stroke gradient -> none, radial -> linear, linear -> color.
        self.js('undo()')
        self.assertEqual(self.js("byId('a').fill.type"), 'radial')
        self.js('undo()')
        self.assertEqual(self.js("[byId('a').fill.type, byId('a').stroke, byId('a').sw]"), ['radial', 'none', 0])
        self.js('undo()')
        self.assertEqual(self.js("byId('a').fill.type"), 'linear')
        self.js('undo()')
        self.assertEqual(self.js("byId('a').fill"), '#123456')
        # Angle in the UI: counter-clockwise, as the rotation. 90 in the UI is -90 in the data (bottom to top).
        p.click(seg % ('Fill', 'linear'))
        f = p.get_by_label('Fill angle (°)')
        f.fill('90'); f.press('Enter')
        self.assertEqual(self.js("byId('a').fill.angle"), -90)
        self.assertEqual(self.js("document.getElementById('a.fill').getAttribute('y1')"), '200')   # stop 0 at the bottom
        self.assertIn('0° → right, counter-clockwise', self.js("document.querySelector('#pane-inspect .grad').textContent"))
        # Radial fields; a radius below GRAD_R_MIN is not used.
        p.click(seg % ('Fill', 'radial'))
        for label, v in [('Fill center X (0–1)', '0.25'), ('Fill center Y (0–1)', '0.75'), ('Fill radius', '1.5')]:
            f = p.get_by_label(label, exact=True); f.fill(v); f.press('Enter')
        self.assertEqual({k: self.js("byId('a').fill")[k] for k in ('cx', 'cy', 'r')}, {'cx': 0.25, 'cy': 0.75, 'r': 1.5})
        for bad in ('0', '0.0005'):
            f = p.get_by_label('Fill radius', exact=True); f.fill(bad); f.press('Enter')
            self.assertEqual(self.js("byId('a').fill.r"), 1.5)
            self.assertEqual(f.get_attribute('aria-invalid'), 'true')
        # The preview square shows the radial gradient (not a line).
        self.assertIn('radial-gradient', self.js("document.querySelector('#pane-inspect .grad-prev > div').style.backgroundImage"))

    def test_linear_on_a_line_starts_along_the_line(self):
        self.put("{id: 'l', type: 'line', x1: 100, y1: 300, x2: 300, y2: 100, fill: 'none', stroke: '#ff0000', sw: 8, opacity: 1}")
        self.js("sel = ['l']; render()")
        self.page.click('#pane-inspect .seg[aria-label="Stroke paint"] button[data-v=linear]')
        self.assertEqual(self.js("byId('l').stroke.angle"), -45)   # up and to the right on the screen
        self.js("sel = []; render()")   # no selection frame on the probes
        self.probe_both([(104, 296, RED)], 'line start', tol=40)
        (cv, ex), = self.both_px([(296, 104)])
        for c in (cv, ex):
            self.assertGreater(c[1], 200, c)   # the end is near the second stop: red at 0 % alpha on white

    def test_alpha_fields_and_interpolated_new_stop(self):
        p = self.page
        self.put("{id: 'a', type: 'rect', x: 100, y: 100, w: 100, h: 100, fill: {type: 'linear', angle: 0, stops: [{at: 0, color: '#000000'}, {at: 1, color: '#ffffff00'}]}, stroke: 'none', sw: 0, opacity: 1, fx: {glow: {color: '#ff0000', blur: 3}}}")
        self.js("sel = ['a']; render()")
        self.assertEqual(p.get_by_label('Fill stop 2 alpha (%)').input_value(), '0')
        f = p.get_by_label('Fill stop 1 alpha (%)'); f.fill('50'); f.press('Enter')
        self.assertEqual(self.js("byId('a').fill.stops[0].color"), '#00000080')
        f = p.get_by_label('Fill stop 1 alpha (%)'); f.fill('100'); f.press('Enter')
        self.assertEqual(self.js("byId('a').fill.stops[0].color"), '#000000')   # 100 % leaves the alpha out
        f = p.get_by_label('Glow alpha (%)'); f.fill('25'); f.press('Enter')
        self.assertEqual(self.js("byId('a').fx.glow.color"), '#ff000040')
        f = p.get_by_label('Glow alpha (%)'); f.fill('101'); f.press('Enter')
        self.assertEqual(f.get_attribute('aria-invalid'), 'true')
        # Add stop: the middle of the largest gap, with the color of the gradient there (the look stays).
        p.click('[aria-label="Fill: add stop"]')
        self.assertEqual(self.js("byId('a').fill.stops[1]"), {'at': 0.5, 'color': '#80808080'})
        # The stop bar and the preview are on a checker (colors with alpha, dark mode).
        self.assertTrue(self.js("document.querySelector('#pane-inspect .grad-bar').classList.contains('checker')"))

    def test_focus_stays_on_an_enabled_control(self):
        p, k = self.page, self.page.keyboard
        self.put("{id: 'a', type: 'rect', x: 100, y: 100, w: 100, h: 100, fill: %s, stroke: 'none', sw: 0, opacity: 1}" % (LIN % 0))
        self.js("sel = ['a']; render()")
        p.focus('[aria-label="Fill: add stop"]')
        for n in range(3, 9):
            k.press('Enter')
            self.assertEqual(len(self.js("byId('a').fill.stops")), n)
        # At 8 stops, Add stop is off: the focus goes to the color of the new stop.
        active = self.js("document.activeElement.getAttribute('aria-label')")
        self.assertRegex(active, r'^Fill stop \d hex$')
        self.assertTrue(self.js("document.querySelector('[aria-label=\"Fill: add stop\"]').disabled"))
        # Delete down to 2 stops: the Delete buttons go off, and the focus goes to Add stop.
        p.focus('[aria-label="Fill stop 1: delete"]')
        for n in range(7, 1, -1):
            k.press('Enter')
            self.assertEqual(len(self.js("byId('a').fill.stops")), n)
        self.assertEqual(self.js("document.activeElement.getAttribute('aria-label')"), 'Fill: add stop')

    def test_effect_past_the_page_edge_has_a_note(self):
        self.put("{id: 'a', type: 'rect', x: 100, y: 100, w: 100, h: 100, fill: '#000000', stroke: 'none', sw: 0, opacity: 1, fx: {glow: {color: '#ff0000', blur: 10}}}")
        self.js("sel = ['a']; render()")
        note = "!!document.querySelector('#pane-inspect [data-fx-edge]')"
        self.assertFalse(self.js(note))
        self.js("change(() => { byId('a').fx.glow.blur = 40; })")   # 120 px of reach: past the left and top edges
        self.assertTrue(self.js(note))
        self.js("change(() => { byId('a').fx = {shadow: {dx: 700, dy: 0, blur: 0, color: '#000000'}}; })")
        self.assertTrue(self.js(note))

    def test_keyboard_on_the_controls(self):
        p, k = self.page, self.page.keyboard
        self.put("{id: 'a', type: 'rect', x: 100, y: 100, w: 100, h: 100, fill: '#123456', stroke: 'none', sw: 0, opacity: 1}")
        self.js("sel = ['a']; render()")
        # Paint control: Tab reaches it, Enter presses, and the focus stays on the pressed button.
        p.focus('#pane-inspect .seg[aria-label="Fill paint"] button[data-v=color]')
        k.press('Tab'); k.press('Enter')
        self.assertEqual(self.js("byId('a').fill.type"), 'linear')
        self.assertEqual(self.js("document.activeElement.dataset.v + ' ' + document.activeElement.parentNode.getAttribute('aria-label')"), 'linear Fill paint')
        # Add a stop with the keyboard: it goes in the middle of the largest gap.
        p.focus('[aria-label="Fill: add stop"]'); k.press('Enter')
        self.assertEqual(self.js("byId('a').fill.stops.map(s => s.at)"), [0, 0.5, 1])
        self.assertEqual(self.js("document.activeElement.getAttribute('aria-label')"), 'Fill: add stop')
        # A new position sorts the stops; the focus follows the stop.
        p.focus('[aria-label="Fill stop 1 position"]')
        k.press('Control+a'); k.type('0.75'); k.press('Enter')
        self.assertEqual(self.js("byId('a').fill.stops.map(s => [s.at, s.color])"), [[0.5, '#12345680'], [0.75, '#123456'], [1, '#12345600']])   # the new stop has the color in the middle
        self.assertEqual(self.js("document.activeElement.getAttribute('aria-label')"), 'Fill stop 2 position')
        # A stop color from the hex field.
        p.focus('[aria-label="Fill stop 3 hex"]')
        k.press('Control+a'); k.type('#ff000080'); k.press('Enter')
        self.assertEqual(self.js("byId('a').fill.stops[2].color"), '#ff000080')
        # Delete with the keyboard; at 2 stops Delete is off.
        p.focus('[aria-label="Fill stop 1: delete"]'); k.press('Enter')
        self.assertEqual(len(self.js("byId('a').fill.stops")), 2)
        self.assertTrue(self.js("document.querySelector('[aria-label=\"Fill stop 1: delete\"]').disabled"))
        # Effects: Space on the Glow check box, then its blur field.
        p.focus('#pane-inspect input[aria-label=Glow]'); k.press('Space')
        self.assertEqual(self.js("byId('a').fx"), {'glow': {'color': '#ffd54f', 'blur': 6}})
        self.assertEqual(self.js("document.activeElement.getAttribute('aria-label')"), 'Glow')
        f = p.get_by_label('Glow blur (px)'); f.fill('12'); f.press('Enter')
        p.focus('#pane-inspect input[aria-label=Shadow]'); k.press('Space')
        for label, v in [('Shadow X (px)', '-3'), ('Shadow Y (px)', '7'), ('Shadow blur (px)', '0')]:
            f = p.get_by_label(label); f.fill(v); f.press('Enter')
        self.assertEqual(self.js("byId('a').fx"), {'glow': {'color': '#ffd54f', 'blur': 12}, 'shadow': {'dx': -3, 'dy': 7, 'blur': 0, 'color': '#00000066'}})
        p.focus('#pane-inspect input[aria-label=Glow]'); k.press('Space')
        p.focus('#pane-inspect input[aria-label=Shadow]'); k.press('Space')
        self.assertIsNone(self.js("byId('a').fx ?? null"))   # no effect left: the field goes
        self.assertIsNone(self.js("document.querySelector('#art g[data-id=a] [filter]')"))

    def test_read_only(self):
        self.open({'gfx/drawing': {'w': 400, 'h': 300, 'items': [{'id': 'a', 'type': 'rect', 'x': 10, 'y': 10, 'w': 100, 'h': 100,
                   'fill': {'type': 'linear', 'angle': 0, 'stops': [{'at': 0, 'color': '#ff0000'}, {'at': 1, 'color': '#0000ff'}]}, 'fx': {'glow': {}}}]},
                   'meta/schema': {'version': 5}})
        self.assertTrue(self.js('readOnly'))
        self.js("sel = ['a']; render()")
        ctl = self.js("""[...document.querySelectorAll('#pane-inspect .seg[aria-label$=" paint"] button, #pane-inspect .grad input, #pane-inspect .grad button, ' +
          '#pane-inspect .fx-toggles input, #pane-inspect [aria-label^="Glow"]')].map(e => [e.getAttribute('aria-label') || e.textContent, e.disabled])""")
        self.assertGreater(len(ctl), 10)
        self.assertEqual([c for c in ctl if not c[1]], [])
        self.assertEqual(self.js("document.getElementById('a.fill').tagName"), 'linearGradient')   # the canvas shows it

    def test_version_3_project_gets_version_4(self):
        self.open({'gfx/drawing': {'w': 400, 'h': 300, 'items': [{'id': 'a', 'type': 'rect', 'x': 10, 'y': 10, 'w': 100, 'h': 100}]}, 'meta/schema': {'version': 3}})
        self.assertFalse(self.js('readOnly'))
        self.js("sel = ['a']; render()")
        self.page.click('#pane-inspect .seg[aria-label="Fill paint"] button[data-v=linear]')
        self.wait_saved()
        self.assertEqual(self.js("__db.docs['meta/schema']"), {'version': 4})
        self.assertEqual(self.js("__db.docs['gfx/drawing'].items[0].fill.type"), 'linear')

    def test_group_items_keep_paint_and_move_with_the_group(self):
        self.put("{id: 'g', type: 'group', items: [{id: 'a', type: 'rect', x: 100, y: 100, w: 100, h: 100, fill: %s, stroke: 'none', sw: 0, opacity: 1, fx: {glow: {color: '#ff0000', blur: 4}}}]}" % (LIN % 0))
        self.js("sel = ['g']; render()")
        self.assertIsNone(self.js("document.querySelector('#pane-inspect .seg[aria-label=\"Fill paint\"]')"))   # a group has no paint
        self.drag((150, 150), (250, 150))
        self.assertEqual(self.js("document.getElementById('a.fill').getAttribute('x1')"), '200')   # the gradient follows the box

    # ---------------------------------------------------------------- turn, flip, special boxes

    def test_turning_lines_and_paths_turns_a_linear_gradient(self):
        rad = RAD.replace('r: 0.5', 'r: 0.4')
        self.put("{id: 'l', type: 'line', x1: 100, y1: 100, x2: 300, y2: 100, fill: 'none', stroke: %s, sw: 8, opacity: 1}" % (LIN % 0),
                 "{id: 'p', type: 'path', pts: [[100, 200], [300, 200], [200, 300]], closed: true, fill: %s, stroke: 'none', sw: 0, opacity: 1}" % rad)
        self.js("sel = ['l']; render()")
        f = self.page.get_by_label('Rotate by (°)'); f.fill('30'); f.press('Enter')   # the UI counts counter-clockwise: -30 in the data
        self.assertEqual(self.js("byId('l').stroke.angle"), -30)
        self.js("change(() => turnItem(byId('p'), 200, 0, 0))")
        self.assertEqual(self.js("byId('p').fill"), self.js("JSON.parse(JSON.stringify(%s))" % rad))   # radial: kept (approximate)
        self.js("undo(); undo()")
        self.assertEqual(self.js("byId('l').stroke.angle"), 0)
        # A rot in the data goes into the points and into the angle.
        r = self.clean("{id: 'l', type: 'line', x1: 0, y1: 0, x2: 100, y2: 0, rot: 90, stroke: %s}" % (LIN % 170))
        self.assertEqual(r['items'][0]['stroke']['angle'], -100)   # 170 + 90 = 260 = -100
        # The look: a horizontal red-to-blue line turned by 90° (clockwise) is red at the top and blue at the bottom.
        self.put("{id: 'l', type: 'line', x1: 100, y1: 200, x2: 300, y2: 200, fill: 'none', stroke: %s, sw: 10, opacity: 1}" % (LIN % 0))
        self.js("change(() => turnItem(byId('l'), 90, 200, 200))")
        self.probe_both([(200, 104, RED), (200, 296, BLUE)], 'turned line', tol=24)

    def test_flip_by_resize_mirrors_the_gradient(self):
        self.put("{id: 'a', type: 'rect', x: 100, y: 100, w: 200, h: 100, fill: %s, stroke: {type: 'radial', cx: 0.2, cy: 0.3, r: 0.5, stops: [{at: 0, color: '#000000'}, {at: 1, color: '#ffffff'}]}, sw: 2, opacity: 1}" % (LIN % 30))
        self.js("sel = ['a']; render()")
        b = self.page.locator('#art .hnd[data-h=e]').bounding_box()
        x, y = b['x'] + b['width'] / 2, b['y'] + b['height'] / 2
        x1, _ = self.screen(50, 150)
        m = self.page.mouse
        m.move(x, y); m.down(); m.move(x1, y, steps=6); m.up()   # the right side goes past the left side: a flip on x
        a = self.js("byId('a')")
        self.assertEqual((a['x'], a['w']), (50, 50))
        self.assertEqual(a['fill']['angle'], 150)   # 180 - 30
        self.assertEqual((a['stroke']['cx'], a['stroke']['cy']), (0.8, 0.3))
        self.js('undo()')
        # A flip on y (the Inspector has no negative size: the data path is the same scaleItem).
        self.js("change(() => { const it = byId('a'), o = JSON.parse(JSON.stringify(it)), b = bboxOf(it); scaleItem(it, o, b, { x: b.x, y: b.y + b.h, w: b.w, h: -b.h }); })")
        a = self.js("byId('a')")
        self.assertEqual(a['fill']['angle'], -30)
        self.assertEqual((a['stroke']['cx'], a['stroke']['cy']), (0.2, 0.7))
        # The look of the x flip: blue at the left, red at the right.
        self.put("{id: 'a', type: 'rect', x: 100, y: 100, w: 200, h: 100, fill: %s, stroke: 'none', sw: 0, opacity: 1}" % (LIN % 0))
        self.js("change(() => { const it = byId('a'), o = JSON.parse(JSON.stringify(it)), b = bboxOf(it); scaleItem(it, o, b, { x: b.x + b.w, y: b.y, w: -b.w, h: b.h }); })")
        self.probe_both([(102, 150, BLUE), (298, 150, RED)], 'flipped', tol=12)

    def test_flipped_group_mirrors_turned_items(self):
        self.put("{id: 'g', type: 'group', items: [{id: 'a', type: 'rect', x: 100, y: 100, w: 100, h: 50, rot: 30, fill: %s, stroke: 'none', sw: 0, opacity: 1},"
                 " {id: 'b', type: 'rect', x: 300, y: 100, w: 50, h: 50, fill: %s, stroke: 'none', sw: 0, opacity: 1}]}" % (LIN % 10, LIN % 10))
        self.js("change(() => { const it = byId('g'), o = JSON.parse(JSON.stringify(it)), b = bboxOf(it); scaleItem(it, o, b, { x: b.x + b.w, y: b.y, w: -b.w, h: b.h }); })")
        self.assertEqual((self.js("byId('a').rot"), self.js("byId('a').fill.angle")), (-30, 170))
        self.assertEqual(self.js("byId('b').fill.angle"), 170)

    def test_zero_size_box_and_tiny_radius(self):
        self.put("{id: 'l', type: 'line', x1: 100, y1: 200, x2: 300, y2: 200, fill: 'none', stroke: %s, sw: 10, opacity: 1}" % RAD,
                 "{id: 'a', type: 'rect', x: 400, y: 100, w: 100, h: 100, fill: {type: 'radial', cx: 0.5, cy: 0.5, r: 0.001, stops: [{at: 0, color: '#ffffff'}, {at: 1, color: '#000000'}]}, stroke: 'none', sw: 0, opacity: 1}")
        # The line has no height: the ellipse takes the line length on both axes (a scale of 0 does not paint).
        self.assertEqual(self.js("document.getElementById('l.stroke').getAttribute('gradientTransform')"), 'translate(200 200) scale(100 100)')
        self.probe_both([(200, 200, WHITE), (296, 200, (0, 0, 0)), (450, 120, (0, 0, 0))], 'zero height and tiny r', tol=24)
        r = self.clean("{id: 'a', type: 'rect', x: 0, y: 0, w: 1, h: 1, fill: {type: 'radial', r: 0.0009, stops: [{at: 0, color: '#ffffff'}, {at: 1, color: '#000000'}]}}")
        self.assertEqual(r['items'][0]['fill']['r'], 0.5)
        self.assertTrue(any('bad r' in x for x in r['problems']))

    def test_hull_keeps_the_gradient(self):
        self.put("{id: 'a', type: 'rect', x: 0, y: 0, w: 100, h: 100, fill: %s, stroke: 'none', sw: 0, opacity: 1, fx: {shadow: {dx: 2, dy: 2, blur: 1, color: '#00000080'}}}" % (LIN % 20),
                 "{id: 'b', type: 'ellipse', x: 150, y: 0, w: 50, h: 50, fill: '#00ff00', stroke: 'none', sw: 0, opacity: 1}")
        self.js("sel = ['a', 'b']; hullSel()")
        h = self.js("byId(sel[0])")
        self.assertEqual(h['fill']['angle'], 20)
        self.assertEqual(h['fx']['shadow']['dx'], 2)
        self.assertIsNot(self.js("byId(sel[0]).fill === byId('a').fill"), True)   # its own copy

    def test_element_cache_rebuilds_on_zoom_and_unit_change(self):
        self.put("{id: 'a', type: 'rect', x: 100, y: 100, w: 100, h: 100, fill: %s, stroke: 'none', sw: 0, opacity: 1, fx: {glow: {color: '#ff0000', blur: 4}}}" % (LIN % 0),
                 "{id: 'o', type: 'rect', x: 300, y: 100, w: 100, h: 100, fill: '#0000ff', stroke: '#ff0000', sw: 8, opacity: 1, align: 'outside'}")
        el = "document.getElementById('%s')"
        self.js("window.__a = %s; window.__o = %s" % (el % 'a.fx', el % 'o.clip'))
        self.js('render()')
        self.assertTrue(self.js("__a === %s && __o === %s" % (el % 'a.fx', el % 'o.clip')))   # unchanged: kept
        self.js('setZoom(2)')
        self.assertTrue(self.js("__a === %s" % (el % 'a.fx')))   # the zoom does not change a gradient or a filter
        self.assertFalse(self.js("__o === %s" % (el % 'o.clip')))   # the seam of an outside outline under a fill is in screen px
        self.js("change(() => setUnit('in'))")
        self.assertFalse(self.js("__a === %s" % (el % 'a.fx')))
        self.assertAlmostEqual(float(self.js("%s.getAttribute('x')" % (el % 'a.fx'))), (100 - 3 * 4) / 96, places=9)

    def test_text_in_a_hidden_canvas_gets_its_box_later(self):
        self.js("document.querySelector('.canvas-wrap').style.display = 'none'")
        self.put("{id: 't', type: 'text', x: 300, y: 300, text: 'Hello world', size: 40, anchor: 'middle', fill: %s, stroke: 'none', sw: 0, opacity: 1}" % (LIN % 0))
        self.assertEqual(self.js("document.getElementById('t.fill').getAttribute('x1')"), '300')   # no layout: the fallback box at the anchor
        self.js("document.querySelector('.canvas-wrap').style.display = ''; render()")
        x1 = float(self.js("document.getElementById('t.fill').getAttribute('x1')"))
        self.assertAlmostEqual(x1, self.js("shapeEls.get('t').getBBox().x"), places=3)
        self.assertLess(x1, 280)

    # ---------------------------------------------------------------- performance

    def test_render_time_with_300_glowing_gradients(self):
        def drawing(fx):
            items = []
            for i in range(PERF_ITEMS):
                it = {'id': 'r%d' % i, 'type': 'rect', 'x': (i % 20) * 40, 'y': (i // 20) * 40, 'w': 30, 'h': 30, 'fill': '#4f8cf7'}
                if fx:
                    it['fill'] = {'type': 'linear', 'angle': 45, 'stops': [{'at': 0, 'color': '#ff0000'}, {'at': 1, 'color': '#0000ff'}]}
                    it['fx'] = {'glow': {'color': '#ffd54f', 'blur': 6}}
                items.append(it)
            return {'w': 800, 'h': 600, 'items': items}
        res = {}
        for fx in (False, True):
            self.open({'gfx/drawing': drawing(fx), 'meta/schema': {'version': 4}})
            res[fx] = self.page.evaluate("""async () => {
              const frame = () => new Promise(r => requestAnimationFrame(() => setTimeout(r, 0)));
              const m = async fn => { const ts = []; for (let i = 0; i < 9; i++) { await frame(); const t0 = performance.now(); fn(); await frame(); ts.push(performance.now() - t0); } return ts.sort((a, b) => a - b)[4]; };
              return { render: await m(() => render()), moveOne: await m(() => { D.items[0].x += 1; render(); }) }; }""")
        print('\nM10 render ms (median, with the next frame), %d rects: plain %r, gradient + glow %r' % (PERF_ITEMS, res[False], res[True]))
        self.assertLess(res[True]['render'], PERF_LIMIT_MS)
        self.assertLess(res[True]['moveOne'], PERF_LIMIT_MS)
        # Kept elements: a render of unchanged items does not build them again.
        self.assertTrue(self.js("(() => { const e = document.getElementById('r5.fx'); render(); return e === document.getElementById('r5.fx'); })()"))

    def test_drag_leaves_out_the_effects(self):
        items = [{'id': 'r%d' % i, 'type': 'rect', 'x': (i % 20) * 40, 'y': (i // 20) * 40, 'w': 30, 'h': 30,
                  'fill': {'type': 'radial', 'cx': 0.5, 'cy': 0.5, 'r': 0.5, 'stops': [{'at': 0, 'color': '#ffffff'}, {'at': 1, 'color': '#0000ff'}]},
                  'fx': {'glow': {'color': '#ffd54f', 'blur': 30}, 'shadow': {'dx': 4, 'dy': 4, 'blur': 10, 'color': '#00000066'}}} for i in range(DRAG_ITEMS)]
        self.open({'gfx/drawing': {'w': 800, 'h': 600, 'items': items}, 'meta/schema': {'version': 4}})
        self.js('setZoom(1)')
        filt = "getComputedStyle(document.querySelector('#art g[data-id=r5] > g')).filter"
        self.assertEqual(self.js(filt), 'url("#r5.fx")')
        x, y = self.screen(15, 15)
        m = self.page.mouse
        m.move(x, y); m.down(); m.move(x + 40, y + 30, steps=5)
        self.assertEqual(self.js(filt), 'none')   # during the drag
        ms = self.page.evaluate("""async () => {
          const frame = () => new Promise(r => requestAnimationFrame(() => setTimeout(r, 0)));
          const ts = [];
          for (let i = 0; i < 9; i++) { await frame(); const t0 = performance.now(); byId('r0').x += 1; renderShapes(); renderOverlay(); await frame(); ts.push(performance.now() - t0); }
          return ts.sort((a, b) => a - b)[4]; }""")
        print('\nM10 drag frame ms (median), %d items with gradient, glow and shadow: %.1f' % (DRAG_ITEMS, ms))
        self.assertLess(ms, DRAG_LIMIT_MS)
        m.up()
        self.assertEqual(self.js(filt), 'url("#r5.fx")')   # back at the end of the drag
        self.assertEqual(self.js("document.getElementById('r0.fx').tagName"), 'filter')
        # Esc cancels a drag: the effects come back too.
        m.move(x + 40, y + 30); m.down(); m.move(x + 80, y + 60, steps=5)
        self.assertEqual(self.js(filt), 'none')
        self.page.keyboard.press('Escape')
        m.up()
        self.assertEqual(self.js(filt), 'url("#r5.fx")')


if __name__ == '__main__':
    unittest.main()
