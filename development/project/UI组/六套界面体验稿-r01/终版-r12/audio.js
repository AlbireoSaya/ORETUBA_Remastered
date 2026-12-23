const tones={hover:'指针掠过',ok:'确认选择',back:'返回',choice:'剧情选择',page:'翻页',paper:'展开页面',close:'关闭页面',stamp:'确认解锁',guide:'攻略轮盘',save:'存档完成',gain:'内容解锁',issue:'操作提醒',finish:'个人通关',all:'全通纪念'};
let hush=false, lastHover=0, lastClick=0, soundWanted='', soundPlaying='', soundBlocked=false;
const fxBank=new Map();
let windowInactive=!document.hasFocus();
function backgroundMute(){return !!val('窗口失焦时静音')&&(windowInactive||document.hidden)}
function fxVolume(){return hush||muted['主音量']||muted['界面音量']||backgroundMute()?0:val('主音量')*val('界面音量')/10000}
function updateMix(){
 mixVideo();
 for(const el of fxBank.values()){el.volume=fxVolume();if(!el.volume)el.pause()}
 if(!fxVolume())resetPlaying();
 const b=$('.mixBtn');if(b)b.innerHTML=icon(hush?'mute':'sound')+(hush?'开启音效':'静音');
}
function resetPlaying(){soundPlaying='';$$('.audition .audible').forEach(b=>{b.classList.remove('audible');$('svg',b).outerHTML=icon('start')})}
function markPlaying(key){
 resetPlaying();const b=$('[data-a="audition:'+key+'"]');if(!b)return;
 soundPlaying=key;b.classList.add('audible');$('svg',b).outerHTML=icon('pause')
}
function stopMusic(except=''){for(const [k,a] of fxBank)if(k!==except&&!a.paused)a.pause();resetPlaying()}
function effect(key,solo=false){
 if(!tones[key]||!fxVolume())return;
 if(!navigator.userActivation?.hasBeenActive&&!solo){if(['finish','all'].includes(key))soundWanted=key;return}
 if(solo)stopMusic();
 if(key!=='hover'&&key!=='paper'&&key!=='stamp')for(const k of ['finish','all'])if(k!==key)fxBank.get(k)?.pause();
 if(!fxBank.has(key)){
  const a=new Audio('十二月来信-r08/sound/'+key+'.wav');a.preload='auto';a.onended=()=>{if(soundPlaying===key)resetPlaying()};fxBank.set(key,a)
 }
 const a=fxBank.get(key);a.volume=fxVolume();a.currentTime=0;
 if(solo)markPlaying(key);
 a.play().then(()=>{soundBlocked=false}).catch(e=>{
  if(e.name==='AbortError')return;
  soundBlocked=true;if(solo){resetPlaying();toast('音效暂时无法播放，请检查浏览器声音权限。')}
 })
}
function gestureTone(cmd){
 const [a,k]=cmd.split(':');lastClick=performance.now();
 if(['cut','playFilm','filmSkip','board','resumeReview','stepUI','startFrom','filmSound','changeCategory','pinReview','still','reel','edToggle'].includes(a)||a==='audition'||a==='silence'||a==='jump'&&k==='end'||a==='sample'||a==='repeatEnd'||a==='repeatAll'||a==='unveil'||a==='mute'||a==='trial'||a==='listen')return;
 if(soundPlaying)stopMusic();
 const sounds={close:'close',back:'back',mark:'choice',benefits:'gain',guide:'guide',setGuide:'choice',branchGuide:'guide',savePage:'page',galPage:'page',flipArt:'page',logPage:'page',route:'page',section:'page',indexList:'page',nextGroup:'page',guideStory:'guide',bodyClick:'',hide:'',full:'',still:'',near:'page',toggleReduced:'ok',togglePen:'ok'};
 effect(Object.hasOwn(sounds,a)?sounds[a]:'ok')
}
function audioView(){
 const view=Object.entries(tones).map(([k,t],i)=>B('audition:'+k,icon('start')+'<i>'+num(i+1)+'</i><span>'+t+'</span><b class="bars">'+Array.from({length:18},(_,j)=>'<u style="--n:'+j+';height:'+(4+Math.floor(20*(1+Math.cos(j*(i+1)*7))/2))+'px"></u>').join('')+'</b>','audioLine',t)).join('');
 return section('界面音效','Sound effects','<div class="audition">'+view+'</div>',note('点击试听，再次点击停止。音量随主音量和界面音量变化。','music')+'<div class="flex">'+action('silence',hush?'mute':'sound',hush?'开启音效':'静音','mixBtn')+action('mixPref','settings','音量设置','red')+'</div>','','soundSheet')
}
function audioCommand(a,k){
 switch(a){
 case 'audition': if(soundPlaying===k){stopMusic();break}
  if(hush){hush=false;updateMix();dock()}
  if(!fxVolume())toast('请先在音量设置中开启主音量和界面音量。');else effect(k,true);break;
 case 'silence':hush=!hush;updateMix();dock();if(!hush)effect('ok');break;
 case 'mixPref':config=3;go('config');break;
 case 'soundPanel':if(page==='audio')back();else go('audio');break;
 default:return false
 }return true
}
document.addEventListener('pointerover',e=>{
 const b=e.target.closest('button:enabled');if(!b||b.contains(e.relatedTarget)||b.closest('#dock,.audition,#review,.afterShot,.movieRoom,.skyEnd')||performance.now()-lastHover<104||performance.now()-lastClick<165||soundPlaying||grab)return;
 lastHover=performance.now();effect('hover')
});
document.addEventListener('pointerdown',e=>{
 if(e.target.closest('[data-quick]'))effect('choice');
 const sound=soundWanted;soundWanted='';
 if(sound&&e.target.closest('.cinema')&&!e.target.closest('button'))effect(sound)
});
window.addEventListener('blur',()=>{windowInactive=true;updateMix()});
window.addEventListener('focus',()=>{windowInactive=false;updateMix()});
document.addEventListener('visibilitychange',()=>{windowInactive=!document.hasFocus();updateMix()});
document.addEventListener('input',e=>{if(e.target.matches('[data-range]'))updateMix()});
document.addEventListener('click',e=>{if(e.target.closest('[data-a^="mute:"],[data-a^="reset"]'))queueMicrotask(updateMix)});

