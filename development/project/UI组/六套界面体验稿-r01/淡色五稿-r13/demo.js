'use strict';
const $=(q,inEl=document)=>inEl.querySelector(q), all=(q,inEl=document)=>Array.from(inEl.querySelectorAll(q));
const stage=$('#stage'),desk=$('#desk'),matrix=$('#matrix'),pop=$('#pop');
const data='../../资源组/美术统一_交付/',bg=id=>data+'CG背景/'+id+'.jpg',person=id=>data+'立绘/'+id+'.png';
const logo='../Godot界面开发实例/标题界面试玩/assets/logo.png';
const design=[
 ['I','晴空航迹','CLEAR AIR','蓝白的弧线向屏幕两端延伸，对话框上缘融进景色。'],
 ['J','花与初雪','FIRST BLOOM','花枝托起居中的姓名牌，用细金线收住暖白的透明边缘。'],
 ['K','薄荷汽水','MINT SODA','头像与圆角气泡分开排，强调说话人的表情。'],
 ['L','月白星图','MOONLIT','把姓名留在左侧月相里，为对白腾出独立的阅读区。'],
 ['M','风过映厅','WIND ON FILM','让字幕浮在最薄的一层光里，将控制键收进画面侧边。']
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
let style=clamp(opt.get('style'),0,4),scene=clamp(opt.get('scene'),0,5),who=clamp(opt.get('who'),0,6),line=clamp(opt.get('line'),0,3),offset=0,view=['title','choice','story'].includes(opt.get('view'))?opt.get('view'):'story',count=clamp(opt.get('count')||3,1,7);
let compare=!location.hash||opt.has('compare'),overlay=opt.get('panel')||'',popup='',hidden=false,chosen=-1,auto=false,expanded=false,navIndex=0,autoTimer;
let size=32,font=0,density=0,scale=1,saved=-1;
const fonts=['方案默认','宋体','雅黑','汇文正楷'],types=['','SimSun,serif','"Microsoft YaHei",sans-serif','Hui,KaiTi,serif'];
if(opt.has('pure'))document.body.classList.add('pure');
const linkStyle=()=>`--delta:${density/100};--text-size:${size}px;${font?'--font:'+types[font]+';':''}`;
function world(t){
 const isTitle=view==='title',char=cast[who],picture=person(char[2]);
 return `<div class="world t${t} ${isTitle?'front':'reading'}" style="${linkStyle()}">${isTitle?titleScene(t):`<div class="scene">${img(bg(scenes[scene][0]),'scenery')+img(picture,'actor actor'+who)}</div>${hidden?'':reader(t)}${!hidden&&view==='choice'?options(t):''}`}${overlay?panel(t):''}</div>`
}
function titleScene(t){
 const env=['bg36','bg75','bg42','bg72','bg14a'][t],heads=['asu01e','miy01','nar01a','asu01','mis03'];
 const background=img(bg(env),'scenery');
 const triptych=()=>'<div class="panes">'+[1,0,3].map((i,j)=>`<div style="--pane:${j}"><div>${img(bg(['bg41','bg13','bg36'][j]),'capBg')+img(person(['miy01a','asu01e','nar01a'][j]),'capFace')}</div></div>`).join('')+'</div>';
 const designs=[`${img(person(heads[0]),'mainActor')}${flight}${plane}${bird}`,`<div class="oval">${img(bg('bg36a'),'capBg')+img(person(heads[1]),'mainActor')}</div>${bloom}<div class="reverse">${bloom}</div>${blossom}`,t===2?triptych()+soda:'',cosmos+stars+moon+bird,`${img(person(heads[4]),'mainActor')}<div class="strip"></div>${bird}`];
 const menu=mainMenu.map(([cmd,cn,en],i)=>bt(cmd,`<i>${two(i+1)}</i><span>${cn}</span><em>${en}</em>${icon('right')}`,i===0?'featured':'')).join('');
 return `<div class="titleArt">${background}<div class="veil"></div>${designs[t]}</div>${img(logo,'logo')}<nav class="menu">${menu}</nav><small class="titleNote">UNDER THE INNOCENT SKY</small>`
}
function reader(t){
 const [name,en,portrait]=cast[who],voice=line!==3;
 const nametag=voice?`<strong class="speaker">${name}</strong><small class="roman">${en}</small>`:'';
 const nameplates=[
  `${plane}<div>${nametag}</div>`,
  `${blossom}${nametag}${blossom}`,
  `<div class="roundFace">${img(person(portrait),'portrait p'+who)}</div>${nametag}`,
  `${moon}${nametag}`,
  `${nametag}`
 ];
 const action=controls.map(([a,label])=>bt(a,icon(a)+'<span>'+label+'</span>',(auto&&a==='auto')?'engaged':'',label)).join('');
 const deco=[flight,`${bloom}<span class="reverse">${bloom}</span>`,soda,stars,bird];
 return `<div class="topline"><div class="chapter">${emblem[t]}<i>${two(scene<3?1:scene-1)}</i><span>${scenes[scene][2]}</span></div>
 <div class="upper">${ib('prev','left','上一句')+ib('next','right','下一句')+ib('quick','menu','快捷菜单')}</div></div>
 <section class="message ${voice?'':'narration'} ${expanded?'unfold':''}">
 <div class="glass"></div>${deco[t]}<div class="speakerTitle">${voice?nameplates[t]:t===3?moon:''}</div>
 <div class="copy" role="status"></div>
 <button class="more" data-do="next" aria-label="继续阅读"><i></i>${t===1?blossom:t===3?icon('spark'):icon('down')}</button>
 <div class="rail">${action}</div>${t===4?ib('expand',expanded?'close':'menu','阅读工具','expander'):''}
 </section>${auto?'<div class="autoFlag">AUTO</div>':''}`
}
function options(t){
 const buttons=choices.slice(0,count).map((x,i)=>bt('select:'+i,`<i>${two(i+1)}</i><b>${x}</b>${t===1?blossom:icon(i===chosen?'check':t===3?'spark':'right')}`,i===chosen?'sel':''));
 const split=Math.ceil(count/2);
 return `<section class="picks ${count<=3?'centered':'sides'}"><div>${buttons.slice(0,count<=3?count:split).join('')}</div>${count>3?'<div>'+buttons.slice(split).join('')+'</div>':''}</section>`
}
// 测量实际字体与行距。只在完整字符边界断页，结尾标点随前字移动。
function paginate(box){
 const str=lines()[line],letters=Array.from(str),h=box.clientHeight;
 let a=offset,b=letters.length;
 const fits=n=>{box.textContent=letters.slice(offset,n).join('');return box.scrollHeight<=h+1};
 while(a<b){const m=Math.ceil((a+b)/2);if(fits(m))a=m;else b=m-1}
 if(a<letters.length){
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
const screens=[['story','正文'],['choice','选项'],['title','标题'],['config','设置']];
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
  stage.replaceChildren();matrix.innerHTML=`<div class="gridTitle"><div>${bird}<h1>五案对照</h1><i>Under the innocent sky</i></div><small>下方切换画面　／　点击任一方案放大</small></div><div class="gridBody">${design.map(([key,title,en,txt],i)=>`<article tabindex="0" role="button" class="boardCard t${i}" data-open="${i}" aria-label="放大${title}"><div class="mini"><div inert>${world(i)}</div></div><div class="gridCaption"><b>${key}</b><strong>${title}</strong><p>${txt}</p>${icon('right')}</div></article>`).join('')}</div>`;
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
 pop.style.right=Math.max(10,innerWidth-target.right)+'px';pop.style.bottom=(desk.offsetHeight+9)+'px'
}
function setView(v){view=v;overlay='';auto=false;hidden=false;chosen=-1;expanded=false;offset=0}
function advance(){
 if(view==='title')return;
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
 case 'theme':style=n;compare=false;break;
 case 'compare':compare=!compare;hidden=false;auto=false;break;
 case 'title':case 'home':setView('title');line=0;break;
 case 'story':case 'resume':setView('story');line=0;break;
 case 'choice':setView('choice');line=0;break;
 case 'line':case 'test':setView('story');line=n;break;
 case 'count':setView('choice');line=0;count=n;break;
 case 'scenes':case 'tweak':popup=popup===k?'':k;openPop();return;
 case 'dismiss':return;
 case 'bg':scene=n;offset=0;if(view==='title')setView('story');break;
 case 'who':who=n;if(view==='title')setView('story');break;
 case 'auto':view='story';overlay='';auto=!auto;break;
 case 'skip':line=0;setView('choice');break;
 case 'prev':if(view==='story'){if(offset)offset=0;else line=(line+3)%4}break;
 case 'next':advance();break;
 case 'select':if(chosen===n){setView('story');line=1}else chosen=n;break;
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
 if(!overlay&&stage.contains(e.target)&&view!=='title'){if(hidden)doIt('hide');else if(view==='story'||chosen>=0)doIt('next')}
});
document.addEventListener('input',e=>{
 const x=e.target;if(!x.dataset.range)return;
 const v=+x.value,isSize=x.dataset.range==='size';if(isSize)size=v;else density=v;
 x.nextElementSibling.textContent=isSize?v+' px':(v>0?'+':'')+v+'%';
 all('.world').forEach(el=>el.setAttribute('style',linkStyle()));offset=0;measure()
});
function escapePreview(){
 if(popup)doIt('dismiss');else if(overlay)doIt('close');else if(hidden)doIt('hide');else if(compare)doIt('compare');else if(view==='choice')doIt('story');else if(document.body.classList.contains('pure'))doIt('clean');else doIt('quick')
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
