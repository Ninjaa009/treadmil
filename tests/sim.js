/* simulated treadmill (FTMS), Stryd (CPS+RSC) and H10 (HR+RR), intervals.icu, speech — for the test harness only */
(()=>{
const W=window;W.__said=[];W.__uploads=[];W.__errs=[];
W.addEventListener('error',e=>W.__errs.push(String(e.message)));
Object.defineProperty(W,'speechSynthesis',{configurable:true,value:{speak(u){if(u.text&&u.text.trim())W.__said.push([Date.now(),u.text])},cancel(){},getVoices(){return[]}}});
Object.defineProperty(W,'SpeechSynthesisUtterance',{configurable:true,writable:true,value:function(t){this.text=t}});
const SIM=W.__sim={run:false,spd:0,tgt:0,inc:0,dist:0,kTrue:1.04,hr:75,pw:0,fail:{},silent:{},offline:false};
const norm=u=>typeof u==='number'?u:String(u).startsWith('0000')?parseInt(String(u).slice(4,8),16):parseInt(String(u).slice(0,8),16);
function mkChar(onWrite,read){const l=[];return{value:null,addEventListener:(t,f)=>l.push(f),get nl(){return l.length},
  fire(bytes){this.value=new DataView(new Uint8Array(bytes).buffer);l.forEach(f=>f({target:this}))},
  startNotifications:async function(){return this},
  readValue:async()=>{if(read)return new DataView(new Uint8Array(read).buffer);throw new Error('no read')},
  writeValueWithResponse:async d=>{onWrite&&onWrite(Array.from(d))}}}
function mkDev(id,name,svcs){const ev={};const dev={id,name,
  gatt:{connected:false,
    connect:async()=>{await new Promise(r=>setTimeout(r,150));if(SIM.fail[id]>0){SIM.fail[id]--;throw new Error('connect failed')}dev.gatt.connected=true;return srv},
    disconnect(){if(!dev.gatt.connected)return;dev.gatt.connected=false;(ev.gattserverdisconnected||[]).forEach(f=>f({}))}},
  addEventListener(t,f){(ev[t]=ev[t]||[]).push(f)}};
  const srv={getPrimaryService:async u=>{const s=svcs[norm(u)];if(id==='dev-st'&&norm(u)===SXS&&SIM.noSx)throw Object.assign(new Error('Origin is not allowed'),{name:'SecurityError'});if(!s)throw new Error('no service');return{getCharacteristic:async c=>{const ch=s[norm(c)];if(!ch)throw new Error('no char');return ch}}}};
  return dev}
const td=mkChar(),fst=mkChar();
W.__cmds=[];
const cp=mkChar(a=>{const op=a[0];W.__cmds.push(a);if(SIM.mute===op)return;const no=SIM.deny===op;setTimeout(()=>cp.fire([0x80,op,no?4:1]),20);if(no)return;
  if(op===7&&!SIM.run)setTimeout(()=>{SIM.run=true;SIM.tgt=1.0},3000);
  if(op===2&&SIM.run)SIM.tgt=(a[1]|(a[2]<<8))/100;
  if(op===3)SIM.inc=((a[1]|(a[2]<<8))<<16>>16)/10;
  if(op===8){SIM.run=false;SIM.tgt=0}});
const tmDev=mkDev('dev-tm','KS-Treadmill',{0x1826:{0x2acd:td,0x2ad9:cp,0x2ad4:mkChar(null,[50,0,0x40,0x06,10,0]),0x2ad5:mkChar(null,[0,0,150,0,5,0]),0x2ada:fst}});
const pwc=mkChar(),rsc=mkChar(),sxc=mkChar();const SXS=0x7e78aa18,SXC=0x7e78aa19;
const stDev=mkDev('dev-st','Stryd',{0x1818:{0x2a63:pwc},0x1814:{0x2a53:rsc},0x180f:{0x2a19:mkChar(null,[87])},[SXS]:{[SXC]:sxc}});
const hrc=mkChar();
const hrDev=mkDev('dev-hr','Polar H10 A1B2',{0x180d:{0x2a37:hrc}});
W.__dev={cTm:tmDev,cSt:stDev,cHr:hrDev};W.__chars={td,cp,fst,pwc,rsc,hrc};
W.__drop=(id,fails)=>{SIM.fail[W.__dev[id].id]=fails||0;W.__dev[id].gatt.disconnect()};
const pick=o=>{if(o.acceptAllDevices)return stDev;const f=JSON.stringify(o.filters||[]);
  if(/1826|6182|"services":\[6182\]/.test(f)||f.includes(String(0x1826)))return tmDev;
  if(f.includes(String(0x1818))||f.includes('1818')||f.includes('Stryd'))return stDev;
  if(f.includes(String(0x180d))||f.includes('180d'))return hrDev;throw Object.assign(new Error('none'),{name:'NotFoundError'})};
navigator.bluetooth={requestDevice:async o=>pick(o),getDevices:async()=>W.__remembered?[tmDev,stDev,hrDev]:[]};
/* belt physics 0.5 km/h/s */
setInterval(()=>{if(SIM.run){const d=SIM.tgt-SIM.spd;SIM.spd+=Math.sign(d)*Math.min(Math.abs(d),0.05)}else SIM.spd=Math.max(0,SIM.spd-0.15);SIM.dist+=SIM.spd/3.6/10},100);
setInterval(()=>{if(!tmDev.gatt.connected||SIM.silent.cTm)return;const x=Math.round(SIM.spd*100),d=Math.round(SIM.dist),i=Math.round(SIM.inc*10)&0xffff;
  td.fire([0x0c,0,x&255,x>>8,d&255,(d>>8)&255,(d>>16)&255,i&255,i>>8,0,0])},500);
/* runner: power from true speed, HR lags power, RR noise gets whiter as intensity rises (so alpha1 falls) */
let p1=0,p2=0,p3=0,beatAcc=0;
const g=()=>{let s=0;for(let k=0;k<6;k++)s+=Math.random();return(s-3)/0.707};
setInterval(()=>{
  const v=SIM.spd*SIM.kTrue;SIM.pw=v>0.5?Math.round(21.5*v+0.8*SIM.inc*v+g()*4):0;
  const hrT=SIM.pw?60+0.4*SIM.pw:70;SIM.hr+=(hrT-SIM.hr)/30;if(SIM.hrFix!=null)SIM.hr=SIM.hrFix;
  if(stDev.gatt.connected&&!SIM.silent.cSt&&v>0.5){pwc.fire([0,0,SIM.pw&255,(SIM.pw>>8)&255]);const s=Math.round(v/3.6*256);rsc.fire([0,s&255,s>>8,Math.round(76+v*.9)])}
  /* form packets keep coming at rest, with zeros */
  if(stDev.gatt.connected&&!SIM.silent.sx){const on=v>0.5,le=(x,n)=>Array.from({length:n},(_,i)=>Math.round(x)>>(8*i)&255);
    sxc.fire([0x32,on?45:0,...le(103,2),...le(on?330-7*v:0,2),...le(on?72:0,2),...le(on?SIM.pw*.3:0,2),on?91:0,0,...le(-7612,4),...le(2741,2),...le(on?2:0,2)])}
  if(hrDev.gatt.connected&&!SIM.silent.cHr){
    const f=Math.min(1.1,SIM.pw/255),w=Math.max(0.05,Math.min(1,1.35-1.25*f)),base=60000/SIM.hr,amp=Math.max(6,30*(1.2-f));
    const rrs=[];beatAcc+=1000;
    while(beatAcc>base){p1=.995*p1+g()*.1;p2=.95*p2+g()*.3;p3=.7*p3+g()*.7;const pink=(p1+p2+p3)/1.2;const rr=base+amp*(w*pink+(1-w)*g());rrs.push(Math.round(rr/1000*1024));beatAcc-=base}
    const b=[0x10,Math.round(SIM.hr)];rrs.forEach(r=>{b.push(r&255,r>>8)});hrc.fire(b)}
},1000);
/* intervals.icu */
W.fetch=async(url,opt={})=>{url=String(url);if(SIM.offline)throw new TypeError('Failed to fetch');
  if(url.includes('/events'))return{ok:true,status:200,json:async()=>[W.__plan]};
  if(url.includes('/activities')&&opt.method==='POST'){if(SIM.noFit&&opt.body.get('file').name.endsWith('.fit')){W.__refused=(W.__refused||0)+1;return{ok:false,status:415,json:async()=>({})}}
    const fl=opt.body.get('file');W.__uploads.push(fl.name.endsWith('.fit')?Array.from(new Uint8Array(await fl.arrayBuffer())):await fl.text());return{ok:true,status:200,json:async()=>({id:'i'+W.__uploads.length})}}
  if(opt.method==='PUT')return{ok:true,status:200,json:async()=>({})};
  return{ok:false,status:404,json:async()=>({})}};
})();
