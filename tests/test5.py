# VO2max: estimate in the session summary, shared log, automatic update from intervals.icu (synthetic athlete, true value 45)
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
 if(/intervals\\.icu/.test(u)&&(!o||!o.method||o.method==='GET')){const m=u.match(/activity\\/([^/]+)\\/streams/);if(m){window.__reads.push(m[1]);return ok(D.S[m[1]]||[])}if(window.__net)return Promise.reject(new TypeError('Failed to fetch'));if(/athlete\\/0$/.test(u)){window.__reads.push('settings');return ok(window.__ath||D.J)}if(/\\/wellness/.test(u))return ok(D.W);if(/\\/activities\\?oldest/.test(u))return ok(D.A)}
 return real(u,o)}}"""%json.dumps({'A':A,'S':S,'W':W,'J':{'icu_weight':KG,'sportSettings':[{'types':['Ride','VirtualRide'],'max_hr':HM},{'types':['Run'],'max_hr':HM},{'types':['Swim'],'max_hr':200}]}})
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
        # no network at first: nothing breaks, the reason is shown
        E("window.__net=true");E("document.getElementById('bEnd').click()");T(1500)
        s=E("document.getElementById('sumBody').textContent")
        check('VO₂max' in s and 'ยังไม่มีน้ำหนักตัว' in s,'summary says weight is missing before the first update')
        check('ต่อ intervals.icu ไม่ได้' in P('.vm'),'offline: says so and keeps what is stored')
        # opening the page updates by itself; max HR missing for running -> highest rate really recorded
        E("window.__net=false;window.__ath={icu_weight:%d,sportSettings:[{types:['Ride'],max_hr:%d}]}"%(KG,HM))
        pg.click('.tabs [data-view=setup]');pg.clock.fast_forward(11*60*1000);pg.click('.tabs [data-view=hist]')
        for _ in range(80):
            T(200)
            if 'อัปเดตแล้ว' in P('.vm'): break
        c=json.loads(E("localStorage.vo2_cfg"));print(P('.vm'),c)
        check(c['run']==HM and c['rest']==HR and c['kg']==KG,'no button needed; HRmax falls back to recorded data without the lone strap spike')
        check('เพิ่ม 16' in P('.vm'),'16 sessions added')
        check('"src":"tm"' in E("localStorage.vo2_log"),'the treadmill session is in the shared log')
        v=[float(x) for x in re.findall(r'(\d\d\.\d)±',P('.vs'))]
        check(len(v)==2 and abs(v[0]-45)<1.2 and v[1]>43,f'bike within 1.2 of the true 45, run includes the simulated session: {v}')
        # within 10 minutes: no new requests; afterwards settings again but no recording is read twice
        n=E("window.__reads.length");pg.click('.tabs [data-view=setup]');pg.click('.tabs [data-view=hist]');T(1500)
        check(E("window.__reads.length")==n,'opening again within 10 min asks nothing')
        pg.clock.fast_forward(11*60*1000);pg.click('.tabs [data-view=setup]');pg.click('.tabs [data-view=hist]');T(2500)
        new=E("window.__reads.slice(%d)"%n);check(new.count('settings')==1 and len(new)<=2,f'later: settings plus nothing already read {new}')
        # HRmax changed in intervals.icu arrives here
        E("window.__ath=null");pg.click('#vo2p [data-a=fill]');T(2500)
        pg.click('#histList [data-a=sum]');T(600)
        s=E("document.getElementById('sumBody').textContent");check('แนวโน้มวิ่ง' in s,'summary shows the value and the trend')
        E("document.getElementById('sumCard').scrollIntoView()");T(600);pg.screenshot(path=f'{OUT}/v-{tag}-summary.png')
        E("document.getElementById('vo2Card').scrollIntoView()");T(300);pg.screenshot(path=f'{OUT}/v-{tag}-progress.png')
        E("(()=>{const i=document.querySelector('#vo2p [data-c=run]');i.value='195';i.onchange()})()");T(300)
        v2=[float(x) for x in re.findall(r'(\d\d\.\d)±',P('.vs'))];check(v2[1]>v[1]+1,f'a higher HRmax recalculates the whole history: run {v[1]} -> {v2[1]}')
        E("document.querySelector('#vo2p [data-a=fill]').click()");T(2500)
        check(json.loads(E("localStorage.vo2_cfg"))['run']==195,'a value typed here survives an update')
        E("document.querySelector('#vo2p [data-a=icu]').click()");T(2500)
        check(json.loads(E("localStorage.vo2_cfg"))['run']==HM and not E("!!document.querySelector('#vo2p [data-a=icu]')"),'back to the intervals.icu value')
        check(E("document.documentElement.scrollWidth<=innerWidth"),'no sideways scroll');check(not errs,f'no page errors {errs}')
        ctx.close()
    b.close()
print('FAILED' if fails else 'ALL PASS',fails)
