"""Run attack.html and page2.html in Playwright's WebKit (CoreText) build."""
import json
from playwright.sync_api import sync_playwright
try:
    with sync_playwright() as pw:
        browser = pw.webkit.launch(headless=True)
        print('webkit', browser.version)
        for name, tag in [('attack.html', 'attack'), ('page2.html', 'page2')]:
            page = browser.new_page(viewport={'width': 1100, 'height': 1200})
            page.goto('http://127.0.0.1:18951/' + name)
            page.wait_for_function("document.title === 'DONE' || document.title.startsWith('ERR')", timeout=30000)
            res = page.evaluate('window.__RESULTS')
            json.dump(res, open(f'results/pwwebkit-{tag}.json', 'w'), indent=1, ensure_ascii=False)
            page.screenshot(path=f'shots/pwwebkit-{tag}.png', full_page=True)
            page.close()
        browser.close()
except Exception as err:
    print('ERR', err)
