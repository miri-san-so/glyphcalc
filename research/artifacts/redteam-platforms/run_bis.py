"""Find which attack row crashes Chrome under forced colors."""
import sys
from playwright.sync_api import sync_playwright
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
pages = sys.argv[1:]
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=CHROME, headless=True)
    for name in pages:
        try:
            page = browser.new_page(viewport={'width': 1100, 'height': 300}, forced_colors='active')
            page.goto(f'http://127.0.0.1:18951/{name}'); page.wait_for_timeout(800)
            page.title(); page.close()
        except Exception as err:
            print(name, 'CRASH', str(err).splitlines()[0])
    browser.close()
print('done')
