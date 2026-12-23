'use strict';
const dataKey='wingless.ui.snow.01';
const fresh=()=>({speed:35,size:29,opacity:88,wait:3.0,volume:26,effect:30,sound:false,still:false});
let cache={};
try{cache=JSON.parse(localStorage.getItem(dataKey))||{}}catch{}
let opt={...fresh(),...cache.options},slots=cache.slots||{},recent=cache.recent||null;
let theme=Math.max(0,'ABCDEF'.indexOf(location.hash.slice(1,2).toUpperCase()||'A')),hero=0,inverse=false,inGame=false;
let noteTimer;
function notify(msg){let t=Q('#toast');t.textContent=msg;t.hidden=false;clearTimeout(noteTimer);noteTimer=setTimeout(()=>t.hidden=true,2000)}
function fit(){
 game.style.setProperty('--scale',Math.min(Q('#screen').clientWidth/1280,Q('#screen').clientHeight/960));
}
new ResizeObserver(fit).observe(Q('#screen'));fit();
function skin(){game.dataset.t='ABCDEF'[theme];game.classList.toggle('still',opt.still);dock()}
function switchTheme(index){theme=index;skin();if(inGame) paintStory(true);else titleView()}
skin();titleView();
scene.addEventListener('pointermove',e=>{if(theme===3&&!inGame){let r=game.getBoundingClientRect();game.style.setProperty('--parallax',((e.clientX-r.left)/r.width-.5)*43+'px')}});

// 仅供比较 UI 的原创试读片段。原作剧本、路线与正式存档不参与本地状态。
const lines=[
 ['bg13a','asu01','渡来明日香','「鹰志君，你看那扇橱窗。玻璃里面的雪，好像是往上飘的。」'],
 ['bg13a','asu01c','羽田鹰志','「那大概是因为，柳木原的雪也得赶晚高峰吧。」'],
 ['bg13a','asu01e','渡来明日香','「那可糟了。我们再站一会儿，末班的雪就要开走了。」'],
 ['bg13b','asu01','渡来明日香','「车站在左边，右边那家店的灯还亮着。今天听你的。」'],
 ['bg44b','','','木门上的铃铛响了两声。门把手很凉，她先一步把它握住了。'],
 ['bg47','hiy01','玉泉日和子','「欢迎光临。两位的话，靠窗的位置可以吗？」'],
 ['bg47','hiy01a','玉泉日和子','「在这儿看得见对面的圣诞树。灯亮起来的时候，连杯子里也会下雪哦。」'],
 ['bg47','asu01d','渡来明日香','「真的呢。你看，我这杯里还有一座小小的城堡。」',12],
 ['bg14b','nar01','凤鸣','「啊，学长！要去车站的话，这条路比较近哦。」'],
 ['bg03b','nar01a','凤鸣','「不过，走得太快就看不到了。那边的大钟，每到整点都会长出翅膀。」'],
 ['bg07b_4','','','人群在斑马线前停住。大楼的广告屏一暗，夜色里慢慢浮出两片雪白的羽毛。'],
 ['bg07b_4','asu01e','渡来明日香','「被我发现了。刚才你在玻璃上画了一座城堡，对不对？」'],
 ['bg13b','','','那一瞬间，玻璃上所有的灯火都有了另一个名字。'],
 ['bg63','','','风从城墙的缺口穿过去。远处，钟声越过湖水，一下一下地敲在十二月的黄昏里。'],
 ['bg13b','asu01c','渡来明日香','「在那边的世界里，今天也会下雪吗？」'],
 ['bg13b','asu01','羽田鹰志','「会吧。不过得等到明天。今天的雪，全都赶来这里了。」'],
 ['bg13b','asu01e','渡来明日香','「那……明天也一起去看看吧。」']
];
const sceneNames=['橱窗里的雪','亮着灯的店','去车站的路','另一片天空'];
const choices=[[4,'推开那扇亮着灯的木门'],[8,'跟着人群慢慢走去车站']];
let historyIds=[],at=0,panel='',concealed=false,mode='',slotPage=0,viewing=-1,track=0,tab='cg',confirmAction=null,fullText='',glyphs=[],pos=0,typing,clock,held=false,blocked=false,selectedSlot=-1,lastSource;
let playable=false,temporarily=false,scrollTime=0;
const chapter=i=>i<4?0:i<8?1:i<12?2:3;
const pad=n=>String(n).padStart(2,'0');
const current=()=>({route:historyIds.slice(),stamp:Date.now()});
const nodeOf=record=>record.route[record.route.length-1];
const valid=r=>r&&Array.isArray(r.route)&&r.route.length>0&&r.route.length<32&&r.route.every(i=>Number.isInteger(i)&&lines[i]);
const previewEntry=(id)=>({route:[id],stamp:Date.now()});
const tracks=[['05','十二月的白色天空'],['03','如此安静的夜晚'],['09','阳光轻抚梦之门'],['01','Main Theme “HAWK”'],['07','被你牵着走的幸福'],['11','黄昏的校园']];
const gallery=[['asu53','放学之后'],['hiy10','冬日的灯火'],['nar10a','橱窗前'],['cg_asu01','同一片天空'],['xx_02','相聚的时刻'],['ai_07','冬装'],['bg13b','柳木原'],['bg63','格雷塔迦露德'],['bg72b','夜空']];
const bgm=Q('#bgm');
const sfx=['hover_soft','click'].map(n=>new Audio(trial+'assets/'+n+'.wav'));
function persist(){
 try{localStorage.setItem(dataKey,JSON.stringify({options:opt,slots,recent}));return true}catch{temporarily=true;return false}
}
function music(){
 bgm.volume=opt.volume/100;
 if(!opt.sound||!playable){bgm.pause();return}
 const t=tracks[track][0];
 if(bgm.dataset.track!==t){bgm.src=R+'BGM统一/bgm'+t+'b.ogg';bgm.dataset.track=t}
 if(bgm.paused)bgm.play().catch(e=>{if(e.name!=='AbortError'&&opt.sound)notify('音乐暂时无法播放，请检查浏览器的声音权限')})
}
function soundFX(n){
 const s=sfx[n];if(!playable||!opt.sound||!opt.effect)return;
 s.volume=(n?.52:.31)*opt.effect/100;s.currentTime=0;s.play().catch(()=>{});
}
function setTrack(i){track=i;music()}
function setAudio(v){opt.sound=v;music();dock();persist()}
function liveVars(){
 game.style.setProperty('--text-size',opt.size+'px');
 game.style.setProperty('--density',opt.opacity/100);
 game.classList.toggle('still',opt.still);
 bgm.volume=opt.volume/100;
}
liveVars();
function pause(){clearTimeout(clock);clearTimeout(typing);mode='';if(held)blocked=true}
function bookmark(){
 recent=current();persist();
}
function goHome(){
 pause();panel='';viewing=-1;concealed=false;inGame=false;sheet.hidden=true;sheet.innerHTML='';scene.inert=false;scene.removeAttribute('aria-hidden');
 skin();titleView();setTrack(theme);if(document.activeElement!==document.body)document.activeElement.blur()
}
function playFrom(record){
 if(!valid(record))return;
 pause();inGame=true;concealed=false;panel='';viewing=-1;sheet.hidden=true;sheet.innerHTML='';scene.inert=false;historyIds=record.route.slice();
 at=nodeOf(record);skin();enterLine();if(document.activeElement!==document.body)document.activeElement.blur()
}
function enterLine(){
 at=historyIds.at(-1);bookmark();
 if(at===3||at===lines.length-1){mode='';blocked=held}
 const song=[0,2,1,3][chapter(at)];if(track!==song)setTrack(song);
 paintStory(false)
}
function stageVisual(id,cls=''){
 const [place,role]=lines[id];
 return '<div class="stage-art '+cls+'">'+pic(bg(place),'fill backdrop')+(role?pic(chr(role),'actor'):'')+'</div>'
}
const commands=[['log','历史'],['auto','自动'],['skip','快进'],['save','存档'],['load','读档'],['map','流程图'],['settings','设置'],['hide','隐藏'],['home','标题']];
function quickStrip(){
 return '<nav aria-label="阅读操作" class="quick">'+commands.map(([a,n])=>btn(a,icon(a)+'<span>'+n+'</span>',n,'q-'+a+(mode===a?' on':''),'aria-pressed="'+(mode===a)+'"')).join('')+'</nav>'
}
function paintStory(preserve){
 clearTimeout(typing);clearTimeout(clock);
 const [place,role,who,line]=lines[at];
 fullText=line;glyphs=Array.from(line);
 if(!preserve)pos=mode==='skip'||!opt.speed?glyphs.length:0;
 const finished=pos>=glyphs.length;
 const extra=at===3?choices.map(([id,c],i)=>btn('choice-'+id,'<i>0'+(i+1)+'</i><span>'+c+'</span>'+icon('right'))).join(''):
 at===lines.length-1?'<p>试读完毕　 /　 橱窗里的雪</p>'+btn('again','重新选择')+btn('home','返回标题'):'';
 const credit='<div class="chapter-tick"><i></i>'+pad(chapter(at)+1)+' &nbsp; ／ &nbsp; '+sceneNames[chapter(at)]+'</div>';
 const dialog='<div class="glass"></div><div class="speaker">'+(who?(theme===2?glint:theme===0?quill:'')+who:'')+'</div><div class="message"></div><div class="turn">'+(theme===0?quill:theme===2?mark:theme===3?glint:icon('down'))+'</div>';
 const old=Q('.story>.stage-art:not(.outgoing)');
 const frame='<div class="story r'+theme+(concealed?' concealed':'')+'" data-do="next"><div class="visual"></div><div class="reading">'+credit+'<div class="dialog'+(who?'':' narrator')+'">'+dialog+'</div>'+quickStrip()+'<div class="decide" '+(!extra||!finished?'hidden':'')+'>'+extra+'</div></div></div>';
 scene.innerHTML=frame;
 let target=Q('.visual');
 if(old&&old.dataset.place===place&&old.dataset.role===role){target.replaceWith(old)}
 else{
   target.outerHTML=stageVisual(at,(old&&old.dataset.place===place?'unchanged':'new-bg'));
   let art=Q('.story>.stage-art');art.dataset.place=place;art.dataset.role=role;
   if(old&&old.dataset.place!==place){art.before(old);old.className='stage-art outgoing';setTimeout(()=>old.remove(),390)}
 }
 setAmbient(place);
 Q('.message').textContent=glyphs.slice(0,pos).join('');
 if(finished)finishLine();else if(!panel&&!concealed)type();
 if(panel)scene.inert=true;
}
function type(){
 if(!inGame||panel||concealed)return;
 if(pos>=glyphs.length||!opt.speed||mode==='skip'){finishLine();return}
 Q('.message').textContent+=glyphs[pos++];
 typing=setTimeout(type,opt.speed*('，！？。……'.includes(glyphs[pos-1])?2.5:1))
}
function finishLine(){
 clearTimeout(typing);clearTimeout(clock);pos=glyphs.length;Q('.message').textContent=fullText;
 let end=at===3||at===lines.length-1;Q('.decide').hidden=!end;Q('.turn').classList.toggle('shown',!end);
 if(end){mode='';updatePlay();return}
 if(!panel&&!concealed&&mode)clock=setTimeout(()=>advance(true),mode==='auto'?opt.wait*1000:260);
}
function updatePlay(){
 for(let a of ['auto','skip']){let el=Q('.q-'+a);if(!el)continue;el.classList.toggle('on',mode===a);el.setAttribute('aria-pressed',String(mode===a))}
}
function toggleMode(m){
 if(at===3||at===lines.length-1){notify('请先选择下一步');return}
 mode=mode===m?'':m;clearTimeout(clock);updatePlay();
 if(mode==='skip'||pos>=glyphs.length)finishLine()
}
function advance(fromTimer=false){
 if(!inGame||panel||confirmAction)return;
 if(concealed){toggleHide();return}
 if(!fromTimer&&mode){mode='';updatePlay();clearTimeout(clock);return}
 if(pos<glyphs.length){finishLine();return}
 if(at===3||at===lines.length-1)return;
 historyIds.push(lines[at][4]??at+1);enterLine()
}
function toggleHide(){
 if(mode){mode='';updatePlay();clearTimeout(clock);blocked=held;return}
 clearTimeout(typing);concealed=!concealed;Q('.story').classList.toggle('concealed',concealed);if(!concealed)type()
}
function rewind(i){let r=historyIds.slice(0,i+1);playFrom({route:r});finishLine()}
function changeTheme(i){
 if(confirmAction)return;
 switchTheme(i);if(!inGame&&!(panel==='gallery'&&tab==='music'))setTrack(i);
 if(panel)drawPanel(true);
}

const names={log:['台词回顾','Backlog'],save:['保存进度','Save'],load:['读取进度','Load'],map:['故事流程图','Story Map'],settings:['系统设置','Settings'],gallery:['鉴赏模式','Gallery'],help:['试映指南','How to play']};
function openPanel(key){
 if(key==='save'&&!inGame)return;
 if(!panel){lastSource=document.activeElement; if(concealed)toggleHide()}
 pause();updatePlay();scene.inert=true;panel=key;viewing=-1;
 if(key==='gallery')tab='cg';
 drawPanel();
}
function closePanel(){
 if(viewing>=0){viewing=-1;drawPanel();return}
 panel='';scene.inert=false;sheet.hidden=true;sheet.innerHTML='';
 if(inGame&&!concealed)type();
 if(lastSource?.isConnected&&lastSource.matches(':focus-visible'))lastSource.focus({preventScroll:true})
}
function drawPanel(keep=false){
 const oldScroll=Q('.logs')?.scrollTop;
 sheet.hidden=false;
 if(viewing>=0){
 let [id,caption]=gallery[viewing];
 sheet.innerHTML='<div class="viewer">'+pic(bg(id),'fill')+btn('imageBack',icon('left'),'上一张')+btn('imageNext',icon('right'),'下一张')+btn('back',icon('close'),'返回鉴赏')+'<span>'+pad(viewing+1)+'　/　'+caption+'</span></div>';return
 }
 const [zh,en]=names[panel];
 const content=({log:logBody,save:slotBody,load:slotBody,map:mapBody,settings:settingsBody,gallery:galleryBody,help:helpBody})[panel]();
 sheet.innerHTML='<div class="system '+(keep?'':'opening')+'"><header><div class="heading">'+(theme===2||theme===3?mark:quill)+'<h1>'+zh+'</h1><em>'+en+'</em></div>'+btn('back',icon('back')+' 返回','返回（Esc）','back')+'</header><div class="body-panel '+panel+'">'+content+'</div><footer><span>'+themes[theme]+'　✦　橱窗里的雪</span><i></i><span>UI TRIAL　 ／　 '+('ABCDEF'[theme])+'</span></footer></div>';
 if(panel==='log'){let l=Q('.logs');l.scrollTop=keep&&oldScroll!=null?oldScroll:l.scrollHeight}
}
function logBody(){
 return '<div class="section-meta">点击台词，从这一句继续阅读。<b>'+pad(historyIds.length)+'　MESSAGES</b></div><div class="logs">'+historyIds.map((id,k)=>{
 const [,actor,name,s]=lines[id],role=name==='羽田鹰志'?'':actor;return btn('rewind-'+k,'<div class="avatar">'+(role?pic(chr(role),'face'):quill)+'</div><div><strong>'+(name||'旁白')+'</strong><p>'+s+'</p></div>'+icon('loop'),'','log-item')
 }).join('')+'</div>'
}
function stamp(t){const d=new Date(t);return d.getFullYear()+'.'+pad(d.getMonth()+1)+'.'+pad(d.getDate())+'　'+pad(d.getHours())+':'+pad(d.getMinutes())}
function slotBody(){
 let cards='';
 for(let k=0;k<6;k++){
 const ix=slotPage*6+k,r=slots[ix],ok=valid(r),i=ok?nodeOf(r):0;
 const label='No. '+String(ix+1).padStart(3,'0');
 const text=ok?'<div class="mini">'+stageVisual(i)+'</div><div class="slot-copy"><small>'+label+'</small><strong>'+sceneNames[chapter(i)]+'</strong><time>'+stamp(r.stamp)+'</time><p>'+lines[i][3]+'</p></div>':'<div class="empty">'+quill+'</div><div class="slot-copy"><small>'+label+'</small><strong>空白存档</strong></div>';
 cards+=btn('slot-'+ix,text,'','slot '+(ok?'used':'blank')+(selectedSlot===ix?' latest':''),(!ok&&panel==='load'?'disabled':''))
 }
 return '<div class="section-meta"><span>'+(temporarily?'浏览器未允许保存，进度仅在本次打开期间有效。':panel==='save'?'请选择存档位置。试玩存档与正式游戏独立。':'请选择要读取的存档。可使用滚轮翻页。')+'</span>'+(panel==='load'&&valid(recent)?btn('recent',icon('log')+' 接续上次阅读','','minor'):'')+'</div><div class="slotlist">'+cards+'</div><div class="pages">'+btn('pageBack',icon('left'),'上一页')+Array.from({length:20},(_,i)=>btn('page-'+i,pad(i+1),'',slotPage===i?'here':'')).join('')+btn('pageNext',icon('right'),'下一页')+'</div>'
}
function mapBody(){
 const r=inGame?historyIds:recent?.route||[];
 const node=(id,label,n)=>btn('jump-'+id,'<div class="pan">'+pic(bg(lines[id][0]))+'</div><span><small>0'+n+'</small>'+label+'</span>'+(r.some(i=>chapter(i)===n-1)?'<b>'+icon('check')+'</b>':''),'','map-node '+(r.length&&chapter(r.at(-1))===n-1?'now':''));
 return '<div class="section-meta">体验章节　／　选择一个场景即可试读。<b>1 个选择　 ·　 2 条分支</b></div><div class="route-view">'+svg('1100 600','<g stroke="currentColor" stroke-width="2" stroke-dasharray="4 6"><path d="M190 300H910 M190 300C385 300 299 143 530 143H580C795 143 724 300 910 300M190 300C385 300 299 458 530 458H580C795 458 724 300 910 300"/></g>','threads')+node(0,sceneNames[0],1)+node(4,sceneNames[1],2)+node(8,sceneNames[2],3)+node(12,sceneNames[3],4)+btn('jump-3',glint+'回到选择','','fork')+'</div>'
}
const options=[['size','阅读字号',24,34,1,' px'],['speed','逐字间隔',0,90,5,' ms'],['wait','自动停留',1,7,.5,' 秒'],['opacity','底板不透明度',60,100,1,'%'],['volume','背景音乐',0,100,1,'%'],['effect','操作音效',0,100,1,'%']];
function settingsBody(){
 return '<div class="settings-sample" style="background-image:url(&quot;'+bg('bg13a')+'&quot;)"><div><span>渡来明日香</span><p>「鹰志君，你看那扇橱窗。玻璃里面的雪，好像是往上飘的。」</p></div></div><div class="tweaks">'+options.map(([key,label,min,max,step,u])=>'<label>'+label+'<input type="range" min="'+min+'" max="'+max+'" step="'+step+'" value="'+opt[key]+'" data-option="'+key+'"><output>'+(key==='speed'&&!opt.speed?'即时':opt[key]+u)+'</output></label>').join('')+'</div><div class="toggles">'+btn('audio',icon(opt.sound?'sound':'mute')+' 声音　'+(opt.sound?'开':'关'),'','minor')+btn('still','减少动态效果　'+(opt.still?'开':'关'),'','minor')+btn('reset','恢复默认','','minor')+'</div>'
}
function galleryBody(){
 const chooser='<div class="tabs">'+btn('cg',icon('gallery')+' 画面鉴赏','',tab==='cg'?'here':'')+btn('music',icon('music')+' 音乐鉴赏','',tab==='music'?'here':'')+'</div>';
 if(tab==='cg')return chooser+'<div class="art-grid">'+gallery.map(([id,n],i)=>btn('gallery-'+i,pic(bg(id))+'<span>'+n+'</span>',n)).join('')+'</div>';
 return chooser+'<div class="jukebox"><div class="album">'+pic(bg(covers[track]))+mark+'</div><div class="tracklist">'+tracks.map(([id,n],i)=>btn('song-'+i,'<small>'+pad(i+1)+'</small>'+n+icon(track===i&&opt.sound?'pause':'start'),'',track===i?'active':'')).join('')+'</div></div>'
}
function helpBody(){
 return '<div class="guide"><h2>橱窗里的雪</h2><p>这是一段专为试读写的小故事。你可以在同一句台词上切换六套设计，也可以从流程图直达两个分支。体验稿不会查看或更改正式游戏的存档。</p><div>'+[
 ['1 – 6　／　A – F','切换设计，保留当前台词'],['T','标题与正文切换'],['H','隐藏或恢复方案栏'],['M','开启或关闭声音'],['左键　／　Enter','显示整句或推进剧情'],['右键　／　空格','停止播放，隐藏或恢复对话框'],['滚轮上／下','查看历史或推进，存读档页翻页'],['按住 Ctrl','快进，遇到选择时暂停'],['Esc','关闭弹窗或返回上一层'],['←　／　→','切换方案，翻页或切换鉴赏图']
 ].map(([key,t])=>'<section><kbd>'+key+'</kbd><span>'+t+'</span></section>').join('')+'</div><p>仅在本地浏览器中记录进度和设置。关闭方案栏后，移到画面下沿中央可将它重新打开。</p></div>'
}
function confirmBox(msg,accept,fn){
 confirmAction=fn;ask.hidden=false;ask.innerHTML='<div class="confirm-card">'+glint+'<p>'+msg+'</p><div>'+btn('cancel','取消')+btn('yes',accept)+'</div></div>';
 scene.inert=sheet.inert=true;Q('#dock').inert=true;
 Q('#alert [data-do=cancel]').focus({preventScroll:true})
}
function resolveBox(yes){
 const fn=confirmAction;confirmAction=null;ask.hidden=true;ask.innerHTML='';sheet.inert=false;scene.inert=!!panel;Q('#dock').inert=false;if(yes)fn?.()
}
function useSlot(ix){
 const r=slots[ix];if(panel==='load'){if(valid(r))confirmBox('读取第 '+(ix+1)+' 号存档？','读取',()=>playFrom(r));return}
 if(!inGame||panel!=='save')return;
 const commit=()=>{slots[ix]=current();selectedSlot=ix;persist();drawPanel(true);notify(temporarily?'已存入本次会话':'已保存至第 '+(ix+1)+' 号存档')};
 if(valid(r))confirmBox('覆盖第 '+(ix+1)+' 号存档？','覆盖',commit);else commit()
}

function toggleDock(){
 const pure=document.body.classList.toggle('pure');
 if(pure)notify('按 H 或移至底部中央恢复方案栏');fit()
}
function goFull(){
 if(!document.fullscreenElement){document.documentElement.requestFullscreen?.().catch(()=>notify('请用 F11 切换全屏'))}
 else document.exitFullscreen()
}
function dispatch(action){
 if(!action)return;
 if(confirmAction){if(action==='cancel'||action==='yes')resolveBox(action==='yes');return}
 let [id,p]=action.split('-'),j=+p;
 switch(id){
 case 'theme':changeTheme(j);break;
 case 'dock':toggleDock();break;
 case 'full':goFull();break;
 case 'swap':inGame?goHome():playFrom(valid(recent)?recent:previewEntry(0));break;
 case 'start':if(valid(recent)&&nodeOf(recent)>0&&nodeOf(recent)!==lines.length-1)confirmBox('从头开始试读？上次阅读位置会更新，手动存档保留。','开始',()=>playFrom(previewEntry(0)));else playFrom(previewEntry(0));break;
 case 'continue':case 'recent':if(valid(recent))playFrom(recent);else {playFrom(previewEntry(0));notify('还没有阅读记录，已从第一句开始')}break;
 case 'nextCast':case 'prevCast':hero=(hero+(id==='nextCast'?1:6))%7;Q('.sky-hero').innerHTML=pic(chr(cast[hero][2]),'person');Q('.showcase>div').innerHTML='<em>'+cast[hero][1]+'</em><span>'+cast[hero][0]+'</span>';break;
 case 'invert':inverse=!inverse;titleView();break;
 case 'cast':hero=j;document.querySelectorAll('.strip').forEach((el,i)=>el.classList.toggle('chosen',i===hero));Q('.number-e').innerHTML='0'+(hero+1)+'<small>／ 07</small>';break;
 case 'audio':setAudio(!opt.sound);if(panel==='settings')drawPanel(true);if(tab==='music'&&panel==='gallery')drawPanel(true);break;
 case 'next':advance();break;
 case 'auto':case 'skip':toggleMode(id);break;
 case 'choice':if(at!==3)return;historyIds.push(j);enterLine();break;
 case 'again':playFrom({route:[0,1,2,3]});finishLine();break;
 case 'jump':playFrom(previewEntry(j));if(j===3)finishLine();break;
 case 'home':goHome();break;
 case 'hide':toggleHide();break;
 case 'back':closePanel();break;
 case 'rewind':rewind(j);break;
 case 'save':case 'load':case 'log':case 'map':case 'settings':case 'help':openPanel(id);break;
 case 'gallery':if(p!=null){viewing=j;drawPanel()}else openPanel(id);break;
 case 'slot':useSlot(j);break;
 case 'page':case 'pageBack':case 'pageNext':slotPage=id==='page'?j:(slotPage+(id==='pageBack'?19:1))%20;drawPanel(true);break;
 case 'reset':opt=fresh();liveVars();music();persist();dock();drawPanel(true);break;
 case 'still':opt.still=!opt.still;liveVars();persist();drawPanel(true);break;
 case 'cg':case 'music':tab=id;drawPanel(true);break;
 case 'imageBack':case 'imageNext':viewing=(viewing+(id==='imageBack'?gallery.length-1:1))%gallery.length;drawPanel();break;
 case 'song':if(track===j&&opt.sound)setAudio(false);else{track=j;setAudio(true)}drawPanel(true);break
 }
}
function interacted(){if(!playable){playable=true;music()}}
document.addEventListener('pointerdown',interacted);
document.addEventListener('pointerover',e=>{let b=e.target.closest('button');if(b&&!b.disabled&&!b.contains(e.relatedTarget))soundFX(0)});
document.addEventListener('click',e=>{
 const el=e.target.closest('[data-do]');if(!el||el.disabled)return;
 if(el.tagName==='BUTTON'){soundFX(1);if(e.detail>0)el.blur()}dispatch(el.dataset.do)
});
Q('#dock').addEventListener('dblclick',e=>{if(!e.target.closest('button'))goFull()});
sheet.addEventListener('input',e=>{
 const key=e.target.dataset.option;if(!key)return;
 opt[key]=Number(e.target.value);e.target.nextElementSibling.textContent=key==='speed'&&!opt.speed?'即时':opt[key]+options.find(x=>x[0]===key)[5];
 liveVars();persist()
});
function backKey(context=false){
 if(confirmAction)resolveBox(false);else if(panel)closePanel();
 else if(inGame){if(context||mode||concealed)toggleHide();else openPanel('settings')}
 else if(document.body.classList.contains('pure'))toggleDock()
}
document.addEventListener('contextmenu',e=>{e.preventDefault();backKey(true)});
function stepLR(delta){
 if(panel==='save'||panel==='load')dispatch(delta>0?'pageNext':'pageBack');
 else if(panel==='gallery'&&viewing>=0)dispatch(delta>0?'imageNext':'imageBack');
 else if(!panel)changeTheme((theme+6+delta)%6)
}
document.addEventListener('wheel',e=>{
 if(confirmAction||performance.now()-scrollTime<175||e.ctrlKey||Math.abs(e.deltaY)<3)return;
 if(panel==='log')return;
 scrollTime=performance.now();
 if(panel==='load'||panel==='save'||(panel==='gallery'&&viewing>=0))stepLR(e.deltaY>0?1:-1);
 else if(inGame&&!panel)e.deltaY>0?advance():openPanel('log')
},{passive:true});
function endHold(){if(held&&mode==='skip'){mode='';clearTimeout(clock);updatePlay()}held=false;blocked=false}
document.addEventListener('keyup',e=>{if(e.key==='Control')endHold()});
window.addEventListener('blur',()=>{endHold();if(mode){mode='';clearTimeout(clock);updatePlay()}});
document.addEventListener('keydown',e=>{
 const k=e.key.toLowerCase(),focus=document.activeElement;interacted();
 if(e.metaKey||e.altKey||e.ctrlKey&&k!=='control')return;
 if(k==='escape'){e.preventDefault();if(!e.repeat)backKey();return}
 if(confirmAction||e.repeat)return;
 if(k==='control'&&inGame&&!panel&&!concealed&&!blocked&&!held){held=true;if(mode!=='skip')toggleMode('skip');return}
 if(focus?.type==='range'&&k.startsWith('arrow'))return;
 if(k==='arrowleft'||k==='arrowright'){e.preventDefault();stepLR(k==='arrowleft'?-1:1);return}
 if(k==='arrowup'||k==='arrowdown'){
  const set=Array.from(document.querySelectorAll(panel?'#sheet button:enabled':inGame?'.story:not(.concealed) .decide:not([hidden]) button,.story:not(.concealed) .quick button':'.item'));
  if(set.length){e.preventDefault();let i=set.indexOf(focus);if(i===-1)i=k==='arrowdown'?-1:0;set[(i+(k==='arrowdown'?1:-1)+set.length)%set.length].focus({preventScroll:true})}
  return
 }
 if(k==='enter'&&focus?.tagName==='BUTTON'&&focus.matches(':focus-visible'))return;
 if(k===' '&&focus?.tagName==='BUTTON'&&(!inGame||panel))return;
 let act='';
 if(/^[1-6]$/.test(k))act='theme-'+(+k-1);
 else if(/^[a-f]$/.test(k))act='theme-'+'abcdef'.indexOf(k);
 else if(k==='h')act='dock';else if(k==='m')act='audio';else if(k==='t')act='swap';
 else if(k==='?'||k==='f1')act=panel==='help'?'back':'help';
 else if(!panel&&inGame)act=({'enter':'next',' ':'hide',l:'log',s:'save',q:'load',v:'auto'})[k];
 else if(!panel&&k==='enter')act='continue';
 if(act){e.preventDefault();dispatch(act)}
});
track=theme;
