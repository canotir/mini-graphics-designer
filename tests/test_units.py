"""M2: drawing units, ratios, paper sizes and the SVG export with units."""
import unittest
import xml.etree.ElementTree as ET

from helpers import PageTest

MM_PER_IN = 25.4
RECT = "{id: 'a', type: 'rect', x: 96, y: 0, w: 96, h: 48, fill: '#000000', stroke: 'none', sw: 0.5, opacity: 1}"


class Units(PageTest):
    def setUp(self):
        self.open()

    def drawing_field(self, label):
        """The input or select of the drawing panel with this label."""
        return self.page.locator('#pane-inspect label.fld', has_text=label).locator('input, select')

    def set_field(self, label, value):
        f = self.drawing_field(label)
        f.fill(str(value))
        f.press('Tab')   # as a user: the blur sends the change event

    def test_unit_change_keeps_real_size(self):
        self.js("change(() => { D.items.push(%s); })" % RECT)
        self.drawing_field('Unit').select_option('in')
        it = self.js("byId('a')")
        self.assertEqual((it['x'], it['w'], it['h']), (1, 1, 0.5))
        self.drawing_field('Unit').select_option('mm')
        self.assertAlmostEqual(self.js("byId('a').w"), MM_PER_IN, places=9)

    def test_unit_round_trip_keeps_precision(self):
        self.js("change(() => { D.items.push(%s); for (const u of ['m', 'px', 'ft', 'px', 'in', 'mm', 'cm', 'px']) setUnit(u); })" % RECT)
        d = self.js('D')
        it = d['items'][0]
        for got, want in [(d['w'], 800), (d['h'], 600), (it['x'], 96), (it['w'], 96), (it['sw'], 0.5)]:
            self.assertAlmostEqual(got, want, places=9)   # 8 unit changes: error below 1e-9

    def test_unit_change_keeps_data_valid(self):
        """A large mm drawing changed to px and a tiny px drawing changed to m stay valid at reload."""
        self.js("change(() => { setUnit('mm'); D.w = 100000; D.h = 50000; D.items.push({id: 'a', type: 'rect', x: 90000, y: 0, w: 10, h: 10, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}); setUnit('px'); })")
        r = self.js('cleanDrawing(D)')
        self.assertEqual(r['problems'], [])
        self.assertEqual(len(r['drawing']['items']), 1)
        self.js("change(() => { setUnit('px'); D.w = 2; D.h = 2; D.items = [{id: 't', type: 'text', x: 0, y: 1, text: 'a', size: 1, font: 'sans', weight: 'normal', anchor: 'start', fill: '#000000', stroke: 'none', sw: 0, opacity: 1}]; setUnit('m'); })")
        r = self.js('cleanDrawing(D)')
        self.assertEqual(r['problems'], [])
        self.assertAlmostEqual(r['drawing']['items'][0]['size'], 0.0254 / 96, places=12)

    def test_paper_keeps_orientation_and_unit(self):
        self.drawing_field('Paper').select_option('A4')   # the default drawing is px and landscape
        d = self.js('D')
        self.assertEqual((d['unit'], d['w'], d['h'], d['ratio']), ('mm', 297, 210, 'A'))
        self.page.click('#pane-inspect >> text=Landscape ⇄')
        self.assertEqual(self.js('[D.w, D.h]'), [210, 297])
        self.drawing_field('Unit').select_option('cm')
        self.assertEqual(self.js('paperOf()'), 'A4')
        self.drawing_field('Paper').select_option('Letter')
        d = self.js('D')
        self.assertEqual(d['unit'], 'cm')
        self.assertAlmostEqual(d['w'], 8.5 * 2.54, places=9)
        self.assertEqual(self.js('paperOf()'), 'Letter')

    def test_ratio_lock_keeps_orientation(self):
        self.js("change(() => { D.w = 1600; D.h = 900; })")
        self.drawing_field('Ratio').select_option('16:9')
        self.assertEqual(self.js('[D.w, D.h]'), [1600, 900])   # matches already: no change
        self.set_field('Width', 800)
        self.assertEqual(self.js('[D.w, D.h]'), [800, 450])
        self.set_field('Height', 2000)
        w, h = self.js('[D.w, D.h]')
        self.assertAlmostEqual(w, 2000 * 16 / 9, places=9)
        self.assertEqual(h, 2000)
        self.page.click('#pane-inspect >> text=Landscape ⇄')
        self.set_field('Width', 900)
        self.assertEqual(self.js('[D.w, D.h]'), [900, 1600])

    def test_same_ratio_keeps_paper(self):
        self.drawing_field('Paper').select_option('A4')
        self.drawing_field('Ratio').select_option('free')
        self.drawing_field('Ratio').select_option('A')
        self.assertEqual(self.js('[D.w, D.h, paperOf()]'), [297, 210, 'A4'])

    def test_export_units(self):
        cases = {'px': ('800', '600'), 'mm': ('800', '600mm'), 'cm': ('2', '1cm'), 'in': ('3', '2in')}
        self.assertEqual(ET.fromstring(self.js('exportSvg(D)')).get('width'), '800')
        for unit, (w, h) in list(cases.items())[1:]:
            self.js("change(() => { setUnit(%r); D.w = %s; D.h = %s; })" % (unit, w, h[:-len(unit)]))
            root = ET.fromstring(self.js('exportSvg(D)'))
            self.assertEqual((root.get('width'), root.get('height')), (w + unit, h))
        self.js("change(() => { setUnit('m'); D.w = 2; D.h = 1; })")
        root = ET.fromstring(self.js('exportSvg(D)'))
        self.assertEqual((root.get('width'), root.get('height'), root.get('viewBox')), ('2000mm', '1000mm', '0 0 2 1'))
        self.js("change(() => { setUnit('ft'); })")
        root = ET.fromstring(self.js('exportSvg(D)'))
        self.assertAlmostEqual(float(root.get('width')[:-2]), 2000 / MM_PER_IN, places=2)   # the export rounds its numbers (final review)
        self.assertTrue(root.get('width').endswith('in'))

    def test_defaults_in_mm_are_round(self):
        self.drawing_field('Paper').select_option('A4')
        self.page.keyboard.press('r')
        self.click_at(20, 20)
        it = self.js('D.items[0]')
        self.assertEqual((it['w'], it['h']), (20, 20))   # 100 px = 26.46 mm, made round
        self.page.keyboard.press('l')
        self.drag((10, 100), (100, 100))
        self.assertEqual(self.js('D.items[1].sw'), 0.5)   # 2 px = 0.53 mm

    def test_pointer_positions_are_rounded(self):
        self.drawing_field('Paper').select_option('A4')
        self.js('setZoom(1)')
        self.page.keyboard.press('r')
        self.drag((10.37, 10.37), (60.11, 40.66))
        it = self.js('D.items[0]')
        for k in ('x', 'y', 'w', 'h'):
            self.assertAlmostEqual(it[k] * 10, round(it[k] * 10), places=9)   # 0.1 mm steps at 100 %

    def test_grid_step_keeps_real_size(self):
        self.assertEqual(self.js('gridStep()'), 10)
        self.drawing_field('Unit').select_option('mm')
        self.assertEqual(self.js('gridStep()'), 2)   # 10 px = 2.6 mm, made round
        self.page.keyboard.press('Control+z')   # the grid is a view setting, but undo of a unit change sets the round step again (C12)
        self.assertEqual(self.js('D.unit'), 'px')
        self.assertEqual(self.js('gridStep()'), 10)
        self.page.keyboard.press('Control+Shift+z')
        self.assertEqual(self.js('gridStep()'), 2)

    def test_large_drawing_fits(self):
        self.js("change(() => { setUnit('m'); D.w = 100; D.h = 50; }); zoomFit()")
        self.assertLess(self.js("+art.getAttribute('width')"), 4000)

    def test_ratio_mismatch_is_a_problem(self):
        r = self.js("cleanDrawing({ratio: 'A', w: 100, h: 100, items: []})")
        self.assertEqual(r['drawing']['ratio'], 'A')
        self.assertEqual(len(r['problems']), 1)


if __name__ == '__main__':
    unittest.main()
