"""Chrome forced-colors emulation and Playwright WebKit sanity run."""
from playwright.sync_api import sync_playwright
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROME, headless=True)
        ctx = browser.new_context(viewport={'width': 1100, 'height': 600}, forced_colors='active', color_scheme='dark')
        page = ctx.new_page()
        page.goto('http://127.0.0.1:18951/attack.html')
        page.wait_for_timeout(3000)
        print('title', page.title(), page.evaluate("matchMedia('(forced-colors: active)').matches"))
        page.screenshot(path='shots/chrome-forced-colors.png', clip={'x': 0, 'y': 0, 'width': 1100, 'height': 140})
        browser.close()
except Exception as err:
    print('ERR', err)
