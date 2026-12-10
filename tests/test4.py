# HR cap hysteresis: over the cap -> slow down; between cap-hys and cap -> hold (no speed-up); at or below cap-hys -> speed up again
import json, os
HERE=os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE,'run_test.py')).read().split("log = []")[0])
from playwright.sync_api import sync_playwright
fails=[]
def check(c,what):
    print(('PASS ' if c else 'FAIL ')+what,flush=True)
    if not c: fails.append(what)
easy={"id":778,"name":"Easy 20′","type":"Run","workout_doc":{"ftp":255,"steps":[{"duration":1200,"_power":{"start":178,"end":190},"text":"Easy 72%"}]}}
with sync_playwright() as p:
    b=p.chromium.launch();ctx=b.new_context(viewport={'width':1180,'height':820},device_scale_factor=2)
    pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.clock.install(time=1796904000)
    pg.add_init_script("window.__plan=%s;localStorage.setItem('tm-icu-key','K');"%json.dumps(easy)+SIM)
    pg.goto(URL);T=pg.clock.run_for;E=pg.evaluate;T(1500)
    for k in ['cTm','cSt','cHr']: pg.click(f'#chk button[data-k={k}]');T(800)
    pg.click('#mAuto');pg.click('#bGoRun');T(300);pg.click('#bWkPlay');T(120000)
    tg=lambda:E("window.__sim.tgt");al=lambda:E("document.getElementById('alert').textContent");cap=lambda:E("document.getElementById('vCap').textContent")
    v0=tg();print('settled',v0,E("document.getElementById('vPow').textContent"))
    E("window.__sim.hrFix=150");T(20000);v1=tg()
    check(v1<v0,f'over cap: slowed {v0} -> {v1}');check('เกิน cap' in al(),'alert: over cap')
    E("window.__sim.hrFix=142");T(1500);v2=tg();T(60000);v3=tg()
    check(v3<=v2,f'142 (between 140 and 144): no speed-up {v2} -> {v3}')
    check('ยังไม่ต่ำกว่า 140' in al(),'alert: waiting for HR ≤ 140 · '+al());check('รอ ≤140' in cap(),'HR tile: '+cap())
    pg.screenshot(path=OUT+'/h-01-held.png')
    E("document.getElementById('mAuto').click()");T(3000)
    check(tg()<=v3,f're-applying auto while held keeps speed ({tg()})')
    E("window.__sim.hrFix=139");T(60000);v4=tg()
    check(v4>v3,f'139: sped up again {v3} -> {v4}');check('140' not in al(),'alert cleared: '+repr(al()))
    # manual mode: hint must not suggest a speed-up while held
    E("document.getElementById('mManual').click()");E("document.querySelector('[data-p=\"7\"]').click()")
    E("window.__sim.hrFix=150");T(5000);E("window.__sim.hrFix=142");T(8000)
    h=E("[document.getElementById('wkHint').textContent,document.getElementById('wkHint').dataset.sug]")
    check('รอ HR' in h[0] and not h[1],f'manual hint while held: {h}')
    pg.screenshot(path=OUT+'/h-02-manual-held.png')
    E("window.__sim.hrFix=139");T(8000)
    h=E("[document.getElementById('wkHint').textContent,document.getElementById('wkHint').dataset.sug]")
    check("ต่ำกว่าเป้า — แตะเพื่อตั้ง" in h[0] and h[1],f'manual hint after release: {h}')
    check(any('เร่งได้' in x[1] for x in E("window.__said")),'voice: HR down, can speed up')
    # hard steps are never capped, so no hold there
    check(not errs,'no page errors '+str(errs))
print('FAILED',fails) if fails else print('ALL PASS')
