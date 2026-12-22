"""Drive Chrome 159 headless via Playwright: run attack.html, save results and screenshot."""
import json, sys
from playwright.sync_api import sync_playwright
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
URL = 'http://127.0.0.1:18951/' + (sys.argv[1] if len(sys.argv) > 1 else 'attack.html')
TAG = sys.argv[2] if len(sys.argv) > 2 else 'attack'
try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROME, headless=True)
        page = browser.new_page(viewport={'width': 1100, 'height': 1200})
        page.goto(URL)
        page.wait_for_function("document.title === 'DONE' || document.title.startsWith('ERR')", timeout=30000)
        res = page.evaluate('window.__RESULTS')
        print(res['ua'] if res else page.title())
        page.screenshot(path=f'shots/chrome-{TAG}.png', full_page=True)
        browser.close()
except Exception as err:
    print('ERR', err)
