"""Shared helpers for the page tests: a headless Chromium page and a mock of the artifact database.

Dev dependency: playwright==1.63.0 (pip) with its Chromium browser. Python standard library otherwise.
"""
import json
import os
import unittest

from playwright.sync_api import sync_playwright

PAGE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'skill', 'mini-graphics', 'assets', 'index.html')
URL = 'file://' + PAGE
VIEWPORT = {'width': 1400, 'height': 900}
SAVE_WAIT_MS = 700       # for timing tests only: longer than SAVE_DELAY_MS (400 ms) of the page

# A mock of claude.use('db'): documents in memory, onSnapshot of a document or a collection, an optional write delay,
# a failing get, and failing writes for paths that start with failSet (a viewer without write rights).
MOCK_DB = r"""
window.__db = { docs: {}, subs: {}, colSubs: {}, delay: 0, failGet: false, failSet: null, writes: [] };
const __snap = (path) => { const d = __db.docs[path]; return { exists: d !== undefined, data: () => JSON.parse(JSON.stringify(d)) }; };
const __write = (path, v) => new Promise((res, rej) => {
  if (__db.failSet !== null && path.startsWith(__db.failSet)) { setTimeout(() => rej(new Error('permission denied')), __db.delay); return; }
  __db.writes.push([path, v === undefined ? null : JSON.parse(JSON.stringify(v))]);
  setTimeout(() => { if (v === undefined) delete __db.docs[path]; else __db.docs[path] = JSON.parse(JSON.stringify(v)); res(); __db.fire(path); }, __db.delay); });
window.claude = { use: async () => ({
  doc: (path) => ({
    get: async () => { if (__db.failGet) throw new Error('net'); return __snap(path); },
    set: (data) => __write(path, data),
    delete: () => __write(path, undefined),
    onSnapshot: (cb) => { (__db.subs[path] ||= []).push(cb); setTimeout(() => __db.fire(path), 0); return () => {}; },
  }),
  collection: (col) => ({
    onSnapshot: (cb) => { (__db.colSubs[col] ||= []).push(cb); setTimeout(() => __db.fireCol(col), 0); return () => {}; },
  }) }) };
__db.fireCol = (col) => {
  const ids = Object.keys(__db.docs).filter(k => k.startsWith(col + '/') && k.split('/').length === 2);
  for (const cb of (__db.colSubs[col] || [])) cb({ docs: ids.map(k => ({ id: k.slice(col.length + 1), data: () => JSON.parse(JSON.stringify(__db.docs[k])) })) });
};
__db.fire = (path) => { for (const cb of (__db.subs[path] || [])) cb(__snap(path)); __db.fireCol(path.split('/')[0]); };
__db.remote = (path, v) => { __db.docs[path] = v; __db.fire(path); };
__db.remove = (path) => { delete __db.docs[path]; __db.fire(path); };
"""


class PageTest(unittest.TestCase):
    """Starts one browser per test class and one page per test."""

    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def open(self, db=None, fail_get=False):
        """Opens the page. db: None for localStorage mode, else a dict path -> document for the mock database."""
        self.page = self.browser.new_page(viewport=VIEWPORT)
        self.addCleanup(self.page.close)
        self.errors = []
        self.page.on('pageerror', lambda e: self.errors.append(str(e)))
        if db is not None:
            init = MOCK_DB + ''.join("__db.docs[%s] = %s;" % (json.dumps(k), json.dumps(v)) for k, v in db.items())
            if fail_get:
                init += '__db.failGet = true;'
            self.page.add_init_script(init)
        self.page.goto(URL)
        self.page.wait_for_function("document.body.dataset.ready === '1'")
        return self.page

    def tearDown(self):
        if getattr(self, 'page', None):
            self.assertEqual(self.errors, [], 'page errors')

    def wait_saved(self):
        """Waits until no save is due and no write is in progress."""
        self.page.wait_for_function('!saveTimer && !saving')

    def js(self, expr):
        return self.page.evaluate(expr)

    def screen(self, x, y):
        """Screen position of a point in drawing units."""
        return self.js("(() => { const p = art.createSVGPoint(); p.x = %r; p.y = %r; const q = p.matrixTransform(art.getScreenCTM()); return [q.x, q.y]; })()" % (x, y))

    def drag(self, a, b, steps=5):
        x0, y0 = self.screen(*a)
        x1, y1 = self.screen(*b)
        m = self.page.mouse
        m.move(x0, y0); m.down(); m.move(x1, y1, steps=steps); m.up()

    def click_at(self, x, y):
        sx, sy = self.screen(x, y)
        self.page.mouse.click(sx, sy)
