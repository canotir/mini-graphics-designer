"""M3b: rulers and guide lines."""
import unittest

from helpers import PageTest


class Guides(PageTest):
    def setUp(self):
        self.open()   # 800 x 600 px
        self.js('setZoom(1); scroll.scrollLeft = MARGIN_PX - 50; scroll.scrollTop = MARGIN_PX - 50')   # the origin near the top left

    def ruler_drag(self, ruler, to):
        """Drags from a ruler to a drawing point. ruler: 'top' or 'left'."""
        box = self.page.locator('#ruler-' + ruler).bounding_box()
        tx, ty = self.screen(*to)
        sx, sy = (tx, box['y'] + box['height'] / 2) if ruler == 'top' else (box['x'] + box['width'] / 2, ty)
        m = self.page.mouse
        m.move(sx, sy); m.down(); m.move(tx, ty, steps=5); m.up()

    def test_drag_from_ruler_makes_guide(self):
        self.ruler_drag('top', (200, 123.4))
        self.ruler_drag('left', (397, 200))   # snaps to the page center
        g = self.js('D.guides')
        self.assertEqual([x['pos'] for x in g['y']], [123])
        self.assertEqual([x['pos'] for x in g['x']], [400])
        self.assertNotEqual(g['x'][0]['color'], g['y'][0]['color'])   # new guides take the colors in turn

    def test_drag_back_to_ruler_cancels_or_deletes(self):
        self.ruler_drag('top', (200, 100))
        box = self.page.locator('#ruler-top').bounding_box()
        x, y = self.screen(200, 100)
        m = self.page.mouse
        m.move(x, y); m.down(); m.move(x, box['y'] + 5, steps=5); m.up()   # the guide back onto its ruler
        self.assertEqual(self.js('D.guides.y'), [])
        self.page.keyboard.press('Control+z')
        self.assertEqual(len(self.js('D.guides.y')), 1)

    def test_move_guide_is_one_undo_step(self):
        self.ruler_drag('left', (100, 100))
        n = self.js('undoStack.length')
        self.drag((100, 300), (250, 300))
        self.assertEqual(self.js('D.guides.x[0].pos'), 250)
        self.assertEqual(self.js('undoStack.length'), n + 1)

    def test_items_snap_to_guides(self):
        self.js("change(() => { D.guides.x.push({pos: 333, color: 'red'}); D.items.push({id: 'a', type: 'rect', x: 100, y: 100, w: 50, h: 50, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}); })")
        self.drag((125, 125), (354, 125))   # the left edge comes to 329: 4 px from the guide
        self.assertEqual(self.js("byId('a').x"), 333)
        self.page.click('#guides-btn')   # hidden guides do not snap
        self.drag((358, 125), (354, 125))
        self.assertEqual(self.js("byId('a').x"), 329)

    def test_guides_panel_add_edit_delete(self):
        self.page.click('[data-tab=guides]')
        f = self.page.locator('[aria-label="New vertical guide position"]')
        f.fill('42.5'); f.press('Enter')
        self.assertEqual(self.js('D.guides.x[0].pos'), 42.5)
        p = self.page.locator('[aria-label="vertical guide 1 position"]')
        p.fill('60'); p.press('Tab')
        self.assertEqual(self.js('D.guides.x[0].pos'), 60)
        self.page.locator('[aria-label="vertical guide 1 color"]').select_option('green')
        self.assertEqual(self.js('D.guides.x[0].color'), 'green')
        f = self.page.locator('[aria-label="New vertical guide position"]')
        f.fill('60'); f.press('Enter')   # a double is refused, with its own message
        self.assertEqual(len(self.js('D.guides.x')), 1)
        self.assertIn('already at 60', self.page.inner_text('#toast'))
        self.assertEqual(self.js("document.activeElement.getAttribute('aria-label')"), 'New vertical guide position')   # the focus stays
        self.page.click('[aria-label="Delete vertical guide 1"]')
        self.assertEqual(self.js('D.guides.x'), [])

    def test_guides_convert_with_unit_and_validate(self):
        self.js("change(() => { D.guides.x.push({pos: 96, color: 'cyan'}); setUnit('in'); })")
        self.assertEqual(self.js('D.guides.x[0].pos'), 1)
        r = self.js("cleanDrawing({guides: {x: [{pos: 1}, {pos: 1}, {pos: 'a'}, {pos: 2, color: 'pink'}, {pos: 3, z: 1}], z: []}, items: []})")
        self.assertEqual(r['drawing']['guides']['x'], [{'pos': 1, 'color': 'magenta'}])
        self.assertEqual(len(r['problems']), 5)

    def ruler_ink_at(self, x_doc):
        """True when the top ruler has a tick at drawing x, in its bottom row (light theme)."""
        return self.js("""(() => {
          const cv = $('#ruler-top'), r = cv.getBoundingClientRect(), dpr = cv.width / r.width;
          const p = art.createSVGPoint(); p.x = %r; p.y = 0; const sx = p.matrixTransform(art.getScreenCTM()).x - r.left;
          const d = cv.getContext('2d').getImageData(Math.floor(sx * dpr) - 1, cv.height - 1, 3, 1).data;
          return Math.min(d[0], d[4], d[8]) < 235; })()   // a tick: darker than the white ruler (minor ticks are light)""" % x_doc)

    def test_rulers_show_drawing_units(self):
        for x in (0, 10, 100):
            self.assertTrue(self.ruler_ink_at(x), x)
        self.assertFalse(self.ruler_ink_at(5))   # no tick between the 10 px ticks at 100 %
        self.js("change(() => setPaper('A4'))")
        self.assertEqual(self.page.inner_text('#ruler-unit'), 'mm')
        self.assertTrue(self.ruler_ink_at(50))

    def test_rulers_redraw_on_scroll(self):
        self.js('scroll.scrollLeft += 37')
        self.page.wait_for_timeout(50)
        self.assertTrue(self.ruler_ink_at(100))

    def test_cancel_new_guide(self):
        box = self.page.locator('#ruler-top').bounding_box()
        x, y = self.screen(200, 100)
        m = self.page.mouse
        m.move(x, box['y'] + 9); m.down(); m.move(x, y, steps=4); m.move(x, box['y'] + 5, steps=4); m.up()   # back onto the ruler
        m.move(x, box['y'] + 9); m.down(); m.move(x, y, steps=4)
        self.page.keyboard.press('Escape'); m.up()
        self.assertEqual(self.js('D.guides.y'), [])

    def test_escape_cancels_guide_move(self):
        self.js("change(() => { D.guides.x.push({pos: 100, color: 'cyan'}); })")
        x, y = self.screen(100, 300)
        m = self.page.mouse
        m.move(x, y); m.down(); m.move(x + 200, y, steps=4)
        self.page.keyboard.press('Escape'); m.up()
        self.assertEqual(self.js('D.guides.x[0].pos'), 100)

    def test_guide_drag_does_not_snap_to_guides(self):
        self.js("setView(() => { V.snap = {page: false, objects: false, grid: false, guides: true}; }); change(() => { D.guides.x.push({pos: 100, color: 'cyan'}, {pos: 300, color: 'red'}); })")
        self.drag((100, 300), (297, 300))
        self.assertEqual(self.js('D.guides.x[0].pos'), 297)

    def test_guide_over_item_is_grabbed(self):
        # As in Mini UI Designer: guides lie above the items, so a press on a guide moves the guide.
        self.js("change(() => { D.guides.x.push({pos: 125, color: 'cyan'}); D.items.push({id: 'a', type: 'rect', x: 100, y: 100, w: 50, h: 50, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}); })")
        self.drag((125, 125), (200, 125))
        self.assertEqual((self.js('D.guides.x[0].pos'), self.js("byId('a').x")), (200, 100))
        self.click_at(110, 125)   # beside the guide: the item
        self.assertEqual(self.js('sel'), ['a'])

    def test_double_click_on_guide_opens_value_dialog(self):
        self.js("change(() => { D.guides.y.push({pos: 300, color: 'cyan'}); })")
        x, y = self.screen(500, 300)
        self.page.mouse.dblclick(x, y)
        self.assertTrue(self.page.locator('#dlg').is_visible())
        f = self.page.locator('[aria-label="Guide position in px"]')
        f.fill('321'); f.press('Enter')
        self.assertEqual(self.js('D.guides.y[0].pos'), 321)

    def test_guide_limit(self):
        self.js("change(() => { for (let i = 0; i < 50; i++) D.guides.x.push({pos: i, color: 'cyan'}); })")
        self.js('addGuide("x", 77)')
        self.assertEqual(len(self.js('D.guides.x')), 50)
        self.assertIn('maximum 50', self.page.inner_text('#toast'))

    def test_read_only_refuses_guides(self):
        self.js("change(() => { D.guides.x.push({pos: 100, color: 'cyan'}); }); readOnly = true; render()")
        self.ruler_drag('top', (200, 100))
        self.drag((100, 300), (250, 300))
        g = self.js('D.guides')
        self.assertEqual((g['y'], g['x'][0]['pos']), ([], 100))
        self.page.click('[data-tab=guides]')
        self.assertTrue(self.page.locator('[aria-label="vertical guide 1 position"]').is_disabled())


if __name__ == '__main__':
    unittest.main()
