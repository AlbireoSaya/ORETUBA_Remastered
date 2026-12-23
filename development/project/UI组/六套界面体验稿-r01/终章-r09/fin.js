// r09 · 结尾构图对照，所有状态只在当前标签页内有效。
(() => {
'use strict';
const art=new URL('../../../资源组/美术统一_交付/CG背景/',document.currentScript.src);
const scenes=[["asu21b","渡来明日香","light"],["miy14","山科京","dark"],["hiy26","玉泉日和子","book"],["nar26a","凤鸣","dark"],["ai_39","香田亚衣","night"],["kob28a","羽田小鸠","door"],["mis79","林田美咲","dinner"]];
const cuts=['全屏旧照片','白边旧照片','留白纪念照'];
const get=id=>document.getElementById(id);
const url=i=>new URL(scenes[i][0]+'.jpg',art).href;
const icon=(d,box='0 0 24 24')=>`<svg viewBox="${box}" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
const icons={
 replay:icon('M4 10a8.2 8.2 0 1 1 1 7M4 4v6h6'),
 expand:icon('M4 9V4h5m6 0h5v5m0 6v5h-5M9 20H4v-5'),
 pause:icon('M8 5v14m8-14v14'),
 skip:icon('M5 5l10 7-10 7zM19 5v14'),
 play:icon('M6 4l13 8-13 8z'),
 eye:icon('M2 12Q12 -2 22 12Q12 26 2 12ZM15.3 12a3.3 3.3 0 1 1-6.6 0a3.3 3.3 0 0 1 6.6 0'),
 feather:'<svg class="feather" viewBox="0 0 52 46" fill="currentColor" aria-hidden="true"><path d="M50 3C27 4 15 10 11 23l3-2-5 7-2 8Q22 18 41 10 20 23 3 44l3-1 9-10 7-1 8-4-6-1 10-2 6-7-8 1 11-5z"/></svg>'
};
const tilde='<span class="swing">~<svg aria-hidden="true" viewBox="0 0 44 14" fill="currentColor"><path d="M.5 12C12.4 -11.6 29.3 20.1 43.4 1.3C31.8 25.8 14 -6 .5 12Z"/></svg></span>';
const mark='<span class="signature" aria-label="~ Fin ~">'+tilde+' <em>Fin</em> '+tilde+'</span>';
const image=(i,who)=>`<span class="frame look${i} ${scenes[who][2]}">
 <span class="print"><img class="cg" alt="${scenes[who][1]}终章" src="${url(who)}" draggable="false">
 <span class="wash"></span><span class="grain"></span>${i===2?'':mark}</span>${i===2?mark:''}
</span>`;
const overview=get('compare'),theater=get('theater'),photo=get('photo');
const entry='ABC'.indexOf(document.body.dataset.view);
const end=5000, root=document.documentElement, reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
let hero=0,slot=-1,clock=end,rolling=false,zero=0,frameID=0,ticket=0,origin=null,wasPlaying=false;
const ctl=(id,name,sym)=>`<button id="${id}" type="button" aria-label="${name}" title="${name}">${icons[sym]}</button>`;
overview.innerHTML=`<header>
 <h1>${icons.feather}结局对照 <small>Ending</small></h1>
 <div class="tools"><button type="button" id="raw" title="按住查看原图">${icons.eye}<span>按住看原图</span></button><button type="button" id="again">${icons.replay}同步重播</button></div>
</header>
<section class="sheet" aria-label="结局构图">
${cuts.map((title,i)=>`<button class="study" type="button" data-pick="${i}" aria-label="${title}，单独观看">
 <span class="holder"></span><span class="caption"><i>${'ABC'[i]}</i><b>${title}</b><span class="ratio">${100-i*10}%</span>${icons.expand}</span>
 </button>`).join('')}
</section>
<div class="track">${ctl('play','播放','play')}<input id="position" type="range" min="0" max="5000" step="1" value="5000" aria-label="动画进度"><output id="timer" for="position">5.0 / 5.0 s</output>${ctl('skip','直接看定格','skip')}</div>
<nav class="cast" aria-label="切换终章画面">${scenes.map(([src,name],i)=>`<button data-person="${i}" type="button"><img alt="" draggable="false" src="${url(i)}"><span>${name}</span></button>`).join('')}</nav>
<footer><span>点击画面单独播放，再次点击返回对照</span><span><kbd>←</kbd> <kbd>→</kbd> 单独观看时切换方案　 <kbd>空格</kbd> 播放 / 暂停　 <kbd>F</kbd> 全屏</span></footer>`;
const range=get('position'),clockLabel=get('timer'),playBtn=get('play');
const ease=v=>{v=Math.min(1,Math.max(0,v));return v*v*(3-2*v)};
function paint(t){
 clock=Math.max(0,Math.min(end,t));
 root.style.setProperty('--age',ease((clock-2000)/2000).toFixed(5));
 root.style.setProperty('--ink',ease((clock-4000)/1000).toFixed(5));
 range.value=String(Math.round(clock));range.style.setProperty('--pc',clock/end*100+'%');
 clockLabel.textContent=(clock/1000).toFixed(1)+' / 5.0 s'
}
function state(value){
 rolling=value;
 playBtn.innerHTML=value?icons.pause:icons.play;
 const label=value?'暂停':'播放';
 playBtn.setAttribute('aria-label',label);playBtn.title=label;
}
function stop(){cancelAnimationFrame(frameID);if(rolling)state(false)}
function animate(t){
 if(!rolling)return;
 paint(t-zero);
 if(clock>=end){stop();return}
 frameID=requestAnimationFrame(animate)
}
function start(t=0){stop();paint(t);state(true);zero=performance.now()-t;frameID=requestAnimationFrame(animate)}
function toggle(){if(rolling)stop();else start(clock>=end?0:clock)}
function still(){stop();paint(end)}
function draw(){
 document.querySelectorAll('.holder').forEach((box,i)=>box.innerHTML=image(i,hero));
 document.querySelectorAll('[data-person]').forEach((b,i)=>b.setAttribute('aria-pressed',String(i===hero)));
 photo.innerHTML=slot<0?'':image(slot,hero)
}
function layout(){
 overview.hidden=slot!==-1;theater.hidden=slot===-1;
 document.body.classList.toggle('solo',slot!==-1);
}
async function enter(i,auto=false){
 stop();slot=i;const id=++ticket;
 layout();photo.innerHTML=image(slot,hero);paint(auto?0:end);
 const im=photo.querySelector('img');
 await im.decode().catch(()=>{});
 if(ticket===id&&auto)start()
}
function leave(){
 if(slot===-1)return;
 ++ticket;const old=slot;slot=-1;still();layout();photo.replaceChildren();
 document.querySelector('[data-pick="'+old+'"]').focus({preventScroll:true})
}
function choose(i){
 ++ticket;hero=(i+scenes.length)%scenes.length;still();draw()
}
function cycle(delta){
 if(slot<0)choose(hero+delta);
 else enter((slot+delta+3)%3)
}
overview.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;
 if(b.dataset.pick!==undefined){enter(+b.dataset.pick,!reduce);return}
 if(b.dataset.person!==undefined){choose(+b.dataset.person);return}
 if(b.id==='again')start();
 if(b.id==='play')toggle();
 if(b.id==='skip')still()
});
range.addEventListener('input',()=>{stop();paint(+range.value)});
function original(){
 if(origin!==null)return;
 origin=clock;wasPlaying=rolling;stop();paint(0);
 get('raw').classList.add('pressed')
}
function restore(){
 if(origin===null)return;
 const value=origin;origin=null;get('raw').classList.remove('pressed');
 if(wasPlaying)start(value);else paint(value)
}
get('raw').addEventListener('pointerdown',e=>{
 if(e.button!==0)return;e.currentTarget.setPointerCapture(e.pointerId);original()
});
for(const ev of ['pointerup','pointercancel','blur'])window.addEventListener(ev,restore);
photo.addEventListener('click',leave);
window.addEventListener('keydown',e=>{
 if(e.metaKey||e.altKey||e.ctrlKey)return;
 const k=e.key.toLowerCase();
 if(e.target===range&&k.startsWith('arrow'))return;
 if(origin!==null&&![' ','enter'].includes(k))restore();
 if(e.target===get('raw')&&(k===' '||k==='enter')){e.preventDefault();original();return}
 if(k==='escape'){leave();return}
 if(k==='f'&&!e.repeat){if(document.fullscreenElement)document.exitFullscreen();else root.requestFullscreen?.().catch(()=>{});return}
 if(k==='arrowleft'||k==='arrowright'){e.preventDefault();cycle(k==='arrowleft'?-1:1);return}
 if(k==='arrowup'||k==='arrowdown'){e.preventDefault();choose(hero+(k==='arrowup'?-1:1));return}
 if(e.repeat)return;
 if(k===' '){e.preventDefault();toggle()}
 if(k==='r')start();
 if(k==='end')still();
 if(k==='enter'&&slot>=0){e.preventDefault();leave();return}
 if(['a','b','c','1','2','3'].includes(k))enter('abc123'.indexOf(k)%3)
});
window.addEventListener('keyup',e=>{if(e.key===' '||e.key==='Enter')restore()});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&rolling)still()});
draw();paint(end);
if(entry>=0)enter(entry,!reduce);else layout()
})();

