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

# A mock of claude.use('db'): documents in memory, onSnapshot, an optional write delay and a failing get.
MOCK_DB = r"""
window.__db = { docs: {}, subs: {}, delay: 0, failGet: false, writes: [] };
window.claude = { use: async () => ({
  doc: (path) => ({
    get: async () => { if (__db.failGet) throw new Error('net'); const d = __db.docs[path]; return { exists: d !== undefined, data: () => JSON.parse(JSON.stringify(d)) }; },
    set: (data) => new Promise(res => { const v = JSON.parse(JSON.stringify(data)); __db.writes.push([path, v]);
      setTimeout(() => { __db.docs[path] = v; res(); __db.fire(path); }, __db.delay); }),
    onSnapshot: (cb) => { (__db.subs[path] ||= []).push(cb); setTimeout(() => __db.fire(path), 0); return () => {}; },
  }) }) };
__db.fire = (path) => { for (const cb of (__db.subs[path] || [])) { const d = __db.docs[path]; cb({ exists: d !== undefined, data: () => JSON.parse(JSON.stringify(d)) }); } };
__db.remote = (path, v) => { __db.docs[path] = v; __db.fire(path); };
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
