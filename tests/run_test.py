import json, re, sys, time, os
HERE=os.path.dirname(os.path.abspath(__file__))
OUT=os.path.join(HERE,'out');os.makedirs(OUT,exist_ok=True)
from playwright.sync_api import sync_playwright

CP = 255
steps = []
for k, f in enumerate([0.55, 0.62, 0.68, 0.74, 0.80, 0.86, 0.92, 0.98]):
    w = round(CP * f)
    steps.append({"duration": 120, "_power": {"start": w - 6, "end": w + 6}, "text": f"Step {k+1} · {round(f*100)}%"})
steps.append({"duration": 120, "_power": {"start": 140, "end": 160}, "text": "Cool-down"})
plan = {"id": 777, "name": "Ramp test 8×2′", "type": "Run", "workout_doc": {"ftp": CP, "steps": steps}}
SIM = open(os.path.join(HERE,'sim.js')).read()
URL = 'file://'+os.path.join(os.path.dirname(HERE),os.environ.get('TM_FILE','index.html'))
log = []
def note(*a):
    s = ' '.join(str(x) for x in a); log.append(s); print(s, flush=True)

def check(cond, what):
    note(('PASS ' if cond else 'FAIL ') + what)

def run(vp, mob, tag):
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport=vp, device_scale_factor=2, is_mobile=mob, has_touch=mob)
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append('pageerror ' + str(e)))
        pg.on('console', lambda m: errs.append('console ' + m.text) if m.type == 'error' and 'fonts' not in m.text else None)
        pg.clock.install(time=1796904000)
        pg.add_init_script("window.__plan=%s;localStorage.setItem('tm-icu-key','K');" % json.dumps(plan) + SIM)
        pg.goto(URL); pg.clock.run_for(1500)
        T = lambda ms: pg.clock.run_for(ms)
        E = lambda js: pg.evaluate(js)
        shot = lambda n: pg.screenshot(path=f'{OUT}/t-{tag}-{n}.png')
        check(E("document.body.classList.contains('v-setup')"), 'opens on the setup view')
        shot('01-setup-empty')
        # connect from the checklist
        for k in ['cTm', 'cSt', 'cHr']:
            pg.click(f'#chk button[data-k={k}]'); T(800)
        T(3000)
        check(E("document.querySelectorAll('#chk li.ok').length") >= 4, 'checklist: devices + key + plan ok')
        check(E("$=id=>document.getElementById(id),document.getElementById('cTm').getAttribute('aria-label')").endswith('แล้ว'), 'chip aria label')
        shot('02-setup-ready')
        # auto mode, go run
        pg.click('#mAuto'); pg.click('#bGoRun'); T(500)
        check(E("document.body.classList.contains('v-run')"), 'run view')
        pg.click('#bWkPlay'); T(8000)
        check(E("window.__sim.run"), 'belt started from plan play')
        T(60000)
        shot('03-run-1min')
        st1 = E("({tgt:document.getElementById('wkTgt').textContent,pow:document.getElementById('vPow').textContent,gauge:document.getElementById('gauge').dataset.s,said:window.__said.map(x=>x[1])})")
        note('after 1 min', st1)
        check(any('เป้า' in s for s in st1['said']), 'voice announced the step with its target')
        # Stryd drop: 2 failed reconnects then success
        E("window.__drop('cSt',2)"); T(1200)
        warn = E("document.getElementById('warnBar').textContent")
        note('warnBar on drop:', warn)
        check('Stryd' in warn, 'warn bar shows Stryd dropped')
        check(E("document.getElementById('cSt').classList.contains('recon')"), 'chip shows reconnecting')
        T(9000)
        check(E("window.__dev.cSt.gatt.connected"), 'Stryd reconnected by itself')
        check(E("window.__chars.pwc.nl") == 1, 'power listener bound once after reconnect (nl=%s)' % E("window.__chars.pwc.nl"))
        check(E("document.getElementById('warnBar').hidden"), 'warn bar cleared')
        # HR goes silent
        E("window.__sim.silent.cHr=true"); T(7000)
        w2 = E("document.getElementById('warnBar').textContent")
        check('HR' in w2, 'stale HR warned: ' + w2)
        E("window.__sim.silent.cHr=false"); T(3000)
        # treadmill drop and back
        E("window.__drop('cTm',1)"); T(6000)
        check(E("window.__dev.cTm.gatt.connected"), 'treadmill reconnected by itself')
        check(E("window.__chars.td.nl") == 1, 'treadmill listener bound once')
        # adjust target
        before = E("document.getElementById('wkTgt').textContent")
        pg.click('#bAdjDn'); T(300)
        after = E("document.getElementById('wkTgt').textContent")
        note('adjust -5%:', before, '->', after)
        check(before != after, 'target changed with -5%')
        pg.click('#bAdjUp'); T(300)
        left0 = E("document.getElementById('wkLeft').textContent"); pg.click('#bExt'); T(300)
        note('+1 min:', left0, '->', E("document.getElementById('wkLeft').textContent"))
        # lock: speed button blocked, STOP still works later
        pg.click('#bLock'); T(300)
        tgt0 = E("window.__sim.tgt")
        pg.mouse.click(*center(pg, '[data-s="0.5"]')); T(1500)
        check(E("window.__sim.tgt") == tgt0, 'locked screen blocks speed buttons')
        # hold to unlock
        hold(pg, '#bLock', T)
        check(not E("document.body.classList.contains('locked')"), 'hold unlocks')
        # run long enough for alpha1 and VT1
        for _ in range(16):
            T(60000)
        shot('04-run-late')
        # reload mid-run: session and plan position resume
        tbefore = E("document.getElementById('vTime').textContent"); ibefore = E("document.getElementById('wkN').textContent")
        pg.evaluate("localStorage.setItem('tm-sess',JSON.stringify(window.__sessDump||null))")
        note('before reload', tbefore, ibefore)
        # end the session with hold
        T(200)
        hold(pg, '#bEnd', T); T(1500)
        check(E("document.body.classList.contains('v-hist')"), 'end jumps to history')
        check(not E("document.getElementById('sumCard').hidden"), 'summary shown')
        sumtxt = E("document.getElementById('sumBody').innerText")
        note('SUMMARY\n' + sumtxt[:1500])
        shot('05-summary')
        pg.screenshot(path=f'{OUT}/t-{tag}-05-summary-full.png', full_page=True)
        # upload from history
        pg.click('.hrow button[data-a=up]'); T(2000)
        ups = E("window.__uploads.length")
        check(ups == 1, 'uploaded once')
        if ups:
            tcx = E("window.__uploads[0]")
            if isinstance(tcx, list):   # draft: FIT, checked field by field in test8.py
                import io, fitdecode
                with fitdecode.FitReader(io.BytesIO(bytes(tcx)), check_crc=fitdecode.CrcCheck.RAISE) as fr:
                    kinds = [m.name for m in fr if m.frame_type == fitdecode.FIT_FRAME_DATA]
                check(kinds.count('lap') >= 9, 'FIT has a lap per plan step')
            else:
                note('TCX laps:', tcx.count('<Lap '), 'trackpoints:', tcx.count('<Trackpoint>'), 'notes:', re.findall(r'<Notes>([^<]*)</Notes>', tcx)[:12])
                check(tcx.count('<Lap ') >= 9, 'TCX has a lap per plan step')
        # delete needs hold
        n0 = E("document.querySelectorAll('.hrow').length")
        pg.click('.hrow button[data-a=del]'); T(800)
        check(E("document.querySelectorAll('.hrow').length") == n0, 'tap on delete does nothing')
        said = E("window.__said.map(x=>x[1])")
        note('VOICE (%d):' % len(said), said[:40])
        note('ERRORS', errs + E("window.__errs"))
        note('LOG', E("document.getElementById('log').textContent")[:2500])
        ctx.close(); b.close()

def center(pg, sel):
    pg.locator(sel).first.scroll_into_view_if_needed()
    bb = pg.locator(sel).first.bounding_box(); return bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2

def hold(pg, sel, T):
    x, y = center(pg, sel); pg.mouse.move(x, y); pg.mouse.down(); T(900); pg.mouse.up(); T(300)

run({'width': 1180, 'height': 820}, False, 'ipad')
open(os.path.join(OUT,'test-log.txt'), 'w').write('\n'.join(log))
