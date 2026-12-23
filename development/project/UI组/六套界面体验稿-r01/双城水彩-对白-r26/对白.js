'use strict';
(()=>{
const key='ABCDEF', palettes=[
 ['栖羽','停栖小鸟与轻薄的弧线','7 32 56'],
 ['暮映','无边渐层，居中字幕','7 16 34'],
 ['侧写','圆形肖像与独立姓名栏','9 38 48'],
 ['双城','水彩天际线与雾白名签','10 38 74'],
 ['冬庭','淡金细线与手绘角饰','37 25 49'],
 ['行间','竖排姓名与独立工具条','13 24 44']];
const scenes=['黄昏街角','晴昼天台','夜色街灯','街景空镜','明亮 CG','深色 CG'];
const samples=['短句','双行对白','长文分页','旁白','三项选择','七项选择','分页后选择'];
const scripts=[
 ['「再等一下。还有十秒钟。」','「鹰志君，你看。橱窗里的雪，好像是往上飘的。\n　要是一直这么飘下去，会不会又回到天上呢？」','橱窗里的灯一盏盏亮了起来。她把手藏进围巾里，往玻璃前又挪了一小步。'],
 ['「今天就从这里绕回去吧。」','「天气真好，连天台的扶手都晒得暖洋洋的。\n　趁下一节课还没开始，再陪我待一会儿吧。」','风从教学楼的另一侧吹来。她轻轻按住了帽檐，阳光从指缝间漏了下来。'],
 ['「咦，已经这么晚了吗？」','「刚才还觉得时间多得用不完，转眼就天黑了。\n　鹰志君，我们再走一小段，好不好？」','街灯依次亮了起来，玻璃映出两个人的影子。有那么一瞬间，我忘记了接下来要说的话。'],
 ['「你看，是不是又要下雪了？」','「来这里的路上，我一直在想一件事。\n　要是那天我们没有遇见，今天我会在哪里呢？」','风停了。街上只剩下脚步声。抬起头，两座大厦之间，露出一小片蓝得透明的天空。'],
 ['「你看，云散开了。」','「鹰志君，快抬头。刚才那朵云已经不见了。\n　原来夏天的天空，能一直蓝到那么远的地方啊。」','她迎着风按住草帽，笑了一下。白色的缎带在风中轻轻扬起，又落回她的肩上。'],
 ['「再坐一会儿吧。」','「你不用急着回答我。反正，我也还没想好。\n　就这样，安安静静地再待一会儿吧。」','远处的声音渐渐低了下去。我没有说话，只听见她轻轻地笑了一声。']
];
const param=(s,max,def)=>{let v=qs.get(s);return v!==null&&/^\d+$/.test(v)&&+v<max?+v:def};
let idx=Math.max(0,key.indexOf((qs.get('v')||'-').toUpperCase())),cut=qs.get('grid')!=='full',sample=param('text',7,1),scene=param('scene',6,0),boardTop=0;
const originalCover=cover,oldNext=skyNext,priorBack=back,prevKeys=skyKeys,priorAction=skyAction;
let follow=true;
cover=()=>originalCover().replace(skyImage,'双城水彩-双标预览-r25/双城水彩-Wing Quest 双标预览.png');
const flight=`<svg viewBox="0 0 302 54" class="flight26" fill="none" aria-hidden="true"><path d="M1 45Q92 54 163 27T300 3M72 52Q127 48 178 25T283 1" stroke="currentColor" stroke-width="1.1"/><path d="M122 41Q156 9 187 9Q146 42 122 41ZM156 33Q168 16 211 26Q191 34 156 33Z" fill="currentColor" opacity=".84"/></svg>`;
const feather=`<svg viewBox="0 0 65 50" class="feather26" aria-hidden="true"><g fill="currentColor"><path d="M6 45C32 22 53 27 63 4C47 5 40 4 28 11L23 19L23 13Q15 18 12 34Q29 17 50 14Q31 21 13 37L2 47Z"/><path d="M16 37Q29 34 37 29L30 28L42 26Q52 23 58 13Q46 23 35 26Z"/></g></svg>`;
const tendril=`<svg viewBox="0 0 172 72" aria-hidden="true" class="vine26" fill="none" stroke="currentColor" stroke-width="1.25"><path d="M2 71V30Q2 2 31 2H169M2 7Q19 48 76 9Q43 42 55 47Q69 52 64 38M2 9Q21 13 21 31Q21 48 14 55M34 23Q48 16 49 12Q51 5 45 5Q36 7 46 17Q60 26 95 17Q123 10 145 11"/><g fill="currentColor" stroke="none"><path d="M19 27Q32 35 22 57Q24 38 19 27M81 15Q98 5 122 9Q110 16 81 15M98 17Q111 16 128 23Q114 24 98 17"/><circle cx="77" cy="9" r="2.1"/><circle cx="169" cy="2" r="1.6"/></g></svg>`;
const mot=[flight+winglet,'','','<span class="winter26"></span>',[0,1,2,3].map(i=>tendril).join(''),''];
const modes=['历史','自动','快进','存档','读档','流程图','设置','隐藏','标题'];
const shellOf=()=>({who:scene===5?2:1,lines:scripts[scene]});
function line(){
 const {who,lines}=shellOf();
 if(!follow||page==='replay')return skyLine();
 if(sample===3)return [0,lines[2]];
 if(sample===2||sample===6)return [who,scene===0?extendedLine:lines[1].replace('\n　','').slice(0,-1)+'我想过好多次，到底该怎样才能把那一天记住。后来才明白，根本不用特意去想。哪怕只是街角的一块招牌，或者擦肩而过的某个人说了一句再普通不过的话，也会让我忽然想起那时候的天空，想起站在我身边的你。」'];
 if(sample===4||sample===5)return [who,scene===0?'「还有一点时间。鹰志君，接下来想去哪里？」':lines[0]];
 return [who,lines[sample]]
}
function layout(id,small=false){
 const [who,txt]=line(),name=who&&val('姓名显示')?speaker(who):'',tone=palettes[id][2];
 const alpha=val('高对比度')?.79:val('对话框不透明度')/100;
 const font=val('对话字号'),lh=font+val('行间距');
 const show=!!name,tag=show?B('voiceSettings',esc(name),'qName','角色语音设置'):'';
 const portrait=id===2&&name?`<span class="cameo26" aria-hidden="true">${who>0?'<img src="'+face(cast[who][2])+'" alt="">':winglet}</span>`:'';
 const mini=`<div class="qMini">${I('listen:talk','sound','重听本句','',who<=0?'disabled':'')}${I('bookmark:'+lineCursor,'heart',book().has(lineCursor)?'取消收藏':'收藏本句',book().has(lineCursor)?'love':'')}${val('对话注释')?I('annotate','info','查看注释'):''}</div>`;
 const menu=actionsStory.map(([a,t],j)=>B(a,icon(readTools[j])+'<span>'+modes[j]+'</span>',t===readingMode?'readingNow':'',modes[j])).join('');
 const css=`--ink:${tone};--a:${alpha};--qsize:${font}px;--qlh:${lh}px;--qfont:${serifSet[val('阅读字体')]};--stroke:${val('文字描边')*.34}px;`;
 return `<section class="qBox q${key[id]} ${name?'':'noSpeaker'}" style="${css}" data-look="${key[id]}" aria-label="${palettes[id][0]}">
 <div class="qGlass"></div><div class="art26" aria-hidden="true">${mot[id]}</div><div class="by26">${portrait}${tag}</div>${mini}
 <p class="qText">${esc(txt)}</p><div class="cue26" aria-live="polite"></div><nav aria-label="阅读工具" class="qBar">${menu}</nav></section>`
}
function visual(id,small=false){
 const replay=page==='replay',r=replay?albumList()[artIndex]||collections[0]:null;
 const art=`<img class="skBackdrop" src="${bg(replay?r[2]:backdrops[scene])}" alt="">${!replay&&scene<3?'<img class="skFigure" src="'+face('asu01')+'" alt="渡来明日香">':''}`;
 if(storyHidden&&!small)return `<section class="skScene" data-a="bodyClick">${art}</section>`;
 const choice=sample>=4||(!small&&page==='choice');
 const info=`<div class="skLabel"><em>${replay?'Scene':num(chapterNo+1)}</em><span>${replay?albumCaption(r):chapterNo?'冬日的约定':'橱窗里的雪'}</span></div><div class="skNav">${replay?B('back',icon('back')+'退出回想','flex'):I('reached:-1','left','上一个已达选项')+I('reached:1','right','下一个已达选项')}${I('quickMenu','menu','快捷菜单')}</div>`;
 return `<section class="skScene sample26" data-a="bodyClick">${art}${info}${layout(id,small)}${choice?skyChoices():''}${readingMode?'<div class="skAuto">'+icon(readingMode==='自动'?'auto':'skip')+readingMode+'中</div>':''}</section>`
}
storyView=()=>visual(idx);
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
 const end='AF'.includes(box.dataset.look)?feather:icon('nextPage');
 cue.innerHTML=(parts.length>1?(p?I('prevLeaf','left','上一页'):'')+`<span>${p+1} / ${parts.length}</span>`:'')+(!opt||!last?B('bodyClick',last?end:icon('right'),'cueAction',last?'下一句':'下一页'):'');
 return [parts,p]
}
paginate=function(){
 const el=$('#base .qBox');if(!el)return;
 [leaves,leafNum]=distribute(el,leafNum)
};
const splitAll=()=>$$('#review .qBox').forEach(b=>distribute(b,0));
const restore=()=>{if(page==='board')splitAll();else if(isStory())paginate()};
document.fonts.ready.then(restore);document.fonts.addEventListener('loadingdone',restore);
function prepare(){
 follow=true;storyHidden=false;readingMode='';marked=-1;leafNum=0;lineCursor=8;count=sample===4?3:7;readHint=sample>=4;guide=guide||1;stress='';holdStudy='';sceneIndex=scene;chapterNo=0;
}
function enter(n,keep=false){
 const fromGrid=!board.hidden;idx=(n+6)%6;
 if(fromGrid){boardTop=board.scrollTop;board.replaceChildren();board.hidden=true;document.body.classList.remove('overview')}
 if(modal){undoModal=null;closeModal()}
 if(keep&&!fromGrid&&isStory()){showPage();return}
 prepare();historyPages=[];go(sample>=4?'choice':'story',false)
}
skyNext=function(){
 if(!follow)return oldNext();
 if(leafNum+1<leaves.length){leafNum++;paginate();if(readingMode)showPage();return}
 if(page!=='story')return;
 leafNum=0;const before=readingMode;
 if(sample===2)sample=3;else if(sample===3)sample=1;else if(sample===1)sample=0;else sample=4;
 count=3;readHint=sample===4;readingMode=sample>=4?'':before;marked=-1;
 go(sample===4?'choice':'story',false)
};
skyAction=function(a){
 if(a.startsWith('logJump:')){follow=false;scene=0}
 if(a==='item:0'){follow=false;scene=sample=0}
 if(a==='stepUI:1'||a==='stepUI:-1'){enter(idx+Number(a.split(':')[1]),true);return true}
 return priorAction(a)
};
back=function(){if(!modal&&isStory()&&!storyHidden&&!historyPages.length&&page!=='replay'){showBoard();return}priorBack()};
stepUI=d=>enter(idx+d,true);

function selectBox(type,label,list,value){
 return `<label class="choice26">${label}<select data-test="${type}" aria-label="${label}">${list.map((l,i)=>`<option value="${i}" ${i===value?'selected':''}>${l}</option>`).join('')}</select></label>`
}
function tools26(){
 return selectBox('scene','场景',scenes,scene)+selectBox('text','示例',samples,sample)+`<label class="scrub26">不透明度<input type="range" min="25" max="85" value="${val('对话框不透明度')}" aria-label="不透明度" data-test="alpha"><output>${val('对话框不透明度')}%</output></label><label class="choice26">字号<select data-test="size" aria-label="字号">${Array.from({length:17},(_,n)=>n+24).map(v=>`<option value="${v}" ${v===val('对话字号')?'selected':''}>${v}</option>`).join('')}</select></label><button data-lab="restore" title="恢复默认字号与不透明度">重置</button>`;
}
const showSize=()=>{
 for(const panel of $$('.crop26')){const w=panel.clientWidth/1440;panel.firstElementChild.style.transform='scale('+w+')'}
};
new ResizeObserver(showSize).observe(board);
function recards(){
 const list=$('#samples26');list.classList.toggle('wideMode',!cut);
 list.innerHTML=palettes.map(([name,info],i)=>`<div class="pick26" role="button" tabindex="0" data-case="${i}" aria-label="打开 ${key[i]} ${name}"><div class="crop26"><div class="fly26" inert>${visual(i,true)}</div></div><div class="cap26"><i>${key[i]}</i><b>${name}</b><small>${info}</small>${icon('right')}</div></div>`).join('');
 showSize();splitAll();
 $$('#modes26 button').forEach(b=>b.setAttribute('aria-pressed',String((b.dataset.lab==='near')===cut)))
}
showBoard=function(){
 const was=page==='board';if(was)boardTop=board.scrollTop;
 if(page==='flow')saveCam();
 clearTimeout(storyTimer);undoModal=null;closeModal();dismissTip();clearEffects();stopMusic();home.replaceChildren();page='board';
 prepare();document.body.classList.add('overview');board.hidden=false;
 board.innerHTML=`<div class="folio26"><header class="mast26"><div>${winglet}<h1>对白六案</h1><em>Under the innocent sky.</em></div><div class="chips26" id="modes26"><button data-lab="near">对白局部</button><button data-lab="far">完整画面</button></div></header>
 <div class="tools26">${tools26()}<span class="help26">点击画面试读　1 – 6 切换</span></div><div id="samples26"></div>
 <div class="footer26">1440 × 1080　 ·　 G 返回对照　 ·　 H 隐藏预览栏　 ·　 Space 隐藏对白　 ·　 F 全屏</div></div>`;
 recards();board.scrollTop=boardTop
};
dock=function(){
 const row=$('#dock');
 row.innerHTML=B('index',icon('grid')+'对照','key','返回六案 G')+`<div class="switch26">${palettes.map(([name],i)=>`<button data-case="${i}" title="${name}" aria-pressed="${idx===i}">${key[i]}<small>${name}</small></button>`).join('')}</div><i></i>`+(isStory()?tools26():`<button data-lab="resume">返回对白</button>`)+'<i></i>'+I('hide','hide','隐藏预览栏 H')+I('full','full','全屏 F')
};
function control26(a){
 if(a==='near'||a==='far'){cut=a==='near';recards();board.scrollTop=0;return}
 if(a==='restore'){settings['对话框不透明度']=59;settings['对话字号']=34}
 if(page==='board')showBoard();else enter(idx,a==='restore'&&isStory())
}
document.addEventListener('click',e=>{
 const el=e.target.closest('[data-case],[data-lab]');if(!el)return;
 e.preventDefault();e.stopImmediatePropagation();
 if(el.dataset.case!==undefined)enter(+el.dataset.case,true);else control26(el.dataset.lab)
},true);
document.addEventListener('input',e=>{
 const el=e.target;if(el.dataset.test!=='alpha')return;
 settings['对话框不透明度']=+el.value;
 el.nextElementSibling.textContent=el.value+'%';
 for(const b of $$('.qBox'))b.style.setProperty('--a',val('高对比度')?.79:+el.value/100)
});
document.addEventListener('change',e=>{
 const el=e.target;if(!el.dataset.test)return;const n=+el.value;
 if(el.dataset.test==='alpha'){el.blur();return}
 if(el.dataset.test==='size')settings['对话字号']=n;
 if(el.dataset.test==='scene')scene=n;
 if(el.dataset.test==='text'){sample=n;if(sample>=4&&page==='board')cut=false}
 if(page==='board')showBoard();else enter(idx)
});
skyKeys=function(e){
 const k=e.key.toLowerCase();
 if(modal||e.ctrlKey||e.altKey||e.metaKey||e.target.matches('input,select,textarea')){prevKeys(e);return}
 const open=page==='board',tile=e.target.closest('[data-case]');
 let act=null;
 if(open&&tile&&(k==='enter'||k===' '))act=()=>enter(+tile.dataset.case);
 else if(/^[1-6]$/.test(k))act=()=>enter(Number(k)-1,true);
 else if(k==='g'||k==='i')act=()=>{if(!open)showBoard()};
 else if(!open&&['arrowleft','arrowright'].includes(k)&&page==='story')act=()=>enter(idx+(k==='arrowleft'?-1:1),true);
 else if(k==='f'&&open)act=()=>run('full');
 else if(k==='h'&&open)act=()=>{cut=!cut;recards()};
 if(act){e.preventDefault();e.stopImmediatePropagation();if(!e.repeat)act();return}
 prevKeys(e)
};
if(qs.has('a'))settings['对话框不透明度']=clamp(parseInt(qs.get('a'))||59,25,85);
if(qs.has('s'))settings['对话字号']=clamp(parseInt(qs.get('s'))||34,24,40);
if(qs.has('v'))enter(idx);else showBoard();
})();
