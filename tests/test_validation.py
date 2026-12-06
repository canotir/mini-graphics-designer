"""Validation of untrusted drawing data (cleanDrawing)."""
import unittest

from helpers import PageTest


class Validation(PageTest):
    def setUp(self):
        self.open()

    def clean(self, raw):
        return self.js("(raw => cleanDrawing(raw))(%s)" % raw)

    def test_duplicate_id_rejected(self):
        r = self.clean("{items: [{id: 'a', type: 'rect', x: 0, y: 0, w: 1, h: 1}, {id: 'a', type: 'rect', x: 0, y: 0, w: 1, h: 1}]}")
        self.assertEqual(len(r['drawing']['items']), 1)
        self.assertTrue(any('two times' in p for p in r['problems']))

    def test_color_must_be_string(self):
        r = self.clean("{bg: ['#fff'], items: [{id: 'a', type: 'rect', x: 0, y: 0, w: 1, h: 1, fill: ['#ff0000']}]}")
        self.assertEqual(r['drawing']['bg'], '#ffffff')
        self.assertEqual(r['drawing']['items'][0]['fill'], '#4f8cf7')
        self.assertEqual(len(r['problems']), 2)

    def test_bad_values_make_problems(self):
        r = self.clean("{items: [{id: 't', type: 'text', x: 0, y: 0, text: 'a', size: 'big', font: 'x'}, {id: 'p', type: 'path', pts: [[0, 0], [1, 1]], closed: 'yes'}]}")
        self.assertEqual(len(r['problems']), 3)

    def test_unknown_type_and_field(self):
        r = self.clean("{items: [{id: 'a', type: 'star'}, {id: 'b', type: 'rect', x: 0, y: 0, w: 1, h: 1, onclick: 'x'}], extra: 1}")
        self.assertEqual([i['id'] for i in r['drawing']['items']], ['b'])
        self.assertEqual(len(r['problems']), 3)

    def test_version_1_data_is_px(self):
        r = self.clean("{w: 400, h: 300, items: []}")
        self.assertEqual(r['drawing']['unit'], 'px')
        self.assertEqual(r['drawing']['ratio'], 'free')
        self.assertEqual(r['problems'], [])

    def test_bad_unit(self):
        r = self.clean("{unit: 'yd', ratio: '5:4', items: []}")
        self.assertEqual(r['drawing']['unit'], 'px')
        self.assertEqual(r['drawing']['ratio'], 'free')
        self.assertEqual(len(r['problems']), 2)


if __name__ == '__main__':
    unittest.main()
