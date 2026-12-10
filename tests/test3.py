import json
import os
HERE=os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE,'run_test.py')).read().split("log = []")[0])
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch();ctx=b.new_context(viewport={'width':390,'height':844},device_scale_factor=2,is_mobile=True,has_touch=True)
    pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.clock.install(time=1796904000)
    pg.add_init_script("window.__plan=%s;localStorage.setItem('tm-icu-key','K');"%json.dumps(plan)+SIM)
    pg.goto(URL);pg.clock.run_for(1500);E=pg.evaluate;T=pg.clock.run_for
    for k in ['cTm','cSt','cHr']: pg.tap(f'#chk button[data-k={k}]');T(800)
    pg.tap('#bGoRun');T(300);pg.tap('#bWkPlay');T(8000)
    E("document.querySelector('[data-p=\"9\"]').click()");T(40000)
    print('hint',E("[document.getElementById('wkHint').textContent,document.getElementById('wkHint').dataset.sug,window.__sim.tgt]"))
    E("document.getElementById('wkHint').click()");T(15000)
    print('after tap',E("[document.getElementById('wkHint').textContent,window.__sim.tgt,document.getElementById('vPow').textContent]"))
    E("scrollTo(0,0)");T(300);pg.screenshot(path=OUT+'/p-03-run-top.png')
    print(E("[getComputedStyle(document.getElementById('wkHint')).display,document.getElementById('wkHint').outerHTML,document.getElementById('wkHint').getBoundingClientRect().height]"));print(errs)
