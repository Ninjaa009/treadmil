# Stryd form metrics (packet, storage, FIT, TCX fallback, missing permission) and the tiles page (needs: pip install fitdecode)
import io,json,os,time
import fitdecode
HERE=os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE,'run_test.py')).read().split("log = []")[0])
def check(c,what):print(('PASS ' if c else 'FAIL ')+what,flush=True)
def open_page(p,vp,mob=False,pre=''):
    b=p.chromium.launch();ctx=b.new_context(viewport=vp,device_scale_factor=2,is_mobile=mob,has_touch=mob)
    pg=ctx.new_page();pg.errs=[];pg.on('pageerror',lambda e:pg.errs.append(str(e)))
    pg.clock.install(time=1796904000)
    pg.add_init_script("window.__plan=%s;localStorage.setItem('tm-icu-key','K');"%json.dumps(plan)+SIM+pre)
    pg.goto(URL);pg.clock.run_for(1500);return b,pg
def until(pg,js):                      # file reads finish in real time, the page runs on a fake clock
    for _ in range(100):
        pg.clock.run_for(200)
        if pg.evaluate(js):return
        time.sleep(.05)
def connect(pg):
    for k in ['cTm','cSt','cHr']:pg.click(f'#chk button[data-k={k}]');pg.clock.run_for(900)
val=lambda pg,k:pg.locator(f'#tiles [data-t={k}] b').text_content()
ids=lambda pg:pg.evaluate("[...document.querySelectorAll('#tiles .tl')].map(e=>e.dataset.t)")
with sync_playwright() as p:
    b,pg=open_page(p,{'width':1180,'height':820});T=pg.clock.run_for;E=pg.evaluate
    connect(pg);T(1500)
    k=E("document.querySelector('#kSt small').textContent");check('ครบทุกค่า' in k and '87%' in k,'checklist: '+k)
    pg.click('#mAuto');pg.click('#bGoRun');T(300);pg.click('#bTiles');T(300);pg.screenshot(path=OUT+'/tiles-idle.png')
    check(val(pg,'gct')=='–','standing still: zeros from the pod shown as no value, got '+val(pg,'gct'))
    pg.click('#bWkPlay');T(70000)
    v={k:val(pg,k) for k in ids(pg)};print(v)
    spd=E("window.__sim.spd*window.__sim.kTrue");check(abs(int(v['cad'])-2*round(76+spd*.9))<=2,'cadence in steps per minute: '+v['cad'])
    check(abs(int(v['gct'])-(330-7*spd))<=2,'ground contact '+v['gct']);check(v['vo']=='7.2' and v['lss']=='11.4','oscillation and stiffness scaled')
    box=E("(()=>{const r=id=>document.querySelector(id).getBoundingClientRect(),t=r('#tiles'),g=r('.ctl .go'),c=r('.ctl .pre');return[document.documentElement.scrollHeight<=innerHeight,t.bottom<=innerHeight,g.right<=t.left,c.bottom<=g.top]})()")
    check(all(box),'iPad: no scrolling, tiles inside the screen, buttons clear of them %s'%box)
    pg.screenshot(path=OUT+'/tiles-ipad.png')
    over=lambda:E("[...document.querySelectorAll('#tiles .tl b')].filter(b=>b.scrollWidth>b.clientWidth+1).map(b=>b.parentNode.dataset.t)")
    check(over()==[],'no number cut off %s'%over())
    # edit: remove, add, widen, drag
    pg.click('#tEdit');T(200);pg.click('#tiles [data-t=fp] .rm');T(100);check('fp' not in ids(pg),'✕ removes')
    pg.click('#tPick [data-add=ilr]');T(100);check(ids(pg)[-1]=='ilr','tap adds at the end');pg.screenshot(path=OUT+'/tiles-edit.png')
    pg.locator('#tiles [data-t=pw] small').click();T(100);check(E("document.querySelector('#tiles [data-t=pw]').classList.contains('w')"),'tap widens')
    a=pg.locator('#tiles [data-t=ilr]').bounding_box();c=pg.locator('#tiles [data-t=hr]').bounding_box()
    pg.mouse.move(a['x']+40,a['y']+40);pg.mouse.down();pg.mouse.move(c['x']+60,c['y']+40,steps=4);pg.mouse.up();T(100)
    check(ids(pg)[1]=='ilr','drag moves the tile: %s'%ids(pg));want=ids(pg)
    pg.click('#tEdit');T(1200);check(over()==[],'wide layout, no number cut off');pg.screenshot(path=OUT+'/tiles-custom.png')
    T(60000)
    # pod drops
    E("window.__sim.silent.sx=true");T(6000);check(val(pg,'gct')=='–' and val(pg,'pw')!='–','silent form channel goes blank, power stays');E("window.__sim.silent.sx=false")
    E("window.__drop('cSt',1)");T(9000);check(val(pg,'gct')!='–','form metrics return after a reconnect')
    E("document.querySelector('#bTiles').click()");T(300);pg.select_option('#selM','gct');T(2500);pg.screenshot(path=OUT+'/tiles-chart.png')
    check(E("document.querySelector('#chM svg').textContent").count('Ground contact')==1,'chart of a form metric')
    pg.click('#bTiles');T(300)
    pg.locator('#tEnd').dispatch_event('pointerdown');T(900);T(1500)
    check(E("document.body.classList.contains('v-hist')") and 'Ground contact' in E("document.getElementById('sumBody').textContent"),'end from the tiles page, summary has form metrics')
    pg.locator('#sumCard').screenshot(path=OUT+'/tiles-summary.png')
    pts=E("new Promise(r=>{const q=indexedDB.open('treadmill',1);q.onsuccess=()=>{const g=q.result.transaction('sessions').objectStore('sessions').getAll();g.onsuccess=()=>r(g.result[0].pts)}})")
    z=pts[-30];print(z);check(all(z.get(k) is not None for k in ['cad','sl','gct','vo','vr','fp','fpr','lss','ilr','duty','air','tmp','hum','alt','sp']),'every metric stored each second')
    pg.click('.hrow button[data-a=up]');until(pg,'window.__uploads.length>0');raw=bytes(E("window.__uploads[0]"));R=[];S=[]
    with fitdecode.FitReader(io.BytesIO(raw),check_crc=fitdecode.CrcCheck.RAISE,error_handling=fitdecode.ErrorHandling.RAISE) as fr:
        for m in fr:
            if m.frame_type==fitdecode.FIT_FRAME_DATA and m.name in('record','session'):(R if m.name=='record' else S).append({x.name:x.value for x in m.fields})
    r=R[-30];print(r)
    check(r['cadence']*2==z['cad'] and abs(r['stance_time']-z['gct'])<.1 and abs(r['vertical_oscillation']-z['vo']*10)<.1 and abs(r['step_length']-z['sl']*1000)<1,'FIT standard fields')
    check(r['Form Power']==z['fp'] and abs(r['Leg Spring Stiffness']-z['lss'])<.01 and r['Impact Loading Rate']==45 and r['Stryd Temperature']==27,'FIT Stryd fields')
    check(S[0]['avg_running_cadence' if 'avg_running_cadence' in S[0] else 'avg_cadence']>70 and S[0]['avg_stance_time']>200,'session averages')
    E("window.__sim.noFit=true");pg.click('.hrow button[data-a=up]');T(800);pg.click('.hrow button[data-a=up]');until(pg,'window.__uploads.length>1')
    u=E("window.__uploads.slice(-1)[0]");check(E("window.__refused||0")>=1 and isinstance(u,str) and '<ns3:RunCadence>' in u,'FIT refused: TCX with cadence instead')
    pg.reload();T(1500);pg.click('[data-view=run]');T(300);check(E("document.body.classList.contains('tiles')") and ids(pg)==want,'layout remembered')
    check(not pg.errs,'no page errors %s'%pg.errs);b.close()
    # every tile count fits
    b,pg=open_page(p,{'width':1180,'height':820},pre=";localStorage.setItem('tm-settings',JSON.stringify({tileView:true,tiles:JSON.parse(localStorage.getItem('n')||'[]')}));")
    T=pg.clock.run_for;E=pg.evaluate;allk=E("[...document.querySelectorAll('#tPick [data-add]')].map(b=>b.dataset.add)");bad=[]
    for n in [1,2,3,4,6,8,12,16,20,len(allk)]:
        E("a=>localStorage.setItem('n',JSON.stringify(a))",allk[:n]);pg.reload();T(1000);pg.click('[data-view=run]');T(1500)
        if E("(()=>{const g=document.querySelector('#tiles').getBoundingClientRect();return [...document.querySelectorAll('#tiles .tl')].reduce((a,t)=>{const r=t.getBoundingClientRect();return a+(r.width+1)*(r.height+1)},0)/(g.width*g.height)<.98})()"):bad.append('hole %d'%n)
        if not E("document.documentElement.scrollHeight<=innerHeight&&[...document.querySelectorAll('#tiles .tl')].every(t=>t.clientHeight>=60)"):bad.append(n)
    check(not bad,'1 to %d tiles all fit without scrolling %s'%(len(allk),bad));b.close()
    # pod permission missing (remembered device from the old version): power still works and the app says what to do
    b,pg=open_page(p,{'width':390,'height':844},True,';window.__sim.noSx=true;');T=pg.clock.run_for;E=pg.evaluate
    connect(pg);check('ตัด แล้ว ต่อ ใหม่' in E("document.querySelector('#kSt small').textContent"),'no permission: checklist says to reconnect')
    pg.tap('#bGoRun');T(200);pg.tap('#bTiles');pg.tap('#bWkPlay');T(30000);check(val(pg,'pw')!='–' and val(pg,'cad')!='–' and val(pg,'gct')=='–','power and cadence still come')
    check('Stryd' in E("document.getElementById('tMsg').textContent"),'tiles page says so too')
    E("window.__sim.noSx=false");pg.tap('#cSt');T(500);pg.tap('#cSt');T(3000);check(val(pg,'gct')!='–','picking the pod again brings them')
    pg.screenshot(path=OUT+'/tiles-phone.png');check(E("document.documentElement.scrollWidth<=innerWidth"),'phone: no sideways scroll')
    pg.tap('#tEdit');T(300);pg.screenshot(path=OUT+'/tiles-phone-edit.png');check(not pg.errs,'no page errors %s'%pg.errs);b.close()
