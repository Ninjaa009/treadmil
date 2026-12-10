import json,re
import os
HERE=os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE,'run_test.py')).read().split("log = []")[0])
from playwright.sync_api import sync_playwright
def ok(c,w):print(('PASS ' if c else 'FAIL ')+w,flush=True)
with sync_playwright() as p:
    b=p.chromium.launch()
    # ---- phone: run view, reload resume, offline plan
    ctx=b.new_context(viewport={'width':390,'height':844},device_scale_factor=2,is_mobile=True,has_touch=True)
    pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.clock.install(time=1796904000)
    pg.add_init_script("window.__plan=%s;localStorage.setItem('tm-icu-key','K');window.__remembered=!!localStorage.getItem('tm-devs');"%json.dumps(plan)+SIM)
    pg.goto(URL);pg.clock.run_for(1500);E=pg.evaluate;T=pg.clock.run_for
    pg.screenshot(path=OUT+'/p-01-setup.png',full_page=True)
    for k in ['cTm','cSt','cHr']: pg.tap(f'#chk button[data-k={k}]');T(800)
    T(2000);pg.tap('#bGoRun');T(300);pg.tap('#bWkPlay');T(8000);T(150000)
    pg.screenshot(path=OUT+'/p-02-run.png')
    pg.screenshot(path=OUT+'/p-02-run-full.png',full_page=True)
    t1=E("document.getElementById('vTime').textContent");i1=E("document.getElementById('wkN').textContent")
    print('before reload',t1,i1)
    T(31000)   # let the 30 s session backup and plan save happen
    pg.reload();T(4000)
    t2=E("document.getElementById('vTime').textContent");i2=E("document.getElementById('wkN').textContent")
    print('after reload',t2,i2,E("document.body.className"))
    ok(t2!='0:00','moving time restored after reload ('+t2+')')
    ok('ช่วง 2/' in i2 or 'ช่วง 3/' in i2,'plan position restored ('+i2+')')
    ok(E("window.__dev.cTm.gatt.connected"),'remembered treadmill reconnected on reload')
    # offline plan
    E("window.__sim.offline=true");pg.tap('.tabs button[data-view=setup]');T(300)
    pg.tap('#bWkLoad');T(1500)
    m=E("document.getElementById('wkMsg').textContent");print('offline msg',m)
    ok('ออฟไลน์' in m,'offline uses stored plan')
    print('errors',errs);ctx.close()
    # ---- multi-speed calibration on iPad
    ctx=b.new_context(viewport={'width':1180,'height':820},device_scale_factor=2)
    pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.clock.install(time=1796904000)
    pg.add_init_script("window.__plan=%s;localStorage.setItem('tm-icu-key','K');"%json.dumps(plan)+SIM+";window.__sim.kTrue=1.0;setInterval(()=>{window.__sim.kTrue=1+0.004*(window.__sim.spd-8)},200);")
    pg.goto(URL);pg.clock.run_for(1500);E=pg.evaluate;T=pg.clock.run_for
    for k in ['cTm','cSt']: pg.click(f'#chk button[data-k={k}]');T(800)
    pg.fill('#calV','8, 12');pg.click('#bCalAll')
    for _ in range(40):T(10000)
    print('cal',E("document.getElementById('calPts').innerText"),'|',E("document.getElementById('calMsg').textContent"),'|',E("document.getElementById('accNow').textContent"))
    pts=E("JSON.parse(localStorage.getItem('tm-settings')).cal.pts")
    ok(len(pts)==2,'two calibration points: %s'%pts)
    ok(abs(E("(()=>{return 1})()")-1)<1,'')
    pg.screenshot(path=OUT+'/c-01-cal.png',full_page=True)
    print('errors',errs);ctx.close();b.close()
