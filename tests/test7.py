# Stryd: the FIT file made for PowerCenter "Upload Run" (needs: pip install fitdecode)
import io,os
import fitdecode
from playwright.sync_api import sync_playwright
HERE=os.path.dirname(os.path.abspath(__file__));OUT=os.path.join(HERE,'out');os.makedirs(OUT,exist_ok=True)
URL='file://'+os.path.join(os.path.dirname(HERE),os.environ.get('TM_FILE','index.html'))
def check(c,what):print(('PASS ' if c else 'FAIL ')+what,flush=True)
SEED='''async()=>{
 const at=Date.UTC(2026,11,27,10,0,0)+400,pts=[];let d=0;
 for(let i=0;i<600;i++){const gap=i>=400?60:0,spd=i<300?8:12;d+=spd/3.6;
  pts.push({t:i,at:at+(i+gap)*1000,hr:i<5?null:130+(i>=300?20:0),a1:null,pw:i<300?180:250,pct:null,ss:spd,sp:spd,spd,dist:d,inc:0})}
 const base={dur:660,dist:d,avgW:215,avgHr:140,up:null,cp:255,lo:65,hi:80,plan:null};
 const put=r=>new Promise((ok,no)=>{const q=indexedDB.open('treadmill',1);q.onupgradeneeded=()=>q.result.createObjectStore('sessions',{keyPath:'id'});q.onsuccess=()=>{const t=q.result.transaction('sessions','readwrite');t.objectStore('sessions').put(r);t.oncomplete=()=>{q.result.close();ok()}};q.onerror=no});
 await put({...base,id:at,start:at,name:'Threshold 3x8',pts,laps:[{at:at,i:0,text:'Easy'},{at:at+300000,i:1,text:'Threshold'}]});
 await put({...base,id:at-9e7,start:at-9e7,name:'No power',pts:pts.map(p=>({...p,at:p.at-9e7,pw:null})),laps:[]});
}'''
with sync_playwright() as p:
    b=p.chromium.launch();ctx=b.new_context(viewport={'width':1180,'height':820},device_scale_factor=2,accept_downloads=True,timezone_id='Asia/Bangkok')
    pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.goto(URL);pg.evaluate(SEED);pg.reload();pg.click('[data-view=hist]')
    row=pg.locator('.hrow',has_text='Threshold');row.wait_for()
    with pg.expect_download() as dl:row.locator('[data-a=st]').click()
    f=dl.value;check(f.suggested_filename=='Treadmill_2026-12-27_1700.fit','file name has the local start time: '+f.suggested_filename)
    raw=open(f.path(),'rb').read()
    M={}
    with fitdecode.FitReader(io.BytesIO(raw),check_crc=fitdecode.CrcCheck.RAISE,error_handling=fitdecode.ErrorHandling.RAISE) as fr:
        for m in fr:
            if m.frame_type==fitdecode.FIT_FRAME_DATA:M.setdefault(m.name,[]).append({x.name:x.value for x in m.fields})
    R,L,S=M['record'],M['lap'],M['session'][0]
    check(M['file_id'][0]['type']=='activity','valid FIT activity, CRC ok')
    check(len(R)==600,'one record per second: %d'%len(R))
    check(R[0]['power']==180 and R[-1]['power']==250,'power in every record')
    check(R[0]['heart_rate'] is None and R[-1]['heart_rate']==150,'HR, empty where the strap was silent')
    sp=R[-1].get('enhanced_speed') or R[-1].get('speed');check(abs(sp-12/3.6)<.01,'speed in m/s: %s'%sp)
    check(S['sport']=='running' and S['sub_sport']=='treadmill','running / treadmill')
    check(abs(S['total_distance']-(300*8/3.6+300*12/3.6))<3,'distance %.1f m'%S['total_distance'])
    check(S['total_timer_time']==600 and S['total_elapsed_time']==660,'pause left out of the timer')
    check(len(L)==2 and [x['avg_power'] for x in L]==[180,250],'a lap per plan step: %s'%[x['avg_power'] for x in L])
    check(abs(sum(x['total_distance'] for x in L)-S['total_distance'])<.1,'laps add up to the session')
    check(row.locator('.stn a').get_attribute('href')=='https://www.stryd.com/powercenter','next steps with the PowerCenter link')
    pg.screenshot(path=OUT+'/stryd-hist.png')
    no=pg.locator('.hrow',has_text='No power');no.locator('[data-a=st]').click();pg.wait_for_timeout(300)
    check(no.locator('.stn').count()==0,'a run without power is refused')
    row.locator('[data-a=sum]').click();pg.wait_for_timeout(500)
    with pg.expect_download():pg.click('#bSumSt')
    check(pg.locator('#sumCard .stn').count()==1 and pg.locator('.stn').count()==1,'button in the summary works too')
    pg.evaluate("()=>{navigator.canShare=()=>true;navigator.share=async o=>{window.__sh=o.files[0].name}}")
    pg.click('#bSumSt');pg.wait_for_timeout(300);check(pg.evaluate("window.__sh||''").endswith('.fit'),'share sheet gets the FIT')
    pg.evaluate("()=>{document.querySelectorAll('.stn').forEach(x=>x.remove());navigator.share=async()=>{throw new DOMException('x','AbortError')}}")
    pg.click('#bSumSt');pg.wait_for_timeout(300);check(pg.locator('.stn').count()==0,'closing the share sheet shows nothing')
    pg.set_viewport_size({'width':390,'height':844});pg.click('[data-view=hist]')
    pg.evaluate("()=>{delete navigator.share;navigator.canShare=()=>false}");row.locator('[data-a=st]').click();pg.wait_for_timeout(300);row.scroll_into_view_if_needed();pg.screenshot(path=OUT+'/stryd-phone.png')
    check(pg.evaluate("document.documentElement.scrollWidth<=innerWidth"),'phone: no sideways scroll')
    check(not errs,'no page errors %s'%errs);b.close()
