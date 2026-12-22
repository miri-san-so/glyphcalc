"""Forced colors: wait for fonts, report font status and widths."""
from playwright.sync_api import sync_playwright
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=CHROME, headless=True)
    for name in ['proto20nocolr', 'proto20-plain']:
        for forced in ['none', 'active']:
            try:
                page = browser.new_page(viewport={'width': 700, 'height': 220}, forced_colors=forced)
                page.goto(f'http://127.0.0.1:18951/fc-{name}.html')
                page.evaluate('document.fonts.ready.then(()=>1)'); page.wait_for_timeout(2500)
                st = page.evaluate("[...document.fonts].map(f=>f.status).join(',') + ' w=' + document.querySelector('p').getBoundingClientRect().width + ' fc=' + matchMedia('(forced-colors: active)').matches")
                page.screenshot(path=f'shots/fc-{name}-{forced}.png'); print(name, forced, st); page.close()
            except Exception as err:
                print(name, forced, 'ERR', str(err).splitlines()[0])
    browser.close()
