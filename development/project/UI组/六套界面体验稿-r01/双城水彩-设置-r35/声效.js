'use strict';
// “雾蓝” —— 新的本地音源。沿用旧事件键，以便搜索与设置索引保持一致。
// r35 逐条校准雾蓝音源。先补足轻敲声的电平，再由用户的主音量和界面音量共同衰减。
// 常用短音和较长乐句独立定标，不压缩动态，不改变频谱。源峰值预留至少 6 dB 叠加余量。
const makeupDB=Object.freeze({
 hover:14, page:12.5, ok:10.5, back:11, paper:11, close:11,
 choice:8.5, stamp:9.5, guide:9, save:8.5, gain:8, issue:9,
 finish:7.5, all:7.5
});
const uiVolumeOption=spec('界面音量');
uiVolumeOption.v=defaults['界面音量']=settings['界面音量']=80;
Object.assign(tones,{page:'切换分类',paper:'打开面板',close:'关闭面板'});
let soundContext=null,soundBus=null,fxNow=null,fxPending=0,fxArmed=false,lastHover=-Infinity,lastSwitch=-Infinity;
const soundBuffers=new Map();
function unlockSound(){
 if(!(window.AudioContext||window.webkitAudioContext))return false;
 if(!soundContext){
  try{
   soundContext=new (window.AudioContext||window.webkitAudioContext)({latencyHint:'interactive'});
   soundBus=soundContext.createGain();
   soundBus.connect(soundContext.destination)
  }catch(err){soundContext=null;return false}
 }
 if(soundContext.state==='suspended')soundContext.resume().catch(()=>{});
 return true
}
function getSample(key){
 if(soundBuffers.has(key))return soundBuffers.get(key);
 const bytes=atob(mistSounds[key]),buf=soundContext.createBuffer(1,bytes.length/2,32000),dst=buf.getChannelData(0);
 const scale=Math.pow(10,(makeupDB[key]??0)/20)/32768;
 for(let i=0;i<dst.length;i++){
  const raw=bytes.charCodeAt(i*2)|(bytes.charCodeAt(i*2+1)<<8);
  dst[i]=(raw<32768?raw:raw-65536)*scale
 }
 soundBuffers.set(key,buf);
 return buf
}
function playSample(key,level,done){
 if(!level||!mistSounds[key]||!unlockSound())return null;
 const voice=soundContext.createBufferSource(),trim=soundContext.createGain(),g=trim.gain;
 voice.buffer=getSample(key);voice.connect(trim);trim.connect(soundBus);
 let releasing=false,volume=level;
 g.value=level;
 const node={key,
  get volume(){return volume},
  set volume(v){
   if(releasing||v===volume)return;
   volume=v;
   g.setTargetAtTime(v,soundContext.currentTime,.007)
  },
  release(fade=.021){
   if(releasing)return;
   releasing=true;
   const now=soundContext.currentTime;
   if(g.cancelAndHoldAtTime)g.cancelAndHoldAtTime(now);
   else {const current=g.value;g.cancelScheduledValues(now);g.setValueAtTime(current,now)}
   g.linearRampToValueAtTime(0,now+fade);
   voice.stop(now+fade+.003)
  }
 };
 voice.onended=()=>{
  voice.disconnect();trim.disconnect();
  if(!releasing)done(node)
 };
 voice.start();return node
}
function canHear(){
 return !sessionMute&&!(val('窗口失焦时静音')&&(!document.hasFocus()||document.hidden))
}
function channelLevel(channel){
 if(!canHear()||muted['主音量']||muted[channel])return 0;
 let n=val('主音量')/100;
 if(channel!=='主音量')n*=val(channel)/100;
 if(channel.startsWith('角色'))n*=muted['语音音量']?0:val('语音音量')/100;
 return clamp(n,0,1)
}
function fxLevel(key){
 if(!val('操作音效')||(key==='hover'&&!val('悬停提示音')))return 0;
 return channelLevel('界面音量')*(key==='hover'?.8:1)
}
function fxStop(){
 clearTimeout(fxPending);
 if(fxNow){fxNow.release(fxNow.key==='hover'?.012:.021);fxNow=null}
}
function fxMix(){
 if(!fxNow)return;
 const vol=fxLevel(fxNow.key);
 if(!vol)fxStop();else fxNow.volume=vol*fxNow.attenuation
}
function fx(key){
 let vol=fxLevel(key);
 if(!vol||!fxArmed||playing||panel==='tones')return;
 if(key==='hover'&&fxNow)return;
 const now=performance.now();
 let attenuation=1;
 if(key==='page'){
  const delta=now-lastSwitch;
  if(delta<68)return;
  attenuation=delta<165?.68:delta<270?.84:1;
  lastSwitch=now;
 }
 fxStop();
 fxNow=playSample(key,vol*attenuation,n=>{if(fxNow===n)fxNow=null});
 if(fxNow)fxNow.attenuation=attenuation
}
function actionTone(id){
 const [k,s,t]=id.split(':');
 if(['sound','soundMute','hear','tones','mute','all','delta','bodyClick','noteType','replay','annotate'].includes(k))return '';
 if(k==='tab')return config===+s?'':'page';
 if(k==='choose'&&val(s)===+t)return '';
 if(k==='close')return 'close';
 if(['leave','home','quit','prevLeaf'].includes(k))return 'back';
 if(['device','result','next','previous','reached'].includes(k))return 'page';
 if(['reset','resetAll','switch','progress'].includes(k))return 'issue';
 if(['help','motion','exitMenu','list','key','exact','try','chapter'].includes(k))return 'paper';
 return 'ok'
}
function handle(id){
 clearTimeout(fxPending);
 const key=actionTone(id);
 dispatchAction(id);
 if(key&&panel!=='tones')fx(key)
}
function primeSound(){
 clearTimeout(fxPending);fxArmed=true;
 if(val('操作音效')&&canHear())unlockSound();
 if(fxNow?.key==='hover')fxStop()
}
document.addEventListener('pointerdown',primeSound,true);
document.addEventListener('keydown',e=>{if(!e.repeat)primeSound()},true);
document.addEventListener('pointerover',e=>{
 if(!fxArmed||e.pointerType==='touch'||e.buttons||panel||trial||floatType||!fxLevel('hover'))return;
 const el=e.target.closest('.categories button:not(.on),.bookExit button,.pageTools button,.bookbody .pills button:not(.on),#app footer button');
 if(!el||el.contains(e.relatedTarget)||el.disabled)return;
 clearTimeout(fxPending);
 fxPending=setTimeout(()=>{
  if(!el.isConnected||!el.matches(':hover')||performance.now()-lastHover<280||panel||trial||floatType)return;
  lastHover=performance.now();fx('hover')
 },165)
});
document.addEventListener('visibilitychange',()=>mixVolume());
