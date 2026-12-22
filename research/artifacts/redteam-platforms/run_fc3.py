"""Re-run attack.html under forced colors (with and without dark scheme) to check the crash is reproducible."""
from playwright.sync_api import sync_playwright
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
for scheme in ['light', 'dark']:
    for forced in ['none', 'active']:
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=CHROME, headless=True)
                page = browser.new_page(viewport={'width': 1100, 'height': 600}, forced_colors=forced, color_scheme=scheme)
                page.goto('http://127.0.0.1:18951/attack.html'); page.wait_for_timeout(2500)
                print(scheme, forced, page.title())
                browser.close()
        except Exception as err:
            print(scheme, forced, 'ERR', str(err).splitlines()[0])
