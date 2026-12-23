'use strict';
// r25 图像上的原六个菜单只作底图，显示区改由七个真实按钮承担。
names38.push('退出游戏');
const titleEdit39=drawTitle38,front39=calls.front;
drawTitle38=function(){
 titleEdit39();$('.skyTitle button:last-child em').textContent='Quit Game'
};
calls.front=i=>+i===6?home38(true):front39(+i);
hotkeys.title=e=>{
 const k=e.key;
 if(k==='Escape')home38(true);
 else if(k==='Enter')handle('front:'+pos38);
 else if(k.startsWith('Arrow'))$$('.skyTitle nav button',ux)[(pos38+(['ArrowLeft','ArrowUp'].includes(k)?6:1))%7].focus();
 else return false;
 return true
};
voiceLine32=function(i){
 const k='角色'+i;
 return `<div class="row voice" data-k="${k}"><div class="lab"><div class="portrait">${i<8?sticker39(i):winglet}</div>${who(i)}</div><div class="pick">${scrub(range(k))}${volume(k)}</div></div>`
};
const looks39=['雪羽','雾金','花笺','夜窗'],letters39='ABCD';
let skin39=0,count39=3,sky39=0,showControls39=true;
const feather39='<svg class="quill39" viewBox="0 0 58 47" aria-hidden="true"><path fill="currentColor" d="M3 45c7-11 18-20 29-27C21 23 14 27 10 32c5-12 12-18 19-22l-2 6 6-8c7-3 13-3 22-6-2 9-5 15-12 22l-12 2 9 1c-6 5-13 7-23 8l6-4c-6 2-10 4-13 9l-4 6Z"/></svg>';
const motif39='<svg class="filigree39" viewBox="0 0 76 46" fill="none" stroke="currentColor" stroke-width="1.15" aria-hidden="true"><path d="M0 23h18l12-12 12 12-12 12-12-12m24 0h17m-37 0 8-8 8 8-8 8-8-8M12 23l10-10 4-1m-14 11 10 10 4 1"/><path d="m30 19 4 4-4 4-4-4zm24 4 3-3 3 3-3 3z" fill="currentColor"/></svg>';
const flower39='<svg class="petals39" viewBox="0 0 72 72" aria-hidden="true">'+[0,72,144,216,288].map(a=>'<path transform="rotate('+a+' 36 36)" fill="currentColor" d="M36 34C26 28 23 15 30 8l6 4 5-4c9 6 3 20-5 26Z"/>').join('')+'<circle cx="36" cy="36" r="5" fill="#bb8242"/></svg>';
function tags39(rec,gold){
 return '<span class="marks39">'+(rec?'<span title="攻略推荐">'+icon('diamond')+'推荐</span>':'')+(gold?'<span class="g39">新 CG</span>':'')+'</span>'
}
function option39(txt,j,n){
 const rec=!!user38().goal&&j===(reading38.gateScene39?+(user38().goal===6):Math.min(n-1,2)),gold=reading38.gold&&j===Math.min(n-1,2);
 const left=[feather39,motif39,flower39,'<span class="no39">'+num(j+1)+'</span>'][skin39];
 const right=rec||gold?tags39(rec,gold):[icon('right'),motif39,icon('right'),icon('right')][skin39];
 const inner='<span class="side39">'+left+'</span><span class="word39">'+esc(txt)+'</span><span class="side39 after39">'+right+'</span>';
 return B('choice38:'+j,inner,(rec?'rec39 ':'')+(txt.length>16?'wrap39':''),txt+(rec?'　攻略推荐':'')+(gold?'　新 CG':''))
}
answerBox38=function(){
 const options=reading38.options,n=options.length,cut=n<=3?n:Math.ceil(n/2);
 const cells=options.map((txt,j)=>option39(txt,j,n));
 return '<div class="answers38 skyOptions design39 look39'+skin39+(n<=3?' center38':'')+'" data-style="'+letters39[skin39]+'"><div>'+cells.slice(0,cut).join('')+'</div><div>'+cells.slice(cut).join('')+'</div></div>'
};
function sampler39(){
 return document.body.dataset.start==='styleA'||/^style[A-D]$/.test(sample38)
}
function compare39(){
 $('.preview39')?.remove();
 if(!showControls39||!sampler39()||view38!=='reader'||!reading38?.try39)return;
 const key=(a,t,current)=>B(a,t,current?'lit39':'',t,'aria-pressed="'+current+'"');
 const choices=looks39.map((name,i)=>key('skin39:'+i,letters39[i]+' '+name,skin39===i)).join('');
 const opts=[[3,'三项'],[7,'七项'],[8,'长句']].map(([num,t])=>key('count39:'+num,t,count39===num)).join('');
 const lounge='<nav class="preview39" aria-label="选项体验控制栏">'+choices+'<span></span>'+opts+'<span></span>'+B('sky39',['黄昏','晴昼','夜景'][sky39],'','切换背景')+B('hide39','隐藏 H','','按 H 唤回')+'</nav>';
 $('.shell').insertAdjacentHTML('beforeend',lounge)
}
function reviewChoices39(){
 const d=question38(Math.min(7,count39),{try39:true,image:['bg13a','bg02','bg13b'][sky39]});
 if(count39===8)d.options=['就在这里等她回来，然后再一起去车站','沿着商店街慢慢走，一直走到那家书店','在橱窗前再站一会儿','去天桥的另一头看看雪景','折回刚才路过的咖啡店，买两杯热可可','绕路走过那条商店街','问问明日香，今天还想不想一起去看电影'];
 return d
}
const previousDraw39=drawRead38;
drawRead38=function(...args){previousDraw39(...args);
 const d=reading38,chapter=$('.episode28',scene);
 if(chapter&&d.ordinal39){
  const number='第 '+d.ordinal39+' 章';
  $('span',chapter).textContent=number;chapter.setAttribute('aria-label',number+'　'+d.title)
 }
 compare39()};
function applySkin39(n){
 skin39=+n;
 if(!reading38.options&&reading38.try39){drawRead38(reviewChoices39());return}
 const el=$('.answers38',scene);
 if(el){
  const old=el.hidden,target=document.activeElement?.dataset.a;
  el.outerHTML=answerBox38();$('.answers38',scene).hidden=old;
  if(target?.startsWith('choice38:'))focus38(target)
 }
 compare39()
}
Object.assign(calls,{
 skin39:applySkin39,count39:n=>{count39=+n;drawRead38(reviewChoices39())},
 sky39:()=>{sky39=(sky39+1)%3;drawRead38(reviewChoices39())},
 hide39:()=>{showControls39=!showControls39;compare39()}
});
const oldReader39=hotkeys.reader;
hotkeys.reader=e=>{
 if(!panel&&reading38?.try39){
  if(e.key.toLowerCase()==='h'){calls.hide39();return true}
  if(e.key===','||e.key==='.'){applySkin39((skin39+(e.key==='.'?1:3))%4);return true}
 }
 return oldReader39(e)
};
const choose39=calls.choice38;
calls.choice38=n=>{
 if(!reading38?.gateScene39)return choose39(n);
 // 只对章节样例演示通过后的视图。绝不根据攻略目标改写玩家选择。
 const u=user38(),r=reading38.page39;
 u.decisions[joint39+'#0']=+n;changeGate39(2);u.r=r;u.s=0;u.at=-1;u.stage=[r,0,r?first39(r):cut39[0]+1+Number(n)];u.latest=[...u.stage];
 goto38('map',null,'clear')
};
function restore39(k,u,show,reader){
 if(k==='exitTitle'){show('title');preset38('退出前确认',1,()=>home38(true));return true}
 if(/^style[A-D]$/.test(k)){
  skin39=letters39.indexOf(k.at(-1));count39=3;sky39=0;showControls39=true;reader(reviewChoices39());return true
 }
 if(!['before166','at166','pass166','autoGuide','resetGuide','fold','unfold'].includes(k))return false;
 const step=k==='before166'?0:['at166','pass166'].includes(k)?1:2;
 const r=step===2?4:0;
 u.gate39=step;u.r=r;u.s=0;u.at=step===0?4:step===1?cut39[r]:-1;
 u.stage=[r,0,step===2?first39(r):u.at];u.latest=[...u.stage];
 if(k==='pass166'){
  reader({...dialog38(),gateScene39:true,page39:r,ordinal39:166,title:chapters[joint39],role:0,image:'bg28b',actor:'',text:'—— '+chapters[joint39]+' ——',notes:[],options:menus[joint39][0]});return true
 }
 if(k==='autoGuide')u.auto39=true;
 if(k==='resetGuide')u.goal=0;
 if(k==='unfold'){u.expanded39={[r]:true};u.at=cut39[r]}
 show('map');if(!['fold','unfold'].includes(k))guide38();return true
}
