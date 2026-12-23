'use strict';
// r37 仅重做悬停音。其他音沿用 r36 的雾蓝音源与音量校准。
// r35 逐条校准雾蓝音源。先补足轻敲声的电平，再由用户的主音量和界面音量共同衰减。
// 常用短音和较长乐句独立定标，留出叠加余量。
const makeupDB=Object.freeze({
 page:12.5, ok:10.5, back:11, paper:11, close:11,
 choice:8.5, stamp:9.5, guide:9, save:8.5, gain:8, issue:9,
 finish:7.5, all:7.5
});
const uiVolumeOption=spec('界面音量');
uiVolumeOption.v=defaults['界面音量']=settings['界面音量']=80;
Object.assign(tones,{page:'切换分类',paper:'打开面板',close:'关闭面板'});
let soundContext=null,soundBus=null,fxNow=null,fxArmed=false,lastHover=-Infinity,lastSwitch=-Infinity;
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
// 解码时只处理一次。短音的前沿更圆，保持同一声音的最强 50 ms 平均能量。
function voiceEnvelope(signal,key){
 const mild=['finish','all','gain','guide','choice'].includes(key);
 const cutoff=key==='page'?700:mild?1640:880;
 const mix=mild?.48:.82, k=1-Math.exp(-2*Math.PI*cutoff/32000);
 const ramp=mild?360:512;
 const windowSize=1600;
 let a=0,b=0,original=0,wet=0,maxDry=0,maxWet=0,peak=0;
 const ring=new Float32Array(windowSize);
 for(let i=0;i<signal.length;i++){
  const x=signal[i],r=i%windowSize,s=Math.min(1,i/ramp);
  original+=x*x-ring[r];ring[r]=x*x;
  a+=k*(x-a);b+=k*(a-b);
  const y=(x+(b-x)*mix)*(.20+.80*s*s*(3-2*s));
  wet+=y*y-(i>=windowSize?signal[i-windowSize]**2:0);
  signal[i]=y;peak=Math.max(peak,Math.abs(y));
  maxDry=Math.max(original,maxDry);maxWet=Math.max(wet,maxWet)
 }
 const balance=Math.min(.49/(peak||1),Math.sqrt(maxDry/(maxWet||1)));
 for(let i=0;i<signal.length;i++)signal[i]*=balance;
 signal[signal.length-1]=0
}
// 悬停专用。轻触后几毫秒内带出 A5 和弦，短泛音先收，留一点高音自然消散。
// 各列为频率 Hz、相对振幅、延后 ms、起音 ms、衰减时间常数 ms、起音时的相对音高偏移。
function hoverSample(){
 const rate=32000,buf=soundContext.createBuffer(1,Math.round(rate*.244),rate);
 const x=buf.getChannelData(0);
 const partials=[
  [739.99,.27,0,10,28,-.004],[880,.64,0,9,34,-.002],
  [1108.73,.66,3,11,38,0],[1318.51,.32,9,15,46,0],
  [1760.7,.22,2,9,35,0],[2217,.082,1,7,19,0],
  [2637,.038,3,5,18,0],[1316.3,.101,25,19,60,0]
 ];
 const ramp=v=>{v=Math.max(0,Math.min(1,v));return v*v*(3-2*v)};
 for(const [hz,level,delay,rise,decay,bend] of partials){
  const start=Math.round(rate*delay/1000);
  for(let i=start;i<x.length;i++){
   const t=(i-start)/rate,phase=t+bend*.009*(1-Math.exp(-t/.009));
   x[i]+=level*Math.sin(2*Math.PI*hz*phase)*ramp(t*1000/rise)*Math.exp(-t*1000/decay)
  }
 }
 // 校准最强 50 ms 的能量。默认音量下约 0.042 RMS，后续仍走主音量和界面音量。
 const windowSize=rate*.05;
 let sum=0,peak50=0,peak=0;
 for(let i=0;i<x.length;i++){
  x[i]*=ramp((x.length-1-i)/(.067*rate));
  sum+=x[i]*x[i]-(i<windowSize?0:x[i-windowSize]**2);
  peak50=Math.max(peak50,sum);peak=Math.max(peak,Math.abs(x[i]))
 }
 const gain=Math.min(.46/peak,.082/Math.sqrt(peak50/windowSize));
 for(let i=0;i<x.length;i++)x[i]*=gain;
 return buf
}
function getSample(key){
 if(soundBuffers.has(key))return soundBuffers.get(key);
 if(key==='hover'){
  const hover=hoverSample();soundBuffers.set(key,hover);return hover
 }
 const bytes=atob(mistSounds[key]),buf=soundContext.createBuffer(1,bytes.length/2,32000),dst=buf.getChannelData(0);
 const scale=Math.pow(10,(makeupDB[key]??0)/20)/32768;
 for(let i=0;i<dst.length;i++){
  const raw=bytes.charCodeAt(i*2)|(bytes.charCodeAt(i*2+1)<<8);
  dst[i]=(raw<32768?raw:raw-65536)*scale
 }
 voiceEnvelope(dst,key);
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

// 悬停与确认分轨，让悬停不必等上一枚按键的尾音结束。
let hoverNode=null,hoverTarget=null;
function clearHover(){
 if(hoverNode){hoverNode.release(.016);hoverNode=null}
}
function fxStop(){
 clearHover();
 if(fxNow){fxNow.release(.025);fxNow=null}
}
function fxMix(){
 for(const note of [hoverNode,fxNow]){
  if(!note)continue;
  const vol=fxLevel(note.key);
  if(vol)note.volume=vol*note.attenuation;
  else if(note===hoverNode)clearHover();
  else fxStop()
 }
}
function fx(key){
 const vol=fxLevel(key);
 if(!vol||!fxArmed||panel==='tones'||(playing&&!(key==='hover'&&(trial||config===1))))return;
 const now=performance.now();
 if(key==='hover'){
  const gap=now-lastHover;
  if(gap<74)return;
  clearHover();
  const weight=(gap<145?.72:gap<245?.87:1)*(fxNow?.85:1);
  hoverNode=playSample(key,vol*weight,n=>{if(hoverNode===n)hoverNode=null});
  if(hoverNode){hoverNode.attenuation=weight;lastHover=now}
  return
 }
 let attenuation=1;
 if(key==='page'){
  const gap=now-lastSwitch;
  if(gap<68)return;
  attenuation=gap<165?.68:gap<270?.84:1;
  lastSwitch=now;
 }
 fxStop();
 fxNow=playSample(key,vol*attenuation,n=>{if(fxNow===n)fxNow=null});
 if(fxNow)fxNow.attenuation=attenuation
}
function actionTone(id){
 const [k,s,t]=id.split(':');
 if(['sound','soundMute','hear','tones','mute','all','delta','noteType','replay'].includes(k))return '';
 if(k==='tab')return config===+s?'':'page';
 if(k==='choose'&&val(s)===+t)return '';
 if(k==='close')return 'close';
 if(k==='tool'){
  if(s==='8'||s==='6')return 'back';
  if(s==='7'||s==='1'&&auto||s==='2'&&fast)return 'close';
  if(s==='1'||s==='2')return 'ok';
  return 'paper'
 }
 if(k==='bookmark')return bookmarked?'close':'ok';
 if(k==='annotate'||k==='voice')return 'paper';
 if(['leave','home','quit','prevLeaf'].includes(k))return 'back';
 if(['device','result','next','previous','reached','bodyClick'].includes(k))return 'page';
 if(['reset','resetAll','switch','progress'].includes(k))return 'issue';
 if(['help','motion','exitMenu','list','key','exact','try','chapter'].includes(k))return 'paper';
 return 'ok'
}
function handle(id){
 const key=actionTone(id);
 // 重听本句沿用试听声。下一次实际按钮操作可以自然接替试听尾音。
 if(playing&&key&&(trial||config===1))stopTone();
 dispatchAction(id);
 if(key&&panel!=='tones')fx(key)
}
function primeSound(){
 fxArmed=true;
 if(val('操作音效')&&canHear()&&unlockSound()&&!soundBuffers.has('hover'))getSample('hover');
 clearHover()
}
document.addEventListener('pointerdown',primeSound,true);
document.addEventListener('keydown',e=>{if(!e.repeat)primeSound()},true);
const hoverSelector=[
 '.categories button:not(.on)','.bookExit button','.pageTools button',
 '.bookbody .pills button:not(.on)','#app footer button','.floatTools button',
 '#app header .util button','.noteLeft button','.noteIcon','#scene .qBox button[data-a]',
 '#scene .menu28','#scene #slip31 button','#app #slip31 button'
].join(',');
// 只响应指针移动。自动阅读、气泡翻页或重绘工具栏时，不在静止光标下重复发声。
document.addEventListener('pointermove',e=>{
 if(!fxArmed||e.pointerType==='touch'||e.buttons||panel||floatType)return;
 const el=e.target.closest(hoverSelector);
 if(!el||el.disabled||el.closest('[hidden],[inert],.vanish')){hoverTarget=null;return}
 if(hoverTarget===el)return;
 hoverTarget=el;
 if(fxLevel('hover'))fx('hover')
},{passive:true});
document.addEventListener('pointerout',e=>{
 if(!e.relatedTarget||!(e.relatedTarget instanceof Node)||!hoverTarget?.contains(e.relatedTarget))hoverTarget=null
});
document.addEventListener('visibilitychange',()=>mixVolume());
