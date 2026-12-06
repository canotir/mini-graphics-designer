"""The built-in sample drawing: it is clean data, it shows each feature that the README screenshots show, and it loads,
saves and exports without problems."""
import json
import unittest
import xml.etree.ElementTree as ET

from helpers import PageTest

# A flat list of all items of the sample (groups and the items in them), with the depth of each item.
FLAT_JS = """(() => { const out = []; const go = (list, depth) => { for (const it of list) { out.push({ ...it, depth, items: undefined });
  if (it.type === 'group') go(it.items, depth + 1); } }; go(sampleDrawing().items, 0); return out; })()"""


class Sample(PageTest):
    def setUp(self):
        self.open()

    def test_sample_is_clean(self):
        r = self.js('cleanDrawing(sampleDrawing())')
        self.assertEqual(r['problems'], [])
        raw = self.js('sampleDrawing()')
        # cleanDrawing changes nothing: the values are already clean (no default fills in, nothing is left out).
        clean = r['drawing']
        for k in ('unit', 'ratio', 'w', 'h', 'bg', 'guides'):
            self.assertEqual(clean[k], raw[k], k)
        self.assertEqual(json.dumps(clean['items'], sort_keys=True), json.dumps(raw['items'], sort_keys=True))

    def test_sample_shows_all_features(self):
        d = self.js('sampleDrawing()')
        self.assertEqual((d['unit'], d['ratio'], d['w'], d['h']), ('mm', 'A', 297, 210))   # A4 landscape
        self.assertEqual(self.js("(() => { D = cleanDrawing(sampleDrawing()).drawing; return paperOf(); })()"), 'A4')
        self.assertTrue(d['guides']['x'] and d['guides']['y'])
        items = self.js(FLAT_JS)
        types = {it['type'] for it in items}
        self.assertEqual(types, {'rect', 'ellipse', 'triangle', 'polygon', 'line', 'path', 'text', 'group'})
        has = lambda f: any(f(it) for it in items)
        self.assertTrue(has(lambda it: it['type'] == 'rect' and it.get('rx', 0) > 0), 'rect with corner radius')
        self.assertTrue(has(lambda it: it['type'] == 'triangle' and it.get('rx', 0) > 0), 'triangle with corner radius')
        self.assertTrue(has(lambda it: it['type'] == 'path' and not it['closed'] and not it.get('smooth')), 'open path')
        self.assertTrue(has(lambda it: it['type'] == 'path' and it['closed'] and it.get('rx', 0) > 0), 'closed path with round corners')
        self.assertTrue(has(lambda it: it['type'] == 'path' and it.get('smooth')), 'smooth curve')
        self.assertTrue(has(lambda it: it['type'] == 'path' and it.get('rings')), 'combined shape with a hole')
        self.assertTrue(has(lambda it: it['type'] not in ('line', 'path') and it.get('rot')), 'turned item')
        for a in ('inside', 'outside'):
            self.assertTrue(has(lambda it: it.get('align') == a), 'outline ' + a)
        self.assertTrue(has(lambda it: it['type'] != 'group' and it.get('sw', 0) > 0 and 'align' not in it and it['stroke'] != 'none'), 'outline center')
        self.assertTrue(has(lambda it: it.get('join') == 'miter' and it['type'] in ('triangle', 'polygon', 'path')), 'spiked join')
        self.assertTrue(has(lambda it: it['type'] == 'path' and it['stroke'] != 'none' and it.get('join', 'round') == 'round'), 'round join')
        self.assertTrue(has(lambda it: it.get('fill_op', 1) < 1), 'fill opacity')
        self.assertTrue(has(lambda it: it.get('stroke_op', 1) < 1), 'stroke opacity')
        self.assertTrue(has(lambda it: it['type'] == 'group' and it['depth'] >= 1), 'nested group')
        self.assertTrue(has(lambda it: isinstance(it.get('fill'), dict) and it['fill']['type'] == 'linear'), 'linear gradient')
        self.assertTrue(has(lambda it: isinstance(it.get('fill'), dict) and it['fill']['type'] == 'radial'), 'radial gradient')
        self.assertTrue(has(lambda it: 'glow' in it.get('fx', {})), 'glow')
        self.assertTrue(has(lambda it: 'shadow' in it.get('fx', {})), 'drop shadow')
        # Names show in Layers: each item has a name, and the names are unique.
        names = [it.get('name') for it in items]
        self.assertTrue(all(names), 'each item has a name')
        self.assertEqual(len(names), len(set(names)), 'the names are unique')

    def test_load_button_saves_and_exports(self):
        self.page.click('text=Load sample drawing')
        self.wait_saved()
        self.assertEqual(self.js('problems'), [])
        self.assertEqual(self.js("$('#pb-count').textContent"), '')
        stored = json.loads(self.js("localStorage.getItem('mini-graphics:gfx/drawing')"))
        self.assertEqual(stored['unit'], 'mm')
        self.assertEqual(len(stored['items']), self.js('sampleDrawing().items.length'))
        self.assertEqual(self.js('cleanDrawing(%s).problems' % json.dumps(stored)), [])
        root = ET.fromstring(self.js('exportSvg(D)'))
        self.assertEqual(root.get('width'), '297mm')
        ids = [e.get('id') for e in root.iter() if e.get('id')]
        self.assertEqual(len(ids), len(set(ids)), 'the export has unique ids')
        for need in ('sky.fill', 'sun.fill', 'sun.fx', 'title.fx', 'frame.clip', 'lifebuoy.clip', 'lamproom'):
            self.assertIn(need, ids)


if __name__ == '__main__':
    unittest.main()
