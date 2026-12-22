"""Isolate the forced-colors crash: which font triggers it."""
import sys
from playwright.sync_api import sync_playwright
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
for name in ['none', 'addmul20', 'proto20', 'GlyphCalcDiag']:
    for forced in ['none', 'active']:
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=CHROME, headless=True)
                page = browser.new_page(viewport={'width': 700, 'height': 220}, forced_colors=forced)
                page.goto(f'http://127.0.0.1:18951/fc-{name}.html')
                page.wait_for_timeout(1500)
                page.screenshot(path=f'shots/fc-{name}-{forced}.png')
                print(name, forced, 'ok')
                browser.close()
        except Exception as err:
            print(name, forced, 'ERR', str(err).splitlines()[0])
