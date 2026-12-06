"""Drawing and editing with the pointer and the keyboard, undo, export."""
import unittest
import xml.etree.ElementTree as ET

from helpers import PageTest


class Editing(PageTest):
    def setUp(self):
        self.open()

    def items(self):
        return self.js('D.items')

    def test_draw_move_resize_undo(self):
        self.page.keyboard.press('r')
        self.drag((100, 100), (300, 200))
        it = self.items()[0]
        self.assertEqual((it['x'], it['y'], it['w'], it['h']), (100, 100, 200, 100))
        self.drag((150, 150), (200, 180))
        it = self.items()[0]
        self.assertEqual((it['x'], it['y']), (150, 130))
        self.drag((350, 230), (400, 280))   # the se handle
        it = self.items()[0]
        self.assertEqual((it['w'], it['h']), (250, 150))
        self.page.keyboard.press('Control+z')
        self.assertEqual(self.items()[0]['w'], 200)
        self.page.keyboard.press('Control+Shift+z')
        self.assertEqual(self.items()[0]['w'], 250)

    def test_click_makes_default_shape(self):
        self.page.keyboard.press('e')
        self.click_at(50, 50)
        it = self.items()[0]
        self.assertEqual((it['type'], it['w'], it['h']), ('ellipse', 100, 100))

    def test_path_finish_modes(self):
        self.page.keyboard.press('p')
        for pt in [(50, 400), (150, 450), (250, 400)]:
            self.click_at(*pt)
        self.click_at(50, 400)   # the first point closes
        self.page.keyboard.press('p')
        for pt in [(400, 100), (500, 100)]:
            self.click_at(*pt)
        self.page.keyboard.press('Enter')
        paths = [i for i in self.items() if i['type'] == 'path']
        self.assertEqual([p['closed'] for p in paths], [True, False])
        self.assertEqual(len(paths[0]['pts']), 3)

    def test_delete_during_path_keeps_selection(self):
        self.page.keyboard.press('r')
        self.click_at(10, 10)
        self.page.keyboard.press('p')
        self.click_at(300, 300)
        self.page.keyboard.press('Delete')
        self.assertEqual(len(self.items()), 1)
        self.assertIsNone(self.js('draft'))

    def test_export_is_valid_svg(self):
        self.page.click('text=Load sample drawing')
        svg = self.js('exportSvg(D)')
        root = ET.fromstring(svg)
        self.assertEqual(root.tag, '{http://www.w3.org/2000/svg}svg')
        self.assertEqual(len(root), 1 + self.js('D.items.length'))   # background and the top-level items

    def test_save_to_local_storage(self):
        self.page.keyboard.press('r')
        self.click_at(10, 10)
        self.wait_saved()
        self.assertTrue(self.js("localStorage.getItem('mini-graphics:gfx/drawing') !== null"))


if __name__ == '__main__':
    unittest.main()
