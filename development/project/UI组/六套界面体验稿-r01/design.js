'use strict';
const Q=s=>document.querySelector(s), game=Q('#game'),scene=Q('#scene'),sheet=Q('#sheet'),ask=Q('#alert');
const R='../../资源组/',art=R+'美术统一_交付/',trial='../Godot界面开发实例/标题界面试玩/';
const bg=s=>art+'CG背景/'+s+'.jpg', chr=s=>art+'立绘/'+s+'.png',logo=trial+'assets/logo.png';
const themes=['无垢之空','冬日柳木原','格雷塔迦露德','交错的世界','七色群像','静谧之翼'];
const covers=['ef10','bg14b','bg63','bg13b','bg72','hiy10'];
const cast=[
 ['渡来明日香','Asuka','asu01','asu02','#ef7893'],
 ['玉泉日和子','Hiyoko','hiy03','hiy02a','#ecab56'],
 ['凤鸣','Naru','nar01','nar01b','#65cadf'],
 ['羽田小鸠','Kobato','kob08','kob01a','#8399dd'],
 ['山科京','Miyako','miy01','miy01a','#a989ce'],
 ['香田亚衣','Ai','ai_03','ai_01','#72cca6'],
 ['林田美咲','Misaki','mis03','mis02','#e8876f']
];
const icons={
 left:'M15 5l-7 7 7 7',right:'M9 5l7 7-7 7',up:'M5 15l7-7 7 7',down:'M5 9l7 7 7-7',
 full:'M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5',close:'M5 5l14 14M19 5L5 19',
 music:'M9 17V6l11-3v12M9 10l11-3M9 17a3.5 2.6 -20 1 1-7 1 3.5 2.6 -20 1 1 7-1M20 15a3.5 2.6 -20 1 1-7 1 3.5 2.6 -20 1 1 7-1',
 sound:'M3 9h4l5-5v16l-5-5H3zM16 8q4 4 0 8M19 5q7 7 0 14',mute:'M3 9h4l5-5v16l-5-5H3zM16 9l6 6m0-6-6 6',
 help:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M9 9a3 3 0 1 1 5 2.3L12 13v1M12 17h.01',
 home:'M2 11l10-8 10 8M5 9v11h5v-6h4v6h5V9',
 book:'M12 6C8 4 4 4 2 5v14q5-2 10 0 5-2 10 0V5q-5-1-10 1v13',
 start:'M6 3l14 9-14 9Z',auto:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M10 8.5l5 3.5-5 3.5z',
 skip:'M3 5l9 7-9 7zM12 5l9 7-9 7z',log:'M3 4v5h5M3 9a9 9 0 1 1 .6 8M12 7v6l3.5 2',
 save:'M4 15v5h16v-5M12 3v12m-5-5 5 5 5-5',load:'M4 15v5h16v-5M12 15V3M7 8l5-5 5 5',
 settings:'M3 6h6m4 0h8M3 12h12m4 0h2M3 18h2m4 0h12M13 6a2 2 0 1 0-4 0 2 2 0 1 0 4 0M19 12a2 2 0 1 0-4 0 2 2 0 1 0 4 0M9 18a2 2 0 1 0-4 0 2 2 0 1 0 4 0',
 hide:'M2 12q10-15 20 0-10 15-20 0ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0M3 21L21 3',
 map:'M5 3h5v5H5zM2 16h6v5H2zM16 16h6v5h-6zM7.5 8v4H5v4m2.5-4H19v4',
 gallery:'M3 4h18v16H3zM3 17l5-5 4 4 4-5 5 5M10 8a1 1 0 1 1-2 0 1 1 0 1 1 2 0',
 back:'M9 5l-7 7 7 7M3 12h18',menu:'M3 6h18M3 12h18M3 18h18',pause:'M8 4v16M16 4v16',
 check:'M3 12l6 6L21 5',loop:'M4 12a8 8 0 1 0 8-8H5M9 1L5 4l4 4',exit:'M11 3H4v18h7M9 12h13m-6-6 6 6-6 6'
};
const icon=k=>'<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="'+icons[k]+'"/></svg>';
function btn(action,html,label='',cls='',a=''){
 return '<button data-do="'+action+'" class="'+cls+'" '+(label?'title="'+label+'" aria-label="'+label+'" ':'')+a+'>'+html+'</button>'
}
const pic=(src,cls='fill',attr='')=>'<img draggable="false" class="'+cls+'" src="'+src+'" alt="" '+attr+'>';
const svg=(box,body,cls='')=>'<svg aria-hidden="true" class="'+cls+'" viewBox="0 0 '+box+'" fill="none" xmlns="http://www.w3.org/2000/svg">'+body+'</svg>';
const quill=svg('100 100','<path d="M93 6C63 8 49 11 34 25L23 47l3-14C15 43 16 58 16 68c20-25 48-43 64-52C48 39 19 66 3 94l5-2 12-19c10-5 23-4 37-15L42 60l21-8 12-17-16 3 20-9z" fill="currentColor"/>','quill');
const glint=svg('24 24','<path fill="currentColor" d="M12 0Q13 11 24 12 13 13 12 24 11 13 0 12 11 11 12 0Z"/>','glint');
const flour=svg('370 44','<g stroke="currentColor"><path d="M0 22h145c28 0 25-13 12-10s-2 22 15 12l13-13 13 13c17 10 28-9 15-12s-16 10 12 10h145M78 26h65M227 26h65M166 19l19 16 19-16M185 1l-5 21 5 6 5-6Z"/><path d="m10 22 5-3 5 3-5 3zm340 0 5-3 5 3-5 3z" fill="currentColor"/></g>','flour');
const mark=svg('100 100','<g stroke="currentColor"><circle cx="50" cy="50" r="39"/><circle cx="50" cy="50" r="42" stroke-dasharray=".8 4.7"/><path d="M50 0 57 43 100 50 57 57 50 100 43 57 0 50 43 43Z M18 18 50 39 82 18 61 50 82 82 50 61 18 82 39 50Z"/><circle cx="50" cy="50" r="4" fill="currentColor"/></g>','mark');
function particles(type='snow',n=42){
 let seed=608,rand=()=> (seed=seed*16807%2147483647)/2147483647;
 return '<div class="flakes '+type+'">'+Array.from({length:n},(_,i)=>{
 const size=type==='stars'?6+rand()*18:2+rand()**3*7,d=type==='stars'?3+rand()*8:7+rand()*16;
 return '<i style="left:'+rand()*100+'%;top:'+(type==='stars'?rand()*96:0)+'%;width:'+size+'px;height:'+size+'px;--alpha:'+(rand()*.65+.25)+';--drift:'+(rand()*380-210)+'px;animation-duration:'+d+'s;animation-delay:-'+(d*rand())+'s">'+(type==='stars'?glint:'')+'</i>'}).join('')+'</div>'
}
const entries=[['start','开始游戏','New Game'],['continue','继续游戏','Continue'],['load','读取存档','Load'],['map','流程图','Flowchart'],['gallery','鉴赏模式','Gallery'],['settings','系统设置','Config']];
function mainMenu(){
 return '<nav class="title-nav" aria-label="标题菜单">'+entries.map(([id,name,en],i)=>{
 let no=theme===2?['I','II','III','IV','V','VI'][i]:('0'+(i+1));
 return btn(id,'<span class="serial">'+no+'</span><span class="label">'+name+'</span><span class="en">'+en+'</span><span class="selectmark">'+(theme===0?quill:glint)+'</span>',name,'item '+(i===0?'hero':''),'style="--delay:'+(i*.05)+'s"')}).join('')+'</nav>'
}
function artTitle(){return '<div class="identity">'+pic(logo,'brand')+'</div>'}
const birds=svg('500 240','<g fill="currentColor"><path id="bird" d="M0 9Q22-1 36 16 56-5 81 3 60 3 39 21L31 20Q23 8 0 9Z"/><use href="#bird" transform="translate(104,65) scale(.63) rotate(-13)"/><use href="#bird" transform="translate(20,102) scale(.35) rotate(10)"/><use href="#bird" transform="translate(180,11) scale(.45) rotate(20)"/><use href="#bird" transform="translate(231,50) scale(.25)"/></g>','birds');
const inkTitle='<span class="zh-title">我们没有翅膀</span>';
const nextChar=()=>'<div class="showcase">'+btn('prevCast',icon('left'),'上一位')+'<div><em>'+cast[hero][1]+'</em><span>'+cast[hero][0]+'</span></div>'+btn('nextCast',icon('right'),'下一位')+'</div>';
function sky(){
 return pic(bg('ef10'),'fill sky')+'<div class="skylight"></div>'+birds+'<div class="sky-hero">'+pic(chr(cast[hero][2]),'person')+'</div><div class="wind"></div>'+particles('stars',23)+'<div class="feathers">'+quill.repeat(5)+'</div>'+artTitle()+'<div class="caption-a"><b></b>我们没有翅膀 <i>✦</i> 重制版<b></b></div>'+mainMenu()+nextChar()
}
function night(){
 return pic(bg('bg14b'))+'<div class="film"></div>'+particles('snow',86)+'<div class="nightline"><i></i> YANAGIHARA <span> / </span> DECEMBER<span class="line"></span> 23<span class="blink">:</span>47</div><div class="night-name"><div class="subtitle">UNDER THE INNOCENT SKY.</div>'+inkTitle+'<div class="vertical-en">俺たちに翼はない　 ／　 REMASTERED</div></div>'+mainMenu()+'<div class="nightfoot"><i class="eq">'+('<u></u>'.repeat(7))+'</i><b>WINTER NIGHTS</b><span></span>柳木原　·　冬</div>'
}
const corner=svg('142 142','<g stroke="currentColor"><path d="M0 130V0H130L91 5H39L5 39V91Z M7 34V7H34L16 16Z M13 100V55Q12 38 34 30L43 21Q69-2 84 17C92 33 52 40 50 19Q51 14 69 14H105 M100 13H55Q38 12 30 34L21 43Q-2 69 17 84C33 92 40 52 19 50Q14 51 14 69V105 M39 39Q34 68 22 72Q22 50 39 39Q50 22 72 22Q68 34 39 39Z"/><path fill="currentColor" d="M16 16 27 14 14 27ZM25 89l3 9-3 15-3-15zm64-64 9-3 15 3-15 3z"/></g>','corner');
function kingdom(){
 return '<div class="vista">'+pic(bg('bg63'))+'</div><div class="paper"></div><div class="gilt">'+corner.repeat(4)+'</div><div class="crest">'+mark+'</div><div class="book-name"><div>U N D E R　 T H E　 I N N O C E N T　 S K Y</div>'+inkTitle+'<small>格雷塔迦露德与柳木原</small>'+flour+'</div>'+mainMenu()+'<div class="folio"> '+glint+'　 REMASTERED EDITION　 '+glint+'</div>'
}
function crossing(){
 const arc=svg('680 896','<g stroke="currentColor"><path d="M14 894V316Q14 100 340 5Q666 100 666 316V894Z M24 894V320Q24 110 340 15Q656 110 656 320V894M1 874H679 M1 865H679 M1 316H679 M1 327H679" stroke-width="2"/><path d="M18 270C68 69 260 83 340 317C420 83 612 69 662 270 M86 316C86 155 241 155 241 316 M439 316C439 155 594 155 594 316 M340 15V316 M230 316V874 M450 316V874 M18 710H662" stroke-width="4"/><circle cx="340" cy="141" r="81"/><circle cx="340" cy="141" r="72"/><path d="M340 49 356 125 421 141 356 157 340 233 324 157 259 141 324 125Z" fill="currentColor" opacity=".48"/></g>','tracery');
 return pic(bg(inverse?'bg63':'bg13b'),'fill beyond')+'<div class="deep"></div><div class="portal"><div class="through">'+pic(bg(inverse?'bg13b':'bg63'),'fill other')+'<div class="glaze"></div></div>'+arc+'</div>'+particles('stars',40)+'<div class="name-d"><em>Under the innocent sky.</em><strong>我们没有<br><span>翅膀</span></strong>'+quill+'<small>俺たちに翼はない &nbsp; / &nbsp; REMASTERED</small></div>'+mainMenu()+btn('invert',mark+'<span>'+(inverse?'格雷塔迦露德':'柳木原')+'<small>切换表里世界</small></span>'+icon('right'),'切换表里世界','world')
}
function ensemble(){
 return '<div class="rays"></div><div class="strips">'+cast.map(([zh,en,,picID,c],i)=>btn('cast-'+i,'<div class="cut">'+pic(chr(picID),'portrait')+'</div><div class="credit"><b>'+en+'</b><span>'+zh+'</span></div>',zh,'strip '+(i===hero?'chosen':''),'style="--tone:'+c+';--i:'+i+'"')).join('')+'</div><div class="paper-swipe"></div>'+artTitle()+'<div class="number-e">0'+(hero+1)+'<small>／ 07</small></div><div class="banner-e">SEVEN HEROINES　 /　 ONE CITY</div>'+mainMenu()
}
function silent(){
 return pic(bg('hiy10'),'quiet still-cg')+'<div class="white"></div><div class="silent-identity">'+quill+'<div>UNDER THE<br>INNOCENT SKY.</div>'+inkTitle+'<small>重制版</small></div>'+mainMenu()+'<div class="sign-f">冬の記憶<span></span>Yanagihara, December</div>'
}
function titleView(){
 scene.innerHTML='<div class="cover t'+theme+'">'+[sky,night,kingdom,crossing,ensemble,silent][theme]()+'</div>';
 setAmbient(covers[theme]);
}
function setAmbient(key){Q('#ambient').style.backgroundImage='url("'+bg(key)+'")'}
function dock(){
 Q('#dock').innerHTML='<strong>'+quill+'界面试映</strong><div class="modes">'+themes.map((x,i)=>btn('theme-'+i,'<kbd>'+'ABCDEF'[i]+'</kbd><span>'+x+'</span>',x+' · '+(i+1),i===theme?'selected':'','aria-pressed="'+(theme===i)+'"')).join('')+'</div><div class="tools">'+btn('swap',icon(inGame?'home':'book')+'<span>'+(inGame?'标题':'正文')+'</span>',inGame?'返回标题（T）':'直接体验正文（T）')+'<i></i>'+btn('audio',icon(opt.sound?'sound':'mute'),opt.sound?'静音（M）':'开启音乐与音效（M）')+btn('help',icon('help'),'操作说明（?）')+btn('dock',icon('hide'),'隐藏方案栏（H）')+btn('full',icon('full'),'全屏切换（F11 或双击方案栏空白处）')+'</div>'
}
