"""Final review fixes: one number format, data safety, Inspector layout, the lock rule, field validation, read-only,
drag performance, save on hide, and the smaller code review items."""
import json
import math
import re
import unittest
import xml.etree.ElementTree as ET

from helpers import PageTest

RECT = "{id: '%s', type: 'rect', x: %s, y: %s, w: 50, h: 40, fill: '#336699', stroke: 'none', sw: 0, opacity: 1}"
LINE = "{id: 'l', type: 'line', x1: 10, y1: 20, x2: 110, y2: 60, fill: 'none', stroke: '#000000', sw: 2, opacity: 1}"


class FinalUi(PageTest):
    def setUp(self):
        self.open()

    def put(self, *items, sel=None):
        self.js("change(() => { D.items.push(%s); })" % ', '.join(items))
        if sel is not None:
            self.js("sel = %s; render()" % json.dumps(sel))

    def field(self, label):
        return self.page.locator('#pane-inspect input[aria-label="%s"]' % label)

    def headings(self):
        return [t.strip().upper() for t in self.page.locator('#pane-inspect .grp').all_inner_texts()]

    # ---------------------------------------------------------------- 1, 14: number format and field validation

    def test_fields_show_rounded_values_and_data_keeps_them(self):
        self.put("{id: 'a', type: 'rect', x: 10.123456789, y: 1234.56789, w: 0.0123456, h: 5, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}", sel=['a'])
        self.assertEqual(self.field('X').input_value(), '10.12')   # 4 significant digits
        self.assertEqual(self.field('Y').input_value(), '1235')    # the integer digits stay
        self.assertEqual(self.field('W').input_value(), '0.01')    # px: at most 2 decimals
        self.assertEqual(self.js("byId('a').x"), 10.123456789)     # the data keeps its value
        self.js("change(() => setUnit('in'))")
        self.js("sel = ['a']; render()")
        self.assertEqual(self.field('X').input_value(), '0.105')   # in: at most 3 decimals
        self.field('Y').fill('20'); self.field('Y').press('Enter')
        self.assertEqual(self.js("byId('a').y"), 20)
        self.assertEqual(self.js("byId('a').x"), self.js("+(10.123456789 / 96).toPrecision(14)"), 'X keeps its full value')

    def test_hints_and_size_label_use_the_format(self):
        self.page.click('text=Load sample drawing')
        self.js("selectItem('sun'); render()")
        text = self.page.inner_text('#pane-inspect')
        self.assertNotRegex(text, r'\d\.\d{4,}', 'no long numbers in the Inspector')
        self.assertIn('at most 52.91 mm', text)   # rounded down: the shown limit is in the range
        self.assertEqual(self.js("gOver.querySelector('text').textContent"), 'ellipse · 56 × 56 mm')

    def test_bad_value_shows_range_reverts_on_blur_and_esc(self):
        self.put(RECT % ('a', 10, 10), sel=['a'])
        sw = self.field('Stroke width (px)')
        sw.fill('99999'); sw.press('Enter')
        self.assertEqual(sw.get_attribute('aria-invalid'), 'true')
        self.assertEqual(self.page.locator('#pane-inspect .fld-err:visible').inner_text(), 'Use a number from 0 to 5000 px.')
        self.assertEqual(self.js("byId('a').sw"), 0)
        sw.press('Tab')   # blur: the old value comes back, a toast shows the range
        self.assertEqual(sw.input_value(), '0')
        self.assertIsNone(sw.get_attribute('aria-invalid'))
        self.assertIn('from 0 to 5000 px', self.page.inner_text('#toast'))
        x = self.field('X')
        x.fill('77'); x.press('Escape')   # Esc: the old value, and the focus leaves the field
        self.assertEqual(x.input_value(), '10')
        self.assertEqual(self.js("byId('a').x"), 10)
        self.assertEqual(self.js("document.activeElement.className"), 'panel-body')

    def test_range_of_a_mm_field_is_rounded_inward(self):
        self.js("change(() => setUnit('mm'))")
        w = self.page.locator('#pane-inspect input[aria-label="Width (mm)"]')
        w.fill('0'); w.press('Enter')
        self.assertEqual(self.page.locator('#pane-inspect .fld-err:visible').inner_text(), 'Use a number from 0.03 to 105833 mm.')

    def test_grid_step_field_has_unit_and_round_value(self):
        self.page.click('text=Load sample drawing')
        self.assertEqual(self.page.input_value('#grid-size'), '2')   # the sample is in mm: a round 2 mm step
        self.assertEqual(self.page.inner_text('#grid-unit'), 'mm')
        self.js("change(() => setUnit('in'))")
        self.assertEqual(self.page.input_value('#grid-size'), '0.1')
        gs = self.page.locator('#grid-size')
        box = gs.bounding_box()
        self.assertLessEqual(self.js("$('#grid-size').scrollWidth"), self.js("$('#grid-size').clientWidth") + 1, 'the number is not cut')
        self.assertGreater(box['width'], 0)

    def test_export_numbers_are_rounded_and_text_stays(self):
        self.put("{id: 'p', type: 'polygon', n: 5, x: 10.123456, y: 10, w: 100, h: 50, fill: '#ff0000', stroke: 'none', sw: 0, opacity: 0.333333}",
                 "{id: 't', type: 'text', x: 5, y: 9, text: 'v1.23456789 and 3.14159265', size: 20, font: 'sans', weight: 'normal', anchor: 'start', fill: '#000000', stroke: 'none', sw: 0, opacity: 1}",
                 "{id: 'h', type: 'rect', x: 1, y: 1, w: 9, h: 9, fill: '#000000', stroke: '#000000', sw: 0.0123456, opacity: 1}")
        svg = self.js('exportSvg(D)')
        attrs = re.findall(r'="([^"]*)"', svg)
        for a in attrs:
            for m in re.findall(r'-?\d+\.\d+', a):
                dec = len(m.split('.')[1])   # px: 2 decimals, or more for 4 significant digits (a small number)
                self.assertLessEqual(dec, max(2, 3 - math.floor(math.log10(abs(float(m))))), a)
        self.assertIn('opacity="0.3333"', svg)
        self.assertIn('stroke-width="0.01235"', svg)   # a thin outline stays
        self.assertIn('points="60.12,10 ', svg)   # the points too (the first corner is at the top center)
        self.assertIn('v1.23456789 and 3.14159265', svg)   # the text of a text item does not change
        self.assertEqual(self.js("byId('p').x"), 10.123456)
        ET.fromstring(svg)

    # ---------------------------------------------------------------- 2: items that cannot be read

    def test_unreadable_items_show_a_banner_and_stay_in_the_data(self):
        raw = {'unit': 'px', 'w': 800, 'h': 600, 'items': [
            {'id': 'a', 'type': 'rect', 'x': 1, 'y': 1, 'w': 5, 'h': 5},
            {'id': 'bad1', 'type': 'star', 'x': 3},
            {'id': 'g', 'type': 'group', 'items': [{'id': 'b', 'type': 'rect', 'x': 1, 'y': 1, 'w': 5, 'h': 5}, {'id': 'bad2', 'type': 'rect', 'x': 'no'}]},
            'not an item']}
        self.open({'meta/schema': {'version': 4}, 'gfx/drawing': raw})
        self.assertTrue(self.page.locator('#data-banner').is_visible())
        self.assertIn('3 items cannot be read', self.page.inner_text('#data-banner'))
        self.assertIn('x must be a number', '\n'.join(self.js('problems')))   # the problem names the bad field
        self.js("change(() => { byId('a').x = 50; })")
        self.wait_saved()
        saved = self.js("__db.docs['gfx/drawing']")
        self.assertEqual(saved['items'][0]['x'], 50)
        top = saved['items']
        self.assertIn({'id': 'bad1', 'type': 'star', 'x': 3}, top)
        self.assertIn('not an item', top)
        g = [i for i in top if isinstance(i, dict) and i.get('id') == 'g'][0]
        self.assertEqual(g['items'][-1], {'id': 'bad2', 'type': 'rect', 'x': 'no'})   # back in its group
        self.assertNotIn('bad1', self.js("D.items.map(i => i.id)"))
        self.assertNotEqual(self.js("newId('bad')"), 'bad1')   # a new item does not take a kept id
        self.page.click('#data-banner button')
        self.assertEqual(self.page.text_content('#panel-title'), 'Problems')

    # ---------------------------------------------------------------- 3: Hidden and Locked in the Inspector

    def test_hidden_and_locked_check_boxes(self):
        self.put(RECT % ('a', 10, 10), sel=['a'])
        hid = self.page.locator('#pane-inspect input[aria-label="Hidden"]')
        hid.focus(); self.page.keyboard.press('Space')
        self.assertTrue(self.js("byId('a').hidden"))
        self.page.locator('#pane-inspect input[aria-label="Locked"]').check()
        self.assertTrue(self.js("byId('a').locked"))
        self.assertFalse(self.page.locator('#pane-inspect input[aria-label="Locked"]').is_disabled(), 'the way to unlock stays on')
        self.page.locator('#pane-inspect input[aria-label="Locked"]').uncheck()
        self.assertNotIn('locked', self.js("byId('a')"))

    # ---------------------------------------------------------------- 4, 5: panel scroll, fit after the sample

    def test_scroll_place_per_tab_and_top_on_new_selection(self):
        self.page.click('text=Load sample drawing')
        self.assertNotEqual(self.js('zoom'), 1)   # the view fits the poster
        self.js("selectItem('sun'); render()")
        body = '.panel-body'
        self.js("$('%s').scrollTop = 300" % body)
        self.page.click('#tab-layers')
        self.js("$('%s').scrollTop = 40" % body)
        self.page.click('#tab-inspect')
        self.assertEqual(self.js("$('%s').scrollTop" % body), 300)
        self.page.click('#tab-layers')
        self.assertEqual(self.js("$('%s').scrollTop" % body), 40)
        self.page.click('#tab-inspect')
        self.js("selectItem('sky'); render()")
        self.assertEqual(self.js("$('%s').scrollTop" % body), 0)

    def test_load_sample_fits_the_view(self):
        self.page.click('text=Load sample drawing')
        b = self.page.locator('#art').bounding_box()
        art = self.js("(() => { const r = artBg.getBoundingClientRect(), s = scroll.getBoundingClientRect(); return [r.left - s.left, r.right - s.right, r.top - s.top, r.bottom - s.bottom]; })()")
        self.assertGreater(art[0], 0); self.assertLess(art[1], 0); self.assertGreater(art[2], 0); self.assertLess(art[3], 0)
        self.assertGreater(b['width'], 0)

    # ---------------------------------------------------------------- 6 to 12: Inspector layout and labels

    def test_opacity_in_percent_and_alpha_label(self):
        self.put(RECT % ('a', 10, 10), sel=['a'])
        f = self.field('Opacity (%)')
        self.assertEqual(f.input_value(), '100')
        f.fill('25'); f.press('Enter')
        self.assertEqual(self.js("byId('a').opacity"), 0.25)
        self.js("setPaintKind('a', 'fill', 'linear')")
        self.assertIn('Alpha', self.page.locator('#pane-inspect .alpha-l').first.inner_text())

    def test_line_inspector_rows_no_fill_no_hull(self):
        self.put(LINE, sel=['l'])
        y = lambda n: self.field(n).bounding_box()['y']
        self.assertEqual(y('X1'), y('Y1')); self.assertEqual(y('X2'), y('Y2'))
        self.assertLess(y('Rotate by (°)'), y('X1'))
        self.assertLess(y('X1'), y('X2'))
        self.assertEqual(self.page.locator('#pane-inspect .seg[aria-label="Fill paint"]').count(), 0)
        self.assertEqual(self.field('Fill opacity (%)').count(), 0)
        self.assertEqual(self.page.locator('#pane-inspect [data-act=hull]').count(), 0)
        self.assertIn('Rotate by: turns by this angle; the field goes back to 0.', self.page.inner_text('#pane-inspect'))

    def test_path_row_below_geometry(self):
        self.put("{id: 'p', type: 'path', pts: [[0, 0], [50, 10], [20, 60]], closed: true, fill: '#00ff00', stroke: 'none', sw: 0, opacity: 1}", sel=['p'])
        row = self.page.locator('#pane-inspect .path-row')
        self.assertIn('3 points', row.inner_text())
        self.assertGreater(row.bounding_box()['y'], self.field('Rotate by (°)').bounding_box()['y'])

    def test_multi_selection_align_after_geometry(self):
        self.put(RECT % ('a', 10, 10), RECT % ('b', 100, 10), sel=['a', 'b'])
        h = self.headings()
        self.assertEqual(h[:3], ['GEOMETRY (PX)', 'ALIGN', 'COMBINE'])
        self.assertEqual(self.js("[...document.querySelectorAll('#pane-inspect .grp')][0].querySelector('.unit').textContent"), '(px)')
        self.assertEqual(self.js("getComputedStyle(document.querySelector('#pane-inspect .grp .unit')).textTransform"), 'none')

    def test_gradient_and_text_labels(self):
        self.put("{id: 't', type: 'text', x: 5, y: 40, text: 'Hi', size: 20, font: 'sans', weight: 'normal', anchor: 'start', fill: '#000000', stroke: 'none', sw: 0, opacity: 1}", sel=['t'])
        self.js("setPaintKind('t', 'fill', 'radial')")
        text = self.page.inner_text('#pane-inspect')
        self.assertIn('Stops: 0 center, 1 edge.', text)
        self.assertIn('Radius (share of the box)', text)
        self.assertIn('Baseline Y', text)
        al = self.page.locator('#pane-inspect select[aria-label="Align"]')
        self.assertEqual(al.locator('option').all_inner_texts(), ['Left', 'Center', 'Right'])
        al.select_option('Center')
        self.assertEqual(self.js("byId('t').anchor"), 'middle')
        self.assertEqual(self.page.locator('#pane-inspect select[aria-label="Font"] option').all_inner_texts(), ['Sans', 'Serif', 'Mono'])

    def test_combine_reason_is_a_visible_hint(self):
        self.put(RECT % ('a', 10, 10), LINE, sel=['a', 'l'])
        hint = self.page.locator('#pane-inspect [data-combine-why]')
        self.assertTrue(hint.is_visible())
        self.assertIn('Lines and open paths cannot take part', hint.inner_text())

    # ---------------------------------------------------------------- 13, 15, 16, 18: read-only, bar width, hints, small items

    def test_read_only_turns_off_tools_and_swatches(self):
        self.js("readOnly = true; render()")
        self.assertTrue(self.page.locator('#tools .pick[data-tool=rect]').is_disabled())
        self.assertFalse(self.page.locator('#tools .pick[data-tool=select]').is_disabled())
        self.assertTrue(self.page.locator('#swatches .sw').first.is_disabled())
        self.js('art.focus()'); self.page.keyboard.press('r')
        self.assertEqual(self.js('tool'), 'select')
        self.assertIn('Read-only', self.page.inner_text('#toast'))

    def test_left_bar_minimum_width(self):
        sp = self.page.locator('#split-left')
        sp.focus(); sp.press('Home')
        for _ in range(10): sp.press('ArrowLeft')
        self.assertEqual(int(sp.get_attribute('aria-valuenow')), 240)
        self.assertEqual(sp.get_attribute('aria-valuemin'), '240')

    def test_tool_hints_in_drawing_unit(self):
        self.page.keyboard.press('r')
        self.assertIn('Click: a square of 100 px.', self.page.inner_text('#tool-hint'))
        self.js("change(() => setUnit('mm'))")
        self.assertIn('Click: a square of 20 mm.', self.page.inner_text('#tool-hint'))
        self.page.keyboard.press('y')
        self.assertIn('Click: a triangle of 20 mm.', self.page.inner_text('#tool-hint'))
        self.page.keyboard.press('b')
        self.assertIn('smooth curve', self.page.inner_text('#tool-hint'))

    def test_shortcut_sheet_and_small_texts(self):
        self.page.keyboard.press('?')
        keys = self.page.inner_text('#dlg-body')
        for want in ['Ctrl+Y', 'Backspace (path)', 'Shift+drag a rotate handle', 'Zoom 100%']:
            self.assertIn(want, keys)
        self.assertNotIn('Alt+Left', keys)
        self.page.keyboard.press('Escape')
        self.assertEqual(self.page.get_attribute('#zoom-val', 'title'), 'Zoom 100%')
        self.js("setCommentMode(true)"); self.js("setCommentMode(false)")
        self.assertNotIn('Edit mode', self.page.inner_text('#status'))
        # Snap has the same pressed look as Grid and Guides.
        grid = self.js("(() => { const s = getComputedStyle($('#guides-btn')); return [s.boxShadow, s.fontWeight]; })()")
        snap = self.js("(() => { const s = getComputedStyle($('#snap-btn')); return [s.boxShadow, s.fontWeight]; })()")
        self.assertEqual(grid, snap)
        self.assertEqual(self.js("getComputedStyle($('#tools .pick[aria-pressed=true]')).fontWeight"), '400')   # no bold: the label is not cut
        # Snap lines take their color from a class, not from a style attribute (C15).
        self.js("snapLines = { x: [100], y: [] }; drag = { kind: 'move' }; renderOverlay(); drag = null")
        self.assertEqual(self.js("[...gOver.querySelectorAll('line.snap-line')].filter(e => !e.hasAttribute('style')).length"), 1)

    def test_landscape_title_and_paper_labels(self):
        b = self.page.locator('#pane-inspect button', has_text='Landscape')
        self.assertIn('Click: portrait', b.get_attribute('title'))
        self.assertIn('Custom', self.page.locator('#pane-inspect select[aria-label="Paper"]').inner_text())

    # ---------------------------------------------------------------- C1: the lock rule

    def test_locked_item_does_not_change(self):
        self.put(RECT % ('a', 10, 10), RECT % ('b', 100, 10))
        self.js("change(() => { byId('a').locked = true; }); sel = ['a']; render()")
        before = self.js('JSON.stringify(D)')
        for lab in ['Name', 'X']:
            loc = self.page.locator('#pane-inspect input[aria-label="%s"], #pane-inspect label.fld:has-text("%s") input' % (lab, lab)).first
            self.assertTrue(loc.is_disabled(), lab)
        self.assertTrue(self.page.locator('#pane-inspect .seg button').first.is_disabled())
        self.assertTrue(self.page.locator('#pane-inspect button', has_text='Delete').is_disabled())
        self.assertIn('is locked', self.page.inner_text('#pane-inspect [data-locked]'))
        self.js('art.focus()')
        for k in ['Delete', 'Control+d', 'Control+]', 'Alt+ArrowUp']:
            self.page.keyboard.press(k)
            self.assertIn('is locked', self.page.inner_text('#toast'), k)
        self.assertEqual(self.js('JSON.stringify(D)'), before)
        # An item in a locked group: the same rule.
        self.js("change(() => { delete byId('a').locked; }); sel = ['a', 'b']; groupSel(); change(() => { byId(sel[0]).locked = true; }); sel = ['a']; render()")
        self.assertTrue(self.page.locator('#pane-inspect input[aria-label="Name"], #pane-inspect label.fld:has-text("Name") input').first.is_disabled())
        self.assertIn('in a locked group', self.page.inner_text('#pane-inspect [data-locked]'))

    def test_locked_item_is_not_renamed_in_layers(self):
        self.put(RECT % ('a', 10, 10))
        self.js("change(() => { byId('a').locked = true; }); setTab('layers')")
        self.page.locator('#pane-layers .layer[data-id="a"]').focus()
        self.page.keyboard.press('F2')
        self.assertEqual(self.page.locator('#pane-layers .layer-rename').count(), 0)
        self.assertIn('is locked', self.page.inner_text('#toast'))

    # ---------------------------------------------------------------- C3: drag of one item in a large drawing

    def test_drag_builds_only_the_moved_element(self):
        self.js("change(() => { for (let i = 0; i < 300; i++) D.items.push({id: 'r' + i, type: 'rect', x: (i % 30) * 20, y: Math.floor(i / 30) * 20, w: 15, h: 15, fill: '#336699', stroke: 'none', sw: 0, opacity: 1}); })")
        self.js("window.__n = 0; const f = renderShapes; renderShapes = () => { __n++; f(); }")
        x, y = self.screen(5, 5)
        m = self.page.mouse
        m.move(x, y); m.down()   # the press selects: one full render
        self.js("window.__other = document.querySelector('#art [data-id=r5]')")
        n0 = self.js('__n')
        for k in range(1, 6): m.move(x + 10 * k, y + 5 * k)
        self.assertEqual(self.js('__n'), n0, 'no full render during the move')
        self.assertTrue(self.js("__other.isConnected"), 'the other elements stay')
        self.assertTrue(self.js("document.querySelector('#art [data-id=r0]').getBoundingClientRect().left > %f" % (x + 20)))
        m.up()
        self.assertGreater(self.js("byId('r0').x"), 20)

    # ---------------------------------------------------------------- C4, C5, C7, C8

    def test_default_size_in_the_unit(self):
        d = self.js("cleanDrawing({unit: 'mm'}).drawing")
        self.assertEqual((d['w'], d['h']), (self.js('fromPx(800, "mm")'), self.js('fromPx(600, "mm")')))
        self.assertEqual(self.js("cleanDrawing({}).drawing.w"), 800)

    def test_esc_cancels_a_draw_drag(self):
        self.page.keyboard.press('r')
        x, y = self.screen(100, 100)
        m = self.page.mouse
        m.move(x, y); m.down(); m.move(x + 80, y + 60, steps=4)
        self.page.keyboard.press('Escape')
        m.up()
        self.assertEqual(self.js('D.items.length'), 0)
        self.assertEqual(self.js("gOver.querySelectorAll('[opacity]').length"), 0)

    def test_unit_change_has_no_float_noise(self):
        self.js("change(() => setUnit('mm'))")
        self.put("{id: 'a', type: 'rect', x: 25.4, y: 0.3, w: 254, h: 10, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}")
        self.js("change(() => setUnit('cm'))")
        self.assertEqual(self.js("byId('a').x"), 2.54)   # 25.4 × 0.1 is 2.5399999999999996 in floats: the noise goes
        self.assertEqual(self.js("byId('a').y"), 0.03)
        for u in ['m', 'px', 'ft', 'mm']: self.js("change(() => setUnit('%s'))" % u)
        self.assertEqual(self.js("[byId('a').x, byId('a').w]"), [25.4, 254])   # a round trip gives the values back
        self.assertEqual(self.js("canon(cleanDrawing(JSON.parse(JSON.stringify(D))).drawing) === canon(D)"), True)

    def test_click_shape_has_clean_numbers(self):
        self.js("change(() => setUnit('mm')); zoomFit()")
        self.page.keyboard.press('r')
        self.click_at(12.3, 17.7)
        it = self.js('D.items[0]')
        for k in ('x', 'y', 'w', 'h'):
            self.assertEqual(it[k], float('%.12g' % it[k]), k)
        self.assertEqual(self.js("canon(cleanDrawing(JSON.parse(JSON.stringify(D))).drawing) === canon(D)"), True)

    # ---------------------------------------------------------------- C9, C15

    def test_combine_reports_an_unexpected_error(self):
        self.put("{id: 'a', type: 'rect', x: 0, y: 0, w: 50, h: 50, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}",
                 "{id: 'b', type: 'rect', x: 20, y: 20, w: 50, h: 50, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}", sel=['a', 'b'])
        err = self.js("(() => { const f = clipRings; clipRings = () => { throw new TypeError('boom'); }; try { combine('union'); return 'no error'; } catch (e) { return e.message; } finally { clipRings = f; } })()")
        self.assertEqual(err, 'boom')   # not hidden as "too complex"
        self.assertIn('an error in the operation', self.page.inner_text('#toast'))
        msg = self.js("(() => { const f = clipRings; clipRings = () => { throw new BudgetError(); }; try { combine('union'); return 'ok'; } finally { clipRings = f; } })()")
        self.assertEqual(msg, 'ok')
        self.assertIn('too complex', self.page.inner_text('#toast'))


class FinalStore(PageTest):
    def test_own_texts_stay_small_and_save_on_hide(self):
        self.open({'meta/schema': {'version': 4}, 'gfx/drawing': {'unit': 'px', 'w': 800, 'h': 600, 'items': []}})
        for i in range(6):
            self.js("change(() => { D.items.push({id: 'r%d', type: 'rect', x: %d, y: 0, w: 5, h: 5, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}); }); save()" % (i, i * 10))
            self.wait_saved()
        self.assertLessEqual(self.js('ownTexts.length'), 2)
        n = self.js("__db.writes.filter(w => w[0] === 'gfx/drawing').length")
        self.js("change(() => { D.items[0].x = 99; })")
        self.assertTrue(self.js('!!saveTimer'))
        self.js("Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'hidden' }); document.dispatchEvent(new Event('visibilitychange'))")
        self.assertFalse(self.js('!!saveTimer'), 'the save starts at once')
        self.wait_saved()
        self.assertEqual(self.js("__db.writes.filter(w => w[0] === 'gfx/drawing').length"), n + 1)

    def test_local_mode_keeps_no_own_texts(self):
        self.open()
        self.js("change(() => { D.items.push({id: 'r', type: 'rect', x: 0, y: 0, w: 5, h: 5, fill: '#000000', stroke: 'none', sw: 0, opacity: 1}); }); save()")
        self.wait_saved()
        self.assertEqual(self.js('ownTexts.length'), 0)


if __name__ == '__main__':
    unittest.main()
