"""Mobile/integration test (fictional inputs only). ICU_WEBKIT=/path/to/pw_run.sh python test-vasopressors.py."""
import os
import subprocess
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).parent
files=['index.html','sw.js','manifest.webmanifest','apple-touch-icon.png','icon-192.png','icon-512.png']
old={p:subprocess.check_output(['git','show','f5282a4:'+p],cwd=ROOT) for p in files}
new={p:(ROOT/p).read_bytes() for p in files}
current=old
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path=self.path.split('?')[0].removeprefix('/Calc/').lstrip('/') or 'index.html'
        if path not in current: return self.send_error(404)
        self.send_response(200)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Type',{'index.html':'text/html','sw.js':'application/javascript','manifest.webmanifest':'application/manifest+json'}.get(path,'image/png'))
        self.end_headers();self.wfile.write(current[path])
    def log_message(self,*_): pass
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
Thread(target=server.serve_forever,daemon=True).start()
try:
 with sync_playwright() as pw:
    engine=pw.webkit if os.getenv('ICU_WEBKIT') else pw.chromium
    b=engine.launch(executable_path=os.getenv('ICU_WEBKIT') or os.getenv('ICU_CHROMIUM'))
    ctx=b.new_context(**pw.devices['iPhone 13'])
    p=ctx.new_page();p.set_default_timeout(12000);errors=[];p.on('pageerror',lambda e: errors.append(str(e)))
    url=f'http://127.0.0.1:{server.server_port}/Calc/index.html'
    p.goto(url);p.wait_for_function('navigator.serviceWorker.controller')
    p.evaluate("""() => {
      const lx=JSON.parse(localStorage.getItem('anesth_state_v2'));lx.weight=80;lx.tab='dose';
      localStorage.setItem('anesth_state_v2',JSON.stringify(lx));
      localStorage.setItem('anesth_notes','Учебная заметка не должна измениться');
      localStorage.setItem('anesth_pts_v1',JSON.stringify([{id:1,name:'Учебный пациент',sub:'',S:{weight:80},log:{entries:[]}}]));
      return caches.open('fixture-sibling-worker').then(c=>c.put('/unrelated',new Response('keep')));
    }""")
    p.evaluate('window.oldCalcController = navigator.serviceWorker.controller')
    current=new
    p.evaluate('navigator.serviceWorker.ready.then(r=>r.update())')
    p.wait_for_function("caches.keys().then(keys=>keys.includes('anesth-calc-v5')&&!keys.includes('anesth-calc-v4'))")
    p.wait_for_function('navigator.serviceWorker.controller && navigator.serviceWorker.controller !== window.oldCalcController')
    p.goto(url)
    assert p.evaluate("caches.open('fixture-sibling-worker').then(c=>c.match('/unrelated')).then(r=>r.text())")=='keep'
    assert p.evaluate("JSON.parse(localStorage.getItem('anesth_pts_v1'))[0].name")=='Учебный пациент'
    assert p.evaluate("localStorage.getItem('anesth_notes')")=='Учебная заметка не должна измениться'
    expect(p.locator('#pt-1')).to_contain_text('80 кг')
    p.locator('#seg-dose [data-v=bolus]').click();expect(p.locator('#dl-bolus')).to_contain_text('Индукция')
    p.locator('#seg-dose [data-v=em]').click();expect(p.locator('#dl-em')).to_contain_text('Препараты')
    p.locator('#seg-dose [data-v=log]').click();expect(p.locator('#d-log')).to_contain_text('Время анестезии')
    assert p.locator('#seg-dose button').evaluate_all("(buttons)=>buttons.map(b=>b.dataset.v)")==['vaso','bolus','em','log']
    p.locator('#seg-dose [data-v=vaso]').click()
    p.select_option('#vs-drug','ne')
    p.fill('#vs-weight','80');p.fill('#vs-amount','8');p.fill('#vs-volume','64');p.fill('#vs-value','0,125')
    expect(p.locator('#vs-verified')).to_have_count(0)
    expect(p.locator('#vs-output')).to_have_text('4,8')
    p.fill('#vs-value','0,25');expect(p.locator('#vs-output')).to_have_text('9,6')
    p.fill('#vs-volume','');expect(p.locator('#vs-output')).to_have_count(0)
    p.fill('#vs-volume','64');p.fill('#vs-value','0,125')
    expect(p.locator('#vs-output')).to_have_text('4,8')
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    p.set_viewport_size({'width':320,'height':700})
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert p.locator('#vs-units').evaluate('(el)=>el.getBoundingClientRect().width > 115 && getComputedStyle(el).appearance==="none"')
    assert p.locator('#seg-dose button').evaluate_all('(buttons)=>buttons.every(b=>b.scrollWidth<=b.clientWidth)')
    p.set_viewport_size({'width':390,'height':844})
    if os.getenv('CALC_SCREENSHOT'):
        p.set_viewport_size({'width':390,'height':1050})
        p.evaluate('window.scrollTo(0,0)')
        box=p.locator('#vs-result').bounding_box()
        nav=p.locator('.nav').bounding_box()
        assert box['y']+box['height']<nav['y'],(box,nav)
        p.screenshot(path=os.environ['CALC_SCREENSHOT'],animations='disabled')
        p.set_viewport_size({'width':390,'height':844})
    p.locator('[data-vs-dir=dose]').click()
    expect(p.locator('#vs-value')).to_have_value('');expect(p.locator('#vs-output')).to_have_count(0)
    p.fill('#vs-value','4,8');expect(p.locator('#vs-output')).to_have_text('0,125')
    p.select_option('#vs-units','min')
    expect(p.locator('#vs-output')).to_have_count(0)
    expect(p.locator('#vs-weight')).to_be_hidden()
    p.fill('#vs-value','4.8');expect(p.locator('#vs-output')).to_have_text('10')
    p.select_option('#vs-drug','vaso')
    expect(p.locator('#vs-output')).to_have_count(0)
    expect(p.locator('#vs-amount')).to_have_value('');expect(p.locator('#vs-weight')).to_be_hidden()
    p.select_option('#vs-prep','conc')
    p.fill('#vs-conc','0,5');p.fill('#vs-value','3,6')
    expect(p.locator('#vs-output')).to_have_text('0,03')
    p.select_option('#vs-units','hr')
    p.locator('[data-vs-dir=rate]').click()
    p.fill('#vs-value','1,8');expect(p.locator('#vs-output')).to_have_text('3,6')
    for invalid in ['-1','1,5,5','1e3','1 2']:
        p.fill('#vs-value',invalid)
        expect(p.locator('#vs-output')).to_have_count(0)
        expect(p.locator('#vs-value')).to_have_attribute('aria-invalid','true')
    p.fill('#vs-value','0');expect(p.locator('#vs-output')).to_have_text('0')
    p.fill('#vs-conc','0');expect(p.locator('#vs-output')).to_have_count(0)
    p.click('#vs-clear');expect(p.locator('#vs-drug')).to_have_value('')
    p.select_option('#vs-drug','ne');p.select_option('#vs-prep','conc');p.select_option('#vs-conc-unit','mg')
    p.fill('#vs-conc','0,125');p.fill('#vs-weight','80');p.fill('#vs-value','0,125')
    expect(p.locator('#vs-output')).to_have_text('4,8')
    server.shutdown();server.server_close()
    p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.goto(url)
    p.locator('#seg-dose [data-v=vaso]').click();p.select_option('#vs-drug','vaso')
    p.fill('#vs-amount','25');p.fill('#vs-volume','50');p.fill('#vs-value','0,03')
    expect(p.locator('#vs-output')).to_have_text('3,6')
    assert not errors,errors
    print('Calc mobile WebKit: two-way dose, absolute units, fixed vasopressin, guards, clear, saved notes/patient, sibling cache, same-address update and offline OK')
finally:
 server.shutdown()
