# VO2max: estimate in the session summary, shared log, set-up and backfill from intervals.icu (synthetic athlete, true value 45)
import json, os, re, math
HERE=os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE,'run_test.py')).read().split("log = []")[0])
from playwright.sync_api import sync_playwright
fails=[]
def check(c,what):
    print(('PASS ' if c else 'FAIL ')+what,flush=True)
    if not c: fails.append(what)
NOW=1796904000   # same fake clock as the other tests
KG,HM,HR=70,185,50
def synth(watts,secs,sport,true=45):
    t,w,hr=list(range(secs)),[],[];h=.2
    for i in t:
        vo=(10.8*watts/KG+7) if sport=='bike' else (11.5*watts/KG+3.5)
        h+=((vo-3.5)/(true-3.5)-h)/60;w.append(watts);hr.append(round(HR+(HM-HR)*h+2*math.sin(i/9)))
    return [{'type':'time','data':t},{'type':'watts','data':w},{'type':'heartrate','data':hr},{'type':'velocity_smooth','data':[2.8]*secs}]
A,S=[],{}
from datetime import datetime, timezone, timedelta
for k in range(16):
    sp='bike' if k%2 else 'run';i=f'a{k}';S[i]=synth(150 if sp=='bike' else 175,2400,sp)
    A.append({'id':i,'type':'VirtualRide' if sp=='bike' else 'Run','name':f'{sp} {k}','start_date':datetime.fromtimestamp(NOW-86400*(4+5*k),timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),'moving_time':2400,'elapsed_time':2400,'average_heartrate':140,'max_heartrate':HM-(k//2)%3,'icu_average_watts':150,'icu_weight':KG})
A.append({'id':'spike','type':'Run','name':'strap spike','start_date':A[3]['start_date'],'moving_time':2400,'elapsed_time':2400,'average_heartrate':140,'max_heartrate':209,'icu_average_watts':150,'icu_weight':KG})
A.append({'id':'strava','source':'STRAVA','start_date_local':'2026-12-01T10:00:00'})
W=[{'id':str(k),'restingHR':HR+(k%3)-1} for k in range(20)]
MOCK="""{const real=window.fetch;window.__reads=[];window.fetch=(u,o)=>{u=String(u);const D=%s;const ok=x=>Promise.resolve(new Response(JSON.stringify(x),{status:200}));
 if(/intervals\\.icu/.test(u)&&(!o||!o.method||o.method==='GET')){const m=u.match(/activity\\/([^/]+)\\/streams/);if(m){window.__reads.push(m[1]);return ok(D.S[m[1]]||[])}if(/\\/wellness/.test(u))return ok(D.W);if(/\\/activities\\?oldest/.test(u))return ok(D.A)}
 return real(u,o)}}"""%json.dumps({'A':A,'S':S,'W':W})
easy={"id":778,"name":"Easy 20′","type":"Run","workout_doc":{"ftp":255,"steps":[{"duration":1500,"_power":{"start":178,"end":190},"text":"Easy 72%"}]}}
with sync_playwright() as p:
    b=p.chromium.launch()
    for vp,scheme,tag in (((1180,820),'light','ipad'),((390,844),'dark','phone')):
        ctx=b.new_context(viewport={'width':vp[0],'height':vp[1]},device_scale_factor=2,color_scheme=scheme)
        pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        pg.clock.install(time=NOW)
        pg.add_init_script("window.__plan=%s;localStorage.setItem('tm-icu-key','K');"%json.dumps(easy)+SIM+MOCK)
        pg.goto(URL);T=pg.clock.run_for;E=pg.evaluate;T(1500)
        P=lambda s:E("document.querySelector('#vo2p %s').textContent"%s)
        for k in ['cTm','cSt','cHr']: pg.click(f'#chk button[data-k={k}]');T(800)
        pg.click('#mAuto');pg.click('#bGoRun');T(300);pg.click('#bWkPlay');T(25*60*1000)
        E("document.getElementById('bEnd').click()");T(1500)
        s=E("document.getElementById('sumBody').textContent")
        check('VO₂max' in s and 'ยังไม่มีน้ำหนักตัว' in s,'summary says weight is missing before set-up')
        check('ตั้งค่าและดึงประวัติ' in E("document.getElementById('vo2p').textContent"),'first use offers set-up')
        pg.click('#vo2p [data-a=fill]')
        for _ in range(60):
            T(200)
            if 'เพิ่ม' in P('.vm'): break
        c=json.loads(E("localStorage.vo2_cfg"));print(P('.vm'),c)
        check(c['run']==HM and c['rest']==HR and c['kg']==KG,'HRmax ignores the lone strap spike; resting HR and weight read')
        check('เพิ่ม 16' in P('.vm') or 'เพิ่ม 17' in P('.vm'),'16 sessions added')
        v=[float(x) for x in re.findall(r'(\d\d\.\d)±',P('.vs'))]
        check(len(v)==2 and all(abs(x-45)<1.2 for x in v),f'bike and run within 1.2 of the true 45: {v}')
        n=E("window.__reads.length");pg.click('#vo2p [data-a=fill]');T(1500)
        check(E("window.__reads.length")-n<=1,'second fill does not read the same sessions again')
        pg.click('.tabs [data-view=setup]');pg.click('.tabs [data-view=hist]');T(500)
        check('"src":"tm"' in E("localStorage.vo2_log"),'the treadmill session is in the shared log')
        pg.click('#histList [data-a=sum]');T(600)
        s=E("document.getElementById('sumBody').textContent");check('แนวโน้มวิ่ง' in s,'summary shows the value and the trend')
        E("document.getElementById('sumCard').scrollIntoView()");T(600);pg.screenshot(path=f'{OUT}/v-{tag}-summary.png')
        E("document.getElementById('vo2Card').scrollIntoView()");T(300);pg.screenshot(path=f'{OUT}/v-{tag}-progress.png')
        a=P('.vs b');pg.fill('#vo2p [data-c=run]','195',force=True) if E("document.querySelector('#vo2p details').open") else E("(()=>{const i=document.querySelector('#vo2p [data-c=run]');i.value='195';i.onchange()})()")
        pg.keyboard.press('Tab');T(300)
        v2=[float(x) for x in re.findall(r'(\d\d\.\d)±',P('.vs'))];check(v2[1]>v[1]+1,f'a higher HRmax recalculates the whole history: run {v[1]} -> {v2[1]}')
        check(E("document.documentElement.scrollWidth<=innerWidth"),'no sideways scroll');check(not errs,f'no page errors {errs}')
        ctx.close()
    b.close()
print('FAILED' if fails else 'ALL PASS',fails)
