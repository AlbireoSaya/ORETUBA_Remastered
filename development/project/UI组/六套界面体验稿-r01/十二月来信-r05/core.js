'use strict';
const $=(s,e=document)=>e.querySelector(s), $$=(s,e=document)=>[...e.querySelectorAll(s)], screenEl=$('#display'), stage=$('#stage'), home=$('#base'), layer=$('#layer');
const base='../../资源组/美术统一_交付/',bg=n=>base+'CG背景/'+n+'.jpg',face=n=>base+'立绘/'+n+'.png';
const wings='../Godot界面开发实例/标题界面试玩/assets/logo.png';
const photos=[
 ['渡来明日香','明日香','Asuka','asuka',3],
 ['凤鸣','鸣','Naru','naru',25],
 ['明日香与鸣','合照','Asuka & Naru','friends',30]
];
const titles=[['开始游戏','New Game'],['继续游戏','Continue'],['读取存档','Load'],['流程图','Flowchart'],['鉴赏模式','Gallery'],['系统设置','Config']];
const answers=['推开那扇亮着灯的木门','跟着人群慢慢走去车站','在橱窗前再站一会儿','去天桥上看一看夜景','买两杯热可可暖暖手','绕路走过那条商店街','问问明日香想去哪儿'];
const svg=(s,k='')=>'<svg aria-hidden="true" class="'+k+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linejoin="round" stroke-linecap="round"><path d="'+s+'"/></svg>';
const envelope=svg('M2 5h20v14H2z M2 6l10 7L22 6','env');
const right=svg('M8.5 4.5 16 12l-7.5 7.5'),left=svg('M15.5 4.5 8 12l7.5 7.5');
const quill='<svg viewBox="0 0 100 100" aria-hidden="true"><path d="M93 6C63 8 49 11 34 25L23 47l3-14C15 43 16 58 16 68c20-25 48-43 64-52C48 39 19 66 3 94l5-2 12-19c10-5 23-4 37-15L42 60l21-8 12-17-16 3 20-9z" fill="currentColor"/></svg>';
const rose='<svg class="seal" aria-hidden="true" viewBox="0 0 100 100" fill="none" stroke="currentColor"><circle cx="50" cy="50" r="39"/><circle cx="50" cy="50" r="42" stroke-dasharray="1 4"/><path d="M50 0 57 43 100 50 57 57 50 100 43 57 0 50 43 43Z M18 18 50 39 82 18 61 50 82 82 50 61 18 82 39 50Z"/><circle cx="50" cy="50" r="4" fill="currentColor"/></svg>';
const cancel='<svg class="cancel" viewBox="0 0 130 46" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="1.8">'+[6,15,24,33].map(y=>'<path d="M0 '+y+' q15 -6 30 0t30 0 30 0 30 0"/>').join('')+'</g></svg>';
const num=n=>String(n).padStart(2,'0');
const imageURL=i=>'十二月来信-r04/'+photos[i][3]+'.png';
function photo(i,ani=false){return '<img class="'+(ani?'show':'')+'" draggable="false" src="'+imageURL(i)+'" alt="'+photos[i][0]+'" style="object-position:50% '+photos[i][4]+'%">'}
const stampArt=(()=>{
 const flake=(x,y,s)=>'<g fill="none" stroke="currentColor" stroke-width=".9" transform="translate('+x+' '+y+') scale('+s+')">'+Array.from({length:6},(_,i)=>'<path transform="rotate('+i*60+')" d="M0 0V-22m-6 5l6 5 6-5m-10-3 4 4 4-4M-5-3 0-6 5-3"/>').join('')+'</g>';
 const city='<path fill="currentColor" opacity=".25" d="M0 224V169h5v-13h6v13h7v17h2v-4h4v-21h7v-4h3l1-10 1 10h3v5h3v26h8v-15h6v-4h4v6h3v18h2v-9h5v-8h7v8h4v9h7v3h8v5h6v-10h4v9h4v12h9v12Z"/><g stroke="white" stroke-width="2" stroke-dasharray="1 3" opacity=".77"><path d="M27 166v33m5-33v25m5-25v30M4 172v36m4-36v36m4-36v36m41-30v31m5-31v35m16-34v24"/></g>';
 const dots=Array.from({length:123},(_,i)=>'<circle fill="white" opacity="'+(.26+(i%6)/10)+'" cx="'+(i*i*73+789*i+311)%496+'" cy="'+(i*47+13)%224+'" r="'+[.65,1,1.3,1.8][i%4]+'"/>').join('');
 return '<div class="print-detail"><svg aria-hidden="true" viewBox="0 0 496 224" preserveAspectRatio="none">'+city+'<g transform="translate(496 0) scale(-1 1)">'+city+'</g>'+dots+'<g opacity=".53">'+flake(22,61,.78)+flake(375,19,.7)+flake(403,37,.32)+flake(459,148,1)+flake(83,162,.54)+'</g><path fill="none" stroke="currentColor" opacity=".55" d="M240 19h118M246 17h83M260 21h59"/></svg></div>'
})();
function stamp(){
 return '<div class="wingpost"><div class="perforation"><div class="perf"></div></div><div class="postface">'+stampArt+'<div class="air">'+quill+'<span>PAR AVION</span><small>航空便</small></div><div class="value"><sup>✧</sup>80</div><img class="wings" alt="俺たちに翼はない Remastered" src="'+wings+'"><div class="post-edition"><b>柳木原</b>YANAGIHARA</div></div>'+cancel+'</div>'
}
function cover(i,type){
return '<section class="cover h'+type+'"><button class="print" data-a="photo" title="下一张照片（→）" aria-label="'+photos[i][0]+'，点击换照片"><div class="photo">'+photo(i)+'</div><em>十二月，寄自柳木原。</em><div class="tape"></div><div class="tape second"></div></button>'+
'<div class="postmark"><span>YANAGIHARA</span><b>12 · 24</b><span>POST OFFICE</span></div>'+stamp()+
'<nav class="menulist">'+titles.map(([t,e],k)=>'<button class="'+(k===selected?'chosen':'')+'" data-a="item:'+k+'">'+envelope+'<b>'+t+'</b><i>'+e+'</i></button>').join('')+'</nav><div class="menu-rule"></div>'+
'<div class="greeting">To you, under the same sky.</div></section>'
}
function choiceList(n){
const options=answers.slice(0,n).map((text,k)=>'<button class="letter'+(k===marked?' marked':'')+'" data-a="mark:'+k+'"><span class="num">'+num(k+1)+'</span><span class="words">'+text+'</span><span class="hint">'+right+envelope+'</span></button>');
const cut=Math.ceil(n/2);
const groups=n<=3?options.map(option=>[option]):[options.slice(0,cut),options.slice(cut)];
return '<div class="options '+(n<=3?'line':'sides')+(n===3?' three':'')+'" aria-label="'+n+'个选项">'+groups.map(r=>'<div class="row">'+r.join('')+'</div>').join('')+'</div>'
}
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

Object.assign(icons,{
 lock:'M6 10h12v10H6zM8 10V7a4 4 0 0 1 8 0v3M12 14v2',heart:'M12 21S2 15 2 8a5 5 0 0 1 10-1A5 5 0 0 1 22 8c0 7-10 13-10 13Z', mail:'M2 5h20v14H2zM2 6l10 7L22 6',star:'M12 2l3.1 6.5 7.1 1-5.1 5 .9 7-6-3.2-6 3.2.9-7-5.1-5 7.1-1Z',
 camera:'M2 7h5l2-3h6l2 3h5v13H2zM16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0', info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v6M12 7h.01',locate:'M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0 M12 1v5m0 12v5M1 12h5m12 0h5 M14 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
 pen:'M4 15L17 2l5 5L9 20l-7 2zM14 5l5 5M4 15l5 5',grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z', film:'M3 5h13v14H3zM16 10l6-3v10l-6-3', next:'M5 5l10 7-10 7zM19 5v14',prev:'M19 5L9 12l10 7zM5 5v14', plus:'M4 12h16M12 4v16',minus:'M4 12h16',clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M12 6v6l4 3',find:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6',
 feather:'M2 22l13-13M7 17V9l7-7h8v8l-7 7H7M13 11h7', compass:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M16.5 7.5l-3 6-6 3 3-6Z',pin:'M4 4h16L17 8v4l3 4H4l3-4V8ZM12 16v6', note:'M4 3h16v12l-6 6H4zM14 21v-6h6M8 7h8m-8 4h6',bin:'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',swap:'M3 8h18l-5-5M21 16H3l5 5',keyboard:'M2 5h20v14H2zM5 9h.1m3.4 0h.1m3.4 0h.1m3.4 0h.1m3.4 0h.1M5 12h.1m3.4 0h.1m3.4 0h.1m3.4 0h.1m3.4 0h.1M8 15h8'
});
const cast=[
 ['共通','Common','','bg13a','common'],['渡来明日香','Asuka','asu01','asu06','asuka'],['山科京','Miyako','miy01','miy06','kyo'],['玉泉日和子','Hiyoko','hiy03','hiy10','hiyoko'],['凤鸣','Naru','nar01','nar10a','naru'],['香田亚衣','Ai','ai_03','ai_33','ai'],['羽田小鸠','Kobato','kob08','kob61','kobato'],['林田美咲','Misaki','mis03','mis51','misaki'],['额外剧情','Extras','','bg63','prelude']
];
const people=[1,2,7,3,4,5,6],shortName=['共通','明日香','京','日和子','鸣','亚衣','小鸠','美咲','额外剧情'];
const avatar=i=>i>0&&i<8?`<span class="avatar"><img src="../Godot界面开发实例/标题界面试玩/flowchart/art/routes/${cast[i][4]}.png" alt=""></span>`:`<span class="avatar other">${i===8?rose:quill}</span>`;
const artURL=k=>k.startsWith('cin')?base+'CG背景/'+k+'.png':bg(k);
const esc=t=>String(t??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const B=(a,label,cls='',title='',extra='')=>`<button class="${cls}" data-a="${a}" ${title?'title="'+esc(title)+'" aria-label="'+esc(title)+'"':''} ${extra}>${label}</button>`;
const I=(a,i,title,cls='',extra='')=>B(a,icon(i),'icon '+cls,title,extra);
const action=(a,i,t,cls='',extra='')=>B(a,(i?icon(i):'')+t,'btn '+cls,'',extra);
const tabs=(cmd,names,sel,cls='')=>`<nav class="tabs ${cls}">${names.map((name,i)=>B(cmd+':'+i,name,sel===i?'on':'','','aria-pressed="'+(sel===i)+'"')).join('')}</nav>`;
const pager=(cmd,index,max)=>`<div class="pager">${I(cmd+':'+(index-1),'left','上一页','',index?'':'disabled')}<strong>${num(index+1)}</strong><span>/　${num(max)}</span>${I(cmd+':'+(index+1),'right','下一页','',index+1<max?'':'disabled')}</div>`;
const pad=i=>String(i).padStart(3,'0'),clamp=(n,l,h)=>Math.min(h,Math.max(l,n));
const pmark=(a='12 · 24',b='YANAGIHARA',c='POST OFFICE')=>`<div class="sealmark"><span>${b}</span><b>${a}</b><span>${c}</span></div>`;
const section=(cn,en,inside,foot='',extra='',cls='')=>`<section class="leaf ${cls}"><div class="skyline"></div><header><div class="leafTitle">${quill}<h1>${cn}</h1><em>${en}</em></div>${extra}<div class="topRight">${I('help','help','本页帮助')}${B('back',icon('back')+'返回','return')}</div></header><div class="content">${inside}</div><footer>${foot}</footer></section>`;
const note=(txt,ic='info')=>`<span class="hintText">${icon(ic)}${txt}</span>`;
const capLine=(s)=>`<div class="ruler"><span>${s}</span></div>`;
let page='flow',historyPages=[],person=0,head=1,selected=0,marked=-1,count=3,zoom=1,filter=0,cleared=false,modal='',undoModal=null,confirmAction=null,toastTimer;
const currentMode=()=>cleared?'全通关进度':'我的进度';
function toast(text){const n=$('#notice');n.innerHTML=quill+text;n.classList.add('visible');clearTimeout(toastTimer);toastTimer=setTimeout(()=>n.classList.remove('visible'),2050)}
function openModal(kind,html,cls=''){modal=kind;layer.innerHTML=`<div class="veil ${cls}" data-mask>${html}</div>`;dismissTip();layer.querySelector('button:not([disabled])')?.focus({preventScroll:true})}
function closeModal(){modal='';layer.innerHTML='';confirmAction=null;const f=undoModal;undoModal=null;if(f)f()}
function paper(title,en,body,footer='',cls=''){return `<div class="paper ${cls}"><div class="phead">${quill}<b>${title}</b><em>${en}</em>${I('close','close','关闭')}</div>${body}${footer?'<div class="pfoot">'+footer+'</div>':''}</div>`}
function ask(title,body,yes,cb,cancel=null){confirmAction=cb;undoModal=cancel;openModal('ask',paper(title,'Confirmation',`<div class="question">${body}</div>`,action('close','','取消')+action('yes','check',yes,'red'),'questionBox'))}
function fit(){zoom=Math.min(screenEl.clientWidth/1280,screenEl.clientHeight/960);stage.style.setProperty('--scale',zoom)}
new ResizeObserver(fit).observe(screenEl);
const qs=new URLSearchParams(location.hash.slice(1));
function isStory(){return page==='story'||page==='choice'||page==='replay'}

