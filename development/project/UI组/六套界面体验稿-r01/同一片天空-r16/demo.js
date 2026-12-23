'use strict';
const $=(q,inEl=document)=>inEl.querySelector(q), all=(q,inEl=document)=>Array.from(inEl.querySelectorAll(q));
const stage=$('#stage'),desk=$('#desk'),matrix=$('#matrix'),pop=$('#pop');
const data='../../资源组/美术统一_交付/',bg=id=>'同一片天空-r16/art/'+id+'.png',person=id=>data+'立绘/'+id+'.png';
const logo='../Godot界面开发实例/标题界面试玩/assets/logo.png';

const design=[
 ['X','无垢之空','Clear sky','一片白羽。蓝紫色的圆弧对白框取意于原版。'],
 ['Y','柳木原三景','Three skies','鹰志、鹫介与隼人，同一座城市的三段天色。'],
 ['Z','镜中之国','Reflected realm','水面上是柳木原，倒影里是格雷塔迦露德。'],
 ['AA','屋顶初雪','First snow','美空学园放学后，两只小鸟依偎在栏杆上。'],
 ['AB','夜隼','Night flight','把隼人走过的夜街藏进一只展翅的隼。']
];
const cast=[['渡来明日香','ASUKA WATARAI','asu01'],['山科京','MIYAKO YAMASHINA','miy01'],['玉泉日和子','HIYOKO TAMAIZUMI','hiy03'],['凤鸣','NARU OOTORI','nar01'],['林田美咲','MISAKI HAYASHIDA','mis03'],['香田亚衣','AI KOUDA','ai_03'],['羽田小鸠','KOBATO HANEDA','kob08']];
const scenes=[
 ['F','冬日街角','橱窗里的雪','「鹰志君，你看那扇橱窗。玻璃里面的雪，好像是往上飘的。」'],
 ['X','白羽','抬头的时候','「你看，那片羽毛飘了这么久，还没落下来呢。」'],
 ['Y','柳木原','同一片天空','「明明每天都走这条路，一到傍晚，整座城就像变了个样。」'],
 ['Z','倒影','另一边','「如果水面上那座城市是真的，倒映在那里的我们呢？」'],
 ['AA','屋顶','放学以后','「别出声。等那两只小家伙先飞走，我们再下楼。」'],
 ['AB','夜街','夜色里的风','「你刚才也看到了吧？有道影子从楼顶掠过去了。」']
];
const choices=['陪她看一会儿雪','抬头看看天空','问她想去哪里','去街角的餐厅','绕到商店街背面','把围巾递给她','等她再说下去'];
const longLine='「刚才走过来的时候，我在想，要是从那幢最高的楼上往下看，我们两个会不会也像橱窗里的小人一样？每天在同一个路口碰面，沿着同一条街走上一段。可是，一到该分开的时候，我还是会忍不住想，能不能再陪你多走一会儿呢。」';
const lines=()=>[who===0?scenes[scene][3]:scenes[scene][3].replace('鹰志君，',''),'「嗯。那我们就一起再走一会儿吧。」',longLine,'风从楼宇之间穿过，吹起她的围巾。几只鸟掠过柳木原上空，很快就看不见了。'];
const controls=[['log','历史'],['auto','自动'],['skip','快进'],['save','存档'],['load','读档'],['flow','流程图'],['config','设置'],['hide','隐藏'],['home','标题']];
const mainMenu=[['story','开始游戏','New Game'],['resume','继续游戏','Continue'],['load','读取存档','Load'],['flow','流程图','Flowchart'],['gallery','鉴赏模式','Gallery'],['config','系统设置','Config']];
const two=n=>String(n).padStart(2,'0'),img=(src,c='')=>`<img class="${c}" draggable="false" src="${src}" alt="">`;
const bt=(cmd,body,c='',title='')=>`<button type="button" data-do="${cmd}" class="${c}" ${title?'title="'+title+'" aria-label="'+title+'"':''}>${body}</button>`;
const ib=(cmd,key,title,c='')=>bt(cmd,icon(key),c,title);
let opt=new URLSearchParams(location.hash.slice(1)),clamp=(n,a,b)=>Math.min(b,Math.max(a,Math.floor(+n)||0));
let style=clamp(opt.get('style'),0,4),scene=clamp(opt.get('scene'),0,5),who=clamp(opt.get('who'),0,6),line=clamp(opt.get('line'),0,3),offset=0,view=['title','choice','story','art'].includes(opt.get('view'))?opt.get('view'):(location.hash?'story':'title'),count=clamp(opt.get('count')||3,1,7);
let bare=false, compare=!location.hash||opt.has('compare'),overlay=opt.get('panel')||'',popup='',hidden=false,chosen=-1,auto=false,expanded=false,navIndex=0,autoTimer;
let size=32,font=0,density=60,scale=1,saved=-1;
const fonts=['方案默认','宋体','雅黑','汇文正楷'],types=['','SimSun,serif','"Microsoft YaHei",sans-serif','Hui,KaiTi,serif'];
if(opt.has('pure'))document.body.classList.add('pure');
const linkStyle=()=>`--alpha:${(100-density)/100};--text-size:${size}px;${font?'--font:'+types[font]+';':''}`;
const titleView=()=>view==='title'||view==='art';
function world(t){
 const isTitle=titleView(),char=cast[who],picture=person(char[2]);
 return `<div class="world t${t} ${view==='choice'?'choosing':''} ${isTitle?'front':'reading'}" style="${linkStyle()}">${isTitle?titleScene(t):`<div class="scene">${img(bg(scenes[scene][0]),'scenery')+(bare?'':img(picture,'actor actor'+who))}</div>${hidden?'':reader(t)}${!hidden&&view==='choice'?options(t):''}`}${overlay?panel(t):''}</div>`
}



function titleScene(t){
 const base=img(bg(design[t][0]),'scenery');
 if(view==='art')return '<div class="titleArt">'+base+'</div>';
 const marker=[quill,soar,crest,sparrows,falcon][t];
 const controls=mainMenu.map(([cmd,c,e],i)=>bt(cmd,`<i>${marker}</i><span>${c}</span><em>${e}</em>${t===4?'<b>'+two(i+1)+'</b>':''}`,'m'+i+(i===0?' featured lit':''))).join('');
 return `<div class="titleArt">${base}${motes(t)}</div><div class="inset">${['',flight,reflection,'',''][t]}</div>${img(logo,'logo')}<nav class="menu">${controls}</nav>`
}
function reader(t){
 const [name,en]=cast[who],voice=line!==3;
 const action=controls.map(([a,label])=>bt(a,icon(a)+'<span>'+label+'</span>',(auto&&a==='auto')?'engaged':'',label)).join('');
 const decor=[featherTip+'<div class="flip">'+featherTip+'</div>', '<div class="times"></div>', '<div class="mirror"></div>'+reflection,'<div class="wire">'+sparrows+'</div>', '<div class="claw"></div>'][t];
 const badge=[ '',flight,crest,'',falcon ][t];
 const speaker=voice?`<div class="speakerTitle">${badge}<strong class="speaker">${name}</strong><small class="roman">${en}</small></div>`:'<div class="speakerTitle"></div>';
 return `<section class="message ${voice?'':'narration'} ${expanded?'unfold':''}">
 <div class="glass"></div>${decor}${speaker}<div class="copy" role="status"></div>
 <button class="more" data-do="next" aria-label="继续阅读">${[quill,icon('down'),icon('spark'),quill,icon('right')][t]}</button>
 <div class="rail">${action}</div>${[0,2,3].includes(t)?ib('expand',expanded?'close':'menu','阅读工具','expander'):''}
 </section>${auto?'<div class="autoFlag">AUTO</div>':''}`
}
function options(t){
 const buttons=choices.slice(0,count).map((x,i)=>bt('select:'+i,`<i>${[quill,two(i+1),crest,soar,two(i+1)][t]}</i><b>${x}</b>${icon(chosen===i?'check':t===2?'spark':'right')}`,i===chosen?'sel':''));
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
  const lastPause=letters.slice(Math.max(offset,a-5),a).findLastIndex(ch=>/[，。？！、]/.test(ch));
  if(letters.length-a>6&&a-offset>14&&lastPause>=0)a-=4-lastPause;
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
 overlay==='flow'?`<div class="route">${bt('location:0',img(bg('F'))+'<span>01　橱窗里的雪</span>')}<svg viewBox="0 0 150 270" fill="none" stroke="currentColor" stroke-width="2"><path d="M0 135H75V10H150M75 135V260H150"/><circle cx="75" cy="135" r="7" fill="white"/></svg><div>${[3,4].map(i=>bt('location:'+i,img(bg(scenes[i][0]))+'<span>'+two(i-1)+'　'+scenes[i][2]+'</span>')).join('')}</div></div>`:
 overlay==='lightbox'?bt('gallery',img(bg(scenes[navIndex][0])),'zoomPic'):'<div class="quickGrid">'+controls.map(([a,title])=>bt(a,icon(a)+title)).join('')+'</div>';
 return `<div class="dim" data-close><section class="panel"><header>${emblem[t]}<h2>${head[0]}</h2><em>${head[1]}</em>${ib('close','close','返回')}</header>${page}</section></div>`
}
function configPanel(){
 const row=(txt,id,min,max,val)=>`<label><span>${txt}</span><input type="range" data-range="${id}" aria-label="${txt}" min="${min}" max="${max}" value="${val}"><output>${id==='size'?val+' px':val+'%'}</output></label>`;
 return `<div class="prefs"><div class="fontList"><span>阅读字体</span>${fonts.map((f,i)=>bt('font:'+i,f,font===i?'sel':'')).join('')}</div>${row('文字大小','size',28,40,size)}${row('对白框透明度','density',40,82,density)}
 <div class="example" style="background-image:url('${bg(scenes[scene][0])}')"><div>${lines()[0]}</div></div><footer>${bt('default','恢复默认')}${bt('close','完成','solid')}</footer></div>`
}
const screens=[['title','标题'],['story','正文'],['choice','选项'],['config','设置'],['art','原画']];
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
  stage.replaceChildren();matrix.innerHTML=`<div class="gridTitle"><div>${bird}<h1>同一片天空</h1><i>Under the innocent sky</i></div><small>点击放大　／　R 正文　／　P 收起立绘　／　空格 隐藏界面</small>${bt('refs','设计参照 · 20','refLink')}</div><div class="gridBody">${design.map(([key,title,en,txt],i)=>`<article tabindex="0" role="button" class="boardCard t${i}" data-open="${i}" aria-label="放大${title}"><div class="mini"><div inert>${world(i)}</div></div><div class="gridCaption"><b>${key}</b><strong>${title}</strong><p>${txt}</p>${icon('right')}</div></article>`).join('')}</div>`;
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
 <label>对白框透明度<input type="range" min="40" max="82" data-range="density" value="${density}"><output>${density}%</output></label>
 <div class="samples">${bt('bare',bare?'恢复人物':'收起立绘',bare?'sel':'')}${bt('hide','切换界面')}</div><h3>选项数量</h3><div class="samples">${repeat(7,j=>bt('count:'+(j+1),j+1,count===j+1?'sel':''))}</div>`)+`<footer><small>1 – 5 切换方案　·　G 对照　·　H 隐藏工具栏</small>${bt('dismiss','完成')}</footer>`;
 const target=$('[data-do="'+popup+'"]',desk).getBoundingClientRect();
 pop.style.right=Math.max(10,Math.min(innerWidth-pop.offsetWidth-10,innerWidth-target.right))+'px';pop.style.bottom=(desk.offsetHeight+9)+'px'
}
function setView(v){view=v;overlay='';auto=false;hidden=false;chosen=-1;expanded=false;offset=0}
function advance(){
 if(titleView())return;
 if(hidden){hidden=false;return}
 if(view==='choice'){if(chosen>=0){setView('story');line=1}return;}
 const end=+$('.copy',stage)?.dataset.end;
 if(end&&end<Array.from(lines()[line]).length){offset=end;return}
 offset=0;
 if(line===3){line=0;setView('choice')}else line++
}
function doIt(cmd){
 const [k,v]=cmd.split(':'),n=+v;
 if(!['scenes','tweak'].includes(k)){popup='';openPop()}
 switch(k){
 case 'refs':$('#sources').showModal();return;
 case 'doneRefs':$('#sources').close();return;
 case 'theme':hidden=false;if(style!==n)expanded=false;style=n;compare=false;break;
 case 'bare':bare=!bare;hidden=false;if(titleView())setView('story');break;
 case 'compare':expanded=false;compare=!compare;hidden=false;auto=false;break;
 case 'art':setView('art');break;
 case 'title':case 'home':setView('title');line=0;break;
 case 'story':case 'resume':setView('story');line=0;break;
 case 'choice':setView('choice');line=0;break;
 case 'line':case 'test':setView('story');line=n;break;
 case 'count':setView('choice');line=0;count=n;break;
 case 'scenes':case 'tweak':popup=popup===k?'':k;openPop();return;
 case 'dismiss':return;
 case 'bg':hidden=false;scene=n;offset=0;if(titleView())setView('story');break;
 case 'who':hidden=false;bare=false;who=n;offset=0;if(titleView())setView('story');break;
 case 'auto':expanded=false;view='story';overlay='';auto=!auto;break;
 case 'skip':line=0;setView('choice');break;
 case 'prev':if(view==='story'){if(offset){const target=offset;offset=0;const copy=$('.copy',stage);if(copy)while(offset<target){paginate(copy);const end=+copy.dataset.end;if(end>=target||end<=offset)break;offset=end}}else line=(line+3)%4}break;
 case 'next':advance();break;
 case 'select':expanded=false;if(chosen===n){setView('story');line=1}else chosen=n;break;
 case 'expand':expanded=!expanded;break;
 case 'hide':expanded=false;if(titleView()){setView('art');break}hidden=!hidden;auto=false;overlay='';break;
 case 'clean':document.body.classList.toggle('pure');fit();return;
 case 'full':if(document.fullscreenElement)document.exitFullscreen();else document.documentElement.requestFullscreen().catch(()=>{});return;
 case 'close':overlay=overlay==='lightbox'?'gallery':'';break;
 case 'default':font=0;density=60;size=32;offset=0;break;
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
 if(!overlay&&stage.contains(e.target)&&view==='art'){doIt('title');return}
 if(!overlay&&stage.contains(e.target)&&!titleView()){if(hidden)doIt('hide');else if(expanded)doIt('expand');else if(view==='story'||chosen>=0)doIt('next')}
});
document.addEventListener('input',e=>{
 const x=e.target;if(!x.dataset.range)return;
 const v=+x.value,isSize=x.dataset.range==='size';if(isSize)size=v;else density=v;
 x.nextElementSibling.textContent=isSize?v+' px':v+'%';
 all('.world').forEach(el=>el.setAttribute('style',linkStyle()));offset=0;measure()
});
function escapePreview(){
 if(popup)doIt('dismiss');else if(overlay)doIt('close');else if(hidden)doIt('hide');else if(view==='art')doIt('title');else if(compare)doIt('compare');else if(expanded)doIt('expand');else if(view==='choice')doIt('story');else if(document.body.classList.contains('pure'))doIt('clean');else doIt('quick')
}
document.addEventListener('keydown',e=>{
 if($('#sources').open)return;
 const k=e.key.toLowerCase();if(k==='escape'){escapePreview();return}
 if(e.target.matches('input')&&['arrowleft','arrowright','arrowdown','arrowup'].includes(k))return;
 if(e.altKey||e.metaKey||e.ctrlKey)return;
 if(/^[1-5]$/.test(k))return doIt('theme:'+(+k-1));
 if(k==='enter'&&e.target.matches('[data-open]'))return doIt('theme:'+e.target.dataset.open);
 if((k==='enter'||k===' ')&&e.target.closest('button'))return;
 const act=({a:view==='art'?'title':'art',g:'compare',h:'clean',f:'full',b:'scenes',t:'title',c:'choice',r:'story',l:'test:2',p:'bare',' ':'hide',enter:'next',arrowdown:'next',arrowup:'prev',arrowleft:'theme:'+((style+4)%5),arrowright:'theme:'+((style+1)%5)})[k];
 if(!overlay&&!compare&&view==='title'&&['enter','arrowup','arrowdown'].includes(k)){
  const buttons=all('.menu button',stage),curr=buttons.indexOf(document.activeElement);
  e.preventDefault();if(k==='enter'){buttons[0].click();return}
  buttons[((curr<0?0:curr)+(k==='arrowdown'?1:-1)+6)%6].focus();return
 }
 if(titleView()&&act==='hide'){e.preventDefault();doIt(view==='art'?'title':'art');return}
 if((titleView()||compare)&&['next','prev'].includes(act))return;
 if(!act||overlay&&['next','prev','hide'].includes(act))return;
 e.preventDefault();doIt(act)
});
stage.addEventListener('contextmenu',e=>{e.preventDefault();if(view==='art'){doIt('title');return}if(overlay||hidden)escapePreview();else doIt('quick')});
function markMenu(menu,button){
 if(!menu)return;
 const target=button||menu.querySelector('.featured');
 all('button',menu).forEach(n=>n.classList.toggle('lit',n===target))
}
for(const e of ['pointerover','focusin'])stage.addEventListener(e,event=>{
 const selected=event.target.closest('.menu button');
 if(selected)markMenu(selected.closest('.menu'),selected)
});
for(const e of ['pointerout','focusout'])stage.addEventListener(e,event=>{
 const nav=event.target.closest('.menu');
 if(nav&&!nav.contains(event.relatedTarget))markMenu(nav)
});
new ResizeObserver(fit).observe($('#screen'));
paint();document.fonts.ready.then(measure);
