"""M4: triangle, regular polygon and freehand pencil."""
import math
import unittest

from helpers import PageTest


class Shapes(PageTest):
    def setUp(self):
        self.open()
        self.js("setZoom(1); setView(() => { V.snap = {page: false, objects: false, grid: false, guides: false}; })")

    def points(self, i=0):
        return self.js("shapeEl(D.items[%d]).getAttribute('points').split(' ').map(p => p.split(',').map(Number))" % i)

    def test_triangle(self):
        self.page.keyboard.press('y')
        self.drag((100, 100), (300, 200))
        it = self.js('D.items[0]')
        self.assertEqual((it['type'], it['x'], it['y'], it['w'], it['h']), ('triangle', 100, 100, 200, 100))
        self.assertEqual(self.points(), [[200, 100], [300, 200], [100, 200]])

    def test_polygon_and_sides(self):
        self.page.keyboard.press('n')
        self.click_at(100, 100)   # a 100 px polygon
        it = self.js('D.items[0]')
        self.assertEqual((it['type'], it['n'], it['w']), ('polygon', 6, 100))
        pts = self.points()
        self.assertEqual(len(pts), 6)
        self.assertEqual(pts[0], [150, 100])   # the first corner at the top center
        f = self.page.locator('#pane-inspect label.fld', has_text='Sides').locator('input')
        f.fill('5'); f.press('Tab')
        self.assertEqual(len(self.points()), 5)
        f = self.page.locator('#pane-inspect label.fld', has_text='Sides').locator('input')
        f.fill('2.5'); f.press('Tab')   # not an integer: refused
        self.assertEqual(self.js('D.items[0].n'), 5)

    def test_polygon_validation(self):
        r = self.js("cleanDrawing({items: [{id: 'p', type: 'polygon', x: 0, y: 0, w: 1, h: 1, n: 99}, {id: 'q', type: 'polygon', x: 0, y: 0, w: 1, h: 1, n: 5.5}, {id: 's', type: 'polygon', x: 0, y: 0, w: 1, h: 1, n: '5'}, {id: 't', type: 'triangle', x: 0, y: 0, w: 1}]})")
        self.assertEqual([i['n'] for i in r['drawing']['items']], [6, 6, 6])
        self.assertEqual(len(r['problems']), 4)

    def test_shapes_scale_and_convert(self):
        self.js("change(() => { D.items.push({id: 'p', type: 'polygon', n: 3, x: 0, y: 0, w: 96, h: 96, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}); })")
        self.js("sel = ['p']; render()")
        self.drag((96, 96), (192, 144))   # the se handle
        self.assertEqual(self.js("[byId('p').w, byId('p').h]"), [192, 144])
        self.js("change(() => setUnit('in'))")
        self.assertEqual(self.js("[byId('p').w, byId('p').n]"), [2, 3])

    def stroke(self, pts):
        m = self.page.mouse
        x, y = self.screen(*pts[0])
        m.move(x, y); m.down()
        for p in pts[1:]:
            x, y = self.screen(*p)
            m.move(x, y)
        m.up()

    def test_pencil_straight_stroke_becomes_two_points(self):
        self.page.keyboard.press('b')
        self.stroke([(100 + i * 5, 100 + i * 2.5) for i in range(41)])
        it = self.js('D.items[0]')
        self.assertEqual((it['type'], it['closed']), ('path', False))
        self.assertEqual(it['pts'], [[100, 100], [300, 200]])
        self.assertEqual(self.js('tool'), 'pencil')   # the tool stays for the next stroke

    def test_pencil_circle_closes_with_fewer_points(self):
        self.page.keyboard.press('b')
        circle = [(300 + 100 * math.cos(t / 90 * math.pi), 300 + 100 * math.sin(t / 90 * math.pi)) for t in range(181)]
        self.stroke(circle)
        it = self.js('D.items[0]')
        self.assertTrue(it['closed'])
        self.assertLess(len(it['pts']), 60)
        self.assertGreater(len(it['pts']), 8)
        for x, y in it['pts']:
            self.assertAlmostEqual(math.hypot(x - 300, y - 300), 100, delta=2)

    def test_point_limit_keeps_form(self):
        # A zigzag of 3000 teeth (6001 points): the limit keeps as many corners as fit.
        n = self.js("(() => { const raw = []; for (let i = 0; i <= 6000; i++) raw.push([i, (i % 2) * 50]); finishPencil(raw); return D.items[0].pts.length; })()")
        self.assertLessEqual(n, 2000)
        self.assertGreater(n, 1500)

    def test_simplify_keeps_turn_back(self):
        pts = self.js('simplify([[0, 0], [50, 0], [100, 0], [75, 0], [50, 0]], 1.5)')
        self.assertEqual(pts, [[0, 0], [100, 0], [50, 0]])

    def start_stroke(self, pts):
        m = self.page.mouse
        x, y = self.screen(*pts[0])
        m.move(x, y); m.down()
        for p in pts[1:]:
            x, y = self.screen(*p)
            m.move(x, y)

    def test_escape_cancels_stroke(self):
        self.page.keyboard.press('b')
        self.start_stroke([(100 + i * 5, 100) for i in range(20)])
        self.page.keyboard.press('Escape')
        self.page.mouse.up()
        self.assertEqual(self.js('D.items.length'), 0)
        self.assertEqual(self.js('gOver.querySelectorAll("polyline").length'), 0)

    def test_pointer_cancel_discards_stroke(self):
        self.page.keyboard.press('b')
        self.start_stroke([(100 + i * 5, 100) for i in range(20)])
        self.js("art.dispatchEvent(new PointerEvent('pointercancel', {pointerId: drag.pointerId, bubbles: true}))")
        self.page.mouse.up()
        self.assertEqual(self.js('D.items.length'), 0)

    def test_second_pointer_is_ignored(self):
        self.page.keyboard.press('b')
        self.start_stroke([(100 + i * 5, 100) for i in range(20)])
        self.js("art.dispatchEvent(new PointerEvent('pointerdown', {pointerId: 99, button: 0, clientX: 10, clientY: 10, bubbles: true}))")
        self.js("art.dispatchEvent(new PointerEvent('pointerup', {pointerId: 99, button: 0, clientX: 10, clientY: 10, bubbles: true}))")
        x, y = self.screen(300, 100)
        self.page.mouse.move(x, y); self.page.mouse.up()
        self.assertEqual(self.js('D.items[0].pts'), [[100, 100], [300, 100]])

    def test_short_or_tiny_stroke(self):
        self.page.keyboard.press('b')
        self.stroke([(100, 100), (101, 100)])   # tiny: nothing
        self.assertEqual(self.js('D.items.length'), 0)
        self.stroke([(100, 100), (120, 100), (103, 103)])   # short: not closed
        self.assertFalse(self.js('D.items[0].closed'))

    def test_read_only_pencil(self):
        self.js('readOnly = true; render()')
        self.page.keyboard.press('b')
        self.stroke([(100 + i * 5, 100) for i in range(20)])
        self.assertEqual(self.js('D.items.length'), 0)


if __name__ == '__main__':
    unittest.main()
