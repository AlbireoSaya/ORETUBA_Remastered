'use strict';
(()=>{
const scenes=['黄昏街角','晴昼天台','夜色街灯','街景空镜','明亮 CG','深色 CG'];
const samples=['短句','双行对白','长文分页','旁白','三项选择','七项选择','分页后选择','两项选择','四项选择','雪与蛋糕','无注释','一语双注','长注释','旁白续句','开场','绘马'];
const scripts=[
 ['「再等一下。还有十秒钟。」','「鹰志君，你看。橱窗里的雪，好像是往上飘的。\n　要是一直这么飘下去，会不会又回到天上呢？」','橱窗里的灯一盏盏亮了起来。她把手藏进围巾里，往玻璃前又挪了一小步。'],
 ['「今天就从这里绕回去吧。」','「天气真好，连天台的扶手都晒得暖洋洋的。\n　趁下一节课还没开始，再陪我待一会儿吧。」','风从教学楼的另一侧吹来。她轻轻按住了帽檐，阳光从指缝间漏了下来。'],
 ['「咦，已经这么晚了吗？」','「刚才还觉得时间多得用不完，转眼就天黑了。\n　鹰志君，我们再走一小段，好不好？」','街灯依次亮了起来，玻璃映出两个人的影子。有那么一瞬间，我忘记了接下来要说的话。'],
 ['「你看，是不是又要下雪了？」','「来这里的路上，我一直在想一件事。\n　要是那天我们没有遇见，今天我会在哪里呢？」','风停了。街上只剩下脚步声。抬起头，两座大厦之间，露出一小片蓝得透明的天空。'],
 ['「你看，云散开了。」','「鹰志君，快抬头。刚才那朵云已经不见了。\n　原来夏天的天空，能一直蓝到那么远的地方啊。」','她迎着风按住草帽，笑了一下。白色的缎带在风中轻轻扬起，又落回她的肩上。'],
 ['「再坐一会儿吧。」','「你不用急着回答我。反正，我也还没想好。\n　就这样，安安静静地再待一会儿吧。」','远处的声音渐渐低了下去。我没有说话，只听见她轻轻地笑了一声。']
];
const param=(s,max,def)=>{let v=qs.get(s);return v!==null&&/^\d+$/.test(v)&&+v<max?+v:def};
let sample=param('text',samples.length,12),scene=param('scene',scenes.length,0);
const cases=[7,4,8,5], optionCounts=[2,3,4,7];
const chapterNames=['橱窗里的雪','冬日的约定'];
const originalCover=cover,oldNext=skyNext,priorBack=back,prevKeys=skyKeys,priorAction=skyAction;
let follow=true;
cover=()=>originalCover().replace(skyImage,'双城水彩-双标预览-r25/双城水彩-Wing Quest 双标预览.png');
const modes=['历史','自动','快进','存档','读档','流程图','设置','隐藏','标题'];
const shellOf=()=>({who:scene===5?2:1,lines:scripts[scene]});

/* 只供演示的台词和释义。每条注释与对应的台词一起出现。 */
const moment={
 9:['「鹰志君，我叫你来看雪，你却一直盯着蛋糕。\n　人家是『花不如团子』，你是『雪不如蛋糕』吧？」','dango'],
 10:['「好啦，别摆出那种表情。其实我也想吃一块。」'],
 11:['「那就说好了，除夕夜在柳木原碰头。\n　一起去吃碗跨年荞麦面吧。」','city','soba'],
 12:['「等到零点的钟声一响，我们就去初诣。\n　今年，我想许个跟去年不一样的愿望。」','year'],
 13:['明日香伸出食指，在蒙着雾气的橱窗上画了一小块蛋糕。'],
 14:['「鹰志君？你到底在看哪儿呀？」'],
 15:['「听说那里的绘马是小鸟的形状。\n　鹰志君，你想在上面写什么？」','ema']
};
// 注释直接进入正文。换页点依语义划分，气泡内不设按钮行。
const entries={
 dango:['「花不如团子」是日本俗语，\n意思是比起风雅，更看重实惠。'],
 city:['柳木原是故事发生的街区。\n每到十二月，商店街的橱窗里\n就会飘起人造雪。'],
 soba:['除夕夜吃的「跨年荞麦面」，\n面条又细又长，寄托着人们\n对健康长寿的期盼。'],
 year:['新年第一次去神社或寺院参拜，\n在日本叫作「初诣」。\n有些人除夕夜就会出发。','也有人会等到正月头几天，\n再和家人一起去参拜，祈求\n新的一年平安顺遂。'],
 ema:['「绘马」是用来许愿的小木牌。\n人们写好心愿后，会把它挂在\n神社或寺院里。']
};
const modeLabels=['自动气泡','仅图标','关闭'],shortcuts=[12,9,15,11,10,13,14,1,4,5,2,3,0,6,7,8];
const slip=document.getElementById('slip31');
let noteMode=param('mode',3,0),demo=0;
const isChoice=()=>sample>=4&&sample<=8;
function refs(){
 if(!follow||page!=='story')return [];
 return (moment[sample]||[]).slice(1)
}
function eligible(){return !!val('对话注释')&&page==='story'&&follow&&readingMode!=='快进'}
function setMode(n){noteMode=n;settings['对话注释']=n===2?0:1}
function bubble31(lines,count){
 const w=394,h=35*lines+37;
 // 尖端距右边 44px。用一条连续曲线画出外轮廓，半透明区域不会在交界处重叠。
 const d=`M24 1 H${w-24} Q${w-1} 1 ${w-1} 24 V${h-24} Q${w-1} ${h-1} ${w-24} ${h-1}
  H353 C347 ${h-1} 345 ${h+3} 350 ${h+19} Q350 ${h+21} 348 ${h+20}
  C333 ${h+15} 327 ${h-1} 315 ${h-1}
  H24 Q1 ${h-1} 1 ${h-24} V24 Q1 1 24 1Z`.replace(/\s+/g,' ');
 return `<button type="button" class="bubble31" data-a="annotate" style="height:${h}px;--contour:path('${d}')">
  <span class="glass31" aria-hidden="true"></span>
  <svg class="shape31" width="${w}" height="${h+22}" viewBox="0 0 ${w} ${h+22}" aria-hidden="true">
    <defs><linearGradient id="mist31" x1="0" x2=".45" y1="0" y2="1">
      <stop stop-color="#fcfeff" stop-opacity=".75"/><stop offset="1" stop-color="#d1edff" stop-opacity=".59"/>
    </linearGradient><linearGradient id="rim31" x1="0" y1="0" x2=".25" y2="1">
      <stop stop-color="#ffffff" stop-opacity=".98"/><stop offset="1" stop-color="#ecfaff" stop-opacity=".8"/>
    </linearGradient></defs>
    <path d="${d}" fill="url(#mist31)" stroke="url(#rim31)" stroke-width="1.6" stroke-linejoin="round"/>
  </svg>
  <span class="words31"></span>${count>1?'<span aria-hidden="true" class="folio31"></span>':''}
 </button>`
}
function anchor31(icon){
 if(!icon||icon.hidden||slip.hidden)return;
 const r=stage.getBoundingClientRect(),b=icon.getBoundingClientRect();
 if(!r.width||!b.width)return;
 const cx=(b.left+b.width/2-r.left)*1440/r.width,cy=(b.top+b.height/2-r.top)*1080/r.height;
 slip.style.right=Math.round(1440-cx-44)+'px';
 slip.style.bottom=Math.round(1080-cy+38)+'px'
}
const notePlayer=(()=>{
 const step=4000,lifetime=8000,fadeIn=380,fadeOut=480,turn=180;
 const reduced=matchMedia('(prefers-reduced-motion: reduce)');
 const ease=n=>{let x=clamp(n,0,1);return x*x*(3-2*x)};
 let current=null,clock=0,seen=null,frozen=false;
 const ids=()=>current?.ids||refs();
 function syncIcon(){
  const icon=$('#base .qMini [data-a="annotate"]');
  if(icon){icon.hidden=!eligible()||!ids().length;icon.classList.toggle('attached',!!current);anchor31(icon)}
  const lock=$('#dock [data-demo="freeze"]');
  if(lock){
   lock.setAttribute('aria-pressed',String(frozen));lock.disabled=!current;
   lock.querySelector('span').textContent=frozen?'继续':'定格'
  }
 }
 function cancel(){
  cancelAnimationFrame(clock);clock=0;
  current=null;frozen=false;slip.hidden=true;slip.inert=true;
  slip.replaceChildren();slip.style.opacity='0';delete slip.dataset.index;
  syncIcon()
 }
 function paint(now){
  const c=current;if(!c)return;
  const waiting=frozen||!!modal||document.hidden;
  if(!waiting&&!c.waiting)c.elapsed+=Math.max(0,now-c.last);
  c.last=now;c.waiting=waiting;
  const time=c.elapsed;
  if(time>=c.end){cancel();return}
  const index=Math.min(c.pages.length-1,Math.floor(time/step));
  if(c.index!==index){
   c.index=index;slip.dataset.index=String(index+1);
   c.body.textContent=c.pages[index];
   if(c.mark)c.mark.textContent=(index+1)+' / '+c.pages.length
  }
  const a=reduced.matches?1:Math.min(c.from+(1-c.from)*ease(time/fadeIn),ease((c.end-time)/fadeOut));
  const into=time-index*step;
  slip.style.opacity=String(a);
  slip.style.transform=a===1?'none':'translateY('+((1-a)*(time<fadeIn?5:2))+'px)';
  if(!reduced.matches&&index>0&&into<turn){
   c.body.style.opacity=String(.32+.68*ease(into/turn));
   c.body.style.transform='translateY('+(3*(1-ease(into/turn)))+'px)'
  }else{c.body.style.opacity='1';c.body.style.transform='none'}
  if(!frozen)clock=requestAnimationFrame(paint)
 }
 function start(keys){
  // 单一时钟，一个气泡。先撤销上一帧，再整体替换页集、页号与起始时间。
  const from=current?Math.min(.72,+slip.style.opacity||0):0;
  cancel();
  const pages=keys.flatMap(k=>entries[k]),count=pages.length;
  const lines=Math.max(...pages.map(x=>x.split('\n').length));
  slip.innerHTML=bubble31(lines,count);
  const now=performance.now();
  current={ids:keys,pages,index:-1,elapsed:0,from,last:now,waiting:false,end:Math.max(lifetime,step*count),body:slip.querySelector('.words31'),mark:slip.querySelector('.folio31')};
  slip.hidden=false;slip.inert=false;
  syncIcon();paint(now)
 }
 function sync(){
  if(!eligible()||noteMode!==0){seen=null;cancel();return}
  const key=chapterNo+':'+sample;
  if(key!==seen){
   seen=key;
   const cue=refs();
   if(cue.length)start(cue);
   // 连续阅读的普通对白不抢走尚未读完的注释。
  }
  slip.hidden=!current||storyHidden;
  slip.inert=slip.hidden;
  syncIcon()
 }
 function reset(){seen=null;cancel()}
 function freeze(){
  if(!current)return;
  if(!frozen)current.elapsed=clamp(current.elapsed,fadeIn,current.end-fadeOut);
  frozen=!frozen;cancelAnimationFrame(clock);current.last=performance.now();paint(current.last);syncIcon()
 }
 document.addEventListener('visibilitychange',()=>{if(current)current.last=performance.now()});
 window.addEventListener('resize',()=>{if(current)syncIcon()});
 return {sync,reset,ids,freeze,held:()=>frozen}
})();
function detail31(){
 if(!eligible()||storyHidden)return;
 const keys=notePlayer.ids();if(!keys.length)return;
 const body='<div class="detail31">'+keys.map(key=>'<p>'+esc(entries[key].join('').replaceAll('\n',''))+'</p>').join('')+'</div>';
 openModal('annotation',paper('注释','Reading notes',body,action('close','back','继续阅读'),'full31'))
}
let switchJob=0;
function stopDemo(){clearTimeout(switchJob);switchJob=0;demo=0}
function startDemo(which){
 stopDemo();sample=which===1?9:12;
 if(noteMode!==0)setMode(0);
 enter();demo=which;markDemo();
 if(which===3){
  let elapsed=0,last=performance.now();
  const replace=()=>{
   const now=performance.now();
   if(sample!==12||page!=='story'||readingMode||demo!==3||noteMode!==0){stopDemo();markDemo();return}
   if(!modal&&!document.hidden&&!storyHidden&&!notePlayer.held())elapsed+=now-last;
   last=now;
   if(elapsed<3000){switchJob=setTimeout(replace,Math.min(90,3000-elapsed));return}
   switchJob=0;sample=15;leafNum=0;go('story',false)
  };
  switchJob=setTimeout(replace,80)
 }
}
function markDemo(){
 const n=demo===3?3:sample===9?1:sample===12?2:0;
 for(const b of document.querySelectorAll('#dock [data-note]'))b.setAttribute('aria-pressed',String(n===Number(b.dataset.note)))
}
function demoAction(a){
 if(a==='freeze'){notePlayer.freeze();return}
 if(a==='rewind'){sample=14;enter();return}
 if(a==='again'){
  if(demo===3){startDemo(3);return}
  if(!refs().length)sample=12;
  if(noteMode!==0)setMode(0);
  enter()
 }
}

function line(){
 const {who,lines}=shellOf();
 if(!follow||page==='replay')return skyLine();
 if(moment[sample])return [sample===13?0:1,moment[sample][0]];
 if(sample===3)return [0,lines[2]];
 if(sample===2||sample===6)return [who,scene===0?extendedLine:lines[1].replace('\n　','').slice(0,-1)+'我想过好多次，到底该怎样才能把那一天记住。后来才明白，根本不用特意去想。哪怕只是街角的一块招牌，或者擦肩而过的某个人说了一句再普通不过的话，也会让我忽然想起那时候的天空，想起站在我身边的你。」'];
 if(isChoice())return [who,scene===0?'「还有一点时间。鹰志君，接下来想去哪里？」':lines[0]];
 return [who,lines[sample]]
}
function chapterLabel(replay,r){
 const n=chapterNo+1,ordinal=replay?'场景回想':('第'+(Array.from('〇一二三四五六七八九十')[n]||n)+'章');
 const title=replay?albumCaption(r):chapterNames[chapterNo]||chapterNames[1];
 return `<header class="episode28" aria-label="${ordinal}　${esc(title)}"><svg class="plume28" viewBox="0 0 60 87" fill="currentColor" aria-hidden="true">
 <path d="M5 82Q12 60 22 46Q31 32 43 20Q22 39 13 57C13 48 15 40 19 34L19 43Q24 28 32 22L31 27Q37 17 55 7C54 18 53 24 49 30L40 34L48 33Q42 42 34 47L28 48L34 49Q25 55 16 58Q11 68 7 82Z"/>
 <path d="M13 66Q27 59 32 55Q26 63 13 66M9 55Q5 48 10 39Q12 49 9 55" opacity=".76"/></svg>
 <div><span>${ordinal}</span><strong>${esc(title)}</strong></div></header>`
}
/* 章名挂在独立显示层。菜单关闭、台词翻页、选项重绘不改变章节时钟。 */
const chapterCue=(()=>{
 const el=document.getElementById('caption29');
 const fadeIn=500, duration=7000, fadeOut=600;
 let id=null, start=-Infinity, frame=0;
 let inside=false, manualFrom=0, manualStart=-Infinity;
 const curve=v=>{v=Math.min(1,Math.max(0,v));return v*v*(3-2*v)};
 const manual=now=>manualFrom+(Number(inside)-manualFrom)*curve((now-manualStart)/(inside?200:320));
 function paint(){
  cancelAnimationFrame(frame);frame=0;
  if(el.hidden)return;
  const now=performance.now(),dt=now-start;
  const a=Math.min(curve(dt/fadeIn),curve((duration-dt)/fadeOut));
  const opacity=Math.max(a,manual(now));
  el.style.opacity=String(opacity);
  el.setAttribute('aria-hidden',String(opacity<=0));
  // 静止时不逐帧绘制，淡出仍以进入本章的时刻为准。
  if(dt<fadeIn||(duration-fadeOut<=dt&&dt<duration)||now-manualStart<(inside?200:320))
   frame=requestAnimationFrame(paint)
 }
 let wake;
 function play(){
  if(el.hidden||id===null)return;
  start=performance.now();
  clearTimeout(wake);
  const beginFade=()=>{const left=start+duration-fadeOut-performance.now();if(left>0){wake=setTimeout(beginFade,Math.ceil(left));return}paint()};
  wake=setTimeout(beginFade,duration-fadeOut);
  paint()
 }
 function hover(active){
  if(active===inside)return;
  const now=performance.now();manualFrom=manual(now);manualStart=now;inside=active;paint()
 }
 function clearHover(){inside=false;manualFrom=0;manualStart=-Infinity;paint()}
 function sync(){
  el.hidden=!isStory()||storyHidden;
  if(el.hidden){
   if(page==='chapter'||page==='opening'||page==='title')id=null;
   clearHover();return
  }
  const replay=page==='replay', record=replay?albumList()[artIndex]||collections[0]:null;
  const next=replay?'replay:'+artIndex:'chapter:'+chapterNo;
  if(next===id){paint();return}
  id=next;el.innerHTML=chapterLabel(replay,record);
  if(qs.get('note')==='1'&&start===-Infinity&&!firstNote){firstNote=true;start=-duration;paint();return}
  play()
 }
 let firstNote=false;
 stage.addEventListener('pointermove',e=>{
  if(e.pointerType==='touch'||el.hidden||modal||e.buttons){hover(false);return}
  const r=stage.getBoundingClientRect();
  const x=(e.clientX-r.left)*1440/r.width,y=(e.clientY-r.top)*1080/r.height;
  const title=el.firstElementChild;
  const w=Math.max(304,title.offsetLeft+title.offsetWidth+20),h=Math.max(124,title.offsetTop+title.offsetHeight+15);
  const margin=inside?8:0;
  hover(x>=0&&x<w+margin&&y>=0&&y<h+margin)
 },{passive:true});
 stage.addEventListener('pointerleave',()=>hover(false));
 stage.addEventListener('pointercancel',clearHover);
 window.addEventListener('blur',clearHover);
 window.addEventListener('resize',clearHover);
 document.addEventListener('visibilitychange',clearHover);
 new MutationObserver(()=>{if(modal)clearHover()}).observe(layer,{childList:true});
 return {play,sync}
})();
const menuGlyph=`<svg viewBox="0 0 40 34" aria-hidden="true"><path d="M3 6H37 M3 17H37 M3 28H37" fill="none" stroke="#091a34" stroke-opacity=".57" stroke-width="4.55" stroke-linecap="round"/><path d="M3 6H37 M3 17H37 M3 28H37" fill="none" stroke="currentColor" stroke-width="2.9" stroke-linecap="round"/></svg>`;
function seekButton(dir){
 const prev=dir<0,title=prev?'上一选项':'下一选项',desc=prev?'回到上一个已达选项':'快进到下一个已达选项';
 const symbol=`<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M5 4.5v15M18.5 4.5L9.5 12l9 7.5" transform="${prev?'translate(0)':'translate(24 0) scale(-1 1)'}" stroke="currentColor" stroke-width="1.85" stroke-linejoin="round" stroke-linecap="round"/></svg>`;
 return B('reached:'+dir,symbol+'<span>'+title+'</span>','seek28',desc)
}
function layout(){
 const [who,txt]=line(),name=who&&val('姓名显示')?speaker(who):'';
 const alpha=val('高对比度')?.79:val('对话框不透明度')/100;
 // 留出 Noto Sans SC 的完整字面高度，避免大字号被测成单行。
 const font=val('对话字号'),lh=Math.max(font+val('行间距')+2,Math.ceil(font*1.46));
 const tag=name?B('voiceSettings',esc(name),'qName','角色语音设置'):'';
 const mini=`<div class="qMini">${I('listen:talk','sound','重听本句','',who<=0?'disabled':'')}${I('bookmark:'+lineCursor,'heart',book().has(lineCursor)?'取消收藏':'收藏本句',book().has(lineCursor)?'love':'')}${I('annotate','info','查看注释')}</div>`;
 const items=actionsStory.map(([a,t],j)=>B(a,icon(readTools[j])+'<span>'+modes[j]+'</span>',t===readingMode?'readingNow':'',modes[j]));
 if(page==='replay')items.splice(3,0,B('back',icon('back')+'<span>退出回想</span>','return28','退出回想'));
 else items.splice(3,0,seekButton(-1),seekButton(1));
 const menu=items.join('');
 const css=`--ink:7 16 34;--a:${alpha};--qsize:${font}px;--qlh:${lh}px;--stroke:${val('文字描边')*.16}px;`;
 return `<section class="qBox lower27 lookA alignB ${name?'':'noSpeaker'}" style="${css}" aria-label="剧情对白">
 <div class="qGlass"></div><div class="by26">${tag}</div>${mini}
 <p class="qText">${esc(txt)}</p><div class="cue26" aria-live="polite"></div><nav aria-label="阅读工具" class="qBar">${menu}</nav></section>`
}
function visual(){
 const replay=page==='replay',r=replay?albumList()[artIndex]||collections[0]:null;
 const art=`<img class="skBackdrop" src="${bg(replay?r[2]:backdrops[scene])}" alt="">${!replay&&scene<3?'<img class="skFigure" src="'+face('asu01')+'" alt="渡来明日香">':''}`;
 if(storyHidden)return `<section class="skScene" data-a="bodyClick">${art}</section>`;
 const choice=page==='choice';
 const info=B('quickMenu',menuGlyph,'menu28','快捷菜单');
 return `<section class="skScene sample26" data-a="bodyClick">${art}${info}${layout()}${choice?skyChoices():''}${readingMode?'<div class="skAuto">'+icon(readingMode==='自动'?'auto':'skip')+readingMode+'中</div>':''}</section>`
}
storyView=visual;
function distribute(box,which){
 const txt=line()[1],el=$('.qText',box),lh=parseFloat(getComputedStyle(el).lineHeight);
 const h=parseFloat(getComputedStyle(box).getPropertyValue('--capacity'))||144;
 el.style.height=(Math.max(1,Math.floor(h/lh))*lh)+'px';
 const chars=Array.from(txt),parts=[];
 let start=0;
 const fits=n=>{el.textContent=chars.slice(start,n).join('');return el.scrollHeight<=el.clientHeight+1&&el.scrollWidth<=el.clientWidth+1};
 while(start<chars.length){
  let low=start+1,high=chars.length;
  if(fits(high))low=high;
  else while(low<high){const mid=Math.ceil((low+high)/2);if(fits(mid))low=mid;else high=mid-1}
  if(low<chars.length){
   const room=low-start,remaining=chars.length-start;
   const aim=remaining/Math.ceil(remaining/room),min=Math.floor(aim*.68);
   let split=0,best=Infinity;
   for(let j=start+Math.max(1,min);j<=low;j++){
    if(chars.length-j<Math.min(12,min)||/[「『（《【“]/u.test(chars[j-1])||/[」』），。！？、：；…》】”]/u.test(chars[j]||''))continue;
    const penalty=/[。！？…」]/u.test(chars[j-1])?0:/[，、：；]/u.test(chars[j-1])?room*.105:room*.6;
    const cost=Math.abs(j-start-aim)+penalty;
    if(cost<best){split=j;best=cost}
   }
   low=split||low;
   while(low>start+1&&(/[「『（《【“]/u.test(chars[low-1])||/[」』），。！？、：；…》】”]/u.test(chars[low]||'')))low--;
   while(low>start+1&&!fits(low))low--
  }
  parts.push(chars.slice(start,low).join(''));start=low
 }
 const p=clamp(which,0,parts.length-1),last=p===parts.length-1;
 el.textContent=parts[p];const opt=$('.skyOptions',box.parentElement);
 if(opt)opt.hidden=!last;
 const cue=$('.cue26',box);
 const end=icon('nextPage');
 cue.innerHTML=(parts.length>1?(p?I('prevLeaf','left','上一页'):'')+`<span>${p+1} / ${parts.length}</span>`:'')+(!opt||!last?B('bodyClick',last?end:icon('right'),'cueAction',last?'下一句':'下一页'):'');
 return [parts,p]
}
paginate=function(){
 const el=$('#base .qBox');if(!el)return;
 [leaves,leafNum]=distribute(el,leafNum)
};

const restore=()=>{if(isStory())paginate()};
document.fonts.ready.then(restore);document.fonts.addEventListener('loadingdone',restore);
function enter(){
 stopDemo();notePlayer.reset();
 if(modal){undoModal=null;closeModal()}
 historyPages=[];follow=true;storyHidden=false;readingMode='';marked=-1;leafNum=0;lineCursor=8;
 count=optionCounts[cases.indexOf(sample)]||7;readHint=isChoice();stress='';holdStudy='';sceneIndex=scene;
 go(isChoice()?'choice':'story',false)
}
function jumpChoice(dir){
 const slot=sample===6?3:cases.indexOf(sample);
 const idx=(slot<0?(dir<0?1:0):slot)+dir;
 if(idx<0||idx>=cases.length){toast(dir<0?'已到第一个选项':'已到最后一个选项');return}
 ask(dir<0?'回到上一个选项？':'前往下一个选项？','跳转后可以重新选择。','前往',()=>{sample=cases[idx];enter()})
}
skyNext=function(){
 if(demo)stopDemo();
 if(readingMode==='自动'&&!slip.hidden&&(notePlayer.held()||slip.matches(':hover,:focus-within'))){
  clearTimeout(storyTimer);storyTimer=setTimeout(()=>{if(readingMode==='自动'&&page==='story'&&!storyHidden){if(modal||document.hidden)refreshSky();else skyNext()}},230);return
 }
 if(!follow)return oldNext();
 if(leafNum+1<leaves.length){leafNum++;paginate();if(readingMode)showPage();return}
 if(page!=='story')return;
 leafNum=0;const before=readingMode;
 if(moment[sample])sample=({14:9,9:10,10:11,11:12,12:15,15:13,13:4})[sample];else if(sample===2)sample=3;else if(sample===3)sample=1;else if(sample===1)sample=0;else sample=4;
 count=3;readHint=sample===4;readingMode=isChoice()?'':before;marked=-1;
 go(sample===4?'choice':'story',false)
};

skyAction=function(a){
 if(a==='annotate'){detail31();return true}
 if(a==='index'){demoAction('again');return true}
 if(a==='reached:-1'||a==='reached:1'){jumpChoice(a==='reached:-1'?-1:1);return true}
 if(a.startsWith('logJump:')){follow=false;scene=0;sample=1}
 if(a==='item:0'){follow=false;scene=sample=0}
 if(a==='stepUI:1'||a==='stepUI:-1'){stepUI(Number(a.split(':')[1]));return true}
 return priorAction(a)
};
back=function(){
 if(!modal&&isStory()&&page!=='replay'){
  if(storyHidden){storyHidden=false;showPage();return}
  if(!historyPages.length){run('quickMenu');return}
 }
 priorBack()
};
stepUI=d=>{scene=(scene+d+scenes.length)%scenes.length;enter()};
showBoard=()=>{sample=9;enter()};
function selectBox(type,label,list,value){
 return `<label class="choice26">${label}<select data-test="${type}" aria-label="${label}">${list.map((l,i)=>`<option value="${i}" ${i===value?'selected':''}>${l}</option>`).join('')}</select></label>`
}
function tools26(){
 return selectBox('scene','场景',scenes,scene)+selectBox('text','示例',shortcuts.map(i=>samples[i]),shortcuts.indexOf(sample))+selectBox('mode','注释',modeLabels,noteMode)+`<label class="scrub26">不透明度<input type="range" min="25" max="85" value="${val('对话框不透明度')}" aria-label="不透明度" data-test="alpha"><output>${val('对话框不透明度')}%</output></label><label class="choice26">字号<select data-test="size" aria-label="字号">${Array.from({length:17},(_,n)=>n+24).map(v=>`<option value="${v}" ${v===val('对话字号')?'selected':''}>${v}</option>`).join('')}</select></label><button data-lab="restore" title="恢复默认字号与不透明度">重置</button>`;
}

function previewControl(k){
 if(modal||!isStory())return;
 if(storyHidden){storyHidden=false;showPage()}
 if(k==='n'){run('annotate');return}
 if(k==='t'&&page!=='replay'){chapterNo=chapterNo?0:1;enter();return}
 if(k==='r')chapterCue.play()
}
function cueTools(){
 return `<div class="demo31">${['单页','两页','新注释接替'].map((l,i)=>'<button data-note="'+(i+1)+'"><i>'+(i+1)+'</i>'+l+'</button>').join('')}</div>
 <button data-demo="again" title="按 0 重播">${icon('back')}重播</button>
 <button data-demo="freeze" title="按 J 暂停或继续注释计时"><span>定格</span></button><i></i>`
}
dock=function(){
 chapterCue.sync();
 if(!val('对话注释'))noteMode=2;else if(noteMode===2)noteMode=0;

 $('#dock').innerHTML=(isStory()?cueTools()+tools26():'<button data-lab="resume">返回对白</button>')+'<i></i>'+I('hide','hide','隐藏预览栏 H')+I('full','full','全屏 F');
 markDemo();notePlayer.sync()
};
document.addEventListener('click',e=>{
 const input31=e.target.closest('[data-note],[data-demo]');if(input31){
  e.preventDefault();e.stopImmediatePropagation();
  if(modal)return;
  if(input31.dataset.note!==undefined)startDemo(+input31.dataset.note);else demoAction(input31.dataset.demo);
  return
 }

 const demo=e.target.closest('[data-preview]');if(demo){previewControl(demo.dataset.preview);return}
 const control=e.target.closest('[data-lab]');if(!control)return;
 if(control.dataset.lab==='restore'){settings['对话框不透明度']=59;settings['对话字号']=34;leafNum=0;showPage()}
 else enter()
},true);
document.addEventListener('input',e=>{
 const el=e.target;if(el.dataset.test!=='alpha')return;
 settings['对话框不透明度']=+el.value;
 el.nextElementSibling.textContent=el.value+'%';
 for(const b of $$('.qBox'))b.style.setProperty('--a',val('高对比度')?.79:+el.value/100)
});
document.addEventListener('change',e=>{
 const el=e.target;if(!el.dataset.test)return;const n=+el.value;el.blur();
 if(el.dataset.test==='alpha'){el.blur();return}
 if(el.dataset.test==='size'){settings['对话字号']=n;leafNum=0;showPage();return}
 if(el.dataset.test==='scene')scene=n;
 if(el.dataset.test==='mode'){stopDemo();setMode(n);showPage();return}
 if(el.dataset.test==='text')sample=shortcuts[n];
 enter()
});
skyKeys=function(e){
 const k=e.key.toLowerCase();
 if(!e.ctrlKey&&!e.altKey&&!e.metaKey&&!e.target.matches('input,select,textarea')&&!modal){
  let task;
  if(isStory()&&page!=='replay'){
   if(/^[123]$/.test(k))task=()=>startDemo(+k);
   if(k==='j')task=()=>demoAction('freeze');
   if(k==='0')task=()=>demoAction('again');
   if(k==='p')task=()=>demoAction('rewind');
   if(['4','5','6','7','8','9'].includes(k))task=()=>{sample=({4:10,5:11,6:12,7:4,8:5,9:2})[k];enter()};
   if(e.target.closest('#slip31')&&k===' '){e.stopImmediatePropagation();return}
  }
  if(task){e.preventDefault();e.stopImmediatePropagation();if(!e.repeat)task();return}
 }
 if(!e.ctrlKey&&!e.altKey&&!e.metaKey&&!e.target.matches('input,select,textarea')&&isStory()&&['n','r','t'].includes(k)&&(!modal||modal==='annotation'&&k==='n')){
  e.preventDefault();e.stopImmediatePropagation();
  if(!e.repeat){if(modal==='annotation')run('close');else previewControl(k)}
  return
 }
 prevKeys(e)
};
if(qs.has('a'))settings['对话框不透明度']=clamp(parseInt(qs.get('a'))||59,25,85);
if(qs.has('s'))settings['对话字号']=clamp(parseInt(qs.get('s'))||34,24,40);
if(qs.get('pure')==='1')document.body.classList.add('pure');
setMode(noteMode);
guide=2;
chapterNo=param('chapter',chapterNames.length,0);
if(qs.has('demo'))startDemo(param('demo',4,2)||2);else enter();
if(qs.get('note')==='1')run('annotate');
else if(qs.get('play')==='1'){settings['自动阅读间隔']=4;run('auto')}
})();
