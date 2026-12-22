"""Chrome: font-variant-emoji on an expression."""
from playwright.sync_api import sync_playwright
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=CHROME, headless=True)
    page = browser.new_page(viewport={'width': 900, 'height': 260})
    page.goto('http://127.0.0.1:18951/fc-ff.html'); page.wait_for_timeout(1500)
    page.screenshot(path='shots/chrome-emoji.png'); browser.close()
