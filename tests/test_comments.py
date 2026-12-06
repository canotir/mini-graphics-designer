"""Comments for Claude (M7): comment mode, item, area and drawing comments, replies, resolve, pins, live updates, validation."""
import json
import time
import unittest

from helpers import PageTest, SAVE_WAIT_MS

DRAWING = {'unit': 'px', 'w': 400, 'h': 300, 'bg': '#ffffff', 'rev': 1, 'by': 'claude',
           'items': [{'id': 'a', 'type': 'rect', 'x': 20, 'y': 20, 'w': 60, 'h': 40},
                     {'id': 'b', 'type': 'ellipse', 'x': 200, 'y': 100, 'w': 50, 'h': 50, 'locked': True}]}
AT = '2026-12-05T18:00:00Z'
UTC_RE = r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$'
PIN_ITEM_OUT_PX = 16      # ROT_HANDLE_OUT_PX + ROT_HANDLE_R_PX + 1 of the page
PIN_AREA_IN_PX = 2        # PIN_AREA_IN_PX of the page
PIN_AREA_UP_PX = 8        # PIN_AREA_UP_PX of the page
SLOW_WRITE_MS = 600       # a slow database write, for races
MANY = 500                # comments in the speed test
RENDER_LIMIT_MS = 150     # generous (headless, shared machine): one full render with MANY comments
LOAD_LIMIT_S = 10         # page start with MANY comments


def claude_comment(n, **kw):
    d = {'n': n, 'item': None, 'area': None, 'kind': 'question', 'text': 'From Claude', 'status': 'open',
         'waiting': 'user', 'by': 'claude', 'at': AT, 'replies': []}
    d.update(kw)
    return d


class Comments(PageTest):
    def start(self, extra=None, schema=2):
        db = {'gfx/drawing': DRAWING, 'meta/schema': {'version': schema}}
        db.update(extra or {})
        self.open(db)
        self.page.wait_for_function('cmLoaded')

    def docs(self):
        """The comment documents in the mock database, by n."""
        d = self.js('__db.docs')
        return sorted((v for k, v in d.items() if k.startswith('comments/')), key=lambda c: c['n'])

    def wait_cm_written(self):
        self.page.wait_for_function('[...cmWriters.values()].every(w => !w.busy)')

    def post(self, text, kind=None):
        self.page.fill('#new-cm', text)
        if kind:
            self.page.select_option('#pane-comments select[aria-label=Kind]', kind)
        self.page.click('#pane-comments button:has-text("Add comment")')
        self.wait_cm_written()

    def pin_box(self, n=None):
        """Screen box of the bubble of the pin of comment n (or of the only pin)."""
        if n is None:
            self.assertEqual(self.page.locator('.cpin').count(), 1)
        return self.js("[...document.querySelectorAll('.cpin')].find(g => %s).querySelector('path').getBoundingClientRect().toJSON()"
                       % ('true' if n is None else "g.textContent.endsWith('#%d')" % n))

    def focus_fk(self):
        return self.js("document.activeElement.dataset ? document.activeElement.dataset.fk || document.activeElement.id : null")

    def assert_item_pin_at(self, b, x, y):
        """An item pin stands right of and above the corner x, y (drawing units)."""
        sx, sy = self.screen(x, y)
        self.assertAlmostEqual(b['x'], sx + PIN_ITEM_OUT_PX, delta=2)
        self.assertAlmostEqual(b['y'] + b['height'], sy - PIN_ITEM_OUT_PX, delta=2)

    def assert_area_pin_at(self, b, right, top):
        sx, sy = self.screen(right, top)
        self.assertAlmostEqual(b['x'] + b['width'], sx - PIN_AREA_IN_PX, delta=2)
        self.assertAlmostEqual(b['y'], sy - PIN_AREA_UP_PX, delta=2)

    # ---------------------------------------------------------------- create

    def test_item_comment_with_mouse_and_ctrl_enter(self):
        self.start()
        self.page.click('#comment-mode')
        self.assertEqual(self.js('tab'), 'comments')
        self.assertTrue(self.page.locator('#mode-banner').is_visible())
        self.click_at(50, 40)
        self.assertEqual(self.js('sel'), ['a'])
        self.assertIn('rect "a"', self.page.inner_text('#pane-comments .new-cm'))
        self.assertEqual(self.js('document.activeElement.id'), 'new-cm')   # the composer gets the focus
        self.page.keyboard.type('Make this red.')
        self.page.keyboard.press('Control+Enter')
        # The field is empty, the card shows, and the focus stays in the field (no second post of the same text).
        self.assertEqual(self.page.input_value('#new-cm'), '')
        self.assertEqual(self.page.locator('#pane-comments .cm').count(), 1)
        self.assertEqual(self.js('document.activeElement.id'), 'new-cm')
        self.page.keyboard.press('Control+Enter')
        self.wait_cm_written()
        [c] = self.docs()
        self.assertEqual(c['item'], 'a')
        self.assertIsNone(c['area'])
        self.assertEqual((c['n'], c['kind'], c['text'], c['status'], c['waiting'], c['by'], c['replies']),
                         (1, 'note', 'Make this red.', 'open', 'claude', 'user', []))
        self.assertRegex(c['at'], UTC_RE)
        ids = [k for k in self.js('Object.keys(__db.docs)') if k.startswith('comments/')]
        self.assertRegex(ids[0], r'^comments/c_[a-z0-9]{1,30}$')
        # A comment write does not touch the drawing.
        self.page.wait_for_timeout(SAVE_WAIT_MS)
        self.assertEqual([w[0] for w in self.js('__db.writes')], ids)
        self.assertEqual(self.page.locator('.cpin').count(), 1)

    def test_comment_on_locked_item(self):
        self.start()
        self.page.click('#comment-mode')
        self.click_at(225, 125)   # b is locked: comment mode can still take it
        self.post('Unlock and move it.', 'change')
        self.assertEqual(self.docs()[0]['item'], 'b')
        self.assertEqual(self.docs()[0]['kind'], 'change')

    def test_area_comment_with_drag(self):
        self.start()
        self.page.click('#comment-mode')
        x0, y0 = self.screen(100, 150)
        x1, y1 = self.screen(180, 250)
        m = self.page.mouse
        m.move(x0, y0); m.down(); m.move(x1, y1, steps=6)
        self.assertEqual(self.page.locator('#art .cm-area.draft').count(), 1)   # the area shows during the drag
        m.up()
        self.assertIn('the marked area', self.page.inner_text('#pane-comments .new-cm'))
        self.assertEqual(self.js('sel'), [])
        self.post('Add a logo here.', 'change')
        [c] = self.docs()
        self.assertIsNone(c['item'])
        a = c['area']
        self.assertEqual(a['unit'], 'px')
        self.assertAlmostEqual(a['x'], 100, delta=1); self.assertAlmostEqual(a['y'], 150, delta=1)
        self.assertAlmostEqual(a['w'], 80, delta=1); self.assertAlmostEqual(a['h'], 100, delta=1)
        # The pin is inside the top right corner of the area; the area shows after the post, and the card says "on area" (pressed).
        self.assert_area_pin_at(self.pin_box(), a['x'] + a['w'], a['y'])
        self.assertEqual(self.page.locator('#art .cm-area:not(.draft)').count(), 1)
        self.assertIn('on area', self.page.inner_text('#pane-comments .cm'))
        self.assertEqual(self.page.get_attribute('#pane-comments .cm [data-fk^="area:"]', 'aria-pressed'), 'true')

    def test_area_is_clipped_to_the_drawing(self):
        self.start()
        self.page.click('#comment-mode')
        self.drag((350, 250), (450, 330))
        a = self.js('pendingArea')
        self.assertEqual((a['x'] + a['w'], a['y'] + a['h']), (400, 300))

    def test_drawing_comment_with_button(self):
        self.start()
        self.js("sel = ['a']; render()")
        self.page.click('#tab-comments')
        self.assertIn('rect "a"', self.page.inner_text('#pane-comments .new-cm'))
        self.page.click('#cm-drawing')
        self.assertIn('the drawing', self.page.inner_text('#pane-comments .new-cm'))
        self.assertEqual(self.js('document.activeElement.id'), 'new-cm')
        self.post('Use a warmer palette.', 'question')
        [c] = self.docs()
        self.assertEqual((c['item'], c['area'], c['kind']), (None, None, 'question'))
        self.assertEqual(self.page.locator('.cpin').count(), 0)   # a drawing comment has no pin
        self.assertIn('on the drawing', self.page.inner_text('#pane-comments .cm'))
        self.assertEqual(self.js('document.activeElement.id'), 'new-cm')   # after Add, the focus is in the empty field

    def test_click_on_background_in_comment_mode_is_drawing(self):
        self.start()
        self.js("sel = ['a']; render()")
        self.page.click('#comment-mode')
        self.click_at(350, 30)
        self.assertEqual(self.js('sel'), [])
        self.assertIn('the drawing', self.page.inner_text('#pane-comments .new-cm'))

    def test_numbers_and_kinds(self):
        self.start({'comments/c_old': claude_comment(7)})
        self.page.click('#tab-comments')
        for kind in ['note', 'change', 'question']:
            self.post('Kind ' + kind, kind)
        docs = self.docs()
        self.assertEqual([d['n'] for d in docs], [7, 8, 9, 10])
        self.assertEqual([d['kind'] for d in docs[1:]], ['note', 'change', 'question'])

    def test_empty_text_is_not_posted(self):
        self.start()
        self.page.click('#tab-comments')
        self.post('   ')
        self.assertEqual(self.docs(), [])

    # ---------------------------------------------------------------- comment mode

    def test_toggle_is_next_to_undo_redo(self):
        self.start()
        self.assertEqual(self.js("[...document.querySelectorAll('.ed-tools > *')].slice(-3).map(e => e.id)"), ['undo', 'redo', 'comment-mode'])

    def test_escape_ends_comment_mode(self):
        self.start()
        self.page.click('#comment-mode')
        self.drag((100, 100), (150, 150))
        self.assertIsNotNone(self.js('pendingArea'))
        self.page.focus('#art')
        self.page.keyboard.press('Escape')
        self.assertFalse(self.js('cmMode'))
        self.assertIsNone(self.js('pendingArea'))
        self.assertEqual(self.page.get_attribute('#comment-mode', 'aria-pressed'), 'false')
        self.assertTrue(self.page.locator('#mode-banner').is_hidden())
        # After the mode, a drag moves the item again.
        self.drag((50, 40), (70, 40))
        self.assertEqual(self.js("byId('a').x"), 40)

    def test_escape_in_the_comment_field_ends_comment_mode(self):
        self.start()
        self.page.click('#comment-mode')
        self.click_at(50, 40)   # the focus goes to the field
        self.page.keyboard.type('Draft')
        self.page.keyboard.press('Escape')
        self.assertFalse(self.js('cmMode'))
        self.assertNotEqual(self.js('document.activeElement.id'), 'new-cm')
        self.assertEqual(self.page.input_value('#new-cm'), 'Draft')   # the text stays
        self.page.click('#comment-mode')
        self.page.focus('#new-cm')
        self.page.fill('#new-cm', '')
        self.page.keyboard.press('Escape')   # also when it is empty
        self.assertFalse(self.js('cmMode'))

    def test_escape_and_cancel_during_area_drag(self):
        self.start()
        self.page.click('#comment-mode')
        m = self.page.mouse
        x0, y0 = self.screen(100, 100)
        m.move(x0, y0); m.down(); m.move(x0 + 80, y0 + 80, steps=4)
        self.page.keyboard.press('Escape')
        self.assertEqual(self.page.locator('#art .cm-area').count(), 0)
        m.up()
        self.assertIsNone(self.js('pendingArea'))
        self.assertTrue(self.js('cmMode'))   # Esc ended the drag, not the mode
        m.move(x0, y0); m.down(); m.move(x0 + 80, y0 + 80, steps=4)
        self.js("art.dispatchEvent(new PointerEvent('pointercancel', { pointerId: drag.pointerId, bubbles: true }))")
        self.assertIsNone(self.js('drag'))
        m.up()
        self.assertIsNone(self.js('pendingArea'))
        self.assertEqual(self.page.locator('#art .cm-area').count(), 0)

    def test_comment_mode_does_not_edit(self):
        self.start()
        self.page.click('#comment-mode')
        self.drag((50, 40), (150, 140))   # on an item: an area, not a move
        self.assertEqual(self.js("byId('a').x"), 20)
        self.assertIsNotNone(self.js('pendingArea'))
        # Edit keys do nothing in comment mode.
        self.click_at(50, 40)
        self.page.focus('#art')
        for k in ['ArrowRight', 'Shift+ArrowDown', 'Delete', 'Backspace', 'Control+d', 'Control+a']:
            self.page.keyboard.press(k)
        self.assertEqual(self.js("D.items.map(i => [i.id, i.x, i.y])"), [['a', 20, 20], ['b', 200, 100]])
        self.assertEqual(self.js('undoStack.length'), 0)
        # A drag from a ruler makes no guide.
        r = self.page.locator('#ruler-top').bounding_box()
        x, y = self.screen(100, 100)
        self.page.mouse.move(x, r['y'] + 5); self.page.mouse.down(); self.page.mouse.move(x, y, steps=4); self.page.mouse.up()
        self.assertEqual(self.js('D.guides.y.length'), 0)

    def test_draw_tool_ends_comment_mode(self):
        self.start()
        self.page.click('#comment-mode')
        self.page.focus('#art')
        self.page.keyboard.press('r')
        self.assertFalse(self.js('cmMode'))
        self.assertEqual(self.js('tool'), 'rect')

    # ---------------------------------------------------------------- reply, resolve, waiting, focus

    def test_reply_and_resolve(self):
        self.start({'comments/c_q1': claude_comment(1, item='a', text='Which red?')})
        self.page.click('#tab-comments')
        card = self.page.locator('#pane-comments .cm')
        self.assertIn('waiting for you', card.inner_text())
        self.assertIn('Claude', card.inner_text())
        card.locator('button:has-text("Reply")').click()
        self.assertEqual(self.focus_fk(), 'rt:c_q1')   # the reply field takes the focus after the Reply click
        self.page.keyboard.type('Brick red.')
        self.page.click('#pane-comments .cm button:has-text("Send")')
        self.wait_cm_written()
        self.assertEqual(self.focus_fk(), 'reply:c_q1')   # the focus goes back to Reply of the same card
        [c] = self.docs()
        self.assertEqual(len(c['replies']), 1)
        r = c['replies'][0]
        self.assertEqual((r['by'], r['text']), ('user', 'Brick red.'))
        self.assertRegex(r['at'], UTC_RE)
        self.assertEqual((c['status'], c['waiting']), ('open', 'claude'))   # a reply of the user waits for Claude
        self.assertIn('waiting for Claude', self.page.inner_text('#pane-comments .cm'))
        # Resolve: done, waiting for nobody; the pin goes, the card moves to Resolved.
        self.page.click('#pane-comments .cm button:has-text("Resolve")')
        self.wait_cm_written()
        [c] = self.docs()
        self.assertEqual((c['status'], c['waiting']), ('done', None))
        self.assertEqual(self.page.locator('.cpin').count(), 0)
        self.assertEqual(self.page.locator('#pane-comments .cm').count(), 0)
        self.assertEqual(self.focus_fk(), 'f-open')   # no card left: the focus goes to the filter
        self.page.click('#pane-comments button:has-text("Resolved (1)")')
        self.assertEqual(self.focus_fk(), 'f-done')
        self.assertIn('resolved', self.page.inner_text('#pane-comments .cm'))
        self.page.click('#pane-comments .cm button:has-text("Reopen")')
        self.wait_cm_written()
        [c] = self.docs()
        self.assertEqual((c['status'], c['waiting']), ('open', 'claude'))

    def test_resolve_keeps_focus_on_the_card(self):
        self.start({'comments/c_1': claude_comment(1), 'comments/c_2': claude_comment(2)})
        self.page.click('#tab-comments')
        self.page.click('#pane-comments button:has-text("All (2)")')
        self.page.locator('#pane-comments .cm[data-cm=c_1] button:has-text("Resolve")').click()
        self.assertEqual(self.focus_fk(), 'status:c_1')   # the same control, now "Reopen"
        self.assertEqual(self.js("document.activeElement.textContent"), 'Reopen')
        self.page.click('#pane-comments button:has-text("Open (1)")')
        self.page.locator('#pane-comments .cm[data-cm=c_2] button:has-text("Resolve")').click()
        self.assertEqual(self.focus_fk(), 'f-open')

    def test_reply_field_does_not_steal_focus(self):
        self.start({'comments/c_q1': claude_comment(1)})
        self.page.click('#tab-comments')
        self.page.click('#pane-comments .cm button:has-text("Reply")')
        self.page.focus('#art')
        self.js("__db.remote('comments/c_q2', %s)" % json.dumps(claude_comment(2)))
        self.page.wait_for_function('comments.length === 2')
        self.js('render()')
        self.assertEqual(self.js('document.activeElement.id'), 'art')

    def test_delete_comment(self):
        self.start({'comments/c_q1': claude_comment(1)})
        self.page.click('#tab-comments')
        self.page.click('#pane-comments .cm button:has-text("Delete")')
        self.assertEqual(self.js('document.activeElement.textContent'), 'Cancel')   # the safe choice has the focus
        self.assertIn('danger', self.page.get_attribute('#dlg-btns button:has-text("Delete")', 'class'))
        self.page.click('#dlg-btns button:has-text("Delete")')
        self.wait_cm_written()
        self.assertEqual(self.docs(), [])
        self.assertEqual(self.js('comments.length'), 0)

    def test_waiting_colors_of_pins(self):
        self.start({'comments/c_w1': claude_comment(1, item='a', waiting='user'),
                    'comments/c_w2': claude_comment(2, item='a', waiting='claude', by='user')})
        self.assertEqual(self.js("[...document.querySelectorAll('.cpin')].map(g => g.classList.contains('user'))"), [True, False])
        fills = self.js("[...document.querySelectorAll('.cpin path')].map(p => getComputedStyle(p).fill)")
        self.assertNotEqual(fills[0], fills[1])
        self.assertEqual(fills[1], self.js("(() => { const e = document.createElement('i'); e.style.color = 'var(--ed-pin)'; document.body.append(e); const c = getComputedStyle(e).color; e.remove(); return c; })()"))
        # Two pins on one item stand side by side, with a gap.
        b1, b2 = self.pin_box(1), self.pin_box(2)
        self.assertGreater(b2['x'], b1['x'] + b1['width'])

    def test_wide_numbers_do_not_overlap(self):
        self.start({'comments/c_w1': claude_comment(1, item='a'), 'comments/c_w2': claude_comment(123456, item='a'),
                    'comments/c_w3': claude_comment(999999, item='a')})
        boxes = [self.pin_box(n) for n in (1, 123456, 999999)]
        for l, r in zip(boxes, boxes[1:]):
            self.assertGreater(r['x'], l['x'] + l['width'])
        text_w = self.js("[...document.querySelectorAll('.cpin text')].map(t => t.getBoundingClientRect().width)")
        for b, tw in zip(boxes, text_w):
            self.assertGreater(b['width'], tw)   # the number fits in its bubble

    # ---------------------------------------------------------------- pins

    def test_pin_follows_moved_item(self):
        self.start({'comments/c_p1': claude_comment(1, item='a')})
        self.js("for (const k in V.snap) V.snap[k] = false")   # exact positions
        b0 = self.pin_box()
        self.assert_item_pin_at(b0, 80, 20)   # top right corner of a
        # During the drag the pin goes with the item; after it the pin stays at the new place.
        sx, sy = self.screen(50, 40)
        ex, ey = self.screen(150, 140)
        m = self.page.mouse
        m.move(sx, sy); m.down(); m.move((sx + ex) / 2, (sy + ey) / 2, steps=4)
        mid = self.pin_box()
        self.assertGreater(mid['x'], b0['x'] + 10)
        m.move(ex, ey, steps=4); m.up()
        self.assertEqual(self.js("[byId('a').x, byId('a').y]"), [120, 120])
        self.assert_item_pin_at(self.pin_box(), 180, 120)
        # A turned item: the pin is at the corner of the visible box.
        self.js("change(() => { byId('a').rot = 30; })")
        wb = self.js("worldBox(byId('a'))")
        self.assert_item_pin_at(self.pin_box(), wb['x'] + wb['w'], wb['y'])

    def test_pins_do_not_cover_handles(self):
        self.start({'comments/c_p1': claude_comment(1, item='a'), 'comments/c_p2': claude_comment(2, item='a')})
        self.click_at(50, 40)
        hit = "(() => { const out = []; for (const h of document.querySelectorAll('#art .hnd, #art .rhnd')) {" \
              " const r = h.getBoundingClientRect(); const e = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);" \
              " out.push(e === h || h.contains(e)); } return out; })()"
        res = self.js(hit)
        self.assertEqual(len(res), 8)
        self.assertTrue(all(res))
        self.click_at(50, 40)   # a second click: rotate handles
        self.assertTrue(self.js('rotMode'))
        res = self.js(hit)
        self.assertEqual(len(res), 4)
        self.assertTrue(all(res))
        # And no pin box meets a handle box.
        overlap = self.js("(() => { const pins = [...document.querySelectorAll('.cpin path')].map(p => p.getBoundingClientRect());"
                          " return [...document.querySelectorAll('#art .rhnd, #art .hnd')].some(h => { const r = h.getBoundingClientRect();"
                          " return pins.some(p => p.x < r.right && p.right > r.x && p.y < r.bottom && p.bottom > r.y); }); })()")
        self.assertFalse(overlap)

    def test_pin_click_opens_comment(self):
        self.start({'comments/c_p1': claude_comment(1, item='a'),
                    'comments/c_p2': claude_comment(2, area={'x': 300, 'y': 200, 'w': 50, 'h': 50, 'unit': 'px'})})
        b = self.pin_box(1)
        self.page.mouse.click(b['x'] + b['width'] / 2, b['y'] + b['height'] / 2)
        self.assertEqual(self.js('tab'), 'comments')
        self.assertEqual(self.js('sel'), ['a'])
        self.assertEqual(self.page.get_attribute('#pane-comments .cm.flash', 'data-cm'), 'c_p1')
        self.assertEqual(self.js("byId('a').x"), 20)   # a click on a pin does not move the item
        b = self.pin_box(2)
        self.page.mouse.click(b['x'] + b['width'] / 2, b['y'] + b['height'] / 2)
        self.assertEqual(self.js('activeCm'), 'c_p2')
        self.assertEqual(self.page.locator('#art .cm-area').count(), 1)

    def test_pins_with_the_keyboard(self):
        self.start({'comments/c_p1': claude_comment(1, item='a', text='Logo?')})
        pin = self.page.locator('.cpin')
        self.assertEqual(pin.get_attribute('tabindex'), '0')
        self.assertEqual(pin.get_attribute('role'), 'button')
        self.assertEqual(pin.get_attribute('aria-label'), 'Comment #1: Logo?')
        self.page.focus('.cpin')
        self.page.keyboard.press('Enter')
        self.assertEqual(self.js('tab'), 'comments')
        self.assertEqual(self.js('sel'), ['a'])
        self.assertEqual(self.page.get_attribute('#pane-comments .cm.flash', 'data-cm'), 'c_p1')
        self.assertEqual(self.js("document.activeElement.dataset.comment"), 'c_p1')   # the focus stays on the pin
        self.page.click('#tab-inspect')
        self.page.focus('.cpin')
        self.page.keyboard.press(' ')
        self.assertEqual(self.js('tab'), 'comments')
        self.assertFalse(self.js('spaceDown'))   # Space on a pin does not start a pan

    def test_pins_take_no_pointer_in_draw_tools(self):
        self.start({'comments/c_p1': claude_comment(1, item='a')})
        self.page.focus('#art')
        self.page.keyboard.press('r')
        self.assertEqual(self.js("gPins.getAttribute('pointer-events')"), 'none')
        b = self.pin_box()
        self.page.mouse.click(b['x'] + b['width'] / 2, b['y'] + b['height'] / 2)
        self.assertEqual(self.js('D.items.length'), 3)   # the click drew a rectangle
        self.assertEqual(self.js('tab'), 'inspect')

    def test_removed_and_hidden_items(self):
        self.start({'comments/c_r1': claude_comment(1, item='gone')})
        self.page.click('#tab-comments')
        self.assertIn('item removed', self.page.inner_text('#pane-comments .cm'))
        self.assertEqual(self.page.locator('.cpin').count(), 0)
        self.js("__db.remote('comments/c_r1', %s)" % json.dumps(claude_comment(1, item='a')))
        self.page.wait_for_function("document.querySelectorAll('.cpin').length === 1")
        self.js("change(() => { byId('a').hidden = true; })")
        self.assertEqual(self.page.locator('.cpin').count(), 0)

    # ---------------------------------------------------------------- live updates and badge

    def test_remote_comment_from_claude_appears_live(self):
        self.start()
        self.page.click('#tab-comments')
        self.assertEqual(self.page.inner_text('#cm-count'), '')
        self.js("__db.remote('comments/c_cl1', %s)" % json.dumps(claude_comment(1, item='a', text='Is this the logo?')))
        self.page.wait_for_function("document.querySelectorAll('#pane-comments .cm').length === 1")
        self.assertIn('Is this the logo?', self.page.inner_text('#pane-comments .cm'))
        self.assertEqual(self.page.inner_text('#cm-count'), '1')
        self.assertEqual(self.page.get_attribute('#tab-comments', 'aria-label'), 'Comments, 1 open')
        self.assertEqual(self.page.locator('.cpin').count(), 1)
        # Claude answers a comment of the user: a reply, waiting for the user.
        self.post('Make it blue.', 'change')
        cid, own = [(k, v) for k, v in self.js('__db.docs').items() if k.startswith('comments/') and v.get('by') == 'user'][0]
        own['replies'].append({'by': 'claude', 'text': 'Done: fill #1660e8.', 'at': AT})
        own['waiting'] = 'user'
        self.js("__db.remote(%s, %s)" % (json.dumps(cid), json.dumps(own)))
        self.page.wait_for_function("document.querySelector('#pane-comments').innerText.includes('Done: fill #1660e8.')")
        self.assertEqual(self.page.inner_text('#pane-comments').count('waiting for you'), 2)
        # The comment is deleted in the database: it goes away.
        self.js("__db.remove('comments/c_cl1')")
        self.page.wait_for_function("document.querySelectorAll('#pane-comments .cm').length === 1")
        self.assertEqual(self.page.inner_text('#cm-count'), '1')

    def test_typing_is_not_lost_on_remote_change(self):
        self.start()
        self.page.click('#tab-comments')
        self.page.click('#new-cm')
        self.page.keyboard.type('Half a sen')
        self.js("__db.remote('comments/c_cl1', %s)" % json.dumps(claude_comment(1)))
        self.page.wait_for_function('comments.length === 1')
        self.assertEqual(self.page.locator('#pane-comments .cm').count(), 0)   # not built while the user types
        self.page.keyboard.type('tence')
        self.assertEqual(self.page.input_value('#new-cm'), 'Half a sentence')
        # The focus leaves the field to the canvas (the tab stays): the panel is built, with the text and the new card.
        self.page.mouse.click(*self.screen(350, 250))
        self.page.wait_for_function("document.querySelectorAll('#pane-comments .cm').length === 1")
        self.assertEqual(self.js('tab'), 'comments')
        self.assertEqual(self.page.input_value('#new-cm'), 'Half a sentence')

    def test_badge_counts_open_comments(self):
        self.start({'comments/c_b1': claude_comment(1), 'comments/c_b2': claude_comment(2),
                    'comments/c_b3': claude_comment(3, status='done', waiting=None)})
        self.assertEqual(self.page.inner_text('#cm-count'), '2')
        self.page.click('#tab-comments')
        self.assertIn('Open (2)', self.page.inner_text('#pane-comments'))
        self.assertIn('Resolved (1)', self.page.inner_text('#pane-comments'))
        self.assertIn('All (3)', self.page.inner_text('#pane-comments'))
        self.page.locator('#pane-comments .cm').first.locator('button:has-text("Resolve")').click()
        self.assertEqual(self.page.inner_text('#cm-count'), '1')
        self.wait_cm_written()
        self.js("for (let i = 0; i < 120; i++) __db.docs['comments/c_x' + i] = %s; __db.fire('comments/c_x0')" % json.dumps(claude_comment(4)))
        self.page.wait_for_function("$('#cm-count').textContent === '99+'")
        self.assertEqual(self.js("comments.filter(c => c.status === 'open').length"), 121)

    # ---------------------------------------------------------------- concurrent writes

    def test_local_version_during_a_slow_write(self):
        self.start({'comments/c_q1': claude_comment(1)})
        self.js('__db.delay = %d' % SLOW_WRITE_MS)
        self.page.click('#tab-comments')
        self.page.click('#pane-comments .cm button:has-text("Resolve")')
        # A list from the database during the write still has the old version: the page keeps its own.
        self.js("__db.fire('comments/c_q1')")
        self.page.wait_for_timeout(50)
        self.assertEqual(self.js("comments[0].status"), 'done')
        self.wait_cm_written()
        self.assertEqual(self.docs()[0]['status'], 'done')

    def test_resolve_during_a_reply_of_claude(self):
        self.start({'comments/c_q1': claude_comment(1, waiting='claude', by='user')})
        self.js('__db.delay = %d' % SLOW_WRITE_MS)
        self.page.click('#tab-comments')
        self.page.click('#pane-comments .cm button:has-text("Resolve")')
        # Claude replies while the resolve is on its way: the late resolve must not delete the reply.
        reply = claude_comment(1, waiting='user', by='user', replies=[{'by': 'claude', 'text': 'Done.', 'at': AT}])
        self.js("__db.remote('comments/c_q1', %s)" % json.dumps(reply))
        self.wait_cm_written()
        [c] = self.docs()
        self.assertEqual([r['text'] for r in c['replies']], ['Done.'])
        self.assertEqual((c['status'], c['waiting']), ('done', None))

    def test_reply_after_a_reply_of_claude_is_not_doubled(self):
        self.start({'comments/c_q1': claude_comment(1)})
        self.js('__db.delay = %d' % SLOW_WRITE_MS)
        self.page.click('#tab-comments')
        self.page.click('#pane-comments .cm button:has-text("Reply")')
        self.page.keyboard.type('Mine.')
        self.page.click('#pane-comments .cm button:has-text("Send")')
        mine = self.js("cmRaw.get('c_q1').replies[0]")
        other = claude_comment(1, replies=[{'by': 'claude', 'text': 'Other.', 'at': AT}])
        self.js("__db.remote('comments/c_q1', %s)" % json.dumps(other))
        self.wait_cm_written()
        [c] = self.docs()
        self.assertEqual(sorted(r['text'] for r in c['replies']), ['Mine.', 'Other.'])
        self.assertEqual([r for r in c['replies'] if r['text'] == 'Mine.'], [mine])

    # ---------------------------------------------------------------- validation

    def test_validation_problems(self):
        ok = claude_comment(1, item='a')
        bad = {
            'comments/c_ok': ok,
            # Left out: bad id, n or text.
            'comments/BAD': claude_comment(2),
            'comments/c_long': claude_comment(7, text='x' * 4001),
            'comments/c_empty': claude_comment(8, text='  '),
            'comments/c_n': claude_comment(0),
            'comments/c_nbig': claude_comment(1000000),
            'comments/c_nfloat': claude_comment(1.5),
            # Kept, with a default and a problem.
            'comments/c_kind': claude_comment(3, kind='urgent'),
            'comments/c_at': claude_comment(4, at='2026-12-05 18:00'),
            'comments/c_date': claude_comment(5, at='2026-02-30T10:00:00Z'),
            'comments/c_local': claude_comment(6, at='2026-12-05T18:00:00+01:00'),
            'comments/c_both': claude_comment(9, item='a', area={'x': 0, 'y': 0, 'w': 1, 'h': 1, 'unit': 'px'}),
            'comments/c_unit': claude_comment(10, area={'x': 0, 'y': 0, 'w': 1, 'h': 1, 'unit': 'pt'}),
            'comments/c_zero': claude_comment(11, area={'x': 0, 'y': 0, 'w': 0, 'h': 1, 'unit': 'px'}),
            'comments/c_item': claude_comment(12, item='Not An Id'),
            'comments/c_reply': claude_comment(13, replies=[{'by': 'claude', 'text': 'ok', 'at': 'yesterday'}, {'by': 'user', 'text': 'good', 'at': AT}]),
            'comments/c_many': claude_comment(14, replies=[{'by': 'user', 'text': 'r', 'at': AT}] * 101),
            'comments/c_wait': claude_comment(15, waiting='bob'),
            'comments/c_status': claude_comment(16, status='closed'),
            'comments/c_by': claude_comment(17, by='admin'),
            'comments/c_html': claude_comment(18, text='<img src=x onerror="window.__xss=1">'),
            'comments/c_extra': claude_comment(19, page='p_home', replies=[{'by': 'user', 'text': 'r', 'at': AT, 'mood': 1}]),
            'comments/c_key': dict(claude_comment(20), **{'k' * 500: 1}),
        }
        self.start(bad)
        out = ['BAD', 'c_long', 'c_empty', 'c_n', 'c_nbig', 'c_nfloat']
        kept = {k.split('/')[1] for k in bad} - set(out)
        self.assertEqual(set(self.js('comments.map(c => c.id)')), kept)
        probs = self.js('cmProblems')
        self.assertEqual(len([p for p in probs if p.endswith('The comment is left out.')]), len(out))
        c = {x['id']: x for x in self.js('comments')}
        self.assertEqual(c['c_kind']['kind'], 'note')
        self.assertIsNone(c['c_at']['at']); self.assertIsNone(c['c_date']['at']); self.assertIsNone(c['c_local']['at'])
        self.assertEqual((c['c_both']['item'], c['c_both']['area']), ('a', None))   # the item stays, the area goes
        for k in ('c_unit', 'c_zero', 'c_item'):
            self.assertEqual((c[k]['item'], c[k]['area']), (None, None))   # a comment on the drawing
        self.assertEqual([r['text'] for r in c['c_reply']['replies']], ['good'])
        self.assertEqual(len(c['c_many']['replies']), 100)
        self.assertIsNone(c['c_wait']['waiting'])
        self.assertEqual(c['c_status']['status'], 'open')
        self.assertEqual(c['c_by']['by'], 'user')
        self.assertTrue(any('comments/c_kind: kind must be' in p for p in probs))
        self.assertTrue(any('comments/c_extra: unknown field "page"' in p for p in probs))
        self.assertTrue(any('comments/c_extra: reply 1: unknown field "mood"' in p for p in probs))
        self.assertTrue(any(p.startswith('comments/c_key: unknown field "' + 'k' * 80 + '" ') for p in probs))   # the key name is cut
        self.assertEqual(self.page.inner_text('#pb-count'), str(len(probs)))
        self.page.click('#tab-problems')
        self.assertEqual(self.page.locator('#problems li').count(), len(probs))
        # Text is never markup.
        self.page.click('#tab-comments')
        self.page.click('#pane-comments button:has-text("All")')
        self.assertIn('<img src=x', self.page.inner_text('#pane-comments'))
        self.assertIsNone(self.js('window.__xss'))
        self.assertEqual(self.page.locator('#pane-comments img').count(), 0)
        # A write of the page writes the clean document: the unknown fields go.
        self.page.locator('#pane-comments .cm[data-cm=c_extra] button:has-text("Resolve")').click()
        self.wait_cm_written()
        d = self.js("__db.docs['comments/c_extra']")
        self.assertNotIn('page', d)
        self.assertEqual(d['replies'], [{'by': 'user', 'text': 'r', 'at': AT}])

    def test_area_outside_the_drawing_is_a_problem(self):
        self.start({'comments/c_out': claude_comment(1, area={'x': 500, 'y': 10, 'w': 20, 'h': 20, 'unit': 'px'})})
        self.assertEqual(self.js('cmAreaNotes()'), ['comments/c_out: the area is outside the drawing.'])
        self.assertEqual(self.page.inner_text('#pb-count'), '1')
        self.assertEqual(self.page.locator('.cpin').count(), 1)   # it still shows
        self.js("change(() => { D.w = 600; })")
        self.assertEqual(self.page.inner_text('#pb-count'), '')

    def test_bad_comment_does_not_block_drawing_problems(self):
        drawing = dict(DRAWING, items=DRAWING['items'] + [{'id': 'c', 'type': 'star'}])
        self.start({'gfx/drawing': drawing, 'comments/c_k': claude_comment(1, kind='x')})
        probs = self.js('[...problems, ...cmProblems]')
        self.assertEqual(len(probs), 2)
        self.assertEqual(self.page.inner_text('#pb-count'), '2')

    # ---------------------------------------------------------------- units

    def test_area_keeps_its_unit_and_converts(self):
        self.start()
        self.page.click('#comment-mode')
        self.drag((96, 96), (192, 144))
        self.post('Here.')
        [c] = self.docs()
        writes = len(self.js('__db.writes'))
        before = self.pin_box()
        bx = self.js("art.querySelector('.cm-area').getBoundingClientRect().toJSON()")
        # The unit changes: the drawing is written, the comment is not; the area stays at the same place.
        self.page.click('#tab-inspect')
        self.js("sel = []; render()")
        self.page.select_option('#pane-inspect select[aria-label=Unit]', 'in')
        self.page.wait_for_timeout(SAVE_WAIT_MS)
        self.assertEqual(self.js("D.unit"), 'in')
        new_writes = [w[0] for w in self.js('__db.writes')[writes:]]
        self.assertTrue(new_writes and all(not p.startswith('comments/') for p in new_writes))
        self.assertEqual(self.docs()[0]['area'], c['area'])
        a = self.js("areaIn(comments[0].area)")
        self.assertAlmostEqual(a['x'], c['area']['x'] / 96, places=6)
        self.assertAlmostEqual(a['w'], c['area']['w'] / 96, places=6)
        bx2 = self.js("art.querySelector('.cm-area').getBoundingClientRect().toJSON()")
        for k in ('x', 'y', 'width', 'height'):
            self.assertAlmostEqual(bx[k], bx2[k], delta=1)
        after = self.pin_box()
        self.assertAlmostEqual(before['x'], after['x'], delta=1)
        self.assertAlmostEqual(before['y'], after['y'], delta=1)
        # The card gives the area in the new unit.
        self.page.click('#tab-comments')
        self.assertIn(' in', self.page.get_attribute('#pane-comments .cm button:has-text("area")', 'title'))
        # A new area is written in the new unit.
        self.assertTrue(self.js('cmMode'))
        self.drag((1, 1), (2, 2))
        self.assertEqual(self.js('pendingArea.unit'), 'in')

    def test_area_of_claude_in_other_unit(self):
        # Claude wrote the area in mm; the drawing is in px. 25.4 mm = 96 px.
        self.start({'comments/c_mm': claude_comment(1, area={'x': 25.4, 'y': 25.4, 'w': 25.4, 'h': 12.7, 'unit': 'mm'})})
        self.assert_area_pin_at(self.pin_box(), 192, 96)

    # ---------------------------------------------------------------- read-only and rights

    def test_read_only_reads_but_does_not_write(self):
        self.start({'comments/c_r1': claude_comment(1, item='a')}, schema=99)
        self.assertTrue(self.js('readOnly'))
        self.assertTrue(self.page.is_disabled('#comment-mode'))
        self.assertEqual(self.page.locator('.cpin').count(), 1)
        self.page.click('#tab-comments')
        self.assertIn('From Claude', self.page.inner_text('#pane-comments .cm'))
        self.assertTrue(self.page.is_disabled('#new-cm'))
        self.assertTrue(self.page.is_disabled('#pane-comments .cm button:has-text("Reply")'))
        self.assertTrue(self.page.is_disabled('#pane-comments .cm button:has-text("Resolve")'))
        self.js("addComment('x', 'note'); setCommentMode(true)")
        self.assertFalse(self.js('cmMode'))
        self.page.wait_for_timeout(SAVE_WAIT_MS)
        self.assertEqual(self.js('__db.writes.length'), 0)

    def test_refused_write_shows_error_and_keeps_the_text(self):
        self.start()
        self.js("__db.failSet = 'comments/'")
        self.page.click('#tab-comments')
        self.post('Not allowed.')
        self.assertIn('Comment not saved', self.page.inner_text('#status'))
        self.assertEqual(self.js('comments.length'), 0)   # read back: the comment is not stored
        self.assertEqual(self.page.inner_text('#cm-count'), '')
        self.assertEqual(self.page.input_value('#new-cm'), 'Not allowed.')   # the text comes back

    def test_refused_delete_reads_back(self):
        self.start({'comments/c_q1': claude_comment(1)})
        self.js("__db.failSet = 'comments/'")
        self.page.click('#tab-comments')
        self.page.click('#pane-comments .cm button:has-text("Delete")')
        self.page.click('#dlg-btns button:has-text("Delete")')
        self.wait_cm_written()
        self.assertIn('Comment not saved', self.page.inner_text('#status'))
        self.assertEqual(self.js('comments.length'), 1)
        self.assertEqual(self.page.locator('#pane-comments .cm').count(), 1)

    # ---------------------------------------------------------------- speed

    def test_many_comments(self):
        items = [{'id': 'i%d' % i, 'type': 'rect', 'x': (i % 20) * 20, 'y': (i // 20) * 12, 'w': 15, 'h': 8} for i in range(MANY // 2)]
        extra = {'gfx/drawing': dict(DRAWING, items=items)}
        for i in range(MANY):
            anchor = {'item': 'i%d' % (i % len(items))} if i % 2 else {'area': {'x': i % 380, 'y': i % 280, 'w': 10, 'h': 10, 'unit': 'px'}}
            extra['comments/c_m%d' % i] = claude_comment(i + 1, **anchor)
        t0 = time.time()
        self.start(extra)
        self.assertLess(time.time() - t0, LOAD_LIMIT_S)
        self.assertEqual(self.page.locator('.cpin').count(), MANY)
        self.page.click('#tab-comments')
        ms = self.js("(() => { const t = performance.now(); for (let i = 0; i < 10; i++) { sel = [i % 2 ? 'i1' : 'i2']; render(); } return (performance.now() - t) / 10; })()")
        self.assertLess(ms, RENDER_LIMIT_MS)
        # A hover or an overlay render does not build the pins again.
        first = self.js("gPins.firstElementChild")
        self.js("const p = gPins.querySelector('.cpin'); hoverId = 'i3'; renderOverlay(); window.__same = gPins.querySelector('.cpin') === p")
        self.assertTrue(self.js('window.__same'))
        # A drag with many pins stays usable.
        ms = self.js("(() => { const t = performance.now(); for (let i = 0; i < 10; i++) { byId('i0').x += 1; renderShapes(); renderOverlay(); } return (performance.now() - t) / 10; })()")
        self.assertLess(ms, RENDER_LIMIT_MS)


class CommentsLocal(PageTest):
    """localStorage mode: the same functions without the database."""

    def test_local_comments_persist(self):
        self.open()
        self.page.wait_for_function('cmLoaded')
        self.assertEqual(self.js('store.mode'), 'browser')
        self.js("change(() => { D.items.push({ id: 'a', type: 'rect', x: 20, y: 20, w: 60, h: 40, fill: '#4f8cf7', stroke: 'none', sw: 0, opacity: 1 }); })")
        self.page.click('#comment-mode')
        self.click_at(50, 40)
        self.page.fill('#new-cm', 'Local comment.')
        self.page.click('#pane-comments button:has-text("Add comment")')
        self.page.wait_for_function('[...cmWriters.values()].every(w => !w.busy)')
        self.drag((200, 200), (300, 260))
        self.page.fill('#new-cm', 'Local area.')
        self.page.click('#pane-comments button:has-text("Add comment")')
        self.page.wait_for_function('[...cmWriters.values()].every(w => !w.busy)')
        keys = self.js("Object.keys(localStorage).filter(k => k.startsWith('mini-graphics:comments/'))")
        self.assertEqual(len(keys), 2)
        self.wait_saved()
        self.page.reload()
        self.page.wait_for_function("document.body.dataset.ready === '1' && cmLoaded")
        self.assertEqual(self.js('comments.map(c => [c.n, c.item, c.text, !!c.area])'),
                         [[1, 'a', 'Local comment.', False], [2, None, 'Local area.', True]])
        self.assertEqual(self.page.locator('.cpin').count(), 2)
        # Resolve works in the same way.
        self.page.click('#tab-comments')
        self.page.locator('#pane-comments .cm').first.locator('button:has-text("Resolve")').click()
        self.page.wait_for_function('[...cmWriters.values()].every(w => !w.busy)')
        stored = [self.js("JSON.parse(localStorage.getItem(%s))" % json.dumps(k))['status'] for k in keys]
        self.assertEqual(sorted(stored), ['done', 'open'])
        self.assertEqual(self.page.inner_text('#cm-count'), '1')

    def test_bad_local_comment_is_a_problem(self):
        page = self.open()
        page.evaluate("localStorage.setItem('mini-graphics:comments/c_bad', '{not json'); localStorage.setItem('mini-graphics:comments/c_k', JSON.stringify({n: 1, kind: 'x'}))")
        page.reload()
        page.wait_for_function("document.body.dataset.ready === '1' && cmLoaded")
        self.assertEqual(len(self.js('cmProblems')), 2)
        self.assertEqual(self.js('comments.length'), 0)


if __name__ == '__main__':
    unittest.main()
