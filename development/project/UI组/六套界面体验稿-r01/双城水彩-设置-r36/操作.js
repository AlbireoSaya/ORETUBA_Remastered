'use strict';
let sessionMute=false,toastJob,confirmFn=null,playing=null,playKey='',topic='',keyIndex=0;
let floatName='',floatType='',floatAnchor=null;
const scale=()=>Math.min(innerWidth/1440,innerHeight/1080);
function fit(){plane.style.setProperty('--fit',scale());closeFloat()}
function closeFloat(focus=false){
 if(floatAnchor){floatAnchor.setAttribute('aria-expanded','false');if(focus&&floatAnchor.isConnected)floatAnchor.focus({preventScroll:true})}
 floatType=floatName='';floatAnchor=null;fly.hidden=true;fly.replaceChildren()
}
function positionFly(b,width){
 fly.hidden=false;floatAnchor=b;b.setAttribute('aria-expanded','true');
 const r=b.getBoundingClientRect(),p=plane.getBoundingClientRect(),z=scale();
 const y=(r.bottom-p.top)/z,top=(r.top-p.top)/z;fly.style.width=width+'px';
 fly.style.left=clamp((r.right-p.left)/z-width,28,1412-width)+'px';
 const h=fly.offsetHeight;
 fly.style.top=(y+h+12<1060?y+8:top-h-8)+'px'
}
function openList(k){
 closeFloat();
 const o=spec(k);floatName=k;floatType='list';
 fly.innerHTML='<div class="choices" role="listbox" aria-label="'+esc(k)+'">'+o.items.map((n,i)=>B('pick:'+i,icon('check')+esc(i===6&&k==='窗口尺寸'?n+' · '+custom.join(' × '):n),'','',`role="option" aria-selected="${val(k)===i}"`)).join('')+'</div>';
 positionFly($('[data-a="list:'+k+'"]'),k==='窗口尺寸'?300:244);
 const b=$('[aria-selected="true"]',fly);b.focus({preventScroll:true});b.parentElement.scrollTop=Math.max(0,b.offsetTop-b.parentElement.clientHeight/2)
}
function precise(k){
 closeFloat();
 const input=$('input[data-key="'+k+'"]'),item=spec(k)||range(k);
 floatName=k;floatType='exact';
 fly.innerHTML=`<div class="exactValue"><label for="fine">${k.startsWith('角色')?who(+k.slice(2))+'音量':k}</label><div><button data-a="delta:-1" aria-label="减小">−</button><input id="fine" type="number" min="${item.lo}" max="${item.hi}" step="${item.step}" value="${val(k)}"><button data-a="delta:1" aria-label="增大">＋</button>${I('accept','check','确认')}</div><div class="limits"><span>${item.lo} – ${item.hi}${item.unit}</span>${btn('origin','loop','默认值')}</div></div>`;
 positionFly(input.nextElementSibling,287);$('#fine').focus({preventScroll:true});$('#fine').select()
}
function acceptFine(reset=false){
 const k=floatName,input=$('#fine');if(!reset&&(!input.value||!input.checkValidity())){input.reportValidity();return}
 const r=$('input[data-key="'+k+'"]');r.value=reset?defaults[k]:input.value;
 r.dispatchEvent(new Event('input',{bubbles:true}));closeFloat(true)
}
const aliases={'操作音效':'按钮 点击 声音 确认 返回 切换 界面音效','悬停提示音':'指针 掠过 滑过 移入 音效','背景音乐':'BGM 音乐 音量','系统语音':'系统音量 配音','快进范围':'跳过 未读 skip','仅已读':'跳过已读','章节标题时长':'章名 章节名 7秒 时长','窗口尺寸':'分辨率 窗口大小 1440 1080 屏幕尺寸','显示模式':'全屏 窗口化','阅读字体':'字型 字体 黑体 宋体 楷体','对话框颜色':'底色 透明 背景色','底部工具栏':'底栏 菜单 上一选项 下一选项 按钮','对话注释':'气泡 便签','文字描边':'黑边 描边','单页停留时间':'秒 显示时长 8秒 持续','多页翻页间隔':'翻页 4秒 时间 时长','左上角唤回章名':'章节名 章节提示','显示方式':'气泡 便签 图标','气泡不透明度':'透明度 背景','对话框不透明度':'背景 透明度','右键操作':'菜单','注释描边':'描边 白色 白边','动效与指针':'动画 光标','减少动态效果':'动画','文本':'对白 对话 台词 剧情','阅读进度':'通关 存档','界面音量':'提示音 试听','语音音量':'配音 试听 音量'};
const indexList=order.flatMap(i=>sections[i].flatMap(([title,arr])=>arr.map(j=>{
 const key=i===4?'角色'+j:i===6?'key'+j:j===-1?'阅读进度':pref[i][3][j].name;
 const label=i===4?who(j)+'音量':i===6?binds[j]:labelMap[key]||key;
 const extra=i===4?'配音 静音 语音 试听':i===6?'键盘 手柄 绑定 改键':i===1?aliases['文本']:i===9?'注释 便签 气泡':'';
 return {i,j,key,label,title,words:[key,label,title,extra,aliases[key]||'',pretty[i],pref[i][0],translations[i],spec(key)?.items?.length>2?spec(key).items.join(' '):''].join(' ').toLowerCase()}
})));
let results=[],searchAt=0,flash=0;
function search(k){
 const query=k.trim().toLowerCase().split(/\s+/);
 if(!query[0]){closeFloat();return}
 const score=r=>query.reduce((n,q)=>n+(r.label.includes(q)?3:r.key.includes(q)?2:0),0);
 results=indexList.filter(r=>query.every(q=>r.words.includes(q))).sort((a,b)=>score(b)-score(a));searchAt=0;
 floatName='find';floatType='search';
 fly.innerHTML='<div class="results">'+(results.map((r,i)=>B('result:'+i,icon(glyphs[r.i])+'<span>'+r.label+'</span><small>'+pretty[r.i]+'　/　'+r.title+'</small>'+icon('right'),i===0?'match':'')).join('')||'<div class="empty">没有匹配的选项，试试「字号」或「透明度」。</div>')+'</div>';
 positionFly($('.searchBox'),543)
}
function locateSetting(i){
 const r=results[i];if(!r)return;
 closeFloat();$('#find').value='';$('#find').blur();setCategory(r.i);
 const row=$('#rows [data-k="'+r.key+'"]');if(!row)return;
 const area=$('#rows');area.scrollTop=Math.max(0,row.offsetTop-area.clientHeight/2+row.offsetHeight/2);
 $$('.found').forEach(el=>el.classList.remove('found'));row.classList.add('found');
 clearTimeout(flash);flash=setTimeout(()=>row.classList.remove('found'),2400)
}
document.addEventListener('input',ev=>{if(ev.target.id==='find')search(ev.target.value)});
document.addEventListener('focusin',ev=>{if(ev.target.id==='find'&&ev.target.value)search(ev.target.value)});

function moveSegment(g){
 const active=$('[aria-pressed="true"]',g);if(!active)return;
 g.style.setProperty('--sx',active.offsetLeft+'px');g.style.setProperty('--sw',active.offsetWidth+'px')
}
function syncControls(){
 for(const g of $$('.pills'))moveSegment(g);
 const nav=$('.categories'),brush=$('.brush'),active=$('.categories .on');
 if(active&&brush){
  const pos=active.offsetTop,old=Number(nav.dataset.y||pos);
  brush.style.transform='translateY('+pos+'px)';nav.dataset.y=pos;
  if(old!==pos&&!val('减少动态效果'))brush.animate([{transform:'translateY('+old+'px)'},{transform:'translateY('+pos+'px)'}],{duration:240,easing:'cubic-bezier(.2,.8,.3,1)'})
 }
 const r=$('#rows');if(r)r.onscroll=()=>{closeFloat();r.classList.add('moving');clearTimeout(r._timer);r._timer=setTimeout(()=>r.classList.remove('moving'),500)}
}
document.fonts.ready.then(syncControls);
function setCategory(n){
 closeFloat();const old=$('.categories .on')?.offsetTop;
 if(config===n)return;
 config=n;if(config!==9){part=0;leaf=0}
 const before=$('.episode28');render();
 if(old!=null){$('.categories').dataset.y=old;syncControls()}
 if(!val('减少动态效果')&&!val('降低闪光')){
  $('#rows').animate([{opacity:.45,transform:'translateY(5px)'},{opacity:1,transform:'none'}],{duration:200,easing:'ease-out'})
 }
}
function changeOption(k,n){
 const row=$('.row[data-k="'+k+'"]',panel==='motion'?ov:app);if(!row){putSetting(k,n);return}
 const box=$('.switch',row);
 if(box){box.setAttribute('aria-checked',String(!!n));$('span',box).textContent=n?'开':'关'}
 else{
  const group=$('.pills',row);
  if(!group){putSetting(k,n);return}
  $$('button',group).forEach((b,i)=>{b.classList.toggle('on',i===n);b.setAttribute('aria-pressed',String(i===n))});
  moveSegment(group)
 }
 settings[k]=n;
 if(k==='对话注释')settings['显示方式']=n?(val('显示方式')===2?0:val('显示方式')):2;
 if(k==='显示方式')settings['对话注释']=+(n!==2);
 for(const [name,cls]of [['高对比度','strong'],['降低闪光','gentle'],['减少动态效果','still'],['光标样式','feather']])plane.classList.toggle(cls,!!val(name));
 updateScene();note32();mixVolume()
}
function dragRange(b){
 const k=b.dataset.key;settings[k]=+b.value;b.style.setProperty('--level',(b.value-b.min)/(b.max-b.min)*100+'%');
 b.nextElementSibling.textContent=b.value+(spec(k)?.unit||'%');
 if(config===9)note32();else if(config<2)updateScene();
 mixVolume()
}
document.addEventListener('pointerdown',e=>{if(!fly.hidden&&!e.target.closest('#float')&&!floatAnchor?.contains(e.target))closeFloat()});
document.addEventListener('wheel',e=>{
 const input=e.target.closest('.scrub input');if(!input||panel||trial)return;
 e.preventDefault();if(e.deltaY<0)input.stepUp();else input.stepDown();dragRange(input);
},{passive:false});
document.addEventListener('dblclick',e=>{
 const input=e.target.closest('.scrub input');if(!input)return;
 input.value=defaults[input.dataset.key];dragRange(input)
});
async function fullscreen(){
 try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}catch(e){say('请使用浏览器的全屏快捷键')}
}
window.addEventListener('resize',fit);document.addEventListener('fullscreenchange',fit);
function say(t){const box=$('#msg');clearTimeout(toastJob);box.textContent=t;box.classList.add('show');toastJob=setTimeout(()=>box.classList.remove('show'),1950)}
function dismiss(){
 panel='';ov.hidden=true;ov.replaceChildren();confirmFn=null;app.inert=trial;scene.inert=false
}
function pop(key,title,body,buttons='',extra=''){
 closeFloat();
 panel=key;ov.hidden=false;app.inert=scene.inert=true;
 ov.innerHTML=`<div class="modal ${extra}" role="dialog" aria-modal="true" aria-label="${esc(title)}"><div class="popTitle">${winglet}<h3>${esc(title)}</h3>${I('close','close','关闭')}</div><div class="popBody">${body}</div><div class="btns">${buttons||btn('close','check','完成','primary')}</div></div>`;
}
function ask(title,line,ok,fn){pop('ask',title,'<p>'+line+'</p>',btn('close','','取消')+btn('confirm','check',ok,'primary'));confirmFn=fn}
function switchProgress(n){
 const target=['我的进度','全通关进度'][n];if(choice===target)return;
 ask('切换阅读进度？',n?'全通关进度会显示未读剧情的标题。两种进度的存档和收藏分别保留。':'返回我的进度，未开放的内容将重新隐藏。','切换',()=>{choice=target;render();say('当前使用'+target+' · 预览')})
}
function reset(all){
 ask(all?'恢复全部默认设置？':'重置「'+pretty[config]+'」？',all?'还原所有设置及按键，保留阅读进度与存档。':'只还原当前分类中的设置。','恢复默认',()=>{
  if(all){settings={...defaults};muted={}}else{
   for(const o of pref[config][3])settings[o.name]=o.v;
   if(config===4)for(const i of ids){settings['角色'+i]=90;delete muted['角色'+i]}
   if(config===3)for(const o of pref[3][3])delete muted[o.name];
   if(config===9)settings['对话注释']=1;
   if(config===8&&val('显示方式')===2)settings['显示方式']=0;
  }
  if(all||config===0)custom=[1440,1080];
  if(all||config===6)keybinds=bindingDefaults.map(x=>x.slice());
  render();say('已恢复默认值')
 })
}
function putSetting(k,n){
 settings[k]=n;
 if(k==='对话注释')settings['显示方式']=n?(val('显示方式')===2?0:val('显示方式')):2;
 if(k==='显示方式')settings['对话注释']=+(n!==2);
 render()
}
function customSize(){
 pop('custom','自定义窗口',`<div class="sizeInputs"><input aria-label="宽" type="number" min="640" max="8192" value="${custom[0]}"> × <input aria-label="高" type="number" min="480" max="8192" value="${custom[1]}"></div><p>此处仅预览窗口设置，审阅画布保持 1440 × 1080。</p>`,btn('close','','取消')+btn('resize','check','确认','primary'))
}
function bind(j){
 keyIndex=j;
 const t=device?'<div class="padKeys">'+[...new Set([...bindingDefaults[1],'B','Y + A','上 + A'])].map(k=>B('pad:'+k,k)).join('')+'</div>':'<p>请按下新的按键。按 Backspace 清除，Esc 取消。</p>';
 pop('bind',binds[j]+' · '+(device?'手柄':'键盘'),t,btn('close','','取消'))
}
function assignKey(k){
 const list=keybinds[device],i=keyIndex,index=list.findIndex((n,j)=>j!==i&&n.toLowerCase()===k.toLowerCase()&&k!=='未设置');
 const y=$('#rows').scrollTop;const set=()=>{if(index>=0)list[index]=list[i];list[i]=k;dismiss();render();$('#rows').scrollTop=y};
 if(index>=0)ask('按键已被使用',esc(k)+' 已分配给「'+binds[index]+'」，要与「'+binds[i]+'」交换按键吗？','交换',set);else set()
}
function showMotion(){
 pop('motion','动效与指针',['光标样式','减少动态效果','降低闪光','高对比度'].map(k=>row(spec(k))).join(''),btn('flip','play','试看翻页')+btn('close','check','完成','primary'));syncControls()
}
function showTones(){
 pop('tones','界面音效','<div class="soundKeys">'+Object.entries(tones).map(([k,t])=>btn('sound:'+k,playKey===k?'pause':'play',t)).join('')+'</div>',btn('soundMute',sessionMute?'mute':'volume',sessionMute?'开启音效':'静音')+btn('close','settings','音量设置','primary'),'tones')
}
function mixVolume(){
 fxMix();if(playing)playing.volume=channelLevel(topic)
}
window.addEventListener('focus',mixVolume);window.addEventListener('blur',mixVolume);
function stopTone(){
 if(playing){playing.release(.032);playing=null}
 playKey='';if(panel==='tones')showTones()
}
function audition(k,channel='界面音量'){
 fxStop();
 if(k===playKey&&channel===topic&&playing){stopTone();return}
 stopTone();topic=channel;
 const level=channelLevel(channel);
 if(!level){say('当前声道已静音，或窗口未激活');return}
 playing=playSample(k,level,a=>{
  if(playing===a){playing=null;playKey='';if(panel==='tones')showTones()}
 });
 if(!playing){say('当前浏览器无法播放声音');return}
 playKey=k;if(panel==='tones')showTones();
 if(topic!=='界面音量')say((topic.startsWith('角色')?who(+topic.slice(2)):topic)+' · 以提示音试听音量')
}
function dispatchAction(id){
 const [k,s,t]=id.split(':'),n=+s;const was=panel;
 if(k==='close'){if(panel==='tones')stopTone();dismiss();if(was==='motion')render();return}
 if(k==='confirm'){const fn=confirmFn;dismiss();fn?.();return}
 if(k==='result'){locateSetting(n);return}
 if(k==='list'){if(floatType==='list'&&floatName===s)closeFloat(true);else openList(s);return}
 if(k==='pick'){const name=floatName;closeFloat();if(name==='窗口尺寸'&&n===6)customSize();else putSetting(name,n);return}
 if(k==='exact'){if(floatType==='exact'&&floatName===s)closeFloat(true);else precise(s);return}
 if(k==='origin'||k==='accept'){acceptFine(k==='origin');return}
 if(k==='delta'){const f=$('#fine');if(n>0)f.stepUp();else f.stepDown();return}
 if(k==='fullscreen'){fullscreen();return}
 if(k==='tab'){stopTone();setCategory(n);return}
 if(k==='toggle'||k==='choose'){changeOption(s,k==='toggle'?1-val(s):+t);return}
 if(k==='reset'||k==='resetAll'){reset(k==='resetAll');return}
 if(k==='custom'){customSize();return}
 if(k==='resize'){const inputs=$$('.sizeInputs input');if(inputs.some(i=>!i.value||!i.checkValidity())){say('请输入 640 × 480 至 8192 × 8192 之间的整数尺寸');return}custom=inputs.map(i=>+i.value);dismiss();putSetting('窗口尺寸',6);return}
 if(k==='switch'||k==='progress'){switchProgress(k==='switch'?+(choice==='我的进度'):n);return}
 if(k==='device'){const y=$('#rows').scrollTop;device=n;render();$('#rows').scrollTop=y;return}
 if(k==='key'){bind(n);return}
 if(k==='pad'){assignKey(s);return}
 if(k==='mute'){muted[s]=!muted[s];render();return}
 if(k==='all'){ids.forEach(i=>muted['角色'+i]=!!n);render();return}
 if(k==='hear'){audition(s==='界面音量'?'ok':s==='背景音乐'?'finish':s==='音效音量'?'save':'choice',s);return}
 if(k==='tones'){fxStop();stopTone();showTones();return}
 if(k==='sound'){audition(s);return}
 if(k==='soundMute'){sessionMute=!sessionMute;stopTone();mixVolume();showTones();return}
 if(k==='motion'){showMotion();return}
 if(k==='flip'){if(!val('减少动态效果'))$('.modal').animate([{transform:'translateX(0)'},{opacity:.28,transform:'translateX(15px)'},{opacity:1,transform:'none'}],{duration:400});else say('已减少动态效果');return}
 if(k==='next'||k==='previous'){changeScene(k==='next'?1:-1);return}
 if(k==='try'||k==='chapter'||k==='done'){playTrial(k==='chapter');return}
 if(k==='leave'){leaveTrial();return}
 if(k==='help'){pop('help','操作帮助','<p>「对白」页可切换场景，点击「全屏试读」检查排版。试读中点击画面推进，将鼠标移到左上角可查看章名。按 Esc 或右上角的菜单图标返回。</p><p>选择「注释气泡」可调整显示方式和时间。两页注释每页使用翻页间隔，新的注释会立即替换旧内容。</p><p>点击滑块旁的数值可精调，双击滑块恢复默认。用 [ 和 ] 切换分类，按 F 全屏，按 T 试读，按 M 静音。参数仅保留在当前页面。</p>');return}
 if(k==='exitMenu'){pop('menu','游戏菜单','<div class="quickLinks">'+btn('home','home','回到标题')+btn('quit','exit','退出游戏')+'</div>');return}
 if(k==='home'||k==='quit'){
  const home=k==='home',finish=()=>{dismiss();pop('exit',home?'标题画面':'退出游戏',home?'<img class="cover" alt="标题预览" src="双城水彩-双标预览-r25/双城水彩-Wing Quest 双标预览.png">':'<p>退出演示已完成，保留当前浏览器窗口。</p>',btn('close','back','返回设置','primary'))};
  if(val(home?'回标题前确认':'退出前确认'))ask(home?'回到标题画面？':'退出游戏？','仅演示确认流程，当前试调的参数会保留。',home?'返回标题':'退出',finish);else finish();return
 }
 if(k==='noteType'){part=part===3?0:3;leaf=0;render();if(val('显示方式')===0)note32(true,true);return}
 if(k==='replay'||k==='annotate'){if(val('显示方式')===2){if(!trial)say('已关闭注释');return}note32(true,true);return}
 if(k==='bookmark'){bookmarked=!bookmarked;$('.qMini [data-a=bookmark]').classList.toggle('love',bookmarked);return}
 if(k==='voice'){config=4;leaveTrial();return}
 if(k==='reached'){part=(part+n+lines.length)%lines.length;leaf=0;fillScene(true);return}
 if(k==='tool'){
  if(!trial&&(n===1||n===2))playTrial();
  if(n===6){leaveTrial();return}
  if(n===7){$('.shell').classList.toggle('vanish');return}
  if(n===8){dispatchAction('home');return}
  if(n===1||n===2){if(n===1){auto=!auto;fast=false}else{fast=!fast;auto=false}fillScene(false);return}
  say('设置试读中仅展示此入口');return
 }
 if(k==='prevLeaf'){leaf=Math.max(0,leaf-1);drawText();readPage(false);return}
 if(k==='bodyClick')trial?advance():playTrial()
}

document.addEventListener('click',e=>{
 const b=e.target.closest('[data-a]');
 if(b){if(!b.disabled)handle(b.dataset.a);return}
 if(e.target===ov){handle('close');return}
 if(e.target.closest('#scene')){
  if(trial)advance();
  else if($('.shell.vanish'))$('.shell').classList.remove('vanish');
  else playTrial()
 }
});
document.addEventListener('input',e=>{
 const el=e.target,k=el.dataset.key;if(!k||el.type!=='range')return;
 dragRange(el)
});
document.addEventListener('keydown',e=>{
 const key=e.key,k=key.toLowerCase();
 if((e.ctrlKey||e.metaKey)&&k==='f'&&!trial&&!panel){e.preventDefault();$('#find').focus();$('#find').select();return}
 if(e.target.id==='find'){
  if(key==='Escape'){e.preventDefault();closeFloat();e.target.value='';e.target.blur()}
  else if(key==='Enter'&&floatType==='search'){e.preventDefault();if(results.length)handle('result:'+searchAt)}
  else if(['ArrowDown','ArrowUp'].includes(key)&&floatType==='search'&&results.length){
   e.preventDefault();searchAt=(searchAt+results.length+(key==='ArrowDown'?1:-1))%results.length;
   const row=$$('.results button');row.forEach((b,i)=>b.classList.toggle('match',i===searchAt));
   row[searchAt].scrollIntoView({block:'nearest'})
  }else if(key==='Tab')closeFloat();
  return
 }
 if(floatType){
  if(key==='Escape'){e.preventDefault();closeFloat(true);return}
  if(key==='Tab'){closeFloat(true);return}
  if(floatType==='list'&&['ArrowUp','ArrowDown','Home','End'].includes(key)){
   const items=$$('button',fly),i=items.indexOf(document.activeElement),to=key==='Home'?0:key==='End'?items.length-1:clamp(i+(key==='ArrowDown'?1:-1),0,items.length-1);
   items[to].focus();e.preventDefault()
  }else if(floatType==='exact'&&key==='Enter'&&e.target.id==='fine'){e.preventDefault();acceptFine()}
  return
 }
 if(panel==='bind'&&!device){e.preventDefault();if(key==='Escape'){dismiss();return}if(!e.repeat)assignKey(key==='Backspace'?'未设置':key===' '?'Space':key==='Control'?'Ctrl':key.length===1?key.toUpperCase():key);return}
 if(key==='Escape'){if(panel)handle('close');else if(trial)handle('leave');else handle('done');return}
 if((key==='ArrowRight'||key==='ArrowLeft')&&e.target.closest('.pills')){const b=key==='ArrowRight'?e.target.nextElementSibling:e.target.previousElementSibling;if(b){b.focus();b.click()}e.preventDefault();return}
 if(panel){if(key==='Enter'&&panel==='custom')handle('resize');else if(key==='Enter'&&panel==='ask'&&!e.target.closest('button'))handle('confirm');return}
 if(e.target.closest('select,textarea,input[type=number]')||e.ctrlKey||e.altKey||e.metaKey||e.repeat)return;
 if(k==='f')fullscreen();else if(k==='m'){sessionMute=!sessionMute;mixVolume();say(sessionMute?'已静音':'已取消静音')}

 else if(!trial&&['[',']'].includes(k))handle('tab:'+order[(order.indexOf(config)+(k===']'?1:9))%10]);
 else if(!trial&&k==='t')playTrial();
 else if(trial){
  if(key==='Enter'&&!e.target.closest('button'))advance();else if(k==='n')handle('annotate');else if(k===' ')handle('tool:7');else if(k==='c')handle('leave');else if(k==='a')handle('tool:1');else if(k==='s')handle('tool:2');else if(k==='pagedown')advance();else if(k==='pageup')handle('prevLeaf');else return
 }else return;
 e.preventDefault()
});
document.addEventListener('contextmenu',e=>{if(!trial||panel)return;e.preventDefault();if(val('右键操作')===0)handle('tool:7');else leaveTrial()});
document.addEventListener('auxclick',e=>{if(trial&&!panel&&e.button===1){e.preventDefault();handle(['tool:7','tool:2','tool:1'][val('中键操作')])}});
window.addEventListener('wheel',e=>{if(trial&&!panel&&e.deltaY>0&&val('滚轮下翻推进台词'))advance()});
fit();render();
if(params.get('trial')==='1'){
 playTrial();
 if(!navigator.userActivation?.hasBeenActive)say('先轻点画面或按 Enter 启用声音')
}
