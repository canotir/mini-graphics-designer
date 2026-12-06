"""M5: stack order by drag in the Layers panel (as in Mini UI Designer), and Alt+Up / Alt+Down."""
import unittest

from helpers import PageTest


def rect(i, x, extra=''):
    return "{id: '%s', type: 'rect', x: %d, y: 10, w: 40, h: 40, fill: '#000000', stroke: 'none', sw: 0, opacity: 1%s}" % (i, x, extra)


ITEMS = '[' + ', '.join(rect(i, 10 + 50 * n) for n, i in enumerate('abcd')) + ']'


class LayerBase(PageTest):
    """Four items a, b, c, d (d in front) and the Layers tab open."""

    def setUp(self, db=None):
        self.open(db)
        self.js("change(() => { D.items = %s; }); sel = []; render()" % ITEMS)
        self.page.click('[data-tab=layers]')

    def order(self):
        return self.js("D.items.map(it => it.id).join('')")

    def row(self, i):
        b = self.page.locator('#pane-layers .layer[data-id="%s"] .row-btn' % i).bounding_box()
        return b

    def point(self, i, part):
        """A point in the row of item i: part 0 is the top edge, 1 the bottom edge."""
        b = self.row(i)
        return b['x'] + b['width'] / 2, b['y'] + b['height'] * part

    def press_and_move(self, src, dst, part):
        m = self.page.mouse
        x0, y0 = self.point(src, 0.5)
        x1, y1 = self.point(dst, part)
        m.move(x0, y0); m.down(); m.move(x1, y1, steps=6)

    def drag_row(self, src, dst, part):
        self.press_and_move(src, dst, part)
        self.page.mouse.up()


class Layers(LayerBase):
    def test_list_shows_front_first(self):
        ids = self.page.eval_on_selector_all('#pane-layers .layer', 'rs => rs.map(r => r.dataset.id).join("")')
        self.assertEqual(ids, 'dcba')

    def test_drag_to_front_is_one_undo_step(self):
        n0 = self.js('undoStack.length')
        self.drag_row('a', 'd', 0.2)   # the back item onto the top half of the front row
        self.assertEqual(self.order(), 'bcda')
        self.assertEqual(self.js('undoStack.length'), n0 + 1)
        self.assertEqual(self.js('sel'), ['a'])   # the moved item is selected (M9)
        self.page.keyboard.press('Control+z')
        self.assertEqual(self.order(), 'abcd')

    def test_drop_line_shows_place_and_bottom_half_goes_below(self):
        self.press_and_move('d', 'b', 0.8)   # bottom half of row b: below b in the list, so behind b
        line = self.page.locator('#drop-line')
        self.assertTrue(line.is_visible())
        lb, rb = line.bounding_box(), self.row('b')
        self.assertLess(abs(lb['y'] + lb['height'] / 2 - (rb['y'] + rb['height'])), 3)
        self.assertEqual(self.order(), 'abcd')   # nothing changes before the release
        self.assertTrue(self.js("document.body.classList.contains('dragging')"))   # the grabbing cursor
        self.page.mouse.up()
        self.assertFalse(line.is_visible())
        self.assertEqual(self.order(), 'adbc')

    def test_selected_rows_move_together_in_order(self):
        self.page.click('#pane-layers .layer[data-id="a"] .row-btn')
        self.page.click('#pane-layers .layer[data-id="b"] .row-btn', modifiers=['Shift'])
        self.drag_row('b', 'd', 0.2)
        self.assertEqual(self.order(), 'cdab')   # list: b, a, d, c
        self.assertEqual(sorted(self.js('sel')), ['a', 'b'])

    def test_unselected_row_moves_alone(self):
        self.page.click('#pane-layers .layer[data-id="a"] .row-btn')
        self.page.click('#pane-layers .layer[data-id="b"] .row-btn', modifiers=['Shift'])
        self.drag_row('c', 'a', 0.8)
        self.assertEqual(self.order(), 'cabd')

    def test_click_selects_and_small_move_is_a_click(self):
        m = self.page.mouse
        x, y = self.point('b', 0.5)
        m.move(x, y); m.down(); m.move(x, y + 2); m.up()   # below the drag distance
        self.assertEqual(self.js('sel'), ['b'])
        self.assertEqual(self.order(), 'abcd')
        self.page.click('#pane-layers .layer[data-id="c"] .row-btn', modifiers=['Shift'])
        self.assertEqual(self.js('sel'), ['b', 'c'])

    def test_release_on_own_row_is_not_a_click(self):
        self.page.click('#pane-layers .layer[data-id="a"] .row-btn')
        m = self.page.mouse
        x, y = self.point('c', 0.5)
        m.move(x, y); m.down(); m.move(x, y + 40, steps=4); m.move(x, y, steps=4); m.up()
        self.assertEqual(self.js('sel'), ['a'])
        self.assertEqual(self.order(), 'abcd')

    def test_escape_cancels(self):
        self.page.click('#pane-layers .layer[data-id="b"] .row-btn')
        n0 = self.js('undoStack.length')
        self.press_and_move('a', 'd', 0.2)
        self.page.keyboard.press('Escape')
        self.assertFalse(self.page.locator('#drop-line').is_visible())
        self.assertIsNone(self.js('drag'))
        self.assertEqual(self.js('sel'), ['b'])   # Esc ends the drag, not the selection
        self.page.mouse.up()
        self.assertEqual(self.order(), 'abcd')
        self.assertEqual(self.js('undoStack.length'), n0)
        self.assertEqual(self.js('sel'), ['b'])   # the release is not a click on row d

    def test_escape_before_drag_start_is_no_click(self):
        m = self.page.mouse
        x, y = self.point('c', 0.5)
        m.move(x, y); m.down()
        self.page.keyboard.press('Escape')
        m.up()
        self.assertEqual(self.js('sel'), [])

    def test_pointercancel_cancels(self):
        self.press_and_move('a', 'd', 0.2)
        self.js("window.dispatchEvent(new PointerEvent('pointercancel', { pointerId: drag.pointerId }))")
        self.assertIsNone(self.js('drag'))
        self.assertFalse(self.page.locator('#drop-line').is_visible())
        self.page.mouse.up()
        self.assertEqual(self.order(), 'abcd')

    def test_pointercancel_on_canvas_cancels(self):
        self.press_and_move('a', 'd', 0.2)
        cx, cy = self.screen(400, 300)
        self.page.mouse.move(cx, cy, steps=4)   # over the canvas
        self.js("art.dispatchEvent(new PointerEvent('pointercancel', { pointerId: drag.pointerId, bubbles: true }))")
        self.assertIsNone(self.js('drag'))
        self.assertFalse(self.page.locator('#drop-line').is_visible())
        x1, y1 = self.point('d', 0.2)
        self.page.mouse.move(x1, y1, steps=4)
        self.page.mouse.up()   # a later release does not move items
        self.assertEqual(self.order(), 'abcd')

    def test_keys_do_not_change_items_during_drag(self):
        self.page.click('#pane-layers .layer[data-id="b"] .row-btn')
        self.press_and_move('a', 'd', 0.2)
        for k in ('Delete', 'Control+]', 'Alt+ArrowUp', 'ArrowLeft'):
            self.page.keyboard.press(k)
        self.assertEqual(self.order(), 'abcd')
        self.assertEqual(self.js("byId('b').x"), 60)
        self.page.mouse.up()
        self.assertEqual(self.order(), 'bcda')

    def test_lost_release_ends_on_next_press(self):
        self.press_and_move('a', 'd', 0.2)
        # A release outside the window can be lost; the next press of the same pointer ends the old drag.
        self.js("window.dispatchEvent(new PointerEvent('pointerdown', { pointerId: drag.pointerId, button: 0 }))")
        self.assertIsNone(self.js('drag'))
        self.assertFalse(self.page.locator('#drop-line').is_visible())
        self.page.mouse.up()
        self.assertEqual(self.order(), 'abcd')
        self.drag_row('a', 'd', 0.2)   # a new drag works
        self.assertEqual(self.order(), 'bcda')

    def test_row_has_no_touch_scroll(self):
        self.assertEqual(self.page.eval_on_selector('#pane-layers .row-btn', 'b => getComputedStyle(b).touchAction'), 'none')

    def test_read_only_has_no_drag(self):
        self.js('readOnly = true; render()')
        self.press_and_move('a', 'd', 0.2)
        self.assertIsNone(self.js('drag'))
        self.assertFalse(self.page.locator('#drop-line').is_visible())
        self.page.mouse.up()
        self.assertEqual(self.order(), 'abcd')
        self.assertNotIn('Drag', self.page.locator('#pane-layers .hint').text_content())

    def test_locked_item_cannot_be_dragged(self):
        # The lock rule (final review C1): a locked item keeps its stack place, also in Layers. Before, a row drag moved it.
        self.js("change(() => { byId('a').locked = true; })")
        self.drag_row('a', 'd', 0.2)
        self.assertEqual(self.order(), 'abcd')
        self.assertIn('is locked', self.page.inner_text('#toast'))
        self.js("change(() => { delete byId('a').locked; })")
        self.drag_row('a', 'd', 0.2)
        self.assertEqual(self.order(), 'bcda')

    def test_alt_arrows_move_selection_and_keep_focus(self):
        self.page.click('#pane-layers .layer[data-id="b"] .row-btn')
        self.page.keyboard.press('Alt+ArrowUp')
        self.assertEqual(self.order(), 'acbd')
        self.assertEqual(self.js("document.activeElement.closest('.layer').dataset.id"), 'b')
        self.page.keyboard.press('Alt+ArrowDown')
        self.page.keyboard.press('Alt+ArrowDown')
        self.assertEqual(self.order(), 'bacd')
        self.assertEqual(self.js("byId('b').x"), 60)   # Alt+arrow does not move the item
        self.assertIn('Alt+Up', self.page.locator('#pane-layers .layer[data-id="b"] .row-btn').get_attribute('title'))
        self.page.keyboard.press('Alt+ArrowLeft')   # Alt+Left and Alt+Right still move the item
        self.assertEqual(self.js("byId('b').x"), 59)
        self.page.keyboard.press('Alt+ArrowRight')
        self.page.keyboard.press('Alt+ArrowRight')
        self.assertEqual(self.js("byId('b').x"), 61)
        self.assertEqual(self.order(), 'bacd')


class LayersRemote(LayerBase):
    def setUp(self):
        super().setUp(db={'meta/schema': {'version': 2}})
        self.wait_saved()

    def test_remote_change_waits_for_layer_drag(self):
        self.press_and_move('a', 'd', 0.2)
        self.js("__db.remote('gfx/drawing', {w: 800, h: 600, items: [%s], rev: 50, by: 'claude'})" % rect('z', 10))
        self.assertEqual(self.order(), 'abcd')   # held during the drag
        self.assertIsNotNone(self.js('heldRemote'))
        self.page.mouse.up()
        self.assertIsNone(self.js('heldRemote'))
        self.assertEqual(self.order(), 'z')   # the remote version wins; the drop is in Undo
        self.page.keyboard.press('Control+z')
        self.assertEqual(self.order(), 'bcda')


if __name__ == '__main__':
    unittest.main()
