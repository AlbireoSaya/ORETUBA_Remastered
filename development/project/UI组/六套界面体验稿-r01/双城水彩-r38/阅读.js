'use strict';
const names38=['开始游戏','继续游戏','读取存档','流程图','鉴赏模式','系统设置'];
let pos38=0,voice38=null,backlog38=false,reading38=null,hold38=false,shot38=null,plainShot=false,after38=null,shotHTML38='',resumeMode38=0;
const intro38=examples38[0];
const dialog38=(j=0)=>({title:intro38[0],role:1,image:intro38[2],actor:intro38[3],text:lines[j][0],notes:lines[j][1],step:j});
const record38=()=>view38==='reader'?{...reading38,leaf,stage:[...user38().stage]}:user38().record||dialog38();
const spoken38=[
 [1009,'“羽田君。对吧？我是渡来，请多指教。”'],[1010,'“所以呢。你说要跟我交往，可我得陪你干什么啊？”'],[1012,'“嗯。我想也是。那么，你对我没别的事？”'],[1013,'“哦。那就这样。拜拜”']
].map(([voice,text],i)=>({...dialog38(),image:'bg41a',title:chapters['OT:s01_02b.sob'],voice,text,notes:[],uid:i}));
for(const u of sets38)u.logs=spoken38.map(x=>({...x}));
function drawTitle38(){
 const menu=names38.map((t,i)=>B('front:'+i,'<span>'+t+'</span><em>'+['New Game','Continue','Load','Flowchart','Gallery','Config'][i]+'</em>','plain38',t)).join('');
 paint38('<section class="skyTitle"><img src="双城水彩-双标预览-r25/双城水彩-Wing Quest 双标预览.png" alt="我们没有翅膀 Remastered 与 Wing Quest"><nav aria-label="主菜单"><div class="washTitle">'+watery+'</div>'+menu+'</nav></section>','front38');
 const move=i=>{pos38=i;const root=$('.skyTitle');root.classList.toggle('other',i!==0||root.matches(':focus-within'));root.style.setProperty('--place',i);$$('button',root).forEach((b,j)=>b.classList.toggle('lit',j===i))};
 $$('button',ux).forEach((b,j)=>{b.onpointerenter=b.onfocus=()=>move(j)});move(0)
}
function continue38(){
 const u=user38(),available=u.db.map((db,b)=>[db[newest38(b)],id38(b,newest38(b))]).filter(x=>x[0]).sort((a,b)=>b[0].t-a[0].t);
 if(!available.length)return say('暂无可继续的进度');
 const [d,id]=available[0];if(!val('读取前确认'))return read38(d,id);
 ask38('继续游戏？',d.stamp+'　'+d.title+'　'+personName(d),'继续',()=>read38(d,id))
}
calls.front=i=>[()=>{user38().stage=[0,0,4];goto38('reader','start')},continue38,()=>goto38('vault',2),()=>goto38('map'),()=>goto38('album',0),()=>goto38('settings',1)][i]();
hotkeys.title=e=>{
 if(e.key==='Escape'){home38(true);return true}
 if(e.key==='Enter')handle('front:'+pos38);
 else if(e.key.startsWith('Arrow'))$$('button',ux)[(pos38+(['ArrowLeft','ArrowUp'].includes(e.key)?5:1))%6].focus();
 else return false;return true
};
function home38(quit=false){
 const done=()=>quit?pop('exit','已结束本次演示','<p>浏览器窗口和本页演示进度均已保留。</p>',btn('toTitle','home','返回标题','primary')):calls.toTitle();
 if(val(quit?'退出前确认':'回标题前确认'))ask38(quit?'退出游戏？':'回到标题画面？','尚未保存的阅读进度将丢失。',quit?'退出':'回到标题',done);else done()
}
calls.toTitle=()=>goto38('title',undefined,'clear');
function transition38(text,fn,duration=700){
 const ticket=++transition38.serial;
 goto38('transition',text,'replace');
 const id=setTimeout(()=>{if(ticket===transition38.serial&&view38==='transition')fn()},val('减少动态效果')?150:duration);onLeave=()=>clearTimeout(id)
}
transition38.serial=0;
handlers.transition=text=>paint38('<div class="pass38">'+winglet+'<h2>'+esc(text)+'</h2><i></i></div>');
const opts38=['推开那扇亮着灯的木门','跟着人群慢慢走去车站','在橱窗前再站一会儿','去天桥上看一看夜景','买两杯热可可暖暖手','绕路走过那条商店街','问问明日香想去哪儿'];
function question38(n=3,more={}){
 return {...dialog38(),text:'「还有一点时间。鹰志君，接下来想去哪里？」',notes:[],options:opts38.slice(0,n),...more}
}
function answerBox38(){
 const options=reading38.options,n=options.length,split=n<=3?n:Math.ceil(n/2);
 const sel=(t,j)=>B('choice38:'+j,'<em>'+num(j+1)+'</em><span>'+esc(t)+'</span>'+icon('right')+(user38().goal&&j===Math.min(2,n-1)?'<b>推荐</b>':'')+(reading38.gold&&j===Math.min(2,n-1)?'<i>新 CG</i>':''),'',t);
 const cells=options.map(sel);
 return '<div class="answers38 skyOptions '+(n<=3?'center38':'')+'"><div>'+cells.slice(0,split).join('')+'</div><div>'+cells.slice(split).join('')+'</div></div>'
}
function logLine38(d){
 const u=user38();if(d.uid!==undefined&&u.logs[d.uid]?.text===d.text)return;
 d.uid=u.logs.length;u.logs.push({...d})
}
function pause38(){
 auto=fast=false;clearInterval(typing);clearTimeout(timer);timer=typing=0;hold38=false;
 $$('.readingNow',scene).forEach(x=>x.classList.remove('readingNow'));$('.run38')?.remove()
}
function cacheReading38(){
 if(!reading38)return;
 if(!reading38.recall)user38().record=record38();pause38();stopVoice38();
 lines.length=4;scenery.length=6;chapterNames[0]=intro38[0];sceneId=0;changedScene=false;leaf=0;part=0;
 if(after38){Object.assign(settings,after38);after38=null}
}
function drawRead38(d,chapter=false,animate=false){
 const u=user38(),prev=reading38?.title;
 reading38={...d};if(!d.recall)logLine38(reading38);
 if(d.options){if(auto||fast)resumeMode38=auto?1:2;pause38()}
 part=4;leaf=d.leaf||0;
 lines[4]=[d.text,d.options?[]:d.notes||[]];
 scenery[6]=[d.title,d.image,d.actor];changedScene=true;sceneId=6;
 chapterNames[0]=d.title;chapterNo=0;bookmarked=u.likes.has(reading38.uid);isRead=!!d.seen;
 orig38.fill(false);
 const speaker=$('.qName',scene);speaker.textContent=cast[d.role]?.[0]||'';
 $('.by26',scene).hidden=!d.role||!val('姓名显示');
 const menu=$('.menu28',scene);menu.dataset.a='quickMenu';menu.title='快捷菜单';menu.setAttribute('aria-label','快捷菜单');
 const shell=$('.shell',scene);
 if(chapter||prev!==d.title)chapterMotion();
 if(d.options){shell.insertAdjacentHTML('beforeend',answerBox38());drawText();if(val('选项自动聚焦')&&leaf===sheets.length-1)$('.answers38 button').focus({preventScroll:true})}
 if(d.recall)$('.episode28 span',scene).textContent='场景回想';
 if(animate&&!d.options)readPage(true);else readPage(false);
 if(auto||fast)shell.insertAdjacentHTML('beforeend','<div class="run38">'+icon(auto?'auto':'skip')+(auto?'自动阅读':'快进中')+'</div>');
 if(!d.recall)u.record=record38();
 if(d.recall){for(const el of $$('.qBar button,.qMini button',scene)){if(['tool:3','tool:4','bookmark','reached:-1','reached:1','tool:0','tool:5','tool:6'].includes(el.dataset.a)){el.disabled=true;el.title='回想中不可用'}}
 const exit=$('.menu28');exit.title='返回场景回想';exit.setAttribute('aria-label',exit.title);exit.dataset.a='back'}
}
handlers.reader=arg=>{
 ux.hidden=true;app.hidden=true;trial=true;app.inert=true;plane.classList.add('trial');
 resumeMode38=0;const u=user38(),d=typeof arg==='object'&&arg?arg:arg==='start'?dialog38():u.record||dialog38();
 if(d.style){after38={};for(const [k,v] of Object.entries(d.style)){after38[k]=settings[k];settings[k]=v}}
 drawRead38(d,true);if(arg==='start')auto38(1)
};
advance=function(){
 if(view38!=='reader')return orig38.next();
 if(panel)return;
 const shell=$('.shell');if(shell.classList.contains('vanish')){shell.classList.remove('vanish');return}
 if($('.rail38'))return calls.quickMenu();
 if(typing){clearInterval(typing);typing=0;drawText();readPage(false);return}
 if(leaf<sheets.length-1){leaf++;drawText();readPage(!reading38.options);if(leaf===sheets.length-1&&reading38.options&&val('选项自动聚焦'))$('.answers38 button').focus({preventScroll:true});return}
 if(reading38.options)return;
 if(reading38.recall)return back38();
 const step=reading38.step||0,u=user38();u.read.add(step);
 if(step===3){drawRead38(question38(3));auto38(2);return}
 if(fast&&!val('快进范围')&&!u.read.has(step+1))pause38();
 const d=dialog38(step+1);d.seen=u.read.has(step+1);d.title=reading38.title;d.role=reading38.role;d.image=reading38.image;d.actor=reading38.actor;
 drawRead38(d,false,true)
};
function seek38(dir){
 ask38(dir<0?'返回上一选项？':'前往下一选项？','将移动到已经到达的选择支。','跳转',()=>{pause38();drawRead38(question38(dir<0?2:3))})
}
function stopVoice38(){if(voice38){voice38.pause();voice38=null}$$('.talk38').forEach(x=>x.classList.remove('talk38'))}
function speak38(d){
 stopVoice38();if(!d?.voice)return say('这句示例对白没有对应语音');
 const a=voice38=new Audio('../../资源组/krkr素材库/ot/voice/ot_asu'+d.voice+'.ogg');a.volume=channelLevel('角色1');
 if(val('当前语音高亮'))$('[data-voice="'+d.uid+'"]')?.classList.add('talk38');
 a.onended=()=>{if(voice38===a)stopVoice38()};a.play().catch(()=>{if(voice38===a){stopVoice38();say('语音不可用')}})
}
const mix38=()=>{if(voice38)voice38.volume=channelLevel('角色1');if(typeof tune38==='function')tune38()};
for(const ev of ['blur','focus','visibilitychange'])window.addEventListener(ev,mix38);
function setReadMode38(i){
 if(reading38.options){pause38();return}
 const will=i===1?!auto:!fast;pause38();auto=i===1&&will;fast=i===2&&will;
 drawText();readPage(false);
 if(will){$('[data-a="tool:'+i+'"]').classList.add('readingNow');$('.shell').insertAdjacentHTML('beforeend','<div class="run38">'+icon(auto?'auto':'skip')+(auto?'自动阅读':'快进中')+'</div>')}
}
const actBase38=dispatchAction;
dispatchAction=function(id){
 if(view38==='reader'){
  const [k,s]=id.split(':'),n=+s;
  if(reading38?.recall){if(k==='quickMenu'||k==='voice')return back38();if(['qLoad','qSave','reached','bookmark'].includes(k)||k==='tool'&&[0,3,4,5,6].includes(n))return say('回想中不可用')}
  if(k==='tool')return [()=>goto38('logs',0),()=>setReadMode38(1),()=>setReadMode38(2),()=>goto38('vault',1),()=>goto38('vault',0),()=>goto38('map'),()=>goto38('settings',1),()=>$('.shell').classList.toggle('vanish'),()=>home38()][n]();
  if(k==='voice')return goto38('settings',4);
  if(k==='hear')return speak38(reading38);
  if(k==='bookmark'){const set=user38().likes,i=reading38.uid;set.has(i)?set.delete(i):set.add(i);$('.qMini [data-a=bookmark]').classList.toggle('love',set.has(i));return}
  if(k==='reached')return seek38(n);
  if(k==='quickMenu'){
   const rail=$('.rail38');if(rail){rail.remove();return}
   pause38();drawText();$('.shell').classList.remove('vanish');
   $('.shell').insertAdjacentHTML('beforeend','<nav class="rail38" aria-label="快捷菜单">'+[['quickMenu','close','关闭菜单'],['tool:0','log','历史'],['tool:3','save','存档'],['tool:4','load','读档'],['qSave','save','快速存档'],['qLoad','load','快速读档'],['tool:5','map','流程图'],['shot','camera','截图'],['tool:6','settings','设置'],['tool:8','home','标题'],['exit38','exit','退出游戏']].map(a=>btn(...a)).join('')+'</nav>');return
  }
 }
 return actBase38(id)
};
Object.assign(calls,{
 qSave:()=>quick38(),qLoad:()=>quick38(true),exit38:()=>home38(true),
 choice38:n=>{const u=user38();u.decisions['scene']=+n;const text=reading38.options[n],mode=resumeMode38;resumeMode38=0;drawRead38({...reading38,uid:undefined,leaf:0,options:null,text,role:0,notes:[],step:1});if(mode&&val(mode===1?'选择后继续自动':'选择后继续快进'))setReadMode38(mode);},
 shot:()=>{shot38=record38();plainShot=false;shotHTML38='';if(view38==='reader'){const copy=$('.shell',scene).cloneNode(true);copy.classList.remove('vanish');copy.querySelectorAll('.rail38,.menu28,.chapterHot,#slip31,.run38').forEach(el=>el.remove());copy.querySelectorAll('button').forEach(el=>el.tabIndex=-1);shotHTML38=copy.outerHTML}goto38('shot')},
 shotMode:()=>{plainShot=!plainShot;handlers.shot()},
 snap38:()=>{user38().photo={...shot38,plain:plainShot,html:shotHTML38};handlers.shot();say('截图已保留在本页预览')},
 savedShot:()=>{const d=user38().photo;if(d){shot38=d;shotHTML38=d.html||'';plainShot=d.plain;handlers.shot()}},
 listen:i=>speak38(user38().logs[i]),likeLine:i=>{const l=user38().likes;l.has(+i)?l.delete(+i):l.add(+i);filterLog38()},
 returnLine:i=>{const d=user38().logs[i];ask38('跳回这句对白？',d.text,'跳回',()=>{if(trail.at(-1)?.v==='reader')trail.pop();goto38('reader',d,'replace')})},
 logtype:i=>{backlog38=!!+i;filterLog38()}
});
hotkeys.reader=e=>{
 const k=e.key,low=k.toLowerCase();
 if(k==='Escape'){if(reading38.recall&&!$('.rail38'))back38();else handle('quickMenu');return true}
 const choices=$$('.answers38:not([hidden]) button');
 if(choices.length){
  const at=choices.indexOf(document.activeElement);
  if(k.startsWith('Arrow')){choices[(Math.max(0,at)+(['ArrowUp','ArrowLeft'].includes(k)?-1:1)+choices.length)%choices.length].focus();return true}
  if(/^[1-7]$/.test(k)&&choices[k-1]){choices[k-1].click();return true}
 }
 if((k==='Enter'||k===' ')&&e.target.closest('button')&&e.target.matches(':focus-visible'))return false;
 const code=k==='Control'?'Ctrl':k===' '?'Space':k.length===1?k.toUpperCase():k;
 const j=keybinds[0].findIndex(x=>x.toLowerCase()===code.toLowerCase());
 if(j<0)return false;
 if(e.repeat)return true;
 if(j===3){if(!fast){setReadMode38(2);hold38=fast}}
 else handle(['bodyClick','tool:7','tool:1','','tool:2','hear:语音音量','tool:0','shot','tool:3','tool:4','qSave','qLoad','tool:5','tool:6','reached:-1','reached:1','bookmark','refFull'][j]);return true
};
document.addEventListener('keyup',e=>{if(hold38&&(e.key==='Control'?'Ctrl':e.key).toLowerCase()===keybinds[0][3].toLowerCase()){hold38=false;if(fast)setReadMode38(2)}});
document.addEventListener('wheel',e=>{if(view38==='reader'&&!panel&&e.deltaY<0&&val('滚轮上翻打开日志'))handle('tool:0')},{passive:true});
handlers.shot=()=>{
 shot38=shot38||record38();
 paint38(head38('截图预览','Screenshot')+'<div class="photo38">'+art38(shot38)+(plainShot?'':'<div><b>'+personName(shot38)+'</b><p>'+esc(shot38.text)+'</p></div>')+'</div>'+foot38(hint38('保存在本页，可从快捷菜单再次截图。'),(user38().photo?btn('savedShot','gallery','上次截图'):'')+btn('shotMode','hide',plainShot?'显示对白':'隐藏对白')+action38('snap38','camera','保留预览')));
 if(shotHTML38){const box=$('.photo38',ux);box.innerHTML='<section class="copy38 '+(plainShot?'noUI38':'')+'" inert>'+shotHTML38+'</section>'}
};
function filterLog38(){
 const u=user38(),kw=$('#searchLog').value.trim().toLowerCase(),ls=u.logs.filter(d=>(!backlog38||u.likes.has(d.uid))&&(!kw||(d.text+personName(d)+d.title).toLowerCase().includes(kw)));
 $$('.logtabs button').forEach((e,j)=>{e.classList.toggle('chosen',+backlog38===j);e.setAttribute('aria-pressed',+backlog38===j)});
 $('#history38').innerHTML=ls.map(d=>`<article data-voice="${d.uid}"><small>${pad38(d.uid+1)}</small><div><b>${d.role?personName(d):'旁白'}</b><p>${esc(d.text)}</p></div>${I('listen:'+d.uid,'sound',d.voice?'重听本句':'这句没有语音','',d.voice?'':'disabled')}${I('likeLine:'+d.uid,'heart',u.likes.has(d.uid)?'取消收藏':'收藏本句',u.likes.has(d.uid)?'liked':'')}${I('returnLine:'+d.uid,'log','跳回这一句')}</article>`).join('')||'<div class="none38">'+icon('book')+(kw?'没有找到匹配的台词':'还没有收藏台词')+'</div>';
 $('#lineCount').textContent=ls.length+' 句'
}
handlers.logs=n=>{
 if(n!==undefined)backlog38=!!n;
 paint38(head38('台词日志','History',group38('日志类型',[tab38('logtype:0','全部台词',!backlog38),tab38('logtype:1','我的收藏',backlog38)],'segments logtabs'))+'<div class="sub38"><label class="search38">'+icon('find')+'<input id="searchLog" placeholder="搜索人物、章节或台词" aria-label="搜索历史"></label><span id="lineCount"></span></div><div id="history38"></div>'+foot38(hint38('每句完整记录。点击右侧的时钟，跳回该句。'),btn('back','back','继续阅读')));
 $('#searchLog').oninput=filterLog38;filterLog38();$('#history38').scrollTop=$('#history38').scrollHeight;onLeave=stopVoice38
};
const watery=`<svg class="blueWash" aria-hidden="true" viewBox="0 0 218 37"><defs><filter id="paper" x="-20%" y="-90%" width="140%" height="280%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency=".077 .16" numOctaves="3" seed="3"/><feDisplacementMap in="SourceGraphic" scale="14" xChannelSelector="R" yChannelSelector="G"/></filter>
<linearGradient id="azure"><stop stop-color="#71c8fa" stop-opacity=".2"/><stop offset=".24" stop-color="#189de7" stop-opacity=".62"/><stop offset=".64" stop-color="#52c0ed" stop-opacity=".42"/><stop offset="1" stop-color="#3098dc" stop-opacity=".15"/></linearGradient></defs>
<g filter="url(#paper)" fill="url(#azure)"><path d="M11 21L55 12L167 8L200 11L191 18L206 18L171 24L70 24L30 27L18 25Z"/><path d="M26 29L46 19L99 20L173 11L182 14L165 19L178 20L61 27Z" opacity=".6"/></g></svg>`;


let nearEdge38=false;
document.addEventListener('pointermove',e=>{
 if(view38!=='reader'||panel||e.pointerType!=='mouse'||e.buttons||!val('右侧边缘唤出菜单')||reading38?.recall)return;
 const distance=(plane.getBoundingClientRect().right-e.clientX)/scale();
 if(distance>42)nearEdge38=false;
 if(distance>=0&&distance<=6&&!nearEdge38&&!$('.rail38')&&!$('.shell.vanish')){
  nearEdge38=true;handle('quickMenu')
 }
});
