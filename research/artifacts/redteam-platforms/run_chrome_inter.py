"""Chrome 159: contenteditable typing, IME, selection, a11y tree, print-to-PDF, forced colors, zoom."""
import json
from playwright.sync_api import sync_playwright
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
URL = 'http://127.0.0.1:18951/page2.html'
out = {}
def width(page, sel):
    """Return element width."""
    try:
        return page.evaluate(f"document.querySelector('{sel}').getBoundingClientRect().width")
    except Exception as err:
        return str(err)
try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROME, headless=True)
        page = browser.new_page(viewport={'width': 1100, 'height': 1500})
        page.goto(URL); page.wait_for_function("document.title === 'DONE'")
        # contenteditable typing
        page.click('#e1'); page.keyboard.type('129+871=', delay=20)
        out['typed_width'] = width(page, '#e1'); out['typed_html'] = page.inner_html('#e1')
        # Move caret to start and type a digit: 9129+871=
        page.keyboard.press('Home'); page.keyboard.type('9')
        out['insert_html'] = page.inner_html('#e1'); out['insert_text'] = page.inner_text('#e1')
        # Bold the first digit with the editor command (Cmd+B after selecting it)
        page.keyboard.press('Home'); page.keyboard.press('Shift+ArrowRight'); page.keyboard.press('Meta+b')
        out['bold_html'] = page.inner_html('#e1')
        page.locator('#e1').screenshot(path='shots/chrome-editable-bold.png')
        # Type an answer after = : caret End then type " 5" -> "=  5"? check NBSP conversion
        page.keyboard.press('End'); page.keyboard.type('  ')
        out['trailing_spaces_html'] = page.inner_html('#e1')
        # IME composition in the middle of the expression
        cdp = page.context.new_cdp_session(page)
        page.evaluate("document.getElementById('e1').innerHTML=''"); page.click('#e1')
        page.keyboard.type('129+')
        cdp.send('Input.imeSetComposition', {'text': '871=', 'selectionStart': 4, 'selectionEnd': 4})
        page.wait_for_timeout(200)
        out['ime_composing_width'] = width(page, '#e1')
        page.locator('#e1').screenshot(path='shots/chrome-ime-composing.png')
        cdp.send('Input.insertText', {'text': '871='})
        out['ime_committed_width'] = width(page, '#e1')
        # Selection of part of the expression + ::selection colour
        page.add_style_tag(content='#f1::selection{color:#fff;background:#06c}')
        page.evaluate("""(() => {const t=document.getElementById('f1').firstChild; const r=document.createRange(); r.setStart(t,1); r.setEnd(t,5); const s=getSelection(); s.removeAllRanges(); s.addRange(r);})()""")
        page.locator('#f1').screenshot(path='shots/chrome-selection.png')
        out['sel_text'] = page.evaluate('getSelection().toString()')
        page.evaluate('getSelection().removeAllRanges()')
        # Accessibility tree
        snap = page.accessibility.snapshot(root=page.locator('#f1').element_handle())
        out['a11y_f1'] = snap
        ax = cdp.send('Accessibility.getFullAXTree')
        out['a11y_names_with_871'] = sorted({n.get('name', {}).get('value', '') for n in ax['nodes'] if '871' in str(n.get('name', {}).get('value', ''))})
        # Print to PDF
        page.emulate_media(media='print')
        page.pdf(path='shots/chrome-print.pdf', print_background=True)
        page.emulate_media(media='screen')
        # Forced colors
        fc = browser.new_page(viewport={'width': 1100, 'height': 400}, forced_colors='active', color_scheme='dark')
        fc.goto('http://127.0.0.1:18951/attack.html'); fc.wait_for_function("document.title === 'DONE'")
        fc.screenshot(path='shots/chrome-forced-colors.png', clip={'x': 0, 'y': 0, 'width': 1100, 'height': 120})
        # device scale 2 + zoom
        zz = browser.new_page(viewport={'width': 1100, 'height': 400}, device_scale_factor=2)
        zz.goto('http://127.0.0.1:18951/attack.html'); zz.wait_for_function("document.title === 'DONE'")
        zz.evaluate("document.body.style.zoom='1.37'")
        out['zoom_base_width'] = zz.evaluate("document.getElementById('base').getBoundingClientRect().width")
        browser.close()
except Exception as err:
    out['ERR'] = str(err)
json.dump(out, open('results/chrome-inter.json', 'w'), indent=1, ensure_ascii=False)
print(json.dumps(out, indent=1, ensure_ascii=False)[:4000])
