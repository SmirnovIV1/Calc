"""Patient single-step regression: ICU_WEBKIT=/path/to/pw_run.sh python test-patient-steppers.py."""
import os
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parent
assets = ('index.html', 'sw.js', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'apple-touch-icon.png')
previous = '5f25da9edad004fde9e66f019911d6f5d1f556c2'
builds = (
    {p: subprocess.check_output(['git', 'show', f'{previous}:{p}'], cwd=root) for p in assets},
    {p: (root / p).read_bytes() for p in assets},
)
current = 1

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.partition('?')[0].removeprefix('/Calc/').lstrip('/') or 'index.html'
        data = builds[current].get(path)
        if data is None:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Type', {'index.html':'text/html', 'sw.js':'application/javascript',
                         'manifest.webmanifest':'application/manifest+json'}.get(path, 'image/png'))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass

server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
Thread(target=server.serve_forever, daemon=True).start()
url = f'http://127.0.0.1:{server.server_port}/Calc/'
errors = []

def page_in(ctx):
    p = ctx.new_page()
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.goto(url)
    expect(p.locator('#p-patient')).to_have_class('panel on')
    p.wait_for_function('!!navigator.serviceWorker.controller')
    return p

def fields(page, key):
    wrap = page.locator(f'[data-f="{key}"]')
    return page.locator(f'#i-{key}'), wrap.locator('[data-d="1"]'), wrap.locator('[data-d="-1"]')

try:
    with sync_playwright() as pw:
        exe = os.getenv('ICU_WEBKIT')
        b = (pw.webkit if exe else pw.chromium).launch(executable_path=exe)
        device = pw.devices['iPhone 16 Pro']
        fresh = b.new_context(**device)
        p = page_in(fresh)
        for k, start, upper, lower in (('age', 56, 120, 0), ('height', 174, 250, 30), ('weight', 71, 400, 0.3)):
            inp, up, down = fields(p, k)
            inp.fill(str(start))
            up.tap()
            p.wait_for_timeout(500)
            expect(inp).to_have_value(str(start + 1))
            for _ in range(3):
                up.tap()
            expect(inp).to_have_value(str(start + 4))
            down.tap()
            expect(inp).to_have_value(str(start + 3))

            # A real held pointer can change the value only on release/activation.
            up.scroll_into_view_if_needed()
            box = up.bounding_box()
            p.mouse.move(box['x'] + box['width']/2, box['y'] + box['height']/2)
            p.mouse.down()
            p.wait_for_timeout(900)
            expect(inp).to_have_value(str(start + 3))
            p.mouse.up()
            expect(inp).to_have_value(str(start + 4))

            # Touch with no delivered release never starts a timer.
            down.dispatch_event('pointerdown', {'pointerType':'touch', 'pointerId':7})
            p.wait_for_timeout(900)
            expect(inp).to_have_value(str(start + 4))
            down.dispatch_event('pointercancel', {'pointerType':'touch', 'pointerId':7})
            up.press('Enter')
            expect(inp).to_have_value(str(start + 5))
            down.press('Space')
            expect(inp).to_have_value(str(start + 4))
            inp.fill(str(upper)); up.tap(); expect(inp).to_have_value(str(upper))
            inp.fill(str(lower)); down.tap(); expect(inp).to_have_value(str(lower).replace('.', ','))
            inp.fill(str(start))

        age, plus, _ = fields(p, 'age')
        age.fill('1')
        p.locator('#age-unit').tap()
        expect(p.locator('#age-unit')).to_have_text('мес')
        expect(age).to_have_value('12')
        plus.tap()
        expect(age).to_have_value('13')

        # Another section still uses the original hold-to-repeat handler.
        p.locator('#nav [data-tab="gas"]').tap()
        flow, plus, _ = fields(p, 'fgf')
        flow.fill('1')
        plus.dispatch_event('pointerdown', {'pointerType':'touch', 'pointerId':8})
        p.wait_for_timeout(850)
        plus.dispatch_event('pointerup', {'pointerType':'touch', 'pointerId':8})
        after_hold = flow.input_value()
        assert float(after_hold.replace(',', '.')) > 1.1, after_hold
        p.wait_for_timeout(500)
        expect(flow).to_have_value(after_hold)
        fresh.close()

        # Upgrade the real v7 build at the same address, without resetting storage.
        current = 0
        ctx = b.new_context(**device)
        p = page_in(ctx)
        expected = {'age': 53, 'height': 176, 'weight': 76}
        for k, value in expected.items():
            fields(p, k)[0].fill(str(value))
        p.evaluate("""async () => {
          localStorage.setItem('anesth_notes', 'Тестовая заметка');
          await (await caches.open('fixture-sibling-worker')).put('/other', new Response('keep'));
          window.oldWorker = navigator.serviceWorker.controller;
        }""")
        current = 1
        p.evaluate('navigator.serviceWorker.ready.then(r => r.update())')
        p.wait_for_function("navigator.serviceWorker.controller && navigator.serviceWorker.controller !== oldWorker")
        p.wait_for_function("caches.keys().then(keys => keys.includes('anesth-calc-v8') && !keys.includes('anesth-calc-v7'))")
        p.reload()
        for k, value in expected.items():
            inp, plus, _ = fields(p, k)
            expect(inp).to_have_value(str(value))
            plus.tap()
            expect(inp).to_have_value(str(value + 1))
        assert p.evaluate("localStorage.getItem('anesth_notes')") == 'Тестовая заметка'
        assert p.evaluate("caches.open('fixture-sibling-worker').then(c=>c.match('/other')).then(r=>r.text())") == 'keep'

        server.shutdown()
        server.server_close()
        p.close()
        p = page_in(ctx)
        for k, value in expected.items():
            inp, _, minus = fields(p, k)
            expect(inp).to_have_value(str(value + 1))
            minus.tap()
            expect(inp).to_have_value(str(value))
        p.reload()
        for k, value in expected.items():
            expect(fields(p, k)[0]).to_have_value(str(value))
        assert not errors, errors
        print('Calc patient controls: single/rapid tap, long hold, missing release, Enter/Space, age in months, bounds, other controls, v7 upgrade with data and sibling cache intact, offline reopen and edits: OK')
finally:
    server.shutdown()
