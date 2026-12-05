"""M3a: reference point, snapping (page, objects, grid, none) and the grid view."""
import re
import unittest

from helpers import PageTest

RECT = "{id: %r, type: 'rect', x: %s, y: %s, w: %s, h: %s, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}"


class Snap(PageTest):
    def setUp(self):
        self.open()   # default drawing: 800 x 600 px; snap to page and objects on, grid snap off
        self.js('setZoom(1)')

    def add(self, *rects):
        self.js("change(() => { D.items.push(%s); })" % ', '.join(RECT % r for r in rects))

    def snap(self, **on):
        self.js("setView(() => { V.snap = %s; })" % str({k: on.get(k, False) for k in ('page', 'objects', 'grid', 'guides')}).replace('True', 'true').replace('False', 'false'))

    def labels(self, label):
        return self.page.locator('#pane-inspect label.fld', has_text=re.compile('^' + re.escape(label) + '$'))

    def field(self, label):
        return self.labels(label).first.locator('input')

    def set_field(self, label, value):
        f = self.field(label)
        f.fill(str(value))
        f.press('Tab')   # as a user: the blur sends the change event

    def test_move_snaps_center_to_page_center(self):
        self.add(('a', 100, 100, 100, 50))
        self.drag((150, 125), (403, 125))   # the center goes to x = 403: 3 px from the page center
        self.assertEqual(self.js("byId('a').x"), 350)

    def test_move_snaps_edge_to_object(self):
        self.add(('a', 100, 100, 100, 50), ('b', 400, 300, 50, 50))
        self.snap(objects=True)
        self.drag((150, 125), (445, 125))   # the left edge goes to 395: 5 px from b's left edge
        self.assertEqual(self.js("byId('a').x"), 400)

    def test_far_line_does_not_snap(self):
        self.add(('a', 100, 100, 100, 50))
        self.drag((150, 125), (430, 125))   # the center lands at 430: 30 px from the page center
        self.assertEqual(self.js("byId('a').x"), 380)

    def test_grid_snap_sets_position_on_grid(self):
        self.add(('a', 103, 103, 100, 50))
        self.snap(grid=True)
        self.drag((150, 125), (171, 141))
        a = self.js("byId('a')")
        self.assertEqual((a['x'], a['y']), (120, 120))

    def test_none_switches_snapping_off(self):
        self.add(('a', 100, 100, 100, 50))
        self.page.click('#snap-btn')   # the snap choices are in a menu
        self.page.click('#snap [data-snap=none]')
        self.assertEqual(self.js('V.snap'), {'page': False, 'objects': False, 'grid': False, 'guides': False})
        self.drag((150, 125), (447, 125))
        self.assertEqual(self.js("byId('a').x"), 397)

    def test_draw_point_snaps(self):
        self.page.keyboard.press('r')
        self.drag((3, 4), (397, 296))   # page corner and page center
        it = self.js('D.items[0]')
        self.assertEqual((it['x'], it['y'], it['w'], it['h']), (0, 0, 400, 300))

    def test_grid_view_is_separate_from_snap(self):
        self.page.keyboard.press('g')
        self.assertTrue(self.js('V.grid'))
        self.assertFalse(self.js('V.snap.grid'))
        self.assertEqual(self.js("gGrid.style.display"), '')

    def test_reference_point_moves_and_scales(self):
        self.add(('a', 100, 100, 100, 50))
        self.js("sel = ['a']; render()")
        self.page.click('[aria-label="Reference point middle center"]')
        self.assertEqual(self.field('X').input_value(), '150')
        self.set_field('X', 400)
        a = self.js("byId('a')")
        self.assertEqual((a['x'], a['y']), (350, 100))
        self.set_field('W', 200)   # the center stays
        a = self.js("byId('a')")
        self.assertEqual((a['x'], a['w']), (300, 200))

    def test_reference_point_for_several_items(self):
        self.add(('a', 0, 0, 100, 100), ('b', 200, 100, 100, 100))
        self.js("sel = ['a', 'b']; render()")
        self.page.click('[aria-label="Reference point bottom right"]')
        self.assertEqual((self.field('X').input_value(), self.field('Y').input_value()), ('300', '200'))
        self.set_field('H', 100)   # the bottom right corner stays
        b = self.js("byId('b')")
        self.assertEqual((b['y'], b['h']), (150, 50))

    def test_view_is_saved_and_validated(self):
        self.page.keyboard.press('g')
        self.wait_saved()
        doc = self.js("JSON.parse(localStorage.getItem('mini-graphics:gfx/drawing'))")
        self.assertTrue(doc['view']['grid'])
        r = self.js("cleanDrawing({view: {grid: 'yes', grid_px: -1, snap: {page: 1, star: true}, x: 1}})")
        self.assertEqual(len(r['problems']), 5)
        self.assertEqual(r['view']['grid_px'], 10)

    def test_view_is_not_in_undo(self):
        self.add(('a', 0, 0, 10, 10))
        n = self.js('undoStack.length')
        self.page.keyboard.press('g')
        self.assertEqual(self.js('undoStack.length'), n)

    def test_snap_lines_show_during_drag_only(self):
        self.add(('a', 100, 100, 100, 50))
        x0, y0 = self.screen(150, 125)
        x1, y1 = self.screen(403, 125)
        m = self.page.mouse
        m.move(x0, y0); m.down(); m.move(x1, y1, steps=4)
        self.assertEqual(self.js('snapLines.x'), [400])
        m.up()
        self.assertEqual(self.js('gOver.querySelectorAll("line").length'), 0)

    def test_text_and_path_leave_no_snap_line(self):
        self.page.keyboard.press('p')
        self.click_at(398, 100)
        self.click_at(500, 150)
        self.page.keyboard.press('Enter')
        self.assertEqual(self.js('gOver.querySelectorAll("line").length'), 0)
        self.assertEqual(self.js('D.items[0].pts[0]'), [400, 100])

    def test_resize_side_handle_snaps_one_axis(self):
        self.add(('a', 100, 100, 100, 50))
        self.js("sel = ['a']; render()")
        self.drag((200, 125), (396, 297))   # the e handle: x snaps to the page center, y does not count
        a = self.js("byId('a')")
        self.assertEqual((a['x'], a['w'], a['h']), (100, 300, 50))

    def test_shift_lock_and_hidden_items(self):
        self.add(('a', 100, 100, 100, 50), ('b', 300, 400, 50, 50))
        self.js("change(() => { byId('b').hidden = true; })")
        self.snap(objects=True)
        x0, y0 = self.screen(150, 125)
        x1, y1 = self.screen(345, 131)
        m = self.page.mouse
        m.move(x0, y0); m.down()
        self.page.keyboard.down('Shift')   # after the press: Shift+click adds to the selection
        m.move(x1, y1, steps=4); m.up()
        self.page.keyboard.up('Shift')
        a = self.js("byId('a')")
        self.assertEqual((a['x'], a['y']), (295, 100))   # no snap to hidden b (x 300); y stays

    def test_tolerance_is_in_screen_px(self):
        self.add(('a', 100, 100, 100, 50))
        self.js('setZoom(2); scroll.scrollLeft = MARGIN_PX; scroll.scrollTop = MARGIN_PX')   # the drawing origin at the top left of the view
        self.drag((150, 125), (406, 125))   # 6 px in the drawing = 12 px on the screen: no snap
        self.assertEqual(self.js("byId('a').x"), 356)

    def test_geometry_ignores_locked_items(self):
        self.add(('a', 0, 0, 100, 100), ('b', 200, 0, 100, 100))
        self.js("change(() => { byId('b').locked = true; }); sel = ['a', 'b']; render()")
        self.assertEqual(self.field('W').input_value(), '100')
        self.set_field('W', 300)
        self.assertEqual((self.js("byId('a').w"), self.js("byId('b').x")), (300, 200))
        self.js("sel = ['b']; render()")
        self.assertEqual(self.labels('X').count(), 0)

    def test_geometry_rejects_zero_and_out_of_limits(self):
        self.add(('a', 0, 0, 100, 100), ('b', 200, 0, 100, 100))
        self.js("sel = ['a', 'b']; render()")
        self.set_field('W', 0)
        self.assertEqual(self.js("byId('b').x"), 200)
        self.js("change(() => { D.items.push({id: 'l', type: 'line', x1: 0, y1: 0, x2: 100, y2: 0, fill: 'none', stroke: '#000000', sw: 1, opacity: 1}); }); sel = ['l']; render()")
        self.set_field('X', 4000000)
        self.assertEqual(self.js("byId('l').x2"), 100)

    def test_unit_change_sets_round_grid(self):
        self.js("change(() => setUnit('cm'))")
        self.assertEqual(self.js('gridStep()'), 0.2)


if __name__ == '__main__':
    unittest.main()
