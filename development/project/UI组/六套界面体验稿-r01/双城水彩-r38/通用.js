'use strict';
// 本标签页内的体验数据。复用 r37 的舞台、控件、弹窗和声源。
const ux=$('#ux'), pad38=n=>String(n).padStart(3,'0');
Object.assign(icons,{
 list:'M3 4h7v16H3zM14 5h7M14 12h7M14 19h7',time:'M4 4v16M9 5h12M9 12h12M9 19h12M2 5h4M2 12h4M2 19h4',
 clock:'M22 12a10 10 0 11-20 0 10 10 0 1120 0M12 6v6l4 2',
 lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3',unlock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0M12 14v3',
 trash:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7',pin:'M6 3h12v18l-6-4-6 4z',
 plus:'M4 12h16M12 4v16',minus:'M4 12h16',focus:'M3 8V4h5M16 4h5v4M3 16v4h5M16 20h5v-4M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
 film:'M2 4h20v16H2zM6 4v16M18 4v16M2 9h4M18 9h4M2 15h4M18 15h4',
 camera:'M2 7h5l2-3h6l2 3h5v13H2zM16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0',diamond:'M12 2l8 10-8 10-8-10z',
 fly:'M2 10l20-7-6 18-4-8zM12 13L22 3M12 13l-1 6 3-3', alert:'M12 3L2 21h20ZM12 9v5m0 3v.4'
});
const calls={}, handlers={}, hotkeys={};
let view38='', trail=[], sample38='', onLeave=null, oldFocus=null;
const tab38=(a,label,active,g='')=>btn(a,g,label,active?'chosen':'','aria-pressed="'+active+'"');
const group38=(name,buttons,cls='segments')=>'<nav class="'+cls+'" aria-label="'+name+'">'+buttons.join('')+'</nav>';
const head38=(cn,en,mid='',right='')=>`<div class="mast"><div class="brand">${winglet}<h1>${cn}</h1><em>${en}</em></div>${mid}
<div class="util">${right}${btn('profile','swap',choice)}${I('reference','help','操作帮助')}${btn('back','back','返回')}</div></div>`;
const foot38=(left,right,mid='')=>`<div class="bar38"><div>${left}</div>${mid}<div>${right}</div></div>`;
const action38=(a,g,t,why='')=>btn(a,g,t,'primary',why?'disabled title="'+esc(why)+'"':'');
const hint38=s=>'<span class="soft">'+icon('feather')+esc(s)+'</span>';
const art38=(d,cls='')=>`<span class="art38 ${cls} ${d?.actor?'portrait38':''}">${d?.image&&d.thumb!==false?
 '<img alt="" draggable="false" src="'+bg(d.image)+'">'+(d.actor?'<img class="person38" alt="" draggable="false" src="'+face(d.actor)+'">':''):
 icon(d?'hide':'plus')+'<span>'+(d?'未保存画面':'空档位')+'</span>'}</span>`;
const orig38={act:dispatchAction,down:actionTone,close:dismiss,pop,fill:fillScene,next:advance};
function focus38(a){if(a)$('[data-a="'+CSS.escape(a)+'"]')?.focus({preventScroll:true})}
function paint38(html,cls=''){
 const a=ux.contains(document.activeElement)&&document.activeElement.dataset.a;
 ux.className=cls;ux.innerHTML=html;
 if(a)focus38(a)
}
dismiss=function(){
 orig38.close();ux.inert=false;
 if(oldFocus?.isConnected)oldFocus.focus({preventScroll:true});
 oldFocus=null
};
pop=function(...args){
 if(!panel)oldFocus=document.activeElement;
 orig38.pop(...args);ux.inert=true;
 ($('textarea,.popBody input,.btns button:not(:disabled)',ov)||$('.popTitle button',ov))?.focus({preventScroll:true})
};
function purge38(){
 onLeave?.();onLeave=null; if(view38==='reader'){cacheReading38();} if(view38==='settings'&&trial)trial=false;
 clearInterval(typing);clearTimeout(timer);clearTimeout(chapterTimer);cancelAnimationFrame(bubbleFrame);
 auto=fast=trial=false;timer=typing=0;closeFloat();dismiss();stopTone();clearTimeout(toastJob);$('#msg').classList.remove('show');$('#msg').textContent='';
 app.hidden=scene.hidden=true;app.replaceChildren();scene.replaceChildren();ux.hidden=false;ux.replaceChildren();
 plane.classList.remove('trial');plane.classList.add('schemeA');
}
function goto38(v,arg,method='push'){
 if(method==='clear')trail=[];
 else if(method==='push'&&view38&&v!==view38)trail.push({v:view38,focus:document.activeElement?.dataset.a,resume:view38==='reader'&&reading38?.recall?record38():undefined});
 purge38();view38=v;plane.dataset.view=v;
 handlers[v](arg);
}
function back38(){
 const prev=trail.pop();goto38(prev?.v||'board',prev?.resume,'back');
 if(prev?.focus)focus38(prev.focus)
}
handlers.settings=n=>{ux.hidden=true;app.hidden=false;config=n??config;render()};
handlers.title=()=>drawTitle38();
function ask38(t,desc,ok,fn){ask(t,esc(desc),ok,fn)}
const routes38={};
Object.assign(calls,{
 back:back38,board:()=>goto38('board',null,'clear'),refFull:fullscreen,
 reference:()=>pop('help','操作帮助','<p>'+(routes38[view38]||'点击项目查看详情。按 Esc 关闭弹窗或返回上一页。')+'</p><p>按 I 打开界面总览，按 F 全屏。浏览器体验数据只保留到本页刷新。</p>',btn('board','grid','界面总览')+btn('close','check','知道了','primary')),
 profile:()=>ask38('切换阅读进度？',choice==='我的进度'?'全通关进度会显示所有章节和结局。两份进度的存档、备注和收藏各自保留。':'回到我的进度，尚未解锁的内容将重新隐藏。','切换',()=>{
  choice=choice==='我的进度'?'全通关进度':'我的进度';goto38(view38,undefined,'replace');say('当前使用'+choice)
 }),
 open:(v,n)=>goto38(v,n===undefined?undefined:+n),
});
const audioMap38={back:'back',board:'back',layout:'page',bank38:'page',mode:'page',turn:'page',pick:'ok',write:'paper',remove:'issue',edit38:'paper',profile:'issue',choice38:'choice',guide:'guide',open:'paper',mute38:'',sample:'paper',playMusic:'',listen:'',speak:'',clip:'',home:'back'};
actionTone=function(id){const k=id.split(':')[0];if(view38==='vault'&&(k==='write'&&writing38&&(!current38().d||!val('覆盖前确认'))||k==='confirm'&&$('.popTitle h3')?.textContent.startsWith('覆盖')))return '';if(k==='qSave')return '';return audioMap38[k]??orig38.down(id)};
dispatchAction=function(id){
 const [k,...args]=id.split(':');
 if(view38==='settings'&&k==='pick')return orig38.act(id);
 if(view38==='settings'&&k==='tool'&&['0','3','4','5'].includes(args[0])){
  const t=args[0];if(trial)leaveTrial();
  if(t==='0')return goto38('logs',0);if(t==='5')return goto38('map');
  const restricted=trail.some(item=>item.v==='title')&&!trail.some(item=>item.v==='reader');
  return goto38('vault',restricted?2:t==='3'?1:0)
 }
 if(Object.hasOwn(calls,k))return calls[k](...args);
 if(view38==='settings'&&!trial&&k==='done')return back38();
 if(view38==='settings'&&(k==='home'||k==='quit'))return home38(k==='quit');
 return orig38.act(id)
};
let hit38;
document.addEventListener('pointermove',e=>{
 if(!fxArmed||e.pointerType==='touch'||e.buttons||floatType)return;
 const el=e.target.closest('#ux button:enabled:not(.chosen),#overlay button:enabled,#scene .answers38 button:enabled,#scene .rail38 button:enabled');
 if(el&&hit38!==el&&!el.closest('[inert],[hidden]')&&panel!=='tones')fx('hover');
 hit38=el
},{passive:true});
function trap38(e){
 const buttons=$$('button:enabled,input,textarea,select',ov).filter(b=>b.getClientRects().length);
 const at=buttons.indexOf(document.activeElement);
 if(e.key==='Tab'&&buttons.length){e.preventDefault();buttons[(at+buttons.length+(e.shiftKey?-1:1))%buttons.length].focus();return true}
}
function mute38(){sessionMute=!sessionMute;mixVolume();mix38();const button=$('[data-a="mute38"]');if(button)button.innerHTML=icon(sessionMute?'mute':'sound')+(sessionMute?'已静音':'声音');say(sessionMute?'已静音':'已恢复声音')}
calls.mute38=mute38;
document.addEventListener('keydown',e=>{
 const k=e.key,low=k.toLowerCase(),field=e.target.matches('input,textarea,select,[contenteditable]'),stop=()=>{e.stopImmediatePropagation();e.preventDefault()};
 if(e.isComposing){e.stopPropagation();return}
 if(panel){
  if(trap38(e))return stop();
  if(!field&&panel!=='bind'&&low==='i'&&view38!=='board'){stop();handle('board');return}
  if(!field&&panel!=='bind'&&(k==='['||k===']')&&view38!=='settings'){stop();cycle38(k===']'?1:-1);return}
  if(panel==='bind')return;
  if(k==='Escape'){stop();handle('close');return}
  if(panel==='memo'&&e.target.id==='memo38'&&k==='Enter'&&!e.shiftKey){stop();handle('memoOK');return}
  if(field||k!=='Enter'){e.stopPropagation();return}
  return
 }
 if(!field&&!floatType&&!e.altKey&&!e.metaKey&&!e.ctrlKey){
  if(low==='i'&&view38!=='board'){stop();handle('board');return}
  if((k==='['||k===']')&&view38!=='settings'&&view38!=='board'){stop();cycle38(k===']'?1:-1);return}
  if(low==='f'&&!(view38==='reader'&&keybinds[0].includes('F'))){stop();fullscreen();return}
  if(k==='Escape'&&view38!=='settings'){stop();if(!hotkeys[view38]?.(e))handle('back');return}
 }
 if(view38==='settings')return;
 e.stopPropagation();
 if(field){if(k==='Escape'){e.target.blur();e.preventDefault()}
  if(k==='Enter'&&e.target.id==='indexFind'&&showing38.length){e.preventDefault();visit38(showing38[0].key)}return}
 if((k==='Enter'||k===' ')&&e.target.closest('button')&&view38!=='reader'&&!(view38==='vault'&&k==='Enter'&&e.target.closest('.slot38')))return;
 if(hotkeys[view38]?.(e)){e.preventDefault();return}
 if(low==='m'&&!e.ctrlKey)mute38();
},true);
document.addEventListener('contextmenu',e=>{
 if(view38==='settings'||e.target.closest('input,textarea'))return;
 e.stopImmediatePropagation();e.preventDefault();
 if(panel)handle('close');else if(view38==='reader')handle(['tool:7','quickMenu','tool:6'][val('右键操作')]);else handle('back')
},true);
