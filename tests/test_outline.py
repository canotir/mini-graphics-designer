"""M6: fill and stroke opacity, outline position (center, inside, outside) and corners (round, spiked)."""
import struct
import unittest
import xml.etree.ElementTree as ET
import zlib

from helpers import PageTest

SVG = '{http://www.w3.org/2000/svg}'
RED, BLUE, WHITE = (255, 0, 0), (0, 0, 255), (255, 255, 255)
# A 200 x 100 rect at (100, 100) with a 16 px red outline on a blue fill. The near probes are 4 px from the edge, the far probes 12 px and 24 px.
BOX = "{id: 'a', type: 'rect', x: 100, y: 100, w: 200, h: 100, fill: '#0000ff', stroke: '#ff0000', sw: 16, opacity: 1%s}"
PROBES = {   # x of a probe on the line y = 150; the left edge is at x = 100
    'out_far': 76, 'out_near': 96, 'in_near': 104, 'in_far': 112,
}
EXPECT = {
    'center': {'out_far': WHITE, 'out_near': RED, 'in_near': RED, 'in_far': BLUE},
    'inside': {'out_far': WHITE, 'out_near': WHITE, 'in_near': RED, 'in_far': RED},
    'outside': {'out_far': WHITE, 'out_near': RED, 'in_near': BLUE, 'in_far': BLUE},
}

# Items and their export before M6: old drawings must give the same text.
OLD_ITEMS = r"""[{id: 'r', type: 'rect', x: 10, y: 10, w: 100, h: 50, rx: 5, fill: '#ff0000', stroke: '#000000', sw: 2, opacity: 0.5, rot: 10},
 {id: 'e', type: 'ellipse', x: 10, y: 10, w: 100, h: 50, fill: '#ff0000', stroke: '#000000', sw: 2, opacity: 1},
 {id: 't', type: 'triangle', x: 10, y: 10, w: 100, h: 50, fill: '#ff0000', stroke: '#000000', sw: 2, opacity: 1},
 {id: 'g', type: 'polygon', n: 5, x: 10, y: 10, w: 100, h: 50, fill: '#ff0000', stroke: 'none', sw: 0, opacity: 1},
 {id: 'l', type: 'line', x1: 1, y1: 2, x2: 30, y2: 40, fill: 'none', stroke: '#000000', sw: 3, opacity: 1},
 {id: 'p', type: 'path', pts: [[0, 0], [10, 5], [20, 0]], closed: false, fill: 'none', stroke: '#000000', sw: 3, opacity: 1},
 {id: 'q', type: 'path', pts: [[0, 0], [10, 5], [20, 0]], closed: true, fill: '#00ff00', stroke: '#000000', sw: 3, opacity: 1},
 {id: 'x', type: 'text', x: 50, y: 60, text: 'Hi', size: 20, font: 'serif', weight: 'bold', anchor: 'middle', fill: '#000000', stroke: 'none', sw: 0, opacity: 1},
 {id: 'y', type: 'text', x: 50, y: 90, text: 'A\nB', size: 20, font: 'sans', weight: 'normal', anchor: 'start', fill: '#000000', stroke: '#ff0000', sw: 1, opacity: 1}]"""
OLD_EXPORT = '<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600" viewBox="0 0 800 600">\n  <rect x="10" y="10" width="100" height="50" rx="5" fill="#ff0000" stroke="#000000" stroke-width="2" opacity="0.5" id="r" transform="rotate(10 60 35)"/>\n  <ellipse cx="60" cy="35" rx="50" ry="25" fill="#ff0000" stroke="#000000" stroke-width="2" id="e"/>\n  <polygon points="60,10 110,60 10,60" stroke-linejoin="round" fill="#ff0000" stroke="#000000" stroke-width="2" id="t"/>\n  <polygon points="60,10 107.55282581476,27.274575140626 89.389262614624,55.225424859374 30.610737385376,55.225424859374 12.447174185242,27.274575140626" stroke-linejoin="round" fill="#ff0000" stroke="none" id="g"/>\n  <line x1="1" y1="2" x2="30" y2="40" stroke-linecap="round" fill="none" stroke="#000000" stroke-width="3" id="l"/>\n  <polyline points="0,0 10,5 20,0" stroke-linejoin="round" stroke-linecap="round" fill="none" stroke="#000000" stroke-width="3" id="p"/>\n  <polygon points="0,0 10,5 20,0" stroke-linejoin="round" stroke-linecap="round" fill="#00ff00" stroke="#000000" stroke-width="3" id="q"/>\n  <text x="50" y="60" font-size="20" font-family="Georgia, serif" font-weight="bold" text-anchor="middle" fill="#000000" stroke="none" id="x">Hi</text>\n  <text x="50" y="90" font-size="20" font-family="system-ui, sans-serif" fill="#000000" stroke="#ff0000" stroke-width="1" id="y"><tspan x="50">A</tspan><tspan x="50" dy="1.2em">B</tspan></text>\n</svg>\n'

# The export file rounds the numbers of the attributes to the display precision (final review: 2 decimals in px, at least
# 4 significant digits). The canvas keeps the full numbers (OLD_EXPORT); only the regular polygon has long numbers.
OLD_EXPORT_FILE = OLD_EXPORT.replace('60,10 107.55282581476,27.274575140626 89.389262614624,55.225424859374 30.610737385376,55.225424859374 12.447174185242,27.274575140626',
                                     '60,10 107.55,27.27 89.39,55.23 30.61,55.23 12.45,27.27')


def png_pixels(data):
    """Decodes an 8-bit RGB or RGBA PNG without interlace (as Chromium writes it). Returns (width, rows of bytes, bytes per pixel)."""
    assert data[:8] == b'\x89PNG\r\n\x1a\n'
    pos, idat, w = 8, b'', 0
    while pos < len(data):
        n, kind = struct.unpack('>I4s', data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if kind == b'IHDR':
            w, h, depth, ctype, _, _, inter = struct.unpack('>IIBBBBB', body)
            assert depth == 8 and ctype in (2, 6) and inter == 0
            bpp = 3 if ctype == 2 else 4
        elif kind == b'IDAT':
            idat += body
        pos += 12 + n
    raw, stride, rows, prev = zlib.decompress(idat), w * bpp, [], bytearray(w * bpp)
    for r in range(h):
        f, line = raw[r * (stride + 1)], bytearray(raw[r * (stride + 1) + 1:(r + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b, c = prev[i], prev[i - bpp] if i >= bpp else 0
            if f == 1: line[i] = (line[i] + a) & 255
            elif f == 2: line[i] = (line[i] + b) & 255
            elif f == 3: line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c; pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(line); prev = line
    return rows, bpp


class Outline(PageTest):
    def setUp(self):
        self.open()
        self.js("setZoom(1)")

    def put(self, *items):
        self.js("change(() => { D.items = [%s]; sel = []; })" % ', '.join(items))

    def clean(self, *items):
        return self.js("(() => { const r = cleanDrawing({ w: 800, h: 600, items: [%s] }); return { items: r.drawing.items, problems: r.problems }; })()" % ', '.join(items))

    # ---------------------------------------------------------------- data validation

    def test_opacity_fields_validated(self):
        r = self.clean(BOX % ", fill_op: 0.25, stroke_op: 1", BOX.replace("'a'", "'b'") % ", fill_op: 2, stroke_op: 'x'")
        a, b = r['items']
        self.assertEqual(a['fill_op'], 0.25)
        self.assertNotIn('stroke_op', a)   # 1 is left out
        self.assertNotIn('fill_op', b); self.assertNotIn('stroke_op', b)
        self.assertEqual(len(r['problems']), 2, r['problems'])
        self.assertTrue(any('fill_op' in p for p in r['problems']))

    def test_align_only_on_closed_shapes(self):
        r = self.clean(
            BOX % ", align: 'inside'",
            "{id: 'e', type: 'ellipse', x: 0, y: 0, w: 10, h: 10, align: 'outside'}",
            "{id: 'p', type: 'path', pts: [[0, 0], [10, 0], [5, 9]], closed: true, align: 'outside'}",
            "{id: 'q', type: 'path', pts: [[0, 0], [10, 0], [5, 9]], closed: false, align: 'inside'}",
            "{id: 'l', type: 'line', x1: 0, y1: 0, x2: 10, y2: 10, align: 'outside'}",
            "{id: 't', type: 'text', x: 0, y: 0, text: 'Hi', align: 'inside'}",
            "{id: 'c', type: 'rect', x: 0, y: 0, w: 10, h: 10, align: 'center'}",
            "{id: 'z', type: 'rect', x: 0, y: 0, w: 10, h: 10, align: 'left'}")
        got = {it['id']: it.get('align') for it in r['items']}
        self.assertEqual(got, {'a': 'inside', 'e': 'outside', 'p': 'outside', 'q': None, 'l': None, 't': None, 'c': None, 'z': None})
        self.assertEqual(len(r['problems']), 4, r['problems'])   # q, l, t (not closed) and z (bad value); center is silent
        self.assertFalse(any('unknown field' in p for p in r['problems']))

    def test_join_keeps_the_old_default_per_type(self):
        r = self.clean(
            "{id: 'r1', type: 'rect', x: 0, y: 0, w: 10, h: 10, join: 'miter'}",     # default of rect: left out
            "{id: 'r2', type: 'rect', x: 0, y: 0, w: 10, h: 10, join: 'round'}",
            "{id: 't1', type: 'triangle', x: 0, y: 0, w: 10, h: 10, join: 'round'}", # default of triangle: left out
            "{id: 't2', type: 'triangle', x: 0, y: 0, w: 10, h: 10, join: 'miter'}",
            "{id: 'p1', type: 'path', pts: [[0, 0], [10, 0], [5, 9]], join: 'miter'}",
            "{id: 'e1', type: 'ellipse', x: 0, y: 0, w: 10, h: 10, join: 'round'}",  # no corners
            "{id: 'l1', type: 'line', x1: 0, y1: 0, x2: 1, y2: 1, join: 'miter'}",   # no corners
            "{id: 'b1', type: 'polygon', x: 0, y: 0, w: 10, h: 10, n: 5, join: 'bevel'}")
        got = {it['id']: it.get('join') for it in r['items']}
        self.assertEqual(got, {'r1': None, 'r2': 'round', 't1': None, 't2': 'miter', 'p1': 'miter', 'e1': None, 'l1': None, 'b1': None})
        self.assertEqual(len(r['problems']), 3, r['problems'])
        self.assertIn('an ellipse has no corners', ' '.join(r['problems']))
        self.assertIn('a line has no corners', ' '.join(r['problems']))

    # ---------------------------------------------------------------- canvas rendering

    def attrs(self, sel_css, names):
        return self.js("(() => { const e = document.querySelector(%r); return e && Object.fromEntries(%r.map(n => [n, e.getAttribute(n)])); })()" % (sel_css, names))

    def test_old_drawings_render_as_before(self):
        self.put("{id: 'r', type: 'rect', x: 0, y: 0, w: 10, h: 10, fill: '#000000', stroke: '#ff0000', sw: 2, opacity: 1}",
                 "{id: 't', type: 'triangle', x: 0, y: 0, w: 10, h: 10, fill: '#000000', stroke: '#ff0000', sw: 2, opacity: 1}")
        names = ['stroke-linejoin', 'stroke-miterlimit', 'fill-opacity', 'stroke-opacity', 'stroke-width']
        self.assertEqual(self.attrs('#art g[data-id=r] > rect', names), {'stroke-linejoin': None, 'stroke-miterlimit': None, 'fill-opacity': None, 'stroke-opacity': None, 'stroke-width': '2'})
        self.assertEqual(self.attrs('#art g[data-id=t] > polygon', names)['stroke-linejoin'], 'round')

    def test_canvas_attributes(self):
        self.put(BOX % ", fill_op: 0.5, stroke_op: 0.25",
                 "{id: 't', type: 'triangle', x: 0, y: 0, w: 50, h: 50, fill: '#000000', stroke: '#ff0000', sw: 2, opacity: 1, join: 'miter'}",
                 "{id: 'r', type: 'rect', x: 0, y: 0, w: 50, h: 50, fill: '#000000', stroke: '#ff0000', sw: 2, opacity: 1, join: 'round'}")
        a = self.attrs('#art g[data-id=a] > rect', ['fill-opacity', 'stroke-opacity'])
        self.assertEqual(a, {'fill-opacity': '0.5', 'stroke-opacity': '0.25'})
        t = self.attrs('#art g[data-id=t] > polygon', ['stroke-linejoin', 'stroke-miterlimit'])
        self.assertEqual(t, {'stroke-linejoin': 'miter', 'stroke-miterlimit': str(self.js('MITER_LIMIT'))})
        self.assertEqual(self.attrs('#art g[data-id=r] > rect', ['stroke-linejoin'])['stroke-linejoin'], 'round')

    def test_canvas_inside_and_outside_use_clip_paths(self):
        self.put(BOX % ", align: 'inside', opacity: 0.5, stroke_op: 0.5", BOX.replace("'a'", "'b'") % ", align: 'outside'")
        inner = self.js("""(() => { const g = document.querySelector('#art g[data-id=a] > g');
          const s = g.querySelector('rect[clip-path]');
          return [g.getAttribute('opacity'), s.getAttribute('stroke-width'), s.getAttribute('clip-path'), s.getAttribute('stroke-opacity'),
                  !!document.getElementById('a.clip'), g.querySelector(':scope > rect:not([clip-path])').getAttribute('stroke')]; })()""")
        self.assertEqual(inner, ['0.5', '32', 'url(#a.clip)', '0.5', True, 'none'])
        outer = self.js("""(() => { const g = document.querySelector('#art g[data-id=b] > g');
          const kids = [...g.children].map(e => e.tagName + (e.getAttribute('clip-path') ? '+clip' : ''));
          const c = document.getElementById('b.clip').firstChild;
          return [kids, c.tagName, c.getAttribute('clip-rule')]; })()""")
        self.assertEqual(outer, [['defs', 'rect+clip', 'rect'], 'path', 'evenodd'])   # the outline under the fill

    def test_select_box_is_the_shape_box(self):
        self.put(BOX % ", align: 'outside'")
        self.assertEqual(self.js("worldBox(byId('a'))"), {'x': 100, 'y': 100, 'w': 200, 'h': 100})
        self.click_at(200, 150)
        self.assertEqual(self.js('sel'), ['a'])
        self.page.mouse.click(1, 1)   # off the canvas
        self.js('sel = []; render()')
        self.click_at(90, 150)        # on the outside outline, beyond the shape box
        self.assertEqual(self.js('sel'), ['a'])

    # ---------------------------------------------------------------- export

    def test_export_has_defs_with_safe_ids(self):
        self.put(BOX % ", align: 'inside', fill_op: 0.5",
                 BOX.replace("'a'", "'a-clip'") % ", align: 'outside', join: 'round'",
                 "{id: 'l', type: 'line', x1: 0, y1: 0, x2: 9, y2: 9, fill: 'none', stroke: '#000000', sw: 1, opacity: 1, stroke_op: 0.5}")
        root = ET.fromstring(self.js('exportSvg(D)'))
        ids = [e.get('id') for e in root.iter() if e.get('id')]
        self.assertEqual(len(ids), len(set(ids)), ids)
        self.assertEqual(sorted(ids), sorted(['a', 'a.clip', 'a-clip', 'a-clip.clip', 'l']))
        g = root.find(SVG + "g[@id='a']")
        self.assertIsNotNone(g.find(SVG + 'defs/' + SVG + "clipPath[@id='a.clip']"))
        self.assertEqual(g.find(SVG + 'rect[@clip-path]').get('clip-path'), 'url(#a.clip)')
        self.assertEqual(g.find(SVG + 'rect[@fill-opacity]').get('fill-opacity'), '0.5')
        m = root.find(SVG + "g[@id='a-clip']")
        self.assertEqual(m.find(SVG + 'rect[@clip-path]').get('stroke-linejoin'), 'round')
        self.assertEqual(m.find(SVG + 'defs/' + SVG + 'clipPath/' + SVG + 'path').get('clip-rule'), 'evenodd')
        self.assertEqual(root.find(SVG + "line[@id='l']").get('stroke-opacity'), '0.5')

    # ---------------------------------------------------------------- pixel probes: canvas and export

    def canvas_px(self, x, y):
        sx, sy = self.screen(x, y)
        rows, bpp = png_pixels(self.page.screenshot())
        i = int(sx) * bpp
        return tuple(rows[int(sy)][i:i + 3])

    def export_px(self, pts):
        """Colors of the exported SVG at points in drawing units. The SVG is drawn at its real size (CSS px)."""
        return [tuple(p) for p in self.page.evaluate("""async (pts) => {
          const img = new Image(); img.src = 'data:image/svg+xml,' + encodeURIComponent(exportSvg(D)); await img.decode();
          const k = upx(), c = document.createElement('canvas'); c.width = Math.round(D.w * k); c.height = Math.round(D.h * k);
          const cx = c.getContext('2d'); cx.drawImage(img, 0, 0, c.width, c.height);
          return pts.map(([x, y]) => [...cx.getImageData(Math.floor(x * k), Math.floor(y * k), 1, 1).data.slice(0, 3)]); }""", pts)]

    def near(self, got, want, msg):
        self.assertTrue(all(abs(g - w) <= 8 for g, w in zip(got, want)), '%s: %r is not %r' % (msg, got, want))

    def test_pixel_probe_canvas_and_export(self):
        for align in ['center', 'inside', 'outside']:
            self.put(BOX % (", align: '%s'" % align))
            self.page.mouse.move(1, 1)   # no hover outline
            names = list(PROBES)
            exported = self.export_px([[PROBES[n], 150] for n in names])
            for n, ex in zip(names, exported):
                want = EXPECT[align][n]
                self.near(self.canvas_px(PROBES[n], 150), want, align + ' canvas ' + n)
                self.near(ex, want, align + ' export ' + n)

    # ---------------------------------------------------------------- units, Inspector, undo

    def test_unit_change_keeps_the_new_fields(self):
        self.put(BOX % ", align: 'outside', fill_op: 0.5, stroke_op: 0.75, join: 'round'")
        self.js("change(() => setUnit('mm'))")
        it = self.js("byId('a')")
        self.assertEqual([it['align'], it['fill_op'], it['stroke_op'], it['join']], ['outside', 0.5, 0.75, 'round'])
        self.assertAlmostEqual(it['sw'], 16 * 25.4 / 96, places=9)
        self.assertEqual(self.js("cleanDrawing(D).problems"), [])
        self.assertEqual(self.js("document.getElementById('a.clip') !== null"), True)

    def test_inspector_controls_and_undo(self):
        self.put(BOX % "")
        self.click_at(200, 150)
        p = self.page
        seg = p.locator('#pane-inspect .seg[aria-label="Outline position"]')
        seg.locator('button', has_text='Inside').click()
        self.assertEqual(self.js("byId('a').align"), 'inside')
        self.assertEqual(seg.locator('button[aria-pressed=true]').inner_text(), 'Inside')
        p.locator('#pane-inspect .seg[aria-label="Corners"] button', has_text='Round').click()
        self.assertEqual(self.js("byId('a').join"), 'round')
        f = p.get_by_label('Fill opacity'); f.fill('40'); f.press('Enter')   # the fields are in % (the data keeps 0 to 1)
        self.assertEqual(self.js("byId('a').fill_op"), 0.4)
        s = p.get_by_label('Stroke opacity'); s.fill('30'); s.press('Enter')
        self.assertEqual(self.js("byId('a').stroke_op"), 0.3)
        p.locator('#pane-inspect .seg[aria-label="Outline position"] button', has_text='Center').click()
        self.assertNotIn('align', self.js("byId('a')"))   # the default is left out
        for _ in range(5): self.js('undo()')
        self.assertEqual(self.js("Object.keys(byId('a')).filter(k => ['align', 'join', 'fill_op', 'stroke_op'].includes(k))"), [])
        self.js('redo(); redo()')
        self.assertEqual([self.js("byId('a').align"), self.js("byId('a').join")], ['inside', 'round'])

    def test_controls_only_where_they_apply(self):
        self.put("{id: 'l', type: 'line', x1: 100, y1: 100, x2: 300, y2: 100, fill: 'none', stroke: '#000000', sw: 4, opacity: 1}",
                 "{id: 'e', type: 'ellipse', x: 100, y: 300, w: 100, h: 100, fill: '#000000', stroke: '#ff0000', sw: 4, opacity: 1}")
        self.js("sel = ['l']; render()")
        self.assertEqual(self.page.locator('#pane-inspect .seg:not([aria-label$=" paint"])').count(), 0)   # the Paint controls (M10) apply to all types
        self.js("sel = ['e']; render()")
        self.assertEqual(self.page.locator('#pane-inspect .seg[aria-label="Outline position"]').count(), 1)
        self.assertEqual(self.page.locator('#pane-inspect .seg[aria-label="Corners"]').count(), 0)

    def test_open_path_drops_its_align(self):
        self.put("{id: 'p', type: 'path', pts: [[100, 100], [300, 100], [200, 250]], closed: true, fill: '#000000', stroke: '#ff0000', sw: 4, opacity: 1, align: 'inside'}")
        self.js("sel = ['p']; render()")
        self.page.locator('#pane-inspect label', has_text='closed').locator('input').uncheck()
        it = self.js("byId('p')")
        self.assertFalse(it['closed'])
        self.assertNotIn('align', it)
        self.js('undo()')
        self.assertEqual(self.js("byId('p').align"), 'inside')

    def test_color_picker_keeps_the_alpha(self):
        self.put(BOX % ", stroke: '#ff000080'")
        self.js("sel = ['a']; render()")
        p = self.page
        self.assertEqual(p.get_by_label('Stroke hex').input_value(), '#ff000080')
        self.assertEqual(p.get_by_label('Stroke color').input_value(), '#ff0000')
        p.get_by_label('Stroke color').evaluate("e => { e.value = '#00ff00'; e.dispatchEvent(new Event('input')); e.dispatchEvent(new Event('change')); }")
        self.assertEqual(self.js("byId('a').stroke"), '#00ff0080')
        h = p.get_by_label('Stroke hex'); h.fill('#0000ff'); h.press('Enter')   # a typed color is used as it is
        self.assertEqual(self.js("byId('a').stroke"), '#0000ff')


    # ---------------------------------------------------------------- review fixes (A to J)

    def probe_both(self, pts, msg):
        """pts: [(x, y, color)] in drawing units. Checks the canvas screenshot and the exported SVG."""
        self.page.mouse.move(1, 1)   # no hover outline
        exported = self.export_px([[x, y] for x, y, _ in pts])
        rows, bpp = png_pixels(self.page.screenshot())
        for (x, y, want), ex in zip(pts, exported):
            sx, sy = self.screen(x, y)
            self.near(tuple(rows[int(sy)][int(sx) * bpp:int(sx) * bpp + 3]), want, '%s canvas (%g, %g)' % (msg, x, y))
            self.near(ex, want, '%s export (%g, %g)' % (msg, x, y))

    def test_outside_ring_of_a_wide_outline_is_round(self):
        import math
        self.put("{id: 's', type: 'ellipse', x: 100, y: 100, w: 120, h: 120, fill: '#0000ff', stroke: '#ff0000', sw: 14, opacity: 1, align: 'outside'}")
        pts = []
        for deg in range(0, 360, 45):   # the extreme points and the points at 45° (near the corners of the box)
            c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
            pts += [(160 + 67 * c, 160 + 67 * s, RED), (160 + 80 * c, 160 + 80 * s, WHITE), (160 + 54 * c, 160 + 54 * s, BLUE)]
        self.probe_both(pts, 'ellipse ring')

    def test_hit_area_follows_the_cut(self):
        for align, hit, miss in [('outside', 92, 108), ('inside', 108, 92)]:
            self.put((BOX % ", fill: 'none', align: '%s'") % align)
            self.click_at(miss, 150)
            self.assertEqual(self.js('sel'), [], align + ': a click on the cut side')
            self.click_at(hit, 150)
            self.assertEqual(self.js('sel'), ['a'], align + ': a click on the outline')
            self.assertEqual(self.js("document.querySelector('#art g[data-id=a] > [pointer-events=stroke]').getAttribute('clip-path')"), 'url(#a.clip)')

    def test_outside_outline_goes_a_hairline_under_the_fill(self):
        self.put(BOX % ", align: 'outside'")
        hole = "document.getElementById('a.clip').firstChild.getAttribute('d').split('z')[1]"
        self.assertTrue(self.js(hole).startswith('M100.5 100.5'), self.js(hole))   # SEAM_PX at zoom 1
        self.js('setZoom(2)')
        self.assertTrue(self.js(hole).startswith('M100.25 100.25'), self.js(hole))   # the same on the screen
        self.assertIn('M100.5 100.5', self.js('exportSvg(D)'))   # the export is at 100 %
        self.js('setZoom(1)')
        # A sloped edge with the same color for fill and outline: no light pixels at the edge.
        self.put("{id: 't', type: 'triangle', x: 100, y: 100, w: 200, h: 200, fill: '#ff0000', stroke: '#ff0000', sw: 8, opacity: 1, align: 'outside'}")
        self.probe_both([(x, 200, RED) for x in range(146, 157)], 'seam')   # the left edge is at x = 150 on y = 200

    def test_rotated_mm_export_matches(self):
        import math
        self.js("change(() => setUnit('mm'))")
        self.put("{id: 'a', type: 'rect', x: 50, y: 50, w: 60, h: 30, fill: '#0000ff', stroke: '#ff0000', sw: 4, opacity: 1, align: 'outside', rot: 30}")
        cx, cy, c, s = 80, 65, math.cos(math.radians(30)), math.sin(math.radians(30))
        local = [(0, 0, BLUE), (32, 0, RED), (38, 0, WHITE), (0, 17, RED), (0, 21, WHITE), (-32, -17, RED), (28, 13, BLUE)]
        self.probe_both([(cx + x * c - y * s, cy + x * s + y * c, col) for x, y, col in local], 'rotated mm')

    def test_miter_corners_against_the_computed_tip(self):
        # Tip half angle atan(50 / 100): the miter goes 10 / sin(26.57°) = 22.4 above the tip (limit 4 not reached).
        # Tip half angle atan(5 / 200): the miter would be 40 times 10, more than the limit: the corner is cut flat.
        tri = "{id: '%s', type: 'triangle', x: %d, y: 100, w: %d, h: %d, fill: '#0000ff', stroke: '#ff0000', sw: 20, opacity: 1%s}"
        self.put(tri % ('m', 100, 100, 100, ", join: 'miter'"), tri % ('s', 300, 10, 200, ", join: 'miter'"))
        self.probe_both([(150, 82, RED), (150, 74, WHITE), (305, 95, WHITE), (305, 104, RED)], 'miter')
        self.put(tri % ('m', 100, 100, 100, ''), tri % ('s', 300, 10, 200, ''))
        self.probe_both([(150, 82, WHITE), (150, 94, RED), (305, 95, RED)], 'round')

    def test_old_drawings_export_and_render_unchanged(self):
        self.js("D = cleanDrawing({w: 800, h: 600, bg: null, items: %s}).drawing; render()" % OLD_ITEMS)
        self.assertEqual(self.js('exportSvg(D)'), OLD_EXPORT_FILE)
        # The canvas has the same element for each item (the group of the canvas holds the turn).
        canvas = self.js("""D.items.map(it => { const e = shapeEls.get(it.id).cloneNode(true); e.setAttribute('id', it.id);
          const t = rotAttr(it); if (t) e.setAttribute('transform', t); return '  ' + new XMLSerializer().serializeToString(e).replace(' xmlns="' + NS + '"', ''); })""")
        self.assertEqual(canvas, OLD_EXPORT.splitlines()[1:-1])

    def test_inside_hint_and_labels(self):
        self.put(BOX % ", align: 'inside'")
        self.js("sel = ['a']; render()")
        p = self.page
        self.assertIn('no visible effect', p.locator('#pane-inspect').inner_text())
        self.assertIn('no visible effect', p.locator('#pane-inspect .seg[aria-label="Corners"] button').first.get_attribute('title'))
        tops = [p.get_by_label(n, exact=True).bounding_box()['y'] for n in ['Opacity (%)', 'Fill opacity (%)', 'Stroke opacity (%)', 'Stroke width (px)']]
        self.assertEqual(tops[1], tops[2])   # one row, also when a label takes two lines
        self.assertEqual(tops[0], tops[3])

    def test_read_only_and_keyboard(self):
        self.put(BOX % "")
        self.js("sel = ['a']; render()")
        p = self.page
        p.locator('#pane-inspect .seg[aria-label="Outline position"] button[data-v=inside]').focus()
        p.keyboard.press('Space')
        self.assertEqual(self.js("byId('a').align"), 'inside')
        self.assertEqual(self.js("[document.activeElement.dataset.v, document.activeElement.getAttribute('aria-pressed')]"), ['inside', 'true'])
        p.keyboard.press('Tab'); p.keyboard.press('Enter')   # to Outside
        self.assertEqual(self.js("byId('a').align"), 'outside')
        self.assertEqual(self.js("document.activeElement.dataset.v"), 'outside')
        self.js('readOnly = true; render()')
        segs = p.locator('#pane-inspect .seg button')
        self.assertGreater(segs.count(), 0)
        for i in range(segs.count()):
            self.assertTrue(segs.nth(i).is_disabled())
        self.assertEqual(segs.first.evaluate('e => getComputedStyle(e).opacity'), '0.45')
        self.assertTrue(p.get_by_label('Fill opacity (%)').is_disabled())
        self.assertTrue(p.get_by_label('Stroke opacity (%)').is_disabled())


if __name__ == '__main__':
    unittest.main()
