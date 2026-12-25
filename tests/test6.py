# Belt safety: after any stop (safety key, console, app) the old speed is never sent again until the runner asks for it
import json, os
HERE=os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE,'run_test.py')).read().split("log = []")[0])
fails=[]
def check(c,what):
    print(('PASS ' if c else 'FAIL ')+what,flush=True)
    if not c: fails.append(what)
easy={"id":778,"name":"Easy 20′","type":"Run","workout_doc":{"ftp":255,"steps":[{"duration":1200,"_power":{"start":178,"end":190},"text":"Easy 72%"}]}}
with sync_playwright() as p:
    b=p.chromium.launch()
    def start(auto):
        pg=b.new_context(viewport={'width':1180,'height':820}).new_page();pg.clock.install(time=1796904000)
        pg.add_init_script("window.__plan=%s;localStorage.setItem('tm-icu-key','K');"%json.dumps(easy)+SIM)
        pg.goto(URL);T=pg.clock.run_for;E=pg.evaluate;T(1500)
        for k in ['cTm','cSt','cHr']: pg.click(f'#chk button[data-k={k}]');T(800)
        if auto: pg.click('#mAuto');pg.click('#bGoRun');T(300);pg.click('#bWkPlay');T(60000)
        else:
            pg.click('#bGoRun');T(300);tap(E,'[data-p="12"]');T(500);E("document.getElementById('bStart').click()");T(35000)
        return pg,T,E
    def tap(E,sel): E("s=>document.querySelector(s).click()",sel)
    sp=lambda E:round(E("__sim.spd"),1)
    speeds=lambda E:E("__cmds.filter(c=>c[0]===2).map(c=>(c[1]|c[2]<<8)/100)")
    clear=lambda E:E("__cmds.length=0")
    key=lambda E:E("__sim.run=false;__sim.tgt=0")
    console=lambda E:E("__sim.run=true;__sim.tgt=1")
    for auto in (False,True):
        m='auto' if auto else 'manual'
        for status in (False,True):
            pg,T,E=start(auto);v=sp(E);check(v>7,f'{m}: running at {v}')
            clear(E);key(E)
            if status:E("__chars.fst.fire([3])")
            T(20000);console(E);T(40000)
            check(sp(E)==1.0 and not speeds(E),f'{m}, safety key (status message {status}), Start on the console: belt stays at {sp(E)}, speeds sent {speeds(E)}')
            if auto:
                w=E("document.getElementById('warnBar').textContent");check('พักแผน' in w,'plan held and said so: '+w)
                if not status: pg.screenshot(path=OUT+'/s-01-held.png')
                tap(E,'#bWkPlay');T(30000);check(sp(E)>7,f'plan play resumes: {sp(E)}');check(E("document.getElementById('warnBar').hidden"),'warning gone')
            else:
                tap(E,'[data-p="8"]');T(20000);check(abs(sp(E)-8)<0.15,f'a new tap works: {sp(E)}')
            check(not E("__errs"),'no errors');pg.close()
        # speed tap right before STOP
        pg,T,E=start(auto);clear(E);tap(E,'[data-p="10"]');T(100);tap(E,'#bStop');T(20000)
        check(not speeds(E) and sp(E)==0,f'{m}: tap 10 then STOP: speeds sent {speeds(E)}');console(E);T(20000);check(sp(E)==1.0,f'{m}: still {sp(E)} after a console start')
        # app Pause, then Start in the app
        tap(E,'[data-p="9"]');T(20000);tap(E,'#bPause');T(15000);clear(E);tap(E,'#bStart');T(20000)
        check(not speeds(E) and sp(E)==1.0,f'{m}: Pause, Start: {sp(E)}');pg.close()
        # belt slowed at the console without any status message
        pg,T,E=start(auto);clear(E);E("__sim.tgt=5");T(30000)
        check(sp(E)==5.0 and not speeds(E),f'{m}: slowed at the console stays at {sp(E)}, sent {speeds(E)}');pg.close()
        # link lost, belt stopped meanwhile and started again
        pg,T,E=start(auto);clear(E);E("__drop('cTm',3)");key(E);T(1000);console(E);T(40000)
        check(E("__dev.cTm.gatt.connected") and sp(E)==1.0 and not speeds(E),f'{m}: stopped while the link was down: {sp(E)}, sent {speeds(E)}');pg.close()
        # plain drop and return: nothing is held
        pg,T,E=start(auto);v=sp(E);E("__drop('cTm',1)");T(8000);check(abs(sp(E)-v)<1 and E("document.getElementById('warnBar').hidden"),f'{m}: drop and return keeps running {v} -> {sp(E)}');pg.close()
    # STOP while the belt does not answer a speed command: must not wait for it
    pg,T,E=start(False);clear(E);E("__sim.mute=2");tap(E,'[data-p="10"]');T(400);tap(E,'#bStop');T(300)
    check(E("__cmds.some(c=>c[0]===8)"),f'STOP goes out at once: {E("__cmds")}');pg.close()
    # belt refuses STOP: three tries, then a warning
    pg,T,E=start(False);clear(E);E("__sim.deny=8");tap(E,'#bStop');T(1500)
    check(E("__cmds.filter(c=>c[0]===8).length")==3 and any('กุญแจนิรภัย' in x[1] for x in E("__said")),'refused STOP: 3 tries, told to use the safety key');pg.close()
    # STOP during the start countdown
    pg,T,E=start(False);tap(E,'#bStop');T(20000);tap(E,'[data-p="12"]');T(400);clear(E);tap(E,'#bStart');T(1000);tap(E,'#bStop');T(500);console(E);T(20000)
    check(not speeds(E),f'STOP in the countdown cancels the start: {speeds(E)}');pg.close()
    b.close()
print('FAILED',fails) if fails else print('ALL PASS')
