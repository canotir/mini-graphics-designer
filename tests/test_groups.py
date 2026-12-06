"""M9: groups: data and validation, group and ungroup, select, enter and leave, move, resize and turn as one unit,
hide and lock, the Layers tree, duplicate, delete, comments, export, undo, unit change, combine."""
import json
import re
import unittest
import xml.etree.ElementTree as ET

from helpers import PageTest

NS = '{http://www.w3.org/2000/svg}'
GROUP_DEPTH_MAX = 8       # GROUP_DEPTH_MAX of the page
ITEMS_MAX = 5000          # ITEMS_MAX of the page


def rect(i, x, y, w=100, h=100, **kw):
    d = {'id': i, 'type': 'rect', 'x': x, 'y': y, 'w': w, 'h': h, 'fill': '#4f8cf7', 'stroke': 'none', 'sw': 0, 'opacity': 1}
    d.update(kw)
    return d


# a, b at the top level; group g (c, line l, text t) in front; e in front of all.
ITEMS = [
    rect('a', 20, 20),
    rect('b', 150, 20),
    {'id': 'g', 'type': 'group', 'name': 'G', 'items': [
        rect('c', 20, 180, 100, 50),
        {'id': 'l', 'type': 'line', 'x1': 150, 'y1': 180, 'x2': 250, 'y2': 280, 'fill': 'none', 'stroke': '#000000', 'sw': 4, 'opacity': 1},
        {'id': 't', 'type': 'text', 'x': 280, 'y': 220, 'text': 'Hi', 'size': 24, 'font': 'sans', 'weight': 'normal', 'anchor': 'start',
         'fill': '#000000', 'stroke': 'none', 'sw': 0, 'opacity': 1},
    ]},
    rect('e', 380, 20),
]
DRAWING = {'unit': 'px', 'ratio': 'free', 'w': 500, 'h': 350, 'bg': '#ffffff', 'items': ITEMS, 'rev': 1, 'by': 'claude',
           'view': {'grid': False, 'guides': True, 'grid_px': 10, 'snap': {'page': False, 'objects': False, 'grid': False, 'guides': False}}}


class GroupBase(PageTest):
    def start(self, items=None):
        d = dict(DRAWING)
        if items is not None:
            d['items'] = items
        self.open({'gfx/drawing': d, 'meta/schema': {'version': 2}})
        self.page.wait_for_function('cmLoaded')
        self.js('setZoom(1)')   # 1 screen px = 1 px: pointer positions are whole numbers

    def tree(self, items=None):
        """The structure of the items: ids, a group as [id, [...]]."""
        items = self.js('D.items') if items is None else items
        return [[it['id'], self.tree(it['items'])] if it['type'] == 'group' else it['id'] for it in items]

    def item(self, i):
        return self.js("byId(%s)" % json.dumps(i))

    def box(self, i):
        return self.js("worldBox(byId(%s))" % json.dumps(i))

    def leaf_boxes(self):
        return self.js("(() => { const o = {}; walkItems(it => { if (it.type !== 'group') { const b = worldBox(it); o[it.id] = [b.x, b.y, b.w, b.h].map(v => +v.toFixed(6)); } }); return o; })()")

    def clean(self, items):
        return self.js("(() => { const r = cleanDrawing({ w: 500, h: 350, items: %s }); return { items: r.drawing.items, problems: r.problems }; })()" % json.dumps(items))

    def dbl_at(self, x, y):
        sx, sy = self.screen(x, y)
        self.page.mouse.dblclick(sx, sy)

    def handle(self, sel):
        b = self.page.locator(sel).bounding_box()
        return b['x'] + b['width'] / 2, b['y'] + b['height'] / 2


class Validation(GroupBase):
    def setUp(self):
        self.start()

    def test_nested_groups_are_valid(self):
        inner = {'id': 'in', 'type': 'group', 'items': [rect('x', 0, 0)]}
        r = self.clean([{'id': 'out', 'type': 'group', 'name': 'Out', 'hidden': False, 'locked': True, 'items': [inner, rect('y', 5, 5)]}])
        self.assertEqual(r['problems'], [])
        out = r['items'][0]
        self.assertEqual(out, {'id': 'out', 'type': 'group', 'name': 'Out', 'locked': True, 'items': out['items']})   # false flags are left out
        self.assertEqual(self.tree(r['items']), [['out', [['in', ['x']], 'y']]])

    def test_ids_are_unique_in_the_whole_tree(self):
        r = self.clean([rect('a', 0, 0), {'id': 'g', 'type': 'group', 'items': [rect('a', 1, 1), rect('b', 2, 2)]}, {'id': 'g', 'type': 'group', 'items': [rect('z', 0, 0)]}])
        self.assertEqual(self.tree(r['items']), ['a', ['g', ['b']]])
        self.assertEqual(sum('two times' in p for p in r['problems']), 2)
        self.assertTrue(any(p.startswith('Item 2.1') for p in r['problems']), r['problems'])   # the place in the tree

    def test_depth_limit(self):
        it = rect('leaf', 0, 0)
        for n in range(GROUP_DEPTH_MAX + 2, 0, -1):   # 10 levels of groups
            it = {'id': 'g%d' % n, 'type': 'group', 'items': [it]}
        r = self.clean([it])
        depth, node = 0, r['items'][0]
        while node['type'] == 'group':
            depth += 1
            [node] = node['items']
        self.assertEqual(depth, GROUP_DEPTH_MAX)
        self.assertEqual(node['id'], 'leaf')   # the items of the groups that go stay
        self.assertEqual(sum('levels of groups' in p for p in r['problems']), 1)   # one problem for the group and the groups in it

    def test_bad_groups(self):
        r = self.clean([{'id': 'g1', 'type': 'group', 'fill': '#000000', 'rot': 10, 'opacity': 2, 'items': [rect('a', 0, 0)]},
                        {'id': 'g2', 'type': 'group', 'items': 'no'}, {'id': 'g3', 'type': 'group', 'items': []},
                        {'id': 'g4', 'type': 'group', 'items': [{'id': 'bad'}]}])
        self.assertEqual(self.tree(r['items']), [['g1', ['a']]])
        self.assertNotIn('opacity', r['items'][0])   # a group has no opacity
        ps = ' | '.join(r['problems'])
        for word in ['unknown field "fill"', 'unknown field "rot"', 'unknown field "opacity"', 'items must be a list', 'has no items', 'unknown type']:
            self.assertIn(word, ps)

    def test_items_max_counts_all_items_of_the_tree(self):
        r = self.js("(() => { const kids = []; for (let i = 0; i < %d; i++) kids.push({ id: 'k' + i, type: 'rect', x: 0, y: 0, w: 1, h: 1 });"
                    " const c = cleanDrawing({ items: [{ id: 'g', type: 'group', items: kids }, { id: 'z', type: 'rect', x: 0, y: 0, w: 1, h: 1 }] });"
                    " return [c.drawing.items.length, c.drawing.items[0].items.length, c.problems.filter(p => p.includes('more than')).length]; })()" % ITEMS_MAX)
        self.assertEqual(r, [1, ITEMS_MAX - 1, 1])   # the group counts too; z is the item 5002

    def test_loaded_drawing_has_no_problems(self):
        self.assertEqual(self.js('problems'), [])
        self.assertEqual(self.tree(), ['a', 'b', ['g', ['c', 'l', 't']], 'e'])


class GroupUngroup(GroupBase):
    def setUp(self):
        self.start()

    def plain_export(self):
        """The export without the g elements of groups: the look of the items."""
        return re.sub(r'<g id="[^"]*">|</g>|\s+', '', self.js('exportSvg(D)'))

    def test_ctrl_g_groups_with_the_mouse_selection_and_keeps_the_look(self):
        boxes, look = self.leaf_boxes(), self.plain_export()
        n0 = self.js('undoStack.length')
        self.click_at(70, 70)
        self.page.keyboard.down('Shift'); self.click_at(200, 70); self.page.keyboard.up('Shift')
        self.assertEqual(sorted(self.js('sel')), ['a', 'b'])
        self.page.keyboard.press('Control+g')
        gid = self.js('sel[0]')
        self.assertEqual(self.tree(), [[gid, ['a', 'b']], ['g', ['c', 'l', 't']], 'e'])   # at the place of the frontmost item, b
        self.assertEqual(self.item(gid)['type'], 'group')
        self.assertEqual(self.js('undoStack.length'), n0 + 1)
        self.assertEqual(self.leaf_boxes(), boxes)
        self.assertEqual(self.plain_export(), look)
        self.page.keyboard.press('Control+z')
        self.assertEqual(self.tree(), ['a', 'b', ['g', ['c', 'l', 't']], 'e'])

    def test_group_goes_to_the_stack_place_of_the_frontmost_item(self):
        self.js("sel = ['a', 'e']; render()")
        self.page.keyboard.press('Control+g')
        gid = self.js('sel[0]')
        self.assertEqual(self.tree(), ['b', ['g', ['c', 'l', 't']], [gid, ['a', 'e']]])

    def test_items_of_two_levels_group_at_the_frontmost_item(self):
        self.page.click('[data-tab=layers]')
        self.page.click('#pane-layers .layer[data-id="c"] .row-btn')
        self.page.click('#pane-layers .layer[data-id="a"] .row-btn', modifiers=['Shift'])
        self.assertEqual(sorted(self.js('sel')), ['a', 'c'])
        self.page.keyboard.press('Control+g')
        gid = self.js('sel[0]')
        self.assertEqual(self.tree(), ['b', ['g', [[gid, ['a', 'c']], 'l', 't']], 'e'])   # c is in front of a: into the group g
        self.assertEqual(self.js('entered'), 'g')

    def test_ungroup_keeps_the_look_and_the_flags_of_the_items(self):
        self.js("change(() => { byId('l').locked = true; }); sel = ['g']; render()")
        boxes, look = self.leaf_boxes(), self.js('exportSvg(D)')
        n0 = self.js('undoStack.length')
        self.page.keyboard.press('Control+Shift+g')
        self.assertEqual(self.tree(), ['a', 'b', 'c', 'l', 't', 'e'])
        self.assertEqual(sorted(self.js('sel')), ['c', 'l', 't'])
        self.assertTrue(self.item('l')['locked'])
        self.assertEqual(self.leaf_boxes(), boxes)
        self.assertEqual(re.sub(r'<g id="g">|</g>|\s+', '', look), re.sub(r'\s+', '', self.js('exportSvg(D)')))
        self.assertEqual(self.js('undoStack.length'), n0 + 1)
        self.page.keyboard.press('Control+z')
        self.assertEqual(self.tree()[2], ['g', ['c', 'l', 't']])

    def test_ungroup_of_a_hidden_group_hides_the_items(self):
        self.js("change(() => { byId('g').hidden = true; }); sel = ['g']; render()")
        self.page.keyboard.press('Control+Shift+g')
        self.assertTrue(all(self.item(i).get('hidden') for i in 'clt'))

    def test_locked_group_does_not_change(self):
        self.js("change(() => { byId('g').locked = true; }); sel = ['g']; render()")
        before = self.js('JSON.stringify(D)')
        self.page.keyboard.press('Control+Shift+g')
        self.assertIn('locked group does not change', self.page.inner_text('#toast'))
        self.assertNotIn('null', self.page.inner_text('#toast'))   # a toast without an action has no "null" text
        self.js("sel = ['c', 'l']; render()")   # items in the locked group (from Layers)
        self.page.keyboard.press('Control+g')
        self.assertIn('is in a locked group', self.page.inner_text('#toast'))   # the lock rule (lockWhy)
        self.assertEqual(self.js('JSON.stringify(D)'), before)
        self.js("sel = ['g']; render()")
        self.assertEqual(self.page.get_attribute('#pane-inspect [data-act=enter]', 'title'), 'The group is locked: unlock it in Layers first.')
        self.js('art.focus()')
        self.page.keyboard.press('Enter')
        self.assertIsNone(self.js('entered'))
        self.assertIn('locked', self.page.inner_text('#toast'))

    def test_new_group_has_a_name_and_focus_stays_on_the_button(self):
        self.js("sel = ['a', 'b']; render()")
        self.page.click('#pane-inspect [data-act=group]')
        g = self.item(self.js('sel[0]'))
        self.assertEqual(g['name'], 'Group ' + g['id'][len('group'):])
        self.assertEqual(self.js("document.activeElement.dataset.act"), 'group')
        self.assertIn(g['name'] + ' · ', self.js("[...gOver.querySelectorAll('text')].map(t => t.textContent).join('|')"))   # the size label shows the name
        self.page.click('#pane-inspect [data-act=enter]')
        self.assertEqual(self.js('entered'), g['id'])
        self.assertEqual(self.js("document.activeElement.id"), 'art')   # the button is gone: the canvas has the focus

    def test_buttons_in_inspect(self):
        self.js("sel = ['a', 'b']; render()")
        self.page.click('#pane-inspect [data-act=group]')
        gid = self.js('sel[0]')
        self.assertEqual(self.tree()[0], [gid, ['a', 'b']])
        self.assertIn('group', self.page.inner_text('#pane-inspect'))
        self.assertFalse(self.page.is_disabled('#pane-inspect [data-act=group]'))
        self.page.click('#pane-inspect [data-act=ungroup]')
        self.assertEqual(self.tree()[:2], ['a', 'b'])
        self.js("sel = ['a']; render()")
        self.assertTrue(self.page.is_disabled('#pane-inspect [data-act=ungroup]'))
        self.assertEqual(self.page.get_attribute('#pane-inspect [data-act=ungroup]', 'title'), 'Select a group.')

    def test_depth_limit_stops_group(self):
        it = rect('deep', 0, 0)
        for n in range(GROUP_DEPTH_MAX, 0, -1):
            it = {'id': 'd%d' % n, 'type': 'group', 'items': [it]}
        self.js("change(() => { D.items.push(%s); }); sel = ['d1']; render()" % json.dumps(it))
        before = self.js('JSON.stringify(D)')
        self.page.keyboard.press('Control+g')
        self.assertEqual(self.js('JSON.stringify(D)'), before)
        self.assertIn('levels of groups', self.page.inner_text('#toast'))


class SelectEnter(GroupBase):
    def setUp(self):
        self.start()

    def test_click_selects_the_group_double_click_goes_in_esc_goes_out(self):
        self.click_at(70, 205)   # on c
        self.assertEqual(self.js('sel'), ['g'])
        self.assertIn('group', self.page.inner_text('#pane-inspect .hint'))
        self.assertEqual(self.page.locator('#art .entered-frame').count(), 0)
        self.dbl_at(70, 205)
        self.assertEqual((self.js('entered'), self.js('sel')), ('g', ['c']))
        self.assertEqual(self.page.locator('#art .entered-frame').count(), 1)   # the level shows
        self.click_at(200, 230)   # on the line: an item of the group
        self.assertEqual(self.js('sel'), ['l'])
        self.page.keyboard.press('Escape')
        self.assertEqual((self.js('entered'), self.js('sel')), (None, ['g']))
        self.page.keyboard.press('Escape')
        self.assertEqual(self.js('sel'), [])

    def test_nested_levels(self):
        self.js("sel = ['c', 'l']; render(); groupSel()")   # c and l in a group in g
        inner = self.js('sel[0]')
        self.js("entered = null; sel = []; render()")
        self.click_at(70, 205)
        self.assertEqual(self.js('sel'), ['g'])
        self.dbl_at(70, 205)
        self.assertEqual((self.js('entered'), self.js('sel')), ('g', [inner]))
        self.dbl_at(70, 205)
        self.assertEqual((self.js('entered'), self.js('sel')), (inner, ['c']))
        self.page.keyboard.press('Escape')
        self.assertEqual((self.js('entered'), self.js('sel')), ('g', [inner]))

    def test_click_outside_the_entered_group_goes_up(self):
        self.dbl_at(70, 205)
        self.assertEqual(self.js('entered'), 'g')
        self.click_at(70, 70)   # a
        self.assertEqual((self.js('entered'), self.js('sel')), (None, ['a']))

    def test_text_double_click_edits_in_an_entered_group(self):
        self.dbl_at(290, 212)   # on the text: into the group, the text selected
        self.assertEqual((self.js('entered'), self.js('sel')), ('g', ['t']))
        self.assertTrue(self.page.locator('#dlg').is_hidden())
        self.dbl_at(290, 212)
        self.assertTrue(self.page.locator('#dlg').is_visible())
        self.page.fill('#dlg textarea', 'Hello')
        self.page.click('#dlg-btns .primary')
        self.assertEqual(self.item('t')['text'], 'Hello')

    def test_enter_key_and_marquee_and_select_all_use_the_level(self):
        self.js("sel = ['g']; render(); art.focus()")
        self.page.keyboard.press('Enter')
        self.assertEqual((self.js('entered'), self.js('sel')), ('g', ['t']))   # the frontmost item of the group
        self.page.keyboard.press('Control+a')
        self.assertEqual(sorted(self.js('sel')), ['c', 'l', 't'])
        self.page.keyboard.press('Escape')
        self.page.keyboard.press('Escape')
        self.drag((5, 150), (495, 340))   # a frame over the group at the top level
        self.assertEqual(self.js('sel'), ['g'])

    def test_draw_in_an_entered_group(self):
        self.dbl_at(70, 205)
        self.page.keyboard.press('r')
        self.drag((30, 290), (60, 320))
        new = self.js('sel[0]')
        self.assertEqual(self.tree()[2], ['g', ['c', 'l', 't', new]])

    def test_layers_click_goes_to_the_level(self):
        self.page.click('[data-tab=layers]')
        self.page.click('#pane-layers .layer[data-id="l"] .row-btn')
        self.assertEqual((self.js('entered'), self.js('sel')), ('g', ['l']))
        self.page.click('#pane-layers .layer[data-id="a"] .row-btn')
        self.assertEqual((self.js('entered'), self.js('sel')), (None, ['a']))


class Transform(GroupBase):
    def setUp(self):
        self.start()

    def test_drag_moves_the_group_as_one_step(self):
        n0 = self.js('undoStack.length')
        self.drag((70, 205), (100, 225))
        self.assertEqual(self.js('sel'), ['g'])
        c, l, t = self.item('c'), self.item('l'), self.item('t')
        self.assertEqual((c['x'], c['y']), (50, 200))
        self.assertEqual((l['x1'], l['y1'], l['x2'], l['y2']), (180, 200, 280, 300))
        self.assertEqual((t['x'], t['y']), (310, 240))
        self.assertEqual(self.js('undoStack.length'), n0 + 1)
        self.page.keyboard.press('Control+z')
        self.assertEqual(self.item('c')['x'], 20)

    def test_resize_handle_scales_the_items_text_moves_only(self):
        self.click_at(70, 205)
        b0 = self.box('g')
        x0, y0 = self.handle('#art .hnd[data-h=e]')
        dx = b0['w']   # double width, from the left edge
        m = self.page.mouse
        m.move(x0, y0); m.down(); m.move(x0 + dx, y0, steps=5); m.up()
        self.assertAlmostEqual(self.box('g')['x'], b0['x'], delta=0.01)   # the left edge stays
        c, l, t = self.item('c'), self.item('l'), self.item('t')
        k = c['w'] / 100   # the scale of the drag (about 2: the pointer position is rounded)
        self.assertAlmostEqual(k, 2, delta=0.01)
        self.assertEqual((c['x'], c['h']), (20, 50))
        self.assertAlmostEqual(l['x1'], 20 + k * 130, places=6)
        self.assertAlmostEqual(l['x2'], 20 + k * 230, places=6)
        self.assertEqual((l['y1'], l['y2']), (180, 280))
        self.assertAlmostEqual(t['x'], 20 + k * 260, places=6)   # the anchor follows the box
        self.assertEqual(t['size'], 24)   # the size stays
        self.assertEqual(self.js('undoStack.length'), 1)

    def test_rotate_by_turns_the_items_around_the_group_center(self):
        self.js("sel = ['g']; render()")
        b0 = self.box('g')
        cx, cy = b0['x'] + b0['w'] / 2, b0['y'] + b0['h'] / 2
        self.assertEqual(self.page.locator('#pane-inspect input[aria-label="Rotate by (°)"]').count(), 1)
        self.page.fill('#pane-inspect input[aria-label="Rotate by (°)"]', '90')
        self.page.keyboard.press('Enter')
        c = self.item('c')
        self.assertEqual(c['rot'], -90)   # counter-clockwise in the UI
        ccx, ccy = c['x'] + c['w'] / 2, c['y'] + c['h'] / 2
        # (70, 205) turned by -90° around the center: (cx + (205 - cy), cy - (70 - cx))
        self.assertAlmostEqual(ccx, cx + (205 - cy), places=6)
        self.assertAlmostEqual(ccy, cy - (70 - cx), places=6)
        l = self.item('l')
        self.assertNotIn('rot', l)   # the line keeps the turn in its points
        self.assertAlmostEqual(l['x1'], cx + (180 - cy), places=6)
        self.assertEqual(self.item('t')['rot'], -90)
        self.assertNotIn('rot', self.item('g'))
        self.assertEqual(self.js('undoStack.length'), 1)

    def test_rotate_handle_drag(self):
        self.click_at(70, 205)
        self.page.wait_for_timeout(500)   # longer than a double-click (that goes into the group)
        self.click_at(70, 205)   # again: rotate mode
        self.assertTrue(self.js('rotMode'))
        b0 = self.box('g')
        cx, cy = self.screen(b0['x'] + b0['w'] / 2, b0['y'] + b0['h'] / 2)
        x0, y0 = self.handle('#art .rhnd[data-r=se]')
        m = self.page.mouse
        m.move(x0, y0); m.down()
        self.page.keyboard.down('Shift')
        # The se handle to the place of the sw handle mirrored: about 90° clockwise on the screen.
        m.move(cx - (y0 - cy), cy + (x0 - cx), steps=8)
        m.up(); self.page.keyboard.up('Shift')
        self.assertEqual(self.item('c')['rot'], 90)
        self.assertEqual(self.item('t')['rot'], 90)
        self.assertEqual(self.js('undoStack.length'), 1)

    def test_geometry_fields_of_a_group(self):
        self.js("sel = ['g']; render()")
        self.page.fill('#pane-inspect input[aria-label=X]', '40')
        self.page.keyboard.press('Enter')
        self.assertEqual(self.item('c')['x'], 40)
        self.assertAlmostEqual(self.box('g')['x'], 40, places=6)
        self.assertEqual(self.page.locator('#pane-inspect input[aria-label^=Opacity]').count(), 0)   # a group has no opacity

    def test_size_label_and_handles(self):
        self.click_at(70, 205)
        self.assertEqual(self.page.locator('#art .hnd').count(), 8)
        b = self.box('g')
        self.assertIn('G · %.4g × %.4g px' % (b['w'], b['h']), self.js("[...gOver.querySelectorAll('text')].map(t => t.textContent).join('|')"))


class HideLock(GroupBase):
    def setUp(self):
        self.start()
        self.page.click('[data-tab=layers]')

    def test_hide_hides_all_items_and_keeps_their_flags(self):
        self.page.hover('#pane-layers .layer[data-id="g"]')
        self.page.click('#pane-layers .layer[data-id="g"] .lyr[aria-label="Hide G"]')
        self.assertTrue(self.item('g')['hidden'])
        self.assertEqual(self.js("['c', 'l', 't'].filter(i => document.querySelector('#art [data-id=' + i + ']')).length"), 0)
        self.assertTrue(all('hidden' not in self.item(i) for i in 'clt'))
        self.assertNotIn('id="c"', self.js('exportSvg(D)'))
        self.assertIn('is-hidden', self.page.get_attribute('#pane-layers .layer[data-id="c"]', 'class'))   # the rows of the items are dim

    def test_lock_stops_clicks_and_edits(self):
        self.js("change(() => { byId('g').locked = true; })")
        self.click_at(70, 205)
        self.assertEqual(self.js('sel'), [])   # the click goes through, as on a locked item
        self.page.click('#pane-layers .layer[data-id="c"] .row-btn')
        self.assertEqual(self.js('sel'), ['c'])
        self.js('art.focus()')
        self.page.keyboard.press('ArrowRight')
        self.assertEqual(self.item('c')['x'], 20)   # locked by the group
        self.assertEqual(self.page.locator('#art .hnd').count(), 0)
        self.assertNotIn('locked', self.item('c'))


class LayersTree(GroupBase):
    def setUp(self):
        self.start()
        self.page.click('[data-tab=layers]')

    def rows(self):
        return self.page.eval_on_selector_all('#pane-layers .layer', 'rs => rs.map(r => r.dataset.id)')

    def point(self, i, part):
        b = self.page.locator('#pane-layers .layer[data-id="%s"] .row-btn' % i).bounding_box()
        return b['x'] + b['width'] / 2, b['y'] + b['height'] * part

    def drag_row(self, src, dst, part):
        m = self.page.mouse
        m.move(*self.point(src, 0.5)); m.down(); m.move(*self.point(dst, part), steps=6)
        line = self.js("getComputedStyle(document.querySelector('#drop-line')).outlineStyle")
        m.up()
        return line

    def test_tree_rows_indent_and_close(self):
        self.assertEqual(self.rows(), ['e', 'g', 't', 'l', 'c', 'b', 'a'])
        ind = self.js("[...document.querySelectorAll('#pane-layers .layer')].map(r => r.querySelector('.indent').getBoundingClientRect().width)")
        self.assertEqual(ind, [0, 0, 14, 14, 14, 0, 0])
        n0 = self.js('undoStack.length')
        self.page.click('#pane-layers .layer[data-id="g"] .twisty')
        self.assertEqual(self.rows(), ['e', 'g', 'b', 'a'])
        self.assertEqual(self.page.get_attribute('#pane-layers .layer[data-id="g"]', 'aria-expanded'), 'false')
        self.assertEqual(self.js('undoStack.length'), n0)   # a view state: not in undo
        self.page.click('#pane-layers .layer[data-id="a"] .row-btn')   # a selection: the arrows would move it on the canvas
        focused = "document.activeElement.closest('.layer').dataset.id"
        self.page.keyboard.press('ArrowUp')
        self.assertEqual(self.js(focused), 'b')
        self.page.keyboard.press('ArrowUp')
        self.assertEqual(self.js(focused), 'g')
        self.page.keyboard.press('ArrowRight')   # open
        self.assertEqual(self.rows(), ['e', 'g', 't', 'l', 'c', 'b', 'a'])
        self.page.keyboard.press('ArrowRight')   # to the first item
        self.assertEqual(self.js(focused), 't')
        self.page.keyboard.press('ArrowDown')
        self.page.keyboard.press('ArrowLeft')   # an item in a group: to the group row
        self.assertEqual(self.js(focused), 'g')
        self.page.keyboard.press('ArrowLeft')
        self.assertEqual(self.rows(), ['e', 'g', 'b', 'a'])
        self.page.keyboard.press('End')
        self.assertEqual(self.js(focused), 'a')
        self.page.keyboard.press('Home')
        self.assertEqual(self.js(focused), 'e')
        self.assertEqual((self.item('a')['x'], self.item('a')['y']), (20, 20))   # the arrows did not move the selection
        self.assertEqual(self.js('sel'), ['a'])   # and did not change it

    def test_drag_into_and_out_of_a_group(self):
        n0 = self.js('undoStack.length')
        style = self.drag_row('a', 'g', 0.5)   # the middle of the group row: into the group
        self.assertEqual(style, 'solid')   # a frame around the row, not a line
        self.assertEqual(self.tree(), ['b', ['g', ['c', 'l', 't', 'a']], 'e'])   # in front of the items of the group
        self.assertEqual(self.js('undoStack.length'), n0 + 1)
        self.drag_row('c', 'e', 0.2)   # the upper half of row e: out of the group, in front of e
        self.assertEqual(self.tree(), ['b', ['g', ['l', 't', 'a']], 'e', 'c'])
        self.drag_row('a', 'l', 0.8)   # in the group: behind l
        self.assertEqual(self.tree(), ['b', ['g', ['a', 'l', 't']], 'e', 'c'])
        self.page.keyboard.press('Control+z')
        self.assertEqual(self.tree(), ['b', ['g', ['l', 't', 'a']], 'e', 'c'])

    def test_last_item_out_removes_the_group(self):
        self.js("change(() => { byId('g').items = [byId('c')]; })")
        self.drag_row('c', 'b', 0.8)
        self.assertEqual(self.tree(), ['a', 'c', 'b', 'e'])

    def test_no_drop_into_a_locked_group_or_into_itself(self):
        self.js("change(() => { byId('g').locked = true; })")
        self.drag_row('a', 'g', 0.5)
        self.drag_row('b', 'c', 0.2)
        self.assertEqual(self.tree(), ['a', 'b', ['g', ['c', 'l', 't']], 'e'])
        self.js("change(() => { delete byId('g').locked; })")
        self.drag_row('g', 'c', 0.2)   # a group into itself
        self.assertEqual(self.tree(), ['a', 'b', ['g', ['c', 'l', 't']], 'e'])

    def test_alt_arrows_stay_in_the_group(self):
        self.page.click('#pane-layers .layer[data-id="c"] .row-btn')
        self.page.keyboard.press('Alt+ArrowUp')
        self.assertEqual(self.tree()[2], ['g', ['l', 'c', 't']])
        self.page.keyboard.press('Control+Shift+BracketRight')
        self.assertEqual(self.tree()[2], ['g', ['l', 't', 'c']])
        self.page.keyboard.press('Alt+ArrowUp')   # already in front in its group
        self.assertEqual(self.tree(), ['a', 'b', ['g', ['l', 't', 'c']], 'e'])


class Operations(GroupBase):
    def setUp(self):
        self.start()

    def test_duplicate_deep_copy_with_new_ids(self):
        self.click_at(70, 205)
        self.page.keyboard.press('Control+d')
        copy = self.js('sel[0]')
        tree = self.tree()
        self.assertEqual(tree[:4], ['a', 'b', ['g', ['c', 'l', 't']], 'e'])
        self.assertEqual(tree[4][0], copy)
        ids = [copy] + tree[4][1]
        self.assertEqual(len(set(ids) | {'a', 'b', 'g', 'c', 'l', 't', 'e'}), 7 + 4)   # all new
        self.assertEqual(self.js("byId(%s).items[0].x" % json.dumps(copy)), 30)   # moved by the duplicate offset
        self.assertEqual(self.js('cleanDrawing(D).problems'), [])

    def test_delete_and_undo(self):
        self.click_at(70, 205)
        self.page.keyboard.press('Delete')
        self.assertEqual(self.tree(), ['a', 'b', 'e'])
        self.page.keyboard.press('Control+z')
        self.assertEqual(self.tree(), ['a', 'b', ['g', ['c', 'l', 't']], 'e'])

    def test_delete_all_items_of_a_group_removes_it(self):
        self.js("entered = 'g'; sel = ['c', 'l', 't']; render()")
        self.page.keyboard.press('Delete')
        self.assertEqual(self.tree(), ['a', 'b', 'e'])
        self.assertIsNone(self.js('entered'))

    def test_swatch_paints_all_items(self):
        self.click_at(70, 205)
        self.page.click('#swatches [aria-label="Color #c62828"]')
        self.assertEqual([self.item(i)['fill'] for i in 'clt'], ['#c62828'] * 3)
        self.assertNotIn('fill', self.item('g'))

    def test_align_moves_the_group_as_one(self):
        self.js("sel = ['a', 'g']; render()")
        self.page.click('#pane-inspect button:has-text("Right")')
        bg, ba = self.box('g'), self.box('a')
        self.assertAlmostEqual(bg['x'] + bg['w'], ba['x'] + ba['w'], places=6)   # a goes to the right edge of the group box
        self.assertEqual((self.item('c')['x'], self.item('l')['x1']), (20, 150))   # the group is the rightmost: it stays

    def test_export_structure(self):
        self.js("change(() => { byId('t').hidden = true; })")
        root = ET.fromstring(self.js('exportSvg(D)'))
        kids = [k for k in root if k.get('id')]
        self.assertEqual([k.get('id') for k in kids], ['a', 'b', 'g', 'e'])
        g = kids[2]
        self.assertEqual((g.tag, g.get('opacity')), (NS + 'g', None))
        self.assertEqual([(k.tag, k.get('id')) for k in g], [(NS + 'rect', 'c'), (NS + 'line', 'l')])   # the hidden text is left out
        self.js("change(() => { byId('c').hidden = true; byId('l').hidden = true; })")   # no visible item: the group is left out
        self.assertEqual([k.get('id') for k in ET.fromstring(self.js('exportSvg(D)')) if k.get('id')], ['a', 'b', 'e'])

    def test_unit_change_converts_the_items_of_groups(self):
        self.js("change(() => setUnit('in'))")
        c = self.item('c')
        self.assertAlmostEqual(c['x'], 20 / 96, places=12)
        self.assertAlmostEqual(self.item('l')['sw'], 4 / 96, places=12)
        self.assertAlmostEqual(self.item('t')['size'], 24 / 96, places=12)

    def test_combine_with_a_group(self):
        items = [rect('a', 20, 20), {'id': 'g', 'type': 'group', 'items': [rect('c', 100, 20), rect('d', 180, 20, fill='#ff0000')]}]
        self.js("change(() => { D.items = %s; }); sel = ['a', 'g']; render()" % json.dumps(items))
        self.assertFalse(self.page.is_disabled('#pane-inspect [data-act=union]'))
        self.page.click('#pane-inspect [data-act=union]')
        [res] = self.js('D.items')
        self.assertEqual(res['type'], 'path')
        b = self.box(res['id'])
        self.assertEqual((b['x'], b['y'], b['w'], b['h']), (20, 20, 260, 100))
        self.assertNotIn('rings', res)   # a, c and d overlap: one part

    def test_combine_reason_for_a_group_with_a_line(self):
        self.js("sel = ['a', 'g']; render()")
        self.assertEqual(self.page.get_attribute('#pane-inspect [data-act=union]', 'title'), 'Text cannot take part (also in a group): only closed shapes can.')
        self.js("change(() => { byId('g').items = byId('g').items.filter(it => it.id !== 't'); })")
        self.assertEqual(self.page.get_attribute('#pane-inspect [data-act=union]', 'title'),
                         'Lines and open paths cannot take part (also in a group): only closed shapes can. Close an open path first (Close path).')

    def test_snap_to_an_item_in_a_group(self):
        self.js("setView(() => { V.snap.objects = true; })")
        self.drag((70, 70), (70, 202))   # the center of a to y 202: 3 px from the center of c (205), a target of an item in the group only
        self.assertEqual((self.item('a')['x'], self.item('a')['y']), (20, 155))


class Comments(GroupBase):
    def setUp(self):
        self.start()

    def test_comment_on_a_group_and_on_an_item_in_it(self):
        self.page.click('#comment-mode')
        self.click_at(70, 205)
        self.assertEqual(self.js('sel'), ['g'])
        self.assertIn('group "G"', self.page.inner_text('#pane-comments .new-cm'))
        self.page.fill('#new-cm', 'On the group')
        self.page.click('#pane-comments button:has-text("Add comment")')
        self.page.wait_for_function('[...cmWriters.values()].every(w => !w.busy) && comments.length === 1')
        self.assertEqual(self.js('comments[0].item'), 'g')
        self.page.wait_for_function("document.querySelectorAll('.cpin').length === 1")
        self.page.keyboard.press('Escape')
        self.dbl_at(70, 205)   # into the group
        self.page.click('#comment-mode')
        self.click_at(200, 230)   # the line
        self.assertEqual(self.js('sel'), ['l'])
        self.page.fill('#new-cm', 'On the line')
        self.page.click('#pane-comments button:has-text("Add comment")')
        self.page.wait_for_function('comments.length === 2')
        self.assertEqual(sorted(self.js('comments.map(c => c.item)')), ['g', 'l'])
        self.page.wait_for_function("document.querySelectorAll('.cpin').length === 2")
        # A click on the pin of the line goes into the group and selects the line.
        self.page.keyboard.press('Escape')
        self.js("entered = null; sel = []; render()")
        self.page.click('.cpin[data-comment="%s"] path' % self.js("comments.find(c => c.item === 'l').id"))
        self.assertEqual((self.js('entered'), self.js('sel')), ('g', ['l']))
        self.assertEqual(self.js('tab'), 'comments')
        # A hidden group hides the pins of its items.
        self.js("change(() => { byId('g').hidden = true; })")
        self.page.wait_for_function("document.querySelectorAll('.cpin').length === 0")


class Review(GroupBase):
    """The fixes after the reviews of M9."""

    def setUp(self):
        self.start()

    def test_click_on_empty_canvas_leaves_the_group_and_level_cue(self):
        self.page.click('[data-tab=layers]')
        self.dbl_at(70, 205)
        self.assertEqual(self.js('entered'), 'g')
        self.assertTrue(self.page.locator('#level-bar').is_visible())
        self.assertIn('In G', self.page.inner_text('#level-bar'))
        self.assertIn('is-entered', self.page.get_attribute('#pane-layers .layer[data-id="g"]', 'class'))
        self.click_at(450, 320)   # empty canvas
        self.assertEqual((self.js('entered'), self.js('sel')), (None, []))
        self.assertTrue(self.page.locator('#level-bar').is_hidden())
        self.dbl_at(70, 205)
        self.page.click('#level-bar button')   # Leave
        self.assertEqual((self.js('entered'), self.js('sel')), (None, ['g']))

    def test_status_line_after_enter(self):
        self.click_at(70, 205)
        self.page.wait_for_timeout(500)
        self.click_at(70, 205)   # rotate mode
        self.assertIn('Rotate', self.page.inner_text('#status'))
        self.page.keyboard.press('Enter')
        self.assertEqual(self.js('entered'), 'g')
        self.assertNotIn('Rotate', self.page.inner_text('#status'))

    def test_shift_click_on_another_level_tells_why(self):
        self.dbl_at(70, 205)
        self.page.keyboard.down('Shift'); self.click_at(70, 70); self.page.keyboard.up('Shift')
        self.assertEqual((self.js('entered'), self.js('sel')), (None, ['a']))
        self.assertIn('same level only', self.page.inner_text('#toast'))

    def test_undo_resets_a_level_that_is_gone(self):
        self.js("sel = ['a', 'b']; render(); art.focus()")
        self.page.keyboard.press('Control+g')
        self.page.keyboard.press('Enter')
        self.assertIsNotNone(self.js('entered'))
        self.page.keyboard.press('Control+z')
        self.assertIsNone(self.js('entered'))
        self.assertTrue(self.page.locator('#level-bar').is_hidden())

    def test_hidden_or_locked_entered_group_goes_up_and_new_items_stay_out(self):
        self.dbl_at(70, 205)
        self.js("change(() => { byId('g').locked = true; })")
        self.assertIsNone(self.js('entered'))
        self.page.keyboard.press('r')
        self.drag((400, 250), (450, 300))
        self.assertEqual(self.tree()[-1], self.js('sel[0]'))   # at the top level, not in the locked group

    def test_hover_outline_goes_after_a_change(self):
        self.page.mouse.move(*self.screen(70, 70))
        self.assertEqual(self.js('hoverId'), 'a')
        self.js("sel = ['a', 'b']; render(); art.focus()")
        self.page.keyboard.press('Control+g')
        self.assertIsNone(self.js('hoverId'))

    def test_drag_on_an_empty_part_of_a_selected_group_moves_it(self):
        self.js("change(() => { D.items.unshift(%s); })" % json.dumps(rect('z', 40, 240, 40, 30)))   # behind the group, in its box
        self.click_at(70, 205)
        self.assertEqual(self.js('sel'), ['g'])
        self.page.wait_for_timeout(500)   # not a double-click
        self.drag((60, 255), (80, 265))   # on z, behind the group
        self.assertEqual((self.item('c')['x'], self.item('c')['y']), (40, 190))
        self.assertEqual((self.item('z')['x'], self.item('z')['y']), (40, 240))
        self.assertEqual(self.js('sel'), ['g'])
        self.page.wait_for_timeout(500)
        self.drag((130, 290), (140, 290))   # an empty part of the box
        self.assertEqual(self.item('c')['x'], 50)

    def test_box_of_a_group_leaves_out_hidden_items(self):
        self.js("change(() => { byId('t').hidden = true; })")
        b = self.box('g')
        self.assertEqual((b['x'], b['y'], b['w'], b['h']), (20, 180, 230, 100))
        self.js("change(() => { for (const i of ['c', 'l']) byId(i).hidden = true; })")   # all hidden: the box of all items
        self.assertEqual(self.box('g')['x'], 20)

    def test_locked_item_moves_with_its_group_swatch_skips_it(self):
        self.js("change(() => { byId('c').locked = true; })")
        self.drag((200, 230), (210, 240))   # on the line: the group
        self.assertEqual((self.item('c')['x'], self.item('l')['x1']), (30, 160))
        self.page.click('#swatches [aria-label="Color #c62828"]')
        self.assertEqual((self.item('c')['fill'], self.item('l')['fill']), ('#4f8cf7', '#c62828'))

    def test_inherited_lock_shows_on_item_rows(self):
        self.js("change(() => { byId('g').locked = true; })")
        self.page.click('[data-tab=layers]')
        cls = self.page.get_attribute('#pane-layers .layer[data-id="c"] .lyr[aria-label="Lock c"]', 'class')
        self.assertIn('inherited', cls)
        self.assertNotIn('inherited', self.page.get_attribute('#pane-layers .layer[data-id="g"] .lyr[aria-label="Unlock G"]', 'class'))

    def test_text_only_group_has_no_resize(self):
        self.js("change(() => { D.items.push({ id: 'tg', type: 'group', items: [%s] }); }); sel = ['tg']; render()" % json.dumps(ITEMS[2]['items'][2] | {'id': 't2', 'y': 330}))
        self.assertEqual(self.page.locator('#art .hnd').count(), 0)
        self.assertTrue(self.page.is_disabled('#pane-inspect input[aria-label=W]'))
        self.assertTrue(self.page.is_disabled('#pane-inspect input[aria-label=H]'))

    def test_resize_with_turned_items(self):
        items = [{'id': 'g', 'type': 'group', 'items': [rect('q', 100, 100, 100, 50, rot=90), rect('r', 300, 100, 100, 50, rot=30), rect('s', 100, 200, 100, 50)]}]
        self.js("change(() => { D.items = %s; }); sel = ['g']; render()" % json.dumps(items))
        b0 = self.box('g')
        q0, r0 = self.box('q'), self.box('r')
        self.page.fill('#pane-inspect input[aria-label=W]', str(b0['w'] * 2))   # reference point top left: x stays
        self.page.keyboard.press('Enter')
        q, s2 = self.item('q'), self.item('s')
        # q turned by 90°: its own height lies along x, so its h doubles and its w stays; its world box is the scaled box.
        self.assertEqual((q['w'], q['rot']), (100, 90))
        self.assertAlmostEqual(q['h'], 100, places=9)
        qb = self.box('q')
        self.assertAlmostEqual(qb['x'], b0['x'] + (q0['x'] - b0['x']) * 2, places=6)
        self.assertAlmostEqual(qb['w'], q0['w'] * 2, places=6)
        self.assertAlmostEqual(qb['h'], q0['h'], places=6)
        self.assertAlmostEqual(s2['w'], 200, places=9)
        self.assertEqual(s2['h'], 50)
        r = self.item('r')
        import math
        self.assertAlmostEqual(r['w'], 100 * math.hypot(2 * math.cos(math.radians(30)), math.sin(math.radians(30))), places=6)
        self.assertAlmostEqual(r['h'], 50 * math.hypot(2 * math.sin(math.radians(30)), math.cos(math.radians(30))), places=6)
        self.assertEqual(r['rot'], 30)
        self.assertAlmostEqual(r['x'] + r['w'] / 2, b0['x'] + (r0['x'] + r0['w'] / 2 - b0['x']) * 2, places=6)   # the center follows

    def test_proportional_resize_keeps_turned_items_exact(self):
        items = [{'id': 'g', 'type': 'group', 'items': [rect('r', 300, 100, 100, 50, rot=30), rect('s', 100, 200, 100, 50)]}]
        self.js("change(() => { D.items = %s; }); sel = ['g']; render()" % json.dumps(items))
        b0, r0 = self.box('g'), self.box('r')
        self.js("change(() => { const g = byId('g'), o = JSON.parse(JSON.stringify(g)), b = bboxOf(g); scaleItem(g, o, b, { x: b.x, y: b.y, w: b.w * 2, h: b.h * 2 }); })")
        r1 = self.box('r')
        for k in 'xywh':
            want = (r0[k] - b0[k]) * 2 + b0[k] if k in 'xy' else r0[k] * 2
            self.assertAlmostEqual(r1[k], want, places=6)

    def test_one_axis_flip_mirrors_the_angle(self):
        items = [{'id': 'g', 'type': 'group', 'items': [rect('r', 300, 100, 100, 50, rot=30), rect('s', 100, 200, 100, 50)]}]
        self.js("change(() => { D.items = %s; }); sel = ['g']; render()" % json.dumps(items))
        self.js("change(() => { const g = byId('g'), o = JSON.parse(JSON.stringify(g)), b = bboxOf(g); scaleItem(g, o, b, { x: b.x + b.w, y: b.y, w: -b.w, h: b.h }); })")
        self.assertEqual(self.item('r')['rot'], -30)

    def test_rounded_geometry_fields(self):
        self.js("sel = ['g']; render()")
        self.page.fill('#pane-inspect input[aria-label="Rotate by (°)"]', '33')
        self.page.keyboard.press('Enter')
        for f in 'XYWH':
            v = self.page.input_value('#pane-inspect input[aria-label=%s]' % f)
            self.assertLessEqual(len(v.replace('-', '').replace('.', '').lstrip('0')), 8, v)

    def test_counts_all_items(self):
        self.assertIn('7 items', self.page.inner_text('#pane-inspect'))
        self.js("change(() => { byId('t').hidden = true; })")
        self.page.click('#export-open')
        self.assertIn('6 visible items', self.page.inner_text('#dlg'))

    def test_comment_mode_double_click_goes_into_the_group(self):
        self.page.click('#comment-mode')
        self.dbl_at(70, 205)
        self.assertEqual((self.js('entered'), self.js('sel')), ('g', ['c']))
        self.click_at(200, 230)
        self.assertEqual(self.js('sel'), ['l'])
        self.assertIn('line "l"', self.page.inner_text('#pane-comments .new-cm'))

    def test_remote_change_during_a_group_drag(self):
        x, y = self.screen(70, 205)
        m = self.page.mouse
        m.move(x, y); m.down(); m.move(x + 20, y + 20, steps=3)
        self.js("__db.remote('gfx/drawing', { w: 500, h: 350, items: [%s], rev: 50, by: 'claude' })" % json.dumps(rect('z', 10, 10)))
        self.assertEqual(self.tree(), ['a', 'b', ['g', ['c', 'l', 't']], 'e'])   # held during the drag
        m.move(x + 30, y + 30, steps=3); m.up()
        self.assertEqual(self.tree(), ['z'])   # the remote version wins; the group move is in Undo
        self.page.keyboard.press('Control+z')
        self.assertEqual(self.item('c')['x'], 50)
        self.assertEqual(self.js('problems'), [])


class ReviewLayers(LayersTree):
    def test_aria_tree_with_one_tab_stop(self):
        self.assertEqual(self.page.get_attribute('#pane-layers .tree', 'role'), 'tree')
        self.assertEqual(self.page.get_attribute('#pane-layers .tree', 'aria-multiselectable'), 'true')
        self.assertEqual(self.js("[...document.querySelectorAll('#pane-layers [tabindex=\"0\"]')].length"), 1)
        self.assertEqual(self.page.get_attribute('#pane-layers .layer[data-id="c"]', 'aria-level'), '2')
        self.assertEqual(self.page.get_attribute('#pane-layers .layer[data-id="c"]', 'role'), 'treeitem')
        self.assertEqual(self.js("[...document.querySelectorAll('#pane-layers .lyr, #pane-layers .row-btn')].every(b => b.tabIndex === -1)"), True)

    def test_enter_from_layers_selects_then_goes_in(self):
        self.page.focus('#pane-layers .layer[data-id="g"]')
        self.page.keyboard.press('Enter')
        self.assertEqual((self.js('sel'), self.js('entered')), (['g'], None))   # only selected: no double handling
        self.page.keyboard.press('Enter')
        self.assertEqual((self.js('entered'), self.js('sel')), ('g', ['t']))
        self.page.keyboard.press('Escape')   # the focus is in Layers; Esc goes up on the page
        self.assertEqual((self.js('entered'), self.js('sel')), (None, ['g']))

    def test_rename_with_double_click_and_f2(self):
        self.page.dblclick('#pane-layers .layer[data-id="c"] .row-btn')
        self.page.wait_for_selector('#pane-layers .layer-rename')
        self.page.fill('#pane-layers .layer-rename', 'Card')
        self.page.keyboard.press('Enter')
        self.assertEqual(self.item('c')['name'], 'Card')
        self.assertEqual(self.js("document.activeElement.closest('.layer').dataset.id"), 'c')
        self.page.keyboard.press('F2')
        self.page.fill('#pane-layers .layer-rename', 'Other')
        self.page.keyboard.press('Escape')
        self.assertEqual(self.item('c')['name'], 'Card')
        self.assertEqual(self.page.locator('#pane-layers .layer-rename').count(), 0)

    def test_drop_on_the_lower_part_of_an_open_group_row_goes_in_front(self):
        m = self.page.mouse
        m.move(*self.point('a', 0.5)); m.down(); m.move(*self.point('g', 0.9), steps=6)
        line = self.page.locator('#drop-line').bounding_box()
        row = self.page.locator('#pane-layers .layer[data-id="g"]').bounding_box()
        self.assertLess(abs(line['y'] + line['height'] / 2 - (row['y'] + row['height'])), 3)   # a line under the group row: above its first item
        m.up()
        self.assertEqual(self.tree(), ['b', ['g', ['c', 'l', 't', 'a']], 'e'])   # where the line showed
        self.assertEqual((self.js('sel'), self.js('entered')), (['a'], 'g'))   # the moved row is selected, at its level
        self.page.click('#pane-layers .layer[data-id="g"] .twisty')   # closed: the lower part is behind the group
        self.drag_row('e', 'g', 0.9)
        self.assertEqual(self.tree(), ['b', 'e', ['g', ['c', 'l', 't', 'a']]])   # e behind the group

    def test_drop_keeps_the_depth_limit(self):
        it = rect('deep', 0, 0)
        for n in range(GROUP_DEPTH_MAX, 0, -1):
            it = {'id': 'd%d' % n, 'type': 'group', 'items': [it]}
        self.js("change(() => { D.items.unshift(%s); }); closedGroups.add('d1'); render()" % json.dumps(it))
        before = self.js('JSON.stringify(D.items)')
        self.drag_row('d1', 'g', 0.5)   # 8 levels into g: 9 levels
        self.assertEqual(self.js('JSON.stringify(D.items)'), before)


class DeepData(PageTest):
    """Untrusted data with thousands of levels of groups: no stack overflow, the items stay."""
    LEVELS = 3000
    BUILD = ("(() => { let it = { id: 'leaf', type: 'rect', x: 1, y: 1, w: 5, h: 5 };"
             " for (let n = %d; n > 0; n--) it = { id: 'g' + n, type: 'group', items: [it] };"
             " return { unit: 'px', w: 400, h: 300, items: [it], rev: 9, by: 'claude' }; })()")

    def check(self):
        r = self.js("(() => { let d = 0, n = D.items[0]; while (n.type === 'group') { d++; n = n.items[0]; } return [d, n.id, problems.filter(p => p.includes('levels of groups')).length]; })()")
        self.assertEqual(r, [GROUP_DEPTH_MAX, 'leaf', 1])

    def test_load_and_remote_update(self):
        from helpers import MOCK_DB, URL
        self.page = self.browser.new_page()
        self.addCleanup(self.page.close)
        self.errors = []
        self.page.on('pageerror', lambda e: self.errors.append(str(e)))
        self.page.add_init_script(MOCK_DB + "__db.docs['meta/schema'] = { version: 3 }; __db.docs['gfx/drawing'] = " + self.BUILD % self.LEVELS + ';')
        self.page.goto(URL)
        self.page.wait_for_function("document.body.dataset.ready === '1'")
        self.check()
        self.js("change(() => { D.items = []; })")
        self.js("__db.remote('gfx/drawing', %s)" % (self.BUILD % self.LEVELS))
        self.page.wait_for_function("D.items.length === 1")
        self.check()


if __name__ == '__main__':
    unittest.main()
