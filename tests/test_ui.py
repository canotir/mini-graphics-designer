"""M4b: UI parity with Mini UI Designer (layout, cursors, menus, keyboard, feedback)."""
import unittest

from helpers import PageTest


class Ui(PageTest):
    def setUp(self):
        self.open()

    def test_splitter_keys_and_persistence(self):
        sp = self.page.locator('#split-left')
        w0 = int(sp.get_attribute('aria-valuenow'))
        sp.focus(); sp.press('ArrowRight')
        self.assertEqual(int(sp.get_attribute('aria-valuenow')), w0 + 16)
        self.assertEqual(self.js("JSON.parse(localStorage.getItem('mini-graphics:layout')).left"), w0 + 16)
        self.page.reload(); self.page.wait_for_function("document.body.dataset.ready === '1'")
        sp = self.page.locator('#split-left')
        self.assertEqual(int(sp.get_attribute('aria-valuenow')), w0 + 16)   # the saved width comes back
        sp.focus(); sp.press('Home')
        self.assertEqual(int(sp.get_attribute('aria-valuenow')), w0)

    def test_bad_layout_data_gives_defaults(self):
        for bad in ['{"left":"400"}', '[1,2]', '{bad', '{"left":1e9,"closed":["x",5,"draw"]}']:
            self.js("localStorage.setItem('mini-graphics:layout', %r)" % bad)
            lay = self.js('readLayout()')
            self.assertIsNone(lay['left'], bad)
            self.assertTrue(set(lay['closed']) <= {'draw'}, bad)

    def test_splitter_drag_keeps_canvas_width(self):
        sp = self.page.locator('#split-right').bounding_box()
        m = self.page.mouse
        m.move(sp['x'] + 2, sp['y'] + 100); m.down(); m.move(100, sp['y'] + 100, steps=4); m.up()
        work = self.page.locator('.ed-work').bounding_box()
        self.assertGreaterEqual(work['width'], 320)

    def test_section_collapse_is_saved(self):
        self.page.click('[aria-controls=sec-swatches]')
        self.assertFalse(self.page.locator('#sec-swatches').is_visible())
        self.page.reload(); self.page.wait_for_function("document.body.dataset.ready === '1'")
        self.assertFalse(self.page.locator('#sec-swatches').is_visible())

    def test_ruler_cursor_and_guide_tip(self):
        self.assertEqual(self.js("getComputedStyle($('#ruler-top')).cursor"), 'copy')
        box = self.page.locator('#ruler-top').bounding_box()
        x, y = self.screen(200, 100)
        m = self.page.mouse
        m.move(x, box['y'] + 9); m.down(); m.move(x, y, steps=4)
        self.assertEqual(self.page.inner_text('#guide-tip'), 'y 100 px')
        m.move(x, box['y'] + 5, steps=3)
        self.assertEqual(self.page.inner_text('#guide-tip'), 'Delete')
        m.up()
        self.assertTrue(self.page.locator('#guide-tip').is_hidden())
        self.js('readOnly = true; render()')
        self.assertEqual(self.js("getComputedStyle($('#ruler-top')).cursor"), 'auto')

    def test_marquee_selects(self):
        self.js("change(() => { D.items.push({id: 'a', type: 'rect', x: 100, y: 100, w: 50, h: 50, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}, {id: 'b', type: 'rect', x: 300, y: 100, w: 50, h: 50, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}); })")
        self.drag((80, 80), (200, 200))
        self.assertEqual(self.js('sel'), ['a'])
        self.click_at(600, 500)   # a click on the background clears
        self.assertEqual(self.js('sel'), [])

    def test_roving_tabindex_at_load(self):
        self.assertEqual(self.js("[...document.querySelectorAll('.tabs [role=tab]')].map(b => b.tabIndex)"), [0, -1, -1, -1, -1])   # inspect, layers, guides, comments, problems
        self.assertEqual(self.js("[...document.querySelectorAll('#tools .pick')].filter(b => b.tabIndex === 0).length"), 1)

    def test_escape_cancels_marquee(self):
        x0, y0 = self.screen(50, 50)
        x1, y1 = self.screen(300, 300)
        m = self.page.mouse
        m.move(x0, y0); m.down(); m.move(x1, y1, steps=4)
        self.page.keyboard.press('Escape'); m.up()
        self.assertTrue(self.page.locator('#marquee').is_hidden())
        self.assertIsNone(self.js('drag'))

    def test_escape_marquee_keeps_old_selection(self):
        self.js("change(() => { D.items.push({id: 'a', type: 'rect', x: 100, y: 100, w: 50, h: 50, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}, {id: 'b', type: 'rect', x: 300, y: 100, w: 50, h: 50, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}); }); sel = ['a']; render()")
        x0, y0 = self.screen(250, 50)
        x1, y1 = self.screen(400, 300)
        self.page.keyboard.down('Shift')
        m = self.page.mouse
        m.move(x0, y0); m.down(); m.move(x1, y1, steps=4)
        self.page.keyboard.up('Shift')
        self.assertEqual(self.js('sel'), ['a', 'b'])
        self.page.keyboard.press('Escape'); m.up()
        self.assertEqual(self.js('sel'), ['a'])

    def test_snap_menu(self):
        self.page.click('#snap-btn')
        self.assertTrue(self.page.locator('#snap').is_visible())
        box = self.page.locator('#snap').bounding_box()
        self.assertGreater(box['height'], 120)   # all four choices and None show, not clipped by the toolbar
        self.assertTrue(self.page.locator('#snap input[data-snap=guides]').is_visible())
        self.page.click('#snap label:has-text("Grid")')   # a click on the label text
        self.assertTrue(self.js('V.snap.grid'))
        self.assertTrue(self.page.locator('#snap').is_visible())
        self.page.keyboard.press('Escape')
        self.assertTrue(self.page.locator('#snap').is_hidden())
        self.page.click('#snap-btn')
        self.page.mouse.click(700, 500)   # a click outside closes
        self.assertTrue(self.page.locator('#snap').is_hidden())

    def test_tabs_arrow_keys(self):
        self.page.focus('#tab-inspect')
        self.page.keyboard.press('ArrowDown')
        self.assertEqual(self.js('tab'), 'layers')
        self.assertEqual(self.js("[...document.querySelectorAll('.tabs [role=tab]')].map(b => b.tabIndex)"), [-1, 0, -1, -1, -1])

    def test_delete_toast_has_undo(self):
        self.page.keyboard.press('r')
        self.click_at(10, 10)
        self.page.keyboard.press('Delete')
        self.assertNotEqual(self.js("getComputedStyle($('#toast button')).color"), self.js("getComputedStyle($('#toast button')).backgroundColor"))
        self.page.click('#toast button')
        self.assertEqual(self.js('D.items.length'), 1)

    def test_toast_goes_after_a_later_change(self):
        self.page.keyboard.press('r')
        self.click_at(10, 10)
        self.page.keyboard.press('r')
        self.click_at(300, 300)
        self.js("sel = [D.items[0].id]; render()")
        self.page.focus('#art'); self.page.keyboard.press('Delete')
        self.js("change(() => { D.items[0].x = 500; })")   # a later change
        self.assertTrue(self.page.locator('#toast').is_hidden())

    def test_size_label_in_inches(self):
        self.js("change(() => { setUnit('in'); D.items.push({id: 'a', type: 'rect', x: 1, y: 1, w: 0.5208333, h: 1, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}); }); sel = ['a']; render()")
        self.assertEqual(self.js("gOver.querySelector('text').textContent"), 'rect · 0.521 × 1 in')   # one format: at most 3 decimals in in

    def test_dialog_traps_tab(self):
        self.page.focus('#keys-open'); self.page.keyboard.press('Enter')
        for _ in range(5):
            self.page.keyboard.press('Tab')
            self.assertTrue(self.js("$('#dlg .dlg-box').contains(document.activeElement)"))

    def test_dialog_focus_returns(self):
        self.page.focus('#keys-open')
        self.page.keyboard.press('Enter')
        self.assertTrue(self.js("$('#dlg .dlg-box').contains(document.activeElement)"))
        self.page.keyboard.press('Escape')
        self.assertEqual(self.js('document.activeElement.id'), 'keys-open')

    def test_ctrl_0_is_100_percent(self):
        self.page.focus('#art')
        self.page.keyboard.press('Control+0')
        self.assertEqual(self.js('zoom'), 1)

    def test_toolbar_narrow_keeps_sizes(self):
        self.page.set_viewport_size({'width': 1100, 'height': 860})
        w = self.js("[...document.querySelectorAll('.ed-tools > *')].map(e => e.getBoundingClientRect().width)")
        self.assertTrue(all(x >= 24 for x in w if x), w)
        self.assertEqual(self.js("$('#undo').getBoundingClientRect().width"), 28)


if __name__ == '__main__':
    unittest.main()
