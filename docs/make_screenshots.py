"""Makes the README screenshots of the page from its built-in sample drawing.

Run from the repository root: python3 docs/make_screenshots.py
Needs playwright==1.63.0 with its Chromium browser (the dev dependency of the tests). Python standard library otherwise.
The page runs from file:// in localStorage mode, in a new browser profile, so no data of other sessions shows.
The script writes the PNG files to docs/screenshots/ and prints their sizes.
"""
import datetime
import os
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'file://' + os.path.join(ROOT, 'skill', 'mini-graphics', 'assets', 'index.html')
OUT = os.path.join(ROOT, 'docs', 'screenshots')
VIEWPORT = {'width': 1440, 'height': 900}
# A fixed clock, time zone and locale: the "Saved" time and the comment times are the same in each run.
FIXED_TIME = datetime.datetime(2026, 12, 6, 9, 30, tzinfo=datetime.timezone.utc)
SETTLE_MS = 300          # time for a render, the filters and the panel to settle before a screenshot
DOUBLE_CLICK_GAP_MS = 700  # longer than a double-click: the second click on the selection switches to rotate mode
REST_POINT = (1430, 890)   # the pointer rests here (an empty corner of the right panel): no hover outline on the canvas

COMMENTS = [
    # (item id or None for an area, area in mm, kind, text)
    ('lifebuoy', None, 'change', 'Make the lifebuoy a bit smaller and add white stripes.'),
    (None, {'x': 200, 'y': 18, 'w': 80, 'h': 40}, 'question', 'Can you add a crescent moon here, behind the stars?'),
]


def wait_idle(page):
    """Waits until no save is due or in progress and the page has rendered. No control keeps the focus (no focus ring)."""
    page.wait_for_function('!saveTimer && !saving')
    page.evaluate('document.activeElement && document.activeElement.blur()')
    page.mouse.move(*REST_POINT)
    page.evaluate('document.fonts.ready')
    page.wait_for_timeout(SETTLE_MS)


def shot(page, name):
    wait_idle(page)
    path = os.path.join(OUT, name + '.png')
    page.screenshot(path=path)
    return path


def screen(page, x, y):
    """Screen position of a point in drawing units."""
    return page.evaluate("([x, y]) => { const p = art.createSVGPoint(); p.x = x; p.y = y; const q = p.matrixTransform(art.getScreenCTM()); return [q.x, q.y]; }", [x, y])


def main():
    os.makedirs(OUT, exist_ok=True)
    files = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport=VIEWPORT, device_scale_factor=1, locale='en-US', timezone_id='UTC', color_scheme='light')
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.clock.set_fixed_time(FIXED_TIME)
        page.goto(URL)
        page.wait_for_function("document.body.dataset.ready === '1'")
        page.click('text=Load sample drawing')
        page.evaluate('zoomFit()')
        page.wait_for_timeout(SETTLE_MS)   # the first screenshot: also the rulers and the filters of the first render

        files.append(shot(page, 'overview-light'))
        page.emulate_media(color_scheme='dark')
        files.append(shot(page, 'overview-dark'))
        page.emulate_media(color_scheme='light')

        # Rotate mode with real clicks: the first click selects the badge, a second, slower click shows the rotate handles.
        # The point is on the right part of the badge (out of its text), turned with the badge (rot -8 around its center).
        x, y = screen(page, 63.8, 26)
        page.mouse.click(x, y)
        page.wait_for_timeout(DOUBLE_CLICK_GAP_MS)
        page.mouse.click(x, y)
        if page.evaluate('rotMode') is not True or page.evaluate('sel') != ['badge']:
            sys.exit('The badge is not in rotate mode.')
        files.append(shot(page, 'rotate-mode'))

        # Comments go through the page's own functions (the sample cannot hold them: they are separate documents).
        page.keyboard.press('Escape')
        page.wait_for_function('cmLoaded')
        for item, area, kind, text in COMMENTS:
            page.evaluate("""([item, area, kind, text]) => {
              sel = item ? [item] : []; entered = null; pendingArea = area ? { ...area, unit: D.unit } : null;
              addComment(text, kind); }""", [item, area, kind, text])
            page.wait_for_function('[...cmWriters.values()].every(w => !w.busy)')
        # The last new card has a mark (flash) until the panel is built again: build it without the mark.
        page.evaluate("sel = []; activeCm = null; flashCm = null; setTab('comments'); render(); renderCommentsPane('force')")
        page.wait_for_function("document.querySelectorAll('#pane-comments [data-cm]').length === %d" % len(COMMENTS))
        page.evaluate("toastTimer && clearTimeout(toastTimer); $('#toast').hidden = true")
        files.append(shot(page, 'comments'))

        # Layers: an item in the nested group "Lamp room" in "Lighthouse"; the groups around it open.
        page.evaluate("selectItem('lamp'); setTab('layers'); render()")
        files.append(shot(page, 'layers'))

        page.evaluate("sel = []; entered = null; setTab('guides'); render()")
        files.append(shot(page, 'guides'))

        # Inspector of the sky: the linear gradient with its stop editor in view.
        page.evaluate("selectItem('sky'); setTab('inspect'); render()")
        page.evaluate("document.querySelector('#pane-inspect .grad').scrollIntoView({ block: 'center' })")
        files.append(shot(page, 'inspector-gradient'))

        browser.close()
        if errors:
            sys.exit('Page errors: ' + '; '.join(errors))
    total = 0
    for f in files:
        n = os.path.getsize(f)
        total += n
        print('%-28s %7.1f KB' % (os.path.relpath(f, ROOT), n / 1024))
    print('%-28s %7.1f KB' % ('total', total / 1024))


if __name__ == '__main__':
    main()
