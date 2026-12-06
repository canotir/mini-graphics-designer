"""Database sync: remote changes, own echoes, drags, load errors, schema versions."""
import unittest

from helpers import PageTest, SAVE_WAIT_MS

INIT = {'unit': 'px', 'w': 400, 'h': 300, 'bg': '#ffffff', 'rev': 1, 'by': 'claude',
        'items': [{'id': 'a', 'type': 'rect', 'x': 10, 'y': 10, 'w': 50, 'h': 50},
                  {'id': 'b', 'type': 'rect', 'x': 100, 'y': 10, 'w': 50, 'h': 50}]}
SLOW_WRITE_MS = 1000


class Sync(PageTest):
    def start(self, schema=4, **kw):   # the current version: no schema write before the first drawing write
        self.open({'gfx/drawing': INIT, 'meta/schema': {'version': schema}}, **kw)

    def ids(self):
        return self.js('D.items.map(i => i.id)')

    def test_remote_change_wins_over_unsaved_edit(self):
        self.start()
        self.js("sel = ['a']; render()")
        self.page.focus('#art')
        self.page.keyboard.press('ArrowRight')
        self.js("__db.remote('gfx/drawing', {...__db.docs['gfx/drawing'], items: [...__db.docs['gfx/drawing'].items, {id: 'c', type: 'ellipse', x: 0, y: 0, w: 9, h: 9}], rev: 2, by: 'claude'})")
        self.page.wait_for_timeout(SAVE_WAIT_MS)
        self.assertEqual(self.ids(), ['a', 'b', 'c'])
        self.assertEqual(self.js("__db.docs['gfx/drawing'].items.length"), 3)
        self.assertEqual(self.js('undoStack.length'), 2)   # the edit, then the version before the remote change

    def test_own_echo_is_not_a_remote_change(self):
        self.start()
        self.js('__db.delay = %d' % SLOW_WRITE_MS)
        self.js("sel = ['a']; render()")
        self.page.focus('#art')
        self.page.keyboard.press('ArrowRight')
        self.page.wait_for_timeout(SAVE_WAIT_MS - 100)
        self.page.keyboard.press('ArrowRight')
        self.page.wait_for_timeout(2 * SLOW_WRITE_MS + SAVE_WAIT_MS)
        self.assertEqual(self.js("byId('a').x"), 12)
        self.assertEqual(self.js("__db.docs['gfx/drawing'].items[0].x"), 12)
        self.assertEqual(self.js('undoStack.length'), 2)

    def test_remote_change_waits_for_drag(self):
        self.start()
        x, y = self.screen(30, 30)
        m = self.page.mouse
        m.move(x, y); m.down(); m.move(x + 20, y + 20, steps=3)
        self.js("__db.remote('gfx/drawing', {w: 400, h: 300, items: [{id: 'b', type: 'rect', x: 100, y: 10, w: 50, h: 50}], rev: 5, by: 'claude'})")
        self.assertEqual(self.ids(), ['a', 'b'])
        m.move(x + 40, y + 40, steps=3); m.up()
        self.page.wait_for_timeout(100)
        self.assertEqual(self.ids(), ['b'])

    def test_load_error_is_read_only(self):
        self.start(fail_get=True)
        self.assertTrue(self.js('readOnly'))
        self.page.keyboard.press('r')
        self.click_at(200, 200)
        self.page.wait_for_timeout(SAVE_WAIT_MS)
        self.assertEqual(self.js('__db.writes.length'), 0)

    def test_version_2_project_gets_version_4(self):
        self.start(schema=2)
        self.assertFalse(self.js('readOnly'))
        self.js("sel = ['a']; render()")
        self.page.focus('#art')
        self.page.keyboard.press('ArrowRight')
        self.page.wait_for_timeout(SAVE_WAIT_MS)
        self.assertEqual(self.js("__db.docs['meta/schema']"), {'version': 4})   # gradients and effects (M10): an open page of version 3 goes read-only

    def test_version_1_project_gets_version_4(self):
        v1 = {k: v for k, v in INIT.items() if k != 'unit'}
        self.open({'gfx/drawing': v1, 'meta/schema': {'version': 1}})
        self.assertFalse(self.js('readOnly'))
        self.js("sel = ['a']; render()")
        self.page.focus('#art')
        self.page.keyboard.press('ArrowRight')
        self.page.wait_for_timeout(SAVE_WAIT_MS)
        self.assertEqual(self.js("__db.docs['meta/schema']"), {'version': 4})
        doc = self.js("__db.docs['gfx/drawing']")
        self.assertEqual((doc['unit'], doc['ratio'], doc['items'][0]['x']), ('px', 'free', 11))

    def test_unknown_version_is_read_only(self):
        self.start(schema=5)
        self.assertTrue(self.js('readOnly'))

    def test_remote_write_without_view_keeps_view(self):
        self.start()
        self.js("setView(() => { V.grid = true; V.guides = false; V.grid_px = 20; V.snap = {page: false, objects: false, grid: true, guides: false}; })")
        self.page.wait_for_function('!saveTimer && !saving')
        self.js("__db.remote('gfx/drawing', {w: 400, h: 300, items: [], rev: 9, by: 'claude'})")
        self.assertEqual(self.js('V'), {'grid': True, 'guides': False, 'grid_px': 20, 'snap': {'page': False, 'objects': False, 'grid': True, 'guides': False}})


if __name__ == '__main__':
    unittest.main()
