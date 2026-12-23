'use strict';
const $=(q,inEl=document)=>inEl.querySelector(q), all=(q,inEl=document)=>Array.from(inEl.querySelectorAll(q));
const stage=$('#stage'),desk=$('#desk'),matrix=$('#matrix'),pop=$('#pop');
const data='../../资源组/美术统一_交付/',bg=id=>data+'CG背景/'+id+'.jpg',person=id=>data+'立绘/'+id+'.png';
const logo='../Godot界面开发实例/标题界面试玩/assets/logo.png';

const design=[
 ['N','白鸟入云','IN FLIGHT','全景留给天空，白字浮在景色里。'],
 ['O','冬日书签','SIXTEEN FIFTY','像翻开一本小说，从右到左竖排阅读。'],
 ['P','街角电台','ON AIR','唱片、波形与斜切的柠檬黄，跟着对白换节奏。'],
 ['Q','琉璃庭院','LUMIÈRE','彩窗映着雪夜，细金线勾出冰晶的轮廓。'],
 ['R','风铃时雨','AFTER RAIN','风铃垂在树下，绣球花沿着水彩纸边开放。']
];
const cast=[['渡来明日香','ASUKA WATARAI','asu01'],['山科京','MIYAKO YAMASHINA','miy01'],['玉泉日和子','HIYOKO TAMAIZUMI','hiy03'],['凤鸣','NARU OOTORI','nar01'],['林田美咲','MISAKI HAYASHIDA','mis03'],['香田亚衣','AI KOUDA','ai_03'],['羽田小鸠','KOBATO HANEDA','kob08']];
const scenes=[['bg13','冬日','橱窗里的雪','「你看那扇橱窗。玻璃里面的雪，好像是往上飘的。」'],['bg13a','夕照','橱窗里的雪','「你看那扇橱窗。玻璃里面的雪，好像是往上飘的。」'],['bg13b','夜色','橱窗里的雪','「你看那扇橱窗。玻璃里面的雪，好像是往上飘的。」'],['bg41','教室','放学以后','「今天的值日就到这里吧。回去的路上，稍微绕个远怎么样？」'],['bg36','晴街','转角的风','「如果我们沿着这条路一直走，会不会走到海边呢？」'],['bg47','店内','窗边的座位','「这次轮到我请客了。你想喝点什么？我还是老样子。」']];
const choices=['在橱窗前再站一会儿','陪她沿着商店街散步','问她明天有没有空','去天桥上看看夜景','买两杯热可可暖手','一起去车站等电车','听听她想去哪里'];
const longLine='「我本来想赶在第一场雪落下来以前，把这条街从头到尾再走一遍。可是走到这里才发现，原来只要你在身边，就算一直站在这扇橱窗前，等到最后一班电车开走也没关系。你可别笑，我是认真的。」';
const lines=()=>[scenes[scene][3],'「别急着走。就陪我在这里再待一小会儿，好吗？」',longLine,'她把手藏进围巾里，轻轻笑了。冬日的风沿着街角吹来，忽然又静了下去。'];
const controls=[['log','历史'],['auto','自动'],['skip','快进'],['save','存档'],['load','读档'],['flow','流程图'],['config','设置'],['hide','隐藏'],['home','标题']];
const mainMenu=[['story','开始游戏','New Game'],['resume','继续游戏','Continue'],['load','读取存档','Load'],['flow','流程图','Flowchart'],['gallery','鉴赏模式','Gallery'],['config','系统设置','Config']];
const two=n=>String(n).padStart(2,'0'),img=(src,c='')=>`<img class="${c}" draggable="false" src="${src}" alt="">`;
const bt=(cmd,body,c='',title='')=>`<button type="button" data-do="${cmd}" class="${c}" ${title?'title="'+title+'" aria-label="'+title+'"':''}>${body}</button>`;
const ib=(cmd,key,title,c='')=>bt(cmd,icon(key),c,title);
let opt=new URLSearchParams(location.hash.slice(1)),clamp=(n,a,b)=>Math.min(b,Math.max(a,Math.floor(+n)||0));
let style=clamp(opt.get('style'),0,4),scene=clamp(opt.get('scene'),0,5),who=clamp(opt.get('who'),0,6),line=clamp(opt.get('line'),0,3),offset=0,view=['title','choice','story'].includes(opt.get('view'))?opt.get('view'):(location.hash?'story':'title'),count=clamp(opt.get('count')||3,1,7);
let recalled=false, compare=!location.hash||opt.has('compare'),overlay=opt.get('panel')||'',popup='',hidden=false,chosen=-1,auto=false,expanded=false,navIndex=0,autoTimer;
let size=32,font=0,density=0,scale=1,saved=-1;
const fonts=['方案默认','宋体','雅黑','汇文正楷'],types=['','SimSun,serif','"Microsoft YaHei",sans-serif','Hui,KaiTi,serif'];
if(opt.has('pure'))document.body.classList.add('pure');
const linkStyle=()=>`--delta:${density/100};--text-size:${size}px;${font?'--font:'+types[font]+';':''}`;
function world(t){
 const isTitle=view==='title',char=cast[who],picture=person(char[2]);
 return `<div class="world t${t} ${view==='choice'&&!recalled?'choosing':''} ${isTitle?'front':'reading'}" style="${linkStyle()}">${isTitle?titleScene(t):`<div class="scene">${img(bg(scenes[scene][0]),'scenery')+img(picture,'actor actor'+who)}</div>${hidden?'':reader(t)}${!hidden&&view==='choice'&&!recalled?options(t):''}`}${overlay?panel(t):''}</div>`
}

function titleScene(t){
 const sky=id=>img(bg(id),'scenery');
 const art=[
  sky('bg72')+img(bg('bg01'),'city')+'<div class="mist"></div>'+flock+floating+lights,
  sky('bg36a')+'<div class="parch"></div>'+dial+knot+'<div class="bind"></div>'+lights,
  sky('bg01')+'<div class="sweep"></div><div class="scrim"></div>'+disk+'<div class="dotfield"></div><div class="onAir">FM <b>78.6</b>'+signal+'<i>ON AIR</i></div><div class="sound"></div>',
  sky('bg72b')+'<div class="veil"></div>'+rosette+corners()+jewel+lights,
  sky('bg73')+'<div class="veil"></div>'+garden+'<div class="spray">'+garden+'</div>'+lights
 ];
 const menu=mainMenu.map(([cmd,cn,en],i)=>bt(cmd,`${t===4?chime(i):''}<i>${two(i+1)}</i><span>${cn}</span><em>${en}</em>${t===0?feather:t===1?knot:t===2?icon('play'):t===3?icon('spark'):''}`,i===0?'featured':'')).join('');
 return `<div class="titleArt">${art[t]}</div>${img(logo,'logo')}<nav class="menu">${menu}</nav><small class="titleNote">Under the innocent sky</small>`
}
function reader(t){
 const [name,en]=cast[who],voice=line!==3;
 const action=controls.map(([a,label])=>bt(a,icon(a)+'<span>'+label+'</span>',(auto&&a==='auto')?'engaged':'',label)).join('');
 const symbol=[feather,knot,signal,jewel,bird][t];
 const deco=['',dial,disk,corners(),'<div class="sprig">'+garden+'</div>'][t];
 const tag=voice?`<div class="speakerTitle">${symbol}<strong class="speaker">${name}</strong><small class="roman">${en}</small></div>`:'<div class="speakerTitle"></div>';
 const chapter=`<div class="chapter">${two(scene<3?1:scene-1)}　${scenes[scene][2]}</div>`;
 return `${t===1||t===2?chapter:''}<section class="message ${voice?'':'narration'} ${expanded?'unfold':''}">
 <div class="glass"></div>${deco}${tag}
 <div class="copy" role="status" lang="zh-Hans"></div>
 <button class="more" data-do="next" aria-label="继续阅读"><i></i>${[feather,icon('left'),icon('play'),icon('spark'),bird][t]}</button>
 <div class="rail">${action}</div>${[1,4].includes(t)?ib('expand',expanded?'close':'menu','阅读工具','expander'):''}
 </section>${auto?'<div class="autoFlag">AUTO</div>':''}${view==='choice'&&t===1?bt('recall',icon('story')+(recalled?'返回选项':'查看对白'),'recall'):''}`
}
function options(t){
 const buttons=choices.slice(0,count).map((x,i)=>bt('select:'+i,`${t===0?feather:t===3?jewel:t===4?bird:'<i>'+two(i+1)+'</i>'}<b>${x}</b>${icon(i===chosen?'check':t===3?'spark':'right')}`,i===chosen?'sel':''));
 const split=Math.ceil(count/2);
 return `<section class="picks ${count<=3?'centered':'sides'}"><div>${buttons.slice(0,count<=3?count:split).join('')}</div>${count>3?'<div>'+buttons.slice(split).join('')+'</div>':''}</section>`
}
// 测量实际字体与行距。只在完整字符边界断页，结尾标点随前字移动。
function paginate(box){
 const str=lines()[line],letters=Array.from(str),h=box.clientHeight,w=box.clientWidth;
 let a=offset,b=letters.length;
 const fits=n=>{box.textContent=letters.slice(offset,n).join('');return box.scrollHeight<=h+1&&box.scrollWidth<=w+1};
 while(a<b){const m=Math.ceil((a+b)/2);if(fits(m))a=m;else b=m-1}
 if(a<letters.length){
  if(letters.length-a<=6&&a>offset+12){
   let cut=a-1;while(cut>offset+7&&!/[，。？！、]/.test(letters[cut-1]))cut--;
   a=cut>offset+7?cut:Math.max(offset+8,letters.length-8);
  }
  while(a>offset+1&&/[，。、？！…」』）—：；]/.test(letters[a]))a--;
  if(/[「『（]/.test(letters[a-1]))a--;
 }
 a=Math.max(a,offset+1);fits(a);box.dataset.end=a;
 box.closest('.message').classList.toggle('continued',a<letters.length)
}
function measure(){all('.copy').forEach(paginate)}
const panelNames={log:['台词历史','History'],save:['保存进度','Save'],load:['读取进度','Load'],flow:['流程图','Flowchart'],gallery:['鉴赏模式','Gallery'],config:['阅读设置','Settings'],quick:['快捷菜单','Menu'],lightbox:['场景鉴赏','Gallery']};
function panel(t){
 const head=panelNames[overlay];if(!head)return '';
 const page=overlay==='config'?configPanel():overlay==='log'?'<div class="logLines">'+[0,1,3,0].map((l,j)=>bt('line:'+l,`<b>${l===3?'旁白':cast[who][0]}</b><span>${lines()[l]}</span>${icon('right')}`)).join('')+'</div>':
 ['save','load','gallery'].includes(overlay)?'<div class="slots">'+scenes.map(([p,label,title],i)=>bt((overlay==='save'?'slot:':overlay==='load'?'loadSlot:':'zoom:')+i,`${img(bg(p))}<span><i>${two(i+1)}</i> ${overlay==='gallery'?label:saved===i?'当前进度':title}</span>`,saved===i&&overlay!=='gallery'?'highlight':'')).join('')+'</div>':
 overlay==='flow'?`<div class="route">${bt('location:0',img(bg('bg13'))+'<span>01　橱窗里的雪</span>')}<svg viewBox="0 0 150 270" fill="none" stroke="currentColor" stroke-width="2"><path d="M0 135H75V10H150M75 135V260H150"/><circle cx="75" cy="135" r="7" fill="white"/></svg><div>${[3,4].map(i=>bt('location:'+i,img(bg(scenes[i][0]))+'<span>'+two(i-1)+'　'+scenes[i][2]+'</span>')).join('')}</div></div>`:
 overlay==='lightbox'?bt('gallery',img(bg(scenes[navIndex][0])),'zoomPic'):'<div class="quickGrid">'+controls.map(([a,title])=>bt(a,icon(a)+title)).join('')+'</div>';
 return `<div class="dim" data-close><section class="panel"><header>${emblem[t]}<h2>${head[0]}</h2><em>${head[1]}</em>${ib('close','close','返回')}</header>${page}</section></div>`
}
function configPanel(){
 const row=(txt,id,min,max,val)=>`<label><span>${txt}</span><input type="range" data-range="${id}" aria-label="${txt}" min="${min}" max="${max}" value="${val}"><output>${id==='size'?val+' px':(val>0?'+':'')+val+'%'}</output></label>`;
 return `<div class="prefs"><div class="fontList"><span>阅读字体</span>${fonts.map((f,i)=>bt('font:'+i,f,font===i?'sel':'')).join('')}</div>${row('文字大小','size',28,40,size)}${row('底色浓度微调','density',-8,16,density)}
 <div class="example" style="background-image:url('${bg(scenes[scene][0])}')"><div>${lines()[0]}</div></div><footer>${bt('default','恢复默认')}${bt('close','完成','solid')}</footer></div>`
}
const screens=[['title','标题'],['story','正文'],['choice','选项'],['config','设置']];
function toolbar(){
 desk.innerHTML=`<div class="swatches">${design.map(([s,n,_,tip],i)=>bt('theme:'+i,`<i>${s}</i><span>${n}</span>`,'t'+i+(style===i&&!compare?' on':''),s+'　'+n+' · '+tip)).join('')}</div><div class="modes">${screens.map(([k,n])=>bt(k,n,(!overlay&&k===view||k===overlay)?'on':'')).join('')}</div><div class="tools">${view==='choice'&&!overlay?bt(count===7?'count:3':'count:7',count===7?'看三项':'看七项','switchCount'):''}${bt('compare',icon('grid')+(compare?'单看':'对照'),compare?'on':'','五案对照　G')}${bt('scenes',icon('sun')+'场景'+icon('down'),'','切换背景与角色　B')}${bt('tweak',icon('tune')+'试读'+icon('down'),'','调整字号与透明度')}${ib('clean','hide','隐藏审阅工具　H')}${ib('full','full','全屏　F')}</div>`;
}
function fit(){
 const box=$('#screen');
 scale=Math.min(box.clientWidth/1280,box.clientHeight/960);
 stage.style.setProperty('--zoom',scale);
 for(const node of all('.mini'))node.style.setProperty('--zoom',node.clientWidth/1280)
}
function paint(){
 clearTimeout(autoTimer);
 stage.hidden=compare;matrix.hidden=!compare;document.body.classList.toggle('comparing',compare);
 document.body.dataset.theme=style;
 if(compare){
  stage.replaceChildren();matrix.innerHTML=`<div class="gridTitle"><div>${bird}<h1>五种光景</h1><i>Under the innocent sky</i></div><small>点击画面放大　／　下方切换标题、正文与选项</small></div><div class="gridBody">${design.map(([key,title,en,txt],i)=>`<article tabindex="0" role="button" class="boardCard t${i}" data-open="${i}" aria-label="放大${title}"><div class="mini"><div inert>${world(i)}</div></div><div class="gridCaption"><b>${key}</b><strong>${title}</strong><p>${txt}</p>${icon('right')}</div></article>`).join('')}</div>`;
 }else{matrix.replaceChildren();stage.innerHTML=world(style)}
 toolbar();fit();measure();
 if(popup)openPop();
 if(auto&&!overlay&&!compare&&view==='story'&&!hidden)autoTimer=setTimeout(()=>doIt('next'),3400)
}
function openPop(){
 if(!popup){pop.hidden=true;pop.replaceChildren();return}
 pop.hidden=false;
 pop.innerHTML=(popup==='scenes'?`<h3>更换场景</h3><div class="bgGrid">${scenes.map(([k,n],i)=>bt('bg:'+i,img(bg(k))+'<span>'+n+'</span>',i===scene?'sel':'')).join('')}</div><h3>出场角色</h3><div class="castGrid">${cast.map(([n],i)=>bt('who:'+i,n,i===who?'sel':'')).join('')}</div>`:`<h3>试读</h3><div class="samples">${['普通对白','超长对白','旁白'].map((n,i)=>bt('test:'+[0,2,3][i],n,line===[0,2,3][i]?'sel':'')).join('')}</div>
 <label>字号<input type="range" min="28" max="40" data-range="size" value="${size}"><output>${size} px</output></label>
 <label>底色浓度<input type="range" min="-8" max="16" data-range="density" value="${density}"><output>${density>0?'+':''}${density}%</output></label>
 <h3>选项数量</h3><div class="samples">${repeat(7,j=>bt('count:'+(j+1),j+1,count===j+1?'sel':''))}</div>`)+`<footer><small>1 – 5 切换方案　·　G 对照　·　H 隐藏工具栏</small>${bt('dismiss','完成')}</footer>`;
 const target=$('[data-do="'+popup+'"]',desk).getBoundingClientRect();
 pop.style.right=Math.max(10,Math.min(innerWidth-pop.offsetWidth-10,innerWidth-target.right))+'px';pop.style.bottom=(desk.offsetHeight+9)+'px'
}
function setView(v){recalled=false;view=v;overlay='';auto=false;hidden=false;chosen=-1;expanded=false;offset=0}
function advance(){
 if(view==='title')return;
 if(hidden){hidden=false;return}
 if(view==='choice'&&!recalled){if(chosen>=0){setView('story');line=1}return;}
 const end=+$('.copy',stage)?.dataset.end;
 if(end&&end<Array.from(lines()[line]).length){offset=end;return}
 offset=0;if(recalled){recalled=false;return}
 if(line===3){line=0;setView('choice')}else line++
}
function doIt(cmd){
 const [k,v]=cmd.split(':'),n=+v;
 if(!['scenes','tweak'].includes(k)){popup='';openPop()}
 switch(k){
 case 'theme':if(style!==n)expanded=false;style=n;compare=false;recalled=false;break;
 case 'recall':recalled=!recalled;expanded=false;break;
 case 'compare':expanded=recalled=false;compare=!compare;hidden=false;auto=false;break;
 case 'title':case 'home':setView('title');line=0;break;
 case 'story':case 'resume':setView('story');line=0;break;
 case 'choice':setView('choice');line=0;break;
 case 'line':case 'test':setView('story');line=n;break;
 case 'count':setView('choice');line=0;count=n;break;
 case 'scenes':case 'tweak':popup=popup===k?'':k;openPop();return;
 case 'dismiss':return;
 case 'bg':scene=n;offset=0;if(view==='title')setView('story');break;
 case 'who':who=n;if(view==='title')setView('story');break;
 case 'auto':expanded=false;view='story';overlay='';auto=!auto;break;
 case 'skip':line=0;setView('choice');break;
 case 'prev':if(view==='story'){if(offset)offset=0;else line=(line+3)%4}break;
 case 'next':advance();break;
 case 'select':expanded=false;if(chosen===n){setView('story');line=1}else chosen=n;break;
 case 'expand':expanded=!expanded;break;
 case 'hide':hidden=!hidden;auto=false;overlay='';break;
 case 'clean':document.body.classList.toggle('pure');fit();return;
 case 'full':if(document.fullscreenElement)document.exitFullscreen();else document.documentElement.requestFullscreen().catch(()=>{});return;
 case 'close':overlay=overlay==='lightbox'?'gallery':'';break;
 case 'default':font=density=0;size=32;offset=0;break;
 case 'font':font=n;offset=0;break;
 case 'loadSlot':case 'location':setView('story');line=0;scene=n;break;
 case 'slot':saved=n;break;
 case 'zoom':navIndex=n;overlay='lightbox';break;
 default:if(panelNames[k]){overlay=(overlay===k?'':k);auto=false;hidden=false}else return
 }
 paint()
}
document.addEventListener('click',e=>{
 const a=e.target.closest('[data-open]');if(a){doIt('theme:'+a.dataset.open);return}
 const b=e.target.closest('[data-do]');if(b){doIt(b.dataset.do);return}
 if(pop.contains(e.target))return;
 if(popup){doIt('dismiss');return}
 if(e.target.hasAttribute('data-close')){doIt('close');return}
 if(!overlay&&stage.contains(e.target)&&view!=='title'){if(hidden)doIt('hide');else if(expanded)doIt('expand');else if(recalled||view==='story'||chosen>=0)doIt('next')}
});
document.addEventListener('input',e=>{
 const x=e.target;if(!x.dataset.range)return;
 const v=+x.value,isSize=x.dataset.range==='size';if(isSize)size=v;else density=v;
 x.nextElementSibling.textContent=isSize?v+' px':(v>0?'+':'')+v+'%';
 all('.world').forEach(el=>el.setAttribute('style',linkStyle()));offset=0;measure()
});
function escapePreview(){
 if(popup)doIt('dismiss');else if(overlay)doIt('close');else if(hidden)doIt('hide');else if(compare)doIt('compare');else if(recalled)doIt('recall');else if(expanded)doIt('expand');else if(view==='choice')doIt('story');else if(document.body.classList.contains('pure'))doIt('clean');else doIt('quick')
}
document.addEventListener('keydown',e=>{
 const k=e.key.toLowerCase();if(k==='escape'){escapePreview();return}
 if(e.target.matches('input')&&['arrowleft','arrowright','arrowdown','arrowup'].includes(k))return;
 if(e.altKey||e.metaKey||e.ctrlKey)return;
 if(/^[1-5]$/.test(k))return doIt('theme:'+(+k-1));
 if(k==='enter'&&e.target.matches('[data-open]'))return doIt('theme:'+e.target.dataset.open);
 if((k==='enter'||k===' ')&&e.target.closest('button'))return;
 const act=({g:'compare',h:'clean',f:'full',b:'scenes',t:'title',c:'choice',r:'story',l:'test:2',' ':'hide',enter:'next',arrowdown:'next',arrowup:'prev',arrowleft:'theme:'+((style+4)%5),arrowright:'theme:'+((style+1)%5)})[k];
 if(!act||overlay&&['next','prev','hide'].includes(act))return;
 e.preventDefault();doIt(act)
});
stage.addEventListener('contextmenu',e=>{e.preventDefault();if(overlay||hidden)escapePreview();else doIt('quick')});
new ResizeObserver(fit).observe($('#screen'));
paint();document.fonts.ready.then(measure);
