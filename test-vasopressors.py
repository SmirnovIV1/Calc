"""Mobile/integration test (fictional inputs only). ICU_WEBKIT=/path/to/pw_run.sh python test-vasopressors.py."""
import os
import subprocess
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).parent
files=['index.html','sw.js','manifest.webmanifest','apple-touch-icon.png','icon-192.png','icon-512.png']
old={p:subprocess.check_output(['git','show','ea221d1:'+p],cwd=ROOT) for p in files}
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
      const lx=JSON.parse(localStorage.getItem('anesth_state_v2'));lx.weight=78;lx.tab='dose';
      localStorage.setItem('anesth_state_v2',JSON.stringify(lx));
      localStorage.setItem('anesth_notes','Учебная заметка не должна измениться');
      localStorage.setItem('anesth_pts_v1',JSON.stringify([{id:1,name:'Учебный пациент',sub:'',S:{weight:78},log:{entries:[]}}]));
      return caches.open('fixture-sibling-worker').then(c=>c.put('/unrelated',new Response('keep')));
    }""")
    p.evaluate('window.oldCalcController = navigator.serviceWorker.controller')
    current=new
    p.evaluate('navigator.serviceWorker.ready.then(r=>r.update())')
    p.wait_for_function("caches.keys().then(keys=>keys.includes('anesth-calc-v7')&&!keys.includes('anesth-calc-v6'))")
    p.wait_for_function('navigator.serviceWorker.controller && navigator.serviceWorker.controller !== window.oldCalcController')
    p.goto(url)
    assert p.evaluate("caches.open('fixture-sibling-worker').then(c=>c.match('/unrelated')).then(r=>r.text())")=='keep'
    assert p.evaluate("JSON.parse(localStorage.getItem('anesth_pts_v1'))[0].name")=='Учебный пациент'
    assert p.evaluate("localStorage.getItem('anesth_notes')")=='Учебная заметка не должна измениться'
    expect(p.locator('#pt-1')).to_contain_text('78 кг')
    expect(p.locator('#p-patient')).to_have_class('panel on')
    p.locator('#nav [data-tab=dose]').click()
    p.locator('#seg-dose [data-v=bolus]').click();expect(p.locator('#dl-bolus')).to_contain_text('Индукция')
    p.locator('#seg-dose [data-v=em]').click();expect(p.locator('#dl-em')).to_contain_text('Препараты')
    p.locator('#seg-dose [data-v=log]').click();expect(p.locator('#d-log')).to_contain_text('Время анестезии')
    assert p.locator('#seg-dose button').evaluate_all("(buttons)=>buttons.map(b=>b.dataset.v)")==['vaso','bolus','em','log']
    p.locator('#seg-dose [data-v=vaso]').click()
    p.select_option('#vs-drug','ne')
    weight=p.locator('#vs-weight')
    dose=p.locator('#vs-dose')
    rate=p.locator('#vs-rate')
    expect(weight).to_have_value('78')
    expect(p.locator('#vs-weight-from')).to_contain_text('Из раздела')
    expect(rate).to_be_editable();expect(dose).to_be_editable()
    expect(p.locator('#vs-direction')).to_have_count(0)
    p.fill('#vs-amount','8');p.fill('#vs-volume','64');dose.fill('0,125')
    expect(rate).to_have_value('4,68')
    rate.focus()
    weight.fill('80');expect(rate).to_have_value('4,8');expect(dose).to_have_value('0,125')
    expect(p.locator('#vs-dose-role')).to_contain_text('Ввод')
    expect(p.locator('#pt-1')).to_contain_text('78 кг')
    expect(p.locator('#vs-weight-from')).to_contain_text('только для вазопрессоров')
    assert p.evaluate("JSON.parse(localStorage.getItem('anesth_state_v2')).weight")==78
    p.locator('#seg-dose [data-v=bolus]').click()
    expect(p.locator('#d-mass')).to_contain_text('78,0 кг')
    p.locator('#seg-dose [data-v=vaso]').click()
    expect(weight).to_have_value('80')
    p.locator('#vs-weight-copy').click()
    expect(weight).to_have_value('78');expect(rate).to_have_value('4,68')
    p.set_viewport_size({'width':320,'height':700})
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert p.locator('#seg-dose button').evaluate_all('(buttons)=>buttons.every(b=>b.scrollWidth<=b.clientWidth)')
    p.set_viewport_size({'width':390,'height':844})
    if os.getenv('CALC_SCREENSHOT'):
        p.set_viewport_size({'width':390,'height':1050})
        p.evaluate('window.scrollTo(0,0)')
        box=p.locator('#vs-result').bounding_box();nav=p.locator('.nav').bounding_box()
        assert box['y']+box['height']<nav['y'],(box,nav)
        p.screenshot(path=os.environ['CALC_SCREENSHOT'],animations='disabled')
        p.set_viewport_size({'width':390,'height':844})
    weight.fill('7,5');expect(rate).to_have_value('0,45')
    p.locator('#nav [data-tab=patient]').click()
    p.fill('#i-weight','80')
    p.locator('#nav [data-tab=dose]').click()
    expect(weight).to_have_value('80');expect(rate).to_have_value('4,8')
    rate.press('End');rate.press('Backspace')
    expect(rate).to_have_value('4,');expect(dose).to_have_value('')
    rate.press('8');expect(rate).to_have_value('4,8');expect(dose).to_have_value('0,125')
    expect(p.locator('#vs-rate-role')).to_contain_text('Ввод')
    expect(p.locator('#vs-dose-role')).to_contain_text('Расчёт')
    rate.fill('4,8123456789');expect(dose).to_have_value('0,1253215')
    p.fill('#vs-volume','32')
    expect(rate).to_have_value('4,8123456789');expect(dose).to_have_value('0,250643')
    p.fill('#vs-volume','64')
    rate.fill('');expect(dose).to_have_value('')
    rate.fill('4,8');expect(dose).to_have_value('0,125')
    dose.fill('0,25');expect(rate).to_have_value('9,6')
    rate.fill('4,8');expect(dose).to_have_value('0,125')
    weight.fill('');expect(dose).to_have_value('')
    weight.fill('0');expect(dose).to_have_value('')
    weight.fill('83x');expect(dose).to_have_value('')
    p.locator('#vs-weight-copy').click();expect(dose).to_have_value('0,125')
    p.locator('#nav [data-tab=patient]').click()
    p.fill('#i-weight','x')
    p.locator('#nav [data-tab=dose]').click()
    expect(weight).to_have_value('');expect(dose).to_have_value('')
    weight.fill('80');expect(dose).to_have_value('0,125')
    p.select_option('#vs-units','min')
    expect(weight).to_be_hidden()
    rate.fill('4.8');expect(dose).to_have_value('10')
    p.select_option('#vs-drug','vaso');expect(weight).to_be_hidden()
    p.select_option('#vs-prep','conc');p.fill('#vs-conc','0,5');rate.fill('3,6')
    expect(dose).to_have_value('0,03')
    p.select_option('#vs-units','hr')
    dose.fill('1,8');expect(rate).to_have_value('3,6')
    for invalid in ['-1','1,5,5','1e3','1 2']:
        dose.fill(invalid);expect(rate).to_have_value('')
        expect(dose).to_have_attribute('aria-invalid','true')
    dose.fill('0');expect(rate).to_have_value('0')
    p.click('#vs-clear');expect(p.locator('#vs-drug')).to_have_value('')
    fresh=b.new_context(**pw.devices['iPhone 13'])
    fresh_page=fresh.new_page()
    fresh_page.goto(url)
    expect(fresh_page.locator('#p-patient')).to_have_class('panel on')
    fresh.close()
    assert p.evaluate("JSON.parse(localStorage.getItem('anesth_state_v2')).tab")== 'dose'
    server.shutdown();server.server_close()
    p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.goto(url)
    expect(p.locator('#p-patient')).to_have_class('panel on')
    p.locator('#nav [data-tab=dose]').click()
    p.locator('#seg-dose [data-v=vaso]').click();p.select_option('#vs-drug','vaso')
    p.fill('#vs-amount','25');p.fill('#vs-volume','50');p.fill('#vs-dose','0,03')
    expect(p.locator('#vs-rate')).to_have_value('3,6')
    assert not errors,errors
    print('Calc mobile WebKit: two-way dose, absolute units, fixed vasopressin, guards, clear, saved notes/patient, sibling cache, fresh / upgraded / offline patient tab startup, navigation and same-address update OK')
finally:
 server.shutdown()
