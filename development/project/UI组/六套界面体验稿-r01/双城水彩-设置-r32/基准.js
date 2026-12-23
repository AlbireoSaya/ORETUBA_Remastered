'use strict';
// 沿用 H 版 r12 的图标、角色与九类偏好定义。仅在当前窗口内试调。
const base='../../资源组/美术统一_交付/',bg=n=>base+'CG背景/'+n+'.jpg',face=n=>base+'立绘/'+n+'.png';
const num=n=>String(n).padStart(2,'0');
const icon=k=>'<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="'+icons[k]+'"/></svg>';

const esc=t=>String(t??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const B=(a,label,cls='',title='',extra='')=>`<button class="${cls}" data-a="${a}" ${title?'title="'+esc(title)+'" aria-label="'+esc(title)+'"':''} ${extra}>${label}</button>`;
const I=(a,i,title,cls='',extra='')=>B(a,icon(i),'icon '+cls,title,extra);
const cast=[
 ['共通','Common','','bg13a','common'],['渡来明日香','Asuka','asu01','asu06','asuka'],['山科京','Miyako','miy01','miy06','kyo'],['玉泉日和子','Hiyoko','hiy03','hiy10','hiyoko'],['凤鸣','Naru','nar01','nar10a','naru'],['香田亚衣','Ai','ai_03','ai_33','ai'],['羽田小鸠','Kobato','kob08','kob61','kobato'],['林田美咲','Misaki','mis03','mis51','misaki'],['额外剧情','Extras','','bg63','prelude']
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

const people=[1,2,7,3,4,5,6],shortName=['共通','明日香','京','日和子','鸣','亚衣','小鸠','美咲','额外剧情'];
const tones={hover:'指针掠过',ok:'确认选择',back:'返回',choice:'剧情选择',page:'翻页',paper:'展开页面',close:'关闭页面',stamp:'确认解锁',guide:'攻略轮盘',save:'存档完成',gain:'内容解锁',issue:'操作提醒',finish:'个人通关',all:'全通纪念'};
const winglet='<svg viewBox="0 0 89 67" class="winglet" aria-hidden="true"><path d="M88 19 76 15C71 -2 51 2 45 17 41 24 32 31 25 38L1 55 17 52 4 60 29 51C36 54 39 56 45 57L42 65 35 67 50 67 46 65 51 57 56 56 58 65 52 67 69 67 61 64 60 55C70 51 76 41 75 29L76 21Z" fill="currentColor"/><path fill="#fff" d="M30 45Q44 29 58 28 51 26 45 29 36 33 30 45ZM48 44Q58 32 68 33 61 30 55 34Z"/><circle fill="white" cx="66.5" cy="13.6" r="2"/></svg>';
let config=0,settings={},trialText=false,shortcutPage=0,binding=0,device=0,fromTitle=false,slotIndex=0,bank=0;
const opt=(name,items=['关闭','开启'],v=1)=>({name,items,v}),range=(name,v=80,lo=0,hi=100,unit='%',step=1)=>({name,v,lo,hi,unit,step}),switches=(...keys)=>keys.map(k=>opt(k));
const pref=[
 ['画面','Display','full',[opt('显示模式',['窗口','全屏','无边框'],0),opt('窗口尺寸',['800 × 600','960 × 720','1024 × 768','1280 × 960','1440 × 1080','1600 × 1200','自定义'],3),range('画面亮度',100,70,120),opt('画面比例',['保持原比例','适应屏幕'],0),opt('垂直同步'),opt('帧率上限',['30','60','120','不限']),opt('影片播放',['原始比例','铺满屏幕'],0),opt('影片字幕')]],
 ['文本','Typography','book',[opt('阅读字体',['汇文正楷','宋体','黑体'],0),range('对话字号',32,24,40,' px'),range('行间距',15,4,22,' px'),range('文字速度',65),range('对话框不透明度',96,25,100),opt('对话框颜色',['信纸','月白','夜蓝'],0),opt('文字描边',['无','细','粗'],0),opt('已读文字变色'),opt('姓名显示')]],
 ['阅读','Playback','auto',[range('自动阅读间隔',3.5,.8,8,' 秒',.1),opt('根据字数调节停顿'),opt('等语音播完再推进'),opt('快进范围',['仅已读','全部文本'],0),range('快进速度',80),opt('选择后继续自动'),opt('选择后继续快进',['关闭','开启'],0),opt('跳过转场演出'),opt('跳过已看影片'),opt('章节标题时长',['不显示','短','标准','长'],2)]],
 ['声音','Sound','music',[...['主音量','背景音乐','语音音量','音效音量','界面音量','影片音量','系统语音'].map((k,i)=>range(k,[80,55,90,70,45,70,75][i])),opt('语音不中断'),opt('对话时降低音乐'),opt('窗口失焦时静音')]],
 ['角色语音','Voices','sound',[]],
 ['鼠标','Mouse','locate',[opt('右键操作',['隐藏对话框','快捷菜单','打开设置']),opt('中键操作',['隐藏对话框','快进','自动'],0),...switches('滚轮上翻打开日志','滚轮下翻推进台词','右侧边缘唤出菜单','指针自动隐藏','选项自动聚焦'),range('滚轮灵敏度',60),opt('光标样式',['系统','羽毛'],0)]],
 ['快捷键','Controls','keyboard',[]],
 ['存档与进度','Progress','save',[opt('自动存档',['关闭','每章','选择前','章节和选择前'],3),opt('快速档数量',['1','3','6','12'],2),...switches('保存画面缩略图','记住上次页码','覆盖前确认','读取前确认','回标题前确认','退出前确认')]],
 ['辅助功能','Accessibility','help',[...switches('对话注释','显示操作提示','当前语音高亮','记住窗口位置'),opt('减少动态效果',['关闭','开启'],0),opt('降低闪光',['关闭','开启'],0),opt('画面震动'),opt('显示已读标记'),opt('高对比度',['关闭','开启'],0),opt('界面音声',['默认','关闭',...shortName.slice(1,8)],0)]]
];
const binds=['推进对话','隐藏对话框','自动阅读','按住快进','开关快进','重听语音','台词日志','截图','存档','读档','快速存档','快速读档','打开流程图','设置','前一选项','后一选项','收藏台词','全屏'];
const bindingDefaults=[['Enter','Space','A','Ctrl','S','V','L','P','F5','F6','F7','F8','M','C','PageUp','PageDown','B','F11'],['A','Y','X','RT','LT','RB','上','视图','左','右','L3','R3','下','菜单','LB','RB + Y','X + A','未设置']];
let keybinds=bindingDefaults.map(x=>x.slice());
const defaults={};pref.forEach((p,i)=>p[3].forEach(it=>defaults[it.name]=it.v));
for(let i=1;i<=9;i++)defaults['角色'+i]=90;
settings={...defaults};let muted={};
const val=k=>settings[k],optKey=(a,i)=>pref[a][3][i];

const menuGlyph=`<svg viewBox="0 0 40 34" aria-hidden="true"><path d="M3 6H37 M3 17H37 M3 28H37" fill="none" stroke="#091a34" stroke-opacity=".57" stroke-width="4.55" stroke-linecap="round"/><path d="M3 6H37 M3 17H37 M3 28H37" fill="none" stroke="currentColor" stroke-width="2.9" stroke-linecap="round"/></svg>`;
function seekButton(dir){
 const prev=dir<0,title=prev?'上一选项':'下一选项',desc=prev?'回到上一个已达选项':'快进到下一个已达选项';
 const symbol=`<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M5 4.5v15M18.5 4.5L9.5 12l9 7.5" transform="${prev?'translate(0)':'translate(24 0) scale(-1 1)'}" stroke="currentColor" stroke-width="1.85" stroke-linejoin="round" stroke-linecap="round"/></svg>`;
 return B('reached:'+dir,symbol+'<span>'+title+'</span>','seek28',desc)
}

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

function bubble31(lines,count){
 const dx=Math.max(0,val('注释字号')-23)*16,w=394+dx,h=Math.ceil(val('注释字号')*1.5)*lines+37,alpha=val('气泡不透明度')/100;
 // 尖端距右边 44px。用一条连续曲线画出外轮廓，半透明区域不会在交界处重叠。
 const d=`M24 1 H${w-24} Q${w-1} 1 ${w-1} 24 V${h-24} Q${w-1} ${h-1} ${w-24} ${h-1}
  H353 C347 ${h-1} ${345+dx} ${h+3} ${350+dx} ${h+19} Q350 ${h+21} ${348+dx} ${h+20}
  C333 ${h+15} ${327+dx} ${h-1} ${315+dx} ${h-1}
  H24 Q1 ${h-1} 1 ${h-24} V24 Q1 1 24 1Z`.replace(/\s+/g,' ');
 return `<button type="button" class="bubble31" data-a="annotate" style="height:${h}px;--contour:path('${d}')">
  <span class="glass31" aria-hidden="true"></span>
  <svg class="shape31" width="${w}" height="${h+22}" viewBox="0 0 ${w} ${h+22}" aria-hidden="true">
    <defs><linearGradient id="mist31" x1="0" x2=".45" y1="0" y2="1">
      <stop stop-color="#fcfeff" stop-opacity="${Math.min(1,alpha+.08)}"/><stop offset="1" stop-color="#d1edff" stop-opacity="${alpha-.08}"/>
    </linearGradient><linearGradient id="rim31" x1="0" y1="0" x2=".25" y2="1">
      <stop stop-color="#ffffff" stop-opacity=".98"/><stop offset="1" stop-color="#ecfaff" stop-opacity=".8"/>
    </linearGradient></defs>
    <path d="${d}" fill="url(#mist31)" stroke="url(#rim31)" stroke-width="1.6" stroke-linejoin="round"/>
  </svg>
  <span class="words31"></span>${count>1?'<span aria-hidden="true" class="folio31"></span>':''}
 </button>`
}

function chapterLabel(replay,r){
 const n=chapterNo+1,ordinal=replay?'场景回想':('第'+(Array.from('〇一二三四五六七八九十')[n]||n)+'章');
 const title=replay?albumCaption(r):chapterNames[chapterNo]||chapterNames[1];
 return `<header class="episode28" aria-label="${ordinal}　${esc(title)}"><svg class="plume28" viewBox="0 0 60 87" fill="currentColor" aria-hidden="true">
 <path d="M5 82Q12 60 22 46Q31 32 43 20Q22 39 13 57C13 48 15 40 19 34L19 43Q24 28 32 22L31 27Q37 17 55 7C54 18 53 24 49 30L40 34L48 33Q42 42 34 47L28 48L34 49Q25 55 16 58Q11 68 7 82Z"/>
 <path d="M13 66Q27 59 32 55Q26 63 13 66M9 55Q5 48 10 39Q12 49 9 55" opacity=".76"/></svg>
 <div><span>${ordinal}</span><strong>${esc(title)}</strong></div></header>`
}

const clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v));const $=(s,e=document)=>e.querySelector(s),$$=(s,e=document)=>[...e.querySelectorAll(s)];
