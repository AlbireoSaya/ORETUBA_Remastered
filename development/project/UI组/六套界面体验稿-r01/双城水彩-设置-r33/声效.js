'use strict';
// 操作提示和音量试听分轨。试听时停止操作声，避免影响音量判断。
const uiTones=new Map();
let fxNow=null,fxPending=0,lastHover=-Infinity,fxArmed=false;
function canHear(){
 return !sessionMute&&!(val('窗口失焦时静音')&&(!document.hasFocus()||document.hidden))
}
function fxLevel(key){
 if(!canHear()||!val('操作音效')||muted['主音量']||muted['界面音量'])return 0;
 if(key==='hover'&&!val('悬停提示音'))return 0;
 const gain=key==='hover'?.46:key==='page'?.86:1;
 return gain*val('主音量')*val('界面音量')/10000
}
function fxStop(){
 clearTimeout(fxPending);
 if(fxNow){fxNow.audio.pause();fxNow=null}
}
function fxMix(){
 if(!fxNow)return;
 const vol=fxLevel(fxNow.key);
 if(!vol)fxStop();else fxNow.audio.volume=vol
}
function fx(key){
 const vol=fxLevel(key);
 if(!vol||!fxArmed||playing||panel==='tones')return;
 if(key==='hover'&&fxNow&&!fxNow.audio.ended)return;
 fxStop();
 let a=uiTones.get(key);
 if(!a){
  a=new Audio('十二月来信-r08/sound/'+key+'.wav');
  a.preload='auto';uiTones.set(key,a);
  a.onended=()=>{if(fxNow?.audio===a)fxNow=null}
 }
 const token=fxNow={key,audio:a};
 a.currentTime=0;a.volume=vol;
 a.play().catch(err=>{
  if(fxNow===token)fxNow=null;
  if(err.name!=='AbortError'&&err.name!=='NotAllowedError')console.warn('未能播放界面音效',key)
 })
}
function actionTone(id){
 const [k,s,t]=id.split(':');
 if(['sound','soundMute','hear','tones','mute','all','delta','bodyClick','noteType','replay','annotate'].includes(k))return '';
 if(k==='tab')return config===+s?'':'page';
 if(k==='choose'&&val(s)===+t)return '';
 if(['leave','close','home','quit','prevLeaf'].includes(k))return 'back';
 if(['device','result','next','previous','reached'].includes(k))return 'page';
 if(['reset','resetAll','switch','progress'].includes(k))return 'issue';
 if(['help','motion','exitMenu','list','key','exact','try','chapter'].includes(k))return 'paper';
 return 'ok'
}
function handle(id){
 clearTimeout(fxPending);
 const key=actionTone(id);
 dispatchAction(id);
 if(key&&!panel?.includes('tones'))fx(key)
}
document.addEventListener('pointerdown',()=>{fxArmed=true;clearTimeout(fxPending)},true);
document.addEventListener('keydown',e=>{if(!e.repeat)fxArmed=true},true);
document.addEventListener('pointerover',e=>{
 if(!fxArmed||e.pointerType==='touch'||e.buttons||panel||trial||floatType||!fxLevel('hover'))return;
 const el=e.target.closest('.categories button:not(.on),.bookExit button,.pageTools button,.bookbody .pills button:not(.on),#app footer button');
 if(!el||el.contains(e.relatedTarget)||el.disabled)return;
 clearTimeout(fxPending);
 fxPending=setTimeout(()=>{
  if(!el.isConnected||!el.matches(':hover')||performance.now()-lastHover<130||panel||trial||floatType)return;
  lastHover=performance.now();fx('hover')
 },65)
});
document.addEventListener('visibilitychange',()=>mixVolume());
