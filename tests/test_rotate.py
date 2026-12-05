"""M4c: rotation with a second click on the selection, rotation handles and a movable rotation center."""
import math
import unittest
import xml.etree.ElementTree as ET

from helpers import PageTest

RECT = "{id: 'a', type: 'rect', x: 100, y: 100, w: 200, h: 100, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}"


class Rotate(PageTest):
    def setUp(self):
        self.open()
        self.js("setZoom(1); setView(() => { V.snap = {page: false, objects: false, grid: false, guides: false}; }); change(() => { D.items.push(%s); })" % RECT)

    def second_click(self):
        self.click_at(200, 150)   # select
        self.click_at(200, 150)   # again: rotate mode

    def handle(self, sel):
        b = self.page.locator(sel).bounding_box()
        return b['x'] + b['width'] / 2, b['y'] + b['height'] / 2

    def test_click_again_toggles_rotate_mode(self):
        self.second_click()
        self.assertTrue(self.js('rotMode'))
        self.assertEqual(self.page.locator('#art .rhnd').count(), 4)
        self.assertEqual(self.page.locator('#art .hnd').count(), 0)
        self.click_at(150, 120)   # not on the rotation center handle in the middle
        self.assertFalse(self.js('rotMode'))
        self.assertEqual(self.page.locator('#art .hnd').count(), 8)

    def test_rotate_90_with_shift_around_center(self):
        self.second_click()
        x0, y0 = self.handle('#art .rhnd[data-r=se]')
        cx, cy = self.screen(200, 150)
        # Turn the handle by about 90° (clockwise on the screen) around the center; Shift rounds to 15° steps.
        r = math.hypot(x0 - cx, y0 - cy)
        a0 = math.atan2(y0 - cy, x0 - cx)
        m = self.page.mouse
        m.move(x0, y0); m.down()
        self.page.keyboard.down('Shift')
        for k in range(1, 11):
            a = a0 + math.radians(88) * k / 10
            m.move(cx + r * math.cos(a), cy + r * math.sin(a))
        m.up(); self.page.keyboard.up('Shift')
        a = self.js("byId('a')")
        self.assertEqual((a['rot'], a['x'], a['y']), (90, 100, 100))   # the center stays: only the angle changes
        wb = self.js("worldBox(byId('a'))")
        self.assertAlmostEqual(wb['w'], 100, places=6)
        self.assertAlmostEqual(wb['h'], 200, places=6)

    def turn(self, sel, cx, cy, deg, shift=True, esc=False):
        """Drags a handle round the screen point (cx, cy) by deg degrees, clockwise on the screen."""
        x0, y0 = self.handle(sel)
        r, a0 = math.hypot(x0 - cx, y0 - cy), math.atan2(y0 - cy, x0 - cx)
        m = self.page.mouse
        m.move(x0, y0); m.down()
        if shift:
            self.page.keyboard.down('Shift')
        for k in range(1, 13):
            a = a0 + math.radians(deg) * k / 12
            m.move(cx + r * math.cos(a), cy + r * math.sin(a))
        if esc:
            self.page.keyboard.press('Escape')
        m.up()
        if shift:
            self.page.keyboard.up('Shift')

    def test_pivot_moves_the_turn(self):
        self.second_click()
        x, y = self.handle('#art .pivot circle')
        tx, ty = self.screen(100, 100)   # the top left corner as rotation center
        m = self.page.mouse
        m.move(x, y); m.down(); m.move(tx, ty, steps=4); m.up()
        self.assertEqual(self.js('pivot'), {'x': 100, 'y': 100})
        self.turn('#art .rhnd[data-r=se]', tx, ty, 178)   # Shift: 180
        a = self.js("byId('a')")
        self.assertEqual(a['rot'], -180)
        wb = self.js("worldBox(byId('a'))")
        self.assertAlmostEqual(wb['x'], -100, places=6)
        self.assertAlmostEqual(wb['y'], 0, places=6)

    def test_escape_cancels_turn(self):
        self.second_click()
        cx, cy = self.screen(200, 150)
        self.turn('#art .rhnd[data-r=se]', cx, cy, 60, esc=True)
        self.assertNotIn('rot', self.js("byId('a')"))
        self.assertEqual(self.js('sel'), ['a'])
        self.assertIsNone(self.js('drag'))

    def test_turn_shows_angle_tip_and_cursor(self):
        self.second_click()
        x0, y0 = self.handle('#art .rhnd[data-r=se]')
        m = self.page.mouse
        m.move(x0, y0); m.down(); m.move(x0 - 40, y0 + 40, steps=4)
        self.assertTrue(self.page.inner_text('#guide-tip').endswith('°'))
        self.assertIn('url(', self.js("getComputedStyle(document.body).cursor"))
        m.up()
        self.assertTrue(self.page.locator('#guide-tip').is_hidden())

    def test_dead_zone_and_one_undo_step(self):
        self.second_click()
        n = self.js('undoStack.length')
        x0, y0 = self.handle('#art .rhnd[data-r=se]')
        m = self.page.mouse
        m.move(x0, y0); m.down(); m.move(x0 + 1, y0); m.up()   # jitter: no turn
        self.assertEqual(self.js('undoStack.length'), n)
        cx, cy = self.screen(200, 150)
        self.turn('#art .rhnd[data-r=se]', cx, cy, 45)
        self.assertEqual(self.js('undoStack.length'), n + 1)

    def test_shift_gives_final_angle_on_step(self):
        self.js("change(() => { byId('a').rot = -7; })")
        self.second_click()
        cx, cy = self.screen(200, 150)
        self.turn('#art .rhnd[data-r=se]', cx, cy, 33)
        self.assertEqual(self.js("byId('a').rot") % 15, 0)

    def test_pivot_follows_move_and_resets_on_new_selection(self):
        self.second_click()
        x, y = self.handle('#art .pivot circle')
        tx, ty = self.screen(100, 100)
        m = self.page.mouse
        m.move(x, y); m.down(); m.move(tx, ty, steps=4); m.up()
        self.drag((250, 180), (300, 230))   # move the item by 50, 50
        self.assertEqual(self.js('pivot'), {'x': 150, 'y': 150})
        self.js("change(() => { D.items.push({id: 'b', type: 'rect', x: 500, y: 400, w: 50, h: 50, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}); })")
        self.page.click('[data-tab=layers]')
        self.page.click('#pane-layers .row-btn:has-text("b")')
        self.assertEqual((self.js('pivot'), self.js('rotMode')), (None, False))

    def test_click_on_center_switches_back(self):
        self.second_click()
        x, y = self.handle('#art .pivot circle')
        self.page.mouse.click(x, y)
        self.assertFalse(self.js('rotMode'))

    def test_text_turns_around_anchor_and_export_matches(self):
        self.js("change(() => { D.items.push({id: 't', type: 'text', x: 400, y: 300, text: 'Hello world', size: 24, font: 'sans', weight: 'normal', anchor: 'start', fill: '#000000', stroke: 'none', sw: 0, opacity: 1, rot: 90}); })")
        g = self.js("gShapes.querySelector('[data-id=t]').getAttribute('transform')")
        self.assertEqual(g, 'rotate(90 400 300)')
        t = [e for e in ET.fromstring(self.js('exportSvg(D)')) if e.get('id') == 't'][0]
        self.assertEqual(t.get('transform'), g)
        self.js("change(() => { byId('t').text = 'A much longer text now'; })")
        self.assertEqual(self.js("gShapes.querySelector('[data-id=t]').getAttribute('transform')"), g)   # no jump

    def test_double_click_edits_text(self):
        self.js("change(() => { D.items.push({id: 't', type: 'text', x: 400, y: 300, text: 'Hi', size: 40, font: 'sans', weight: 'normal', anchor: 'start', fill: '#000000', stroke: 'none', sw: 0, opacity: 1}); })")
        x, y = self.screen(410, 290)
        self.page.mouse.dblclick(x, y)
        self.assertTrue(self.page.locator('#dlg').is_visible())
        self.assertFalse(self.js('rotMode'))

    def test_line_turn_goes_into_points(self):
        self.js("change(() => { D.items = [{id: 'l', type: 'line', x1: 100, y1: 100, x2: 300, y2: 100, fill: 'none', stroke: '#000000', sw: 4, opacity: 1}]; })")
        self.click_at(200, 100); self.click_at(150, 100)
        cx, cy = self.screen(200, 100)
        self.turn('#art .rhnd[data-r=se]', cx, cy, 88)
        l = self.js("byId('l')")
        self.assertNotIn('rot', l)
        self.assertEqual((l['x1'], l['y1'], l['x2'], l['y2']), (200, 0, 200, 200))
        r = self.js("cleanDrawing({items: [{id: 'l', type: 'line', x1: 0, y1: 0, x2: 2, y2: 0, rot: 90}]})")
        self.assertEqual([r['drawing']['items'][0][k] for k in ('x1', 'y1', 'x2', 'y2')], [1, -1, 1, 1])

    def test_several_items_turn_together(self):
        self.js("change(() => { D.items.push({id: 'b', type: 'rect', x: 400, y: 100, w: 100, h: 100, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}); }); sel = ['a', 'b']; render()")
        self.click_at(450, 150)   # again: rotate mode
        self.assertTrue(self.js('rotMode'))
        self.assertEqual(self.page.locator('#art g rect[stroke-dasharray]').count(), 1)   # the dashed group frame
        cx, cy = self.screen(300, 150)
        self.turn('#art .rhnd[data-r=se]', cx, cy, 88)
        self.assertEqual((self.js("byId('a').rot"), self.js("byId('b').rot")), (90, 90))

    def test_resize_turned_item_keeps_opposite_side(self):
        self.js("change(() => { byId('a').rot = 90; }); sel = ['a']; render()")
        before = self.js("(() => { const it = byId('a'), b = bboxOf(it), c = centerOf(b); return rotPt(b.x, b.y + b.h / 2, c[0], c[1], 90); })()")   # the w side on the screen
        x, y = self.handle('#art .hnd[data-h=e]')
        m = self.page.mouse
        m.move(x, y); m.down(); m.move(x, y + 50, steps=4); m.up()   # the e side of a 90° item points down
        a = self.js("byId('a')")
        self.assertAlmostEqual(a['w'], 250, places=6)
        after = self.js("(() => { const it = byId('a'), b = bboxOf(it), c = centerOf(b); return rotPt(b.x, b.y + b.h / 2, c[0], c[1], 90); })()")
        self.assertAlmostEqual(after[0], before[0], places=6)
        self.assertAlmostEqual(after[1], before[1], places=6)

    def test_inspector_rotation_and_export(self):
        self.js("sel = ['a']; render()")
        f = self.page.locator('#pane-inspect label.fld', has_text='Rotation').locator('input')
        f.fill('270'); f.press('Tab')   # the UI counts counter-clockwise: 270 = -90 = 90 clockwise in the data
        self.assertEqual(self.js("byId('a').rot"), 90)
        rect = [e for e in ET.fromstring(self.js('exportSvg(D)')) if e.get('id') == 'a'][0]
        self.assertEqual(rect.get('transform'), 'rotate(90 200 150)')
        f = self.page.locator('#pane-inspect label.fld', has_text='Rotation').locator('input')
        self.assertEqual(f.input_value(), '-90')
        f = self.page.locator('#pane-inspect label.fld', has_text='Rotation').locator('input')
        f.fill('0'); f.press('Tab')
        self.assertNotIn('rot', self.js("byId('a')"))

    def test_rot_validation(self):
        r = self.js("cleanDrawing({items: [{id: 'a', type: 'rect', x: 0, y: 0, w: 1, h: 1, rot: 270}, {id: 'b', type: 'rect', x: 0, y: 0, w: 1, h: 1, rot: '9'}, {id: 'c', type: 'rect', x: 0, y: 0, w: 1, h: 1, rot: 360}, {id: 'd', type: 'rect', x: 0, y: 0, w: 1, h: 1, rot: 450}]})")
        items = r['drawing']['items']
        self.assertEqual(items[0]['rot'], -90)   # stored from -180 to below 180
        self.assertEqual(self.js('[normDeg(-180.0000000000001), normDeg(180), normDeg(-1e-13), normDeg(12.3456)]'), [-180, -180, 0, 12.35])
        for it in items[1:]:
            self.assertNotIn('rot', it)   # '9' and 450: bad; 360: 0
        self.assertEqual(len(r['problems']), 2)

    def test_snap_and_marquee_use_turned_box(self):
        self.js("change(() => { byId('a').rot = 90; }); setView(() => { V.snap.objects = true; })")
        t = self.js("snapTargets(new Set())")
        self.assertIn(150, [round(x, 6) for x in t['xs']])   # the turned box spans x 150 ... 250
        self.drag((50, 20), (160, 60))   # meets the turned box (y 50 ... 250) only
        self.assertEqual(self.js('sel'), ['a'])

    def test_group_scale_off_with_turned_items(self):
        self.js("change(() => { byId('a').rot = 30; D.items.push({id: 'b', type: 'rect', x: 400, y: 100, w: 50, h: 50, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}); }); sel = ['a', 'b']; render()")
        w = self.page.locator('#pane-inspect label.fld', has_text='W').first.locator('input')
        self.assertTrue(w.is_disabled())

    def test_rotate_by_field_for_line_and_several_items(self):
        self.js("change(() => { D.items.push({id: 'l', type: 'line', x1: 400, y1: 100, x2: 600, y2: 100, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}); }); sel = ['l']; render()")
        f = self.page.locator('#pane-inspect label.fld', has_text='Rotate by').locator('input')
        f.fill('90'); f.press('Tab')   # counter-clockwise on the screen
        l = self.js("byId('l')")
        self.assertEqual((l['x1'], l['y1'], l['x2'], l['y2']), (500, 200, 500, 0))
        self.assertEqual(self.page.locator('#pane-inspect label.fld', has_text='Rotate by').locator('input').input_value(), '0')
        self.js("sel = ['a', 'l']; render()")
        f = self.page.locator('#pane-inspect label.fld', has_text='Rotate by').locator('input')
        f.fill('-90'); f.press('Tab')
        self.assertEqual(self.js("byId('a').rot"), 90)


if __name__ == '__main__':
    unittest.main()
