'use strict';
// r40 沿用既有系统页和审阅编号，161–164 只对照已选外观在不同场景中的表现。总览的情景演示与普通浏览隔离。
const extended38=[['pref9','注释气泡设置'],['oneNote','单页注释'],['newNote','中途接替'],['sideA','A · 列表与大图'],['sideB','B · 六格画面'],['sideC','C · 时间顺序'],['twelve','快速档第二页'],['locked','保护档位'],['fromTitle','标题进入读档'],['noThumb','不保存缩略图'],['both','攻略与新 CG'],['voiceTry','带原声的历史']];
extended38.forEach(([key,name],j)=>index38.push({key,name,g:14,id:j+141,title:'存读档与注释',en:'New'}));
const extra39=[['exitTitle','标题退出'],['before166','到达之前'],['at166','到达第 166 章'],['pass166','走完第 166 章'],['autoGuide','自动选择'],['resetGuide','重置攻略'],['fold','折叠共通线'],['unfold','展开共通线'],['round3','雪羽 · 三项'],['round7','雪羽 · 七项'],['roundLong','雪羽 · 长句'],['roundDark','雪羽 · 夜景']];
extra39.forEach(([key,name],j)=>index38.push({key,name,g:15,id:j+153,title:'流程、选项与鉴赏',en:'New'}));
index38[31].name='对白';
// 保留其他状态的审阅编号。067 的七人汇总页已撤下。
const retired40=index38.findIndex(x=>x.key==='complete');
if(retired40>=0)index38.splice(retired40,1);
index38.find(x=>x.key==='all').name='七鸟定格';
index38.push({key:'winterCG',name:'冬日街头 · 大图',g:15,id:165,title:'流程、选项与鉴赏',en:'New'});
const renew40=id=>[42,165,11,12,13,101,102,103,104,105,106,128,156,161,162,163,164].includes(id);
const renew39=id=>id>152||[1,2,11,12,13,14,15,16,17,18,19,20,26,35,48,49,68,78,85,101,102,103,104,105,106,118,128,151].includes(id)||id>=131&&id<=140;
const shortList38=index38.filter((a,i)=>index38.findIndex(b=>b.g===a.g)===i);
let search38='',section38=-1,showing38=index38,boardY38=0,sceneCopy38=null,clipKey38='';
const bySample38=k=>index38.find(e=>e.key===k||pad38(e.id)===k);
function samples38(){
 const q=search38.trim().toLowerCase();
 showing38=index38.filter(x=>(section38<0||section38===x.g)&&(!q||[pad38(x.id),x.name,x.title,x.en,x.key,x.key==='save'?'存档':'',x.key==='load'?'读档':''].join(' ').toLowerCase().includes(q)));
 $('#results38').innerHTML=showing38.map(d=>`<article>${B('sample:'+d.key,'<img alt="" loading="lazy" width="320" height="240" src="双城水彩-r'+(renew40(d.id)?40:renew39(d.id)?39:38)+'/缩览/'+pad38(d.id)+'.jpg"><span><i>'+pad38(d.id)+'</i>'+d.name+'</span>','proof38',d.name)}${/^ed\d$|^lastED$/.test(d.key)?B('fixed:'+d.key,'定格','instant38'):''}</article>`).join('')||none38('没有匹配的界面');
 $('#sum38').textContent=showing38.length+' / '+index38.length;
 $$('.indexMenu button').forEach((el,j)=>el.classList.toggle('chosen',section38===j-1));
 $('#results38').scrollTop=0
}
function cycle38(dir){
 const ii=showing38.findIndex(x=>x.key===sample38),ls=showing38.length?showing38:index38;
 const d=ls[(ii<0?0:ii+ls.length+dir)%ls.length];visit38(d.key,true)
}
function exitStudy38(){
 if(!sceneCopy38)return;
 const [a,b,c,opts,layout,sortTime]=sceneCopy38;look38=layout;byTime38=sortTime;sets38[0]=a;sets38[1]=b;choice=c;
 if(opts!=null)settings['快速档数量']=opts;
 sceneCopy38=null
}
function study38(){
 sceneCopy38=[...sets38,choice,null,look38,byTime38];look38=1;byTime38=true;
 const a=startSet38(false),b=startSet38(true);
 for(const u of [a,b])u.logs=spoken38.map(d=>({...d}));
 sets38[0]=a;sets38[1]=b;choice='我的进度'
}
handlers.board=()=>{
 exitStudy38();sample38='';
 paint38(`<div class="book38"><div class="brand">${winglet}<h1>双城水彩</h1><em>Remastered</em></div><label class="search38">${icon('find')}<input type="search" id="indexFind" placeholder="搜索界面或三位编号" aria-label="搜索界面或编号" value="${esc(search38)}"></label>
 ${btn('sample:round3','feather','雪羽圆角')}${btn('run38','start','进入标题')}${action38('startBank','grid','存读档三案')}</div>
 <nav class="indexMenu">${B('group38:-1',icon('grid')+'全部界面')}${shortList38.map(g=>B('group38:'+g.g,'<i>'+num(g.g+1)+'</i>'+g.title)).join('')}</nav>
 <div id="results38"></div>${foot38('<small id="sum38"></small>'+hint38('I 返回总览　　[　] 前后切换　　F 全屏'),btn('mute38',sessionMute?'mute':'sound','声音')+btn('refFull','full','全屏'),'<small>HTML 体验稿　·　演示进度仅在当前页面保留</small>')}`,'board38');
 samples38();$('#results38').scrollTop=boardY38;
 $('#indexFind').oninput=e=>{section38=-1;search38=e.target.value;samples38()};
 
 onLeave=()=>{boardY38=$('#results38').scrollTop}
};
Object.assign(calls,{
 group38:j=>{section38=+j;search38='';$('#indexFind').value='';samples38()},
 sample:k=>visit38(k),fixed:k=>visit38(k,true),run38:()=>goto38('title'),startBank:()=>{look38=1;user38().b=0;goto38('vault',0)}
});
hotkeys.board=e=>{if(e.key==='Escape'){if(search38||section38>=0)calls.group38(-1);else goto38('title');return true}if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='f'){$('#indexFind').focus();return true}};
const issues38={
 broken:['存档损坏','无法核对这个档位的数据。可保留原档，改读最近的自动档。','查看自动档'],
 saveFail:['保存失败','剩余空间不足。原有存档保持不变。','重试保存'],
 loadFail:['读取失败','未能读取所选档位，当前剧情仍在原处。','重新读取'],
 nowhere:['暂时无法存档','正在切换场景，请在下一句对白出现后再试。','返回对白'],
 restoreFail:['无法恢复上次进度','上次的记录已不可用。请从其他档位继续。','选择存档'],
 configFail:['无法保存设置','设置仅在当前页面生效，未写入本机。','返回设置'],
 captureFail:['截图失败','画面尚未准备好。请回到原画面后再试。','重试截图'],
 modeFail:['未能切换进度','当前进度和存档均已保留。','重新选择'],
 galleryFail:['媒体不可用','文件缺失或格式不受支持。可返回列表重新选择。','返回鉴赏'],
 favFail:['未能添加收藏','收藏列表未改变。','返回历史'],
 voiceFail:['语音不可用','没有找到这句台词的音频。','返回历史'],
 noQuick:['快速档为空','当前进度尚未快速保存。可选择其他类型的存档。','选择存档']
};
function problem38(k){
 const [t,d,a]=issues38[k];clipKey38=k;
 pop('problem',t,'<p>'+d+'</p>',btn('close','','取消')+action38('recover','arrow',a));fx('issue')
}
calls.recover=()=>{
 const k=clipKey38;dismiss();
 if(k==='broken'){user38().b=2;writing38=false;drawStore38()}
 if(k==='saveFail'||k==='loadFail')storeAction38();
 if(k==='nowhere')goto38('reader',undefined,'replace');
 if(k==='restoreFail'||k==='noQuick')goto38('vault',k==='restoreFail'?2:0,'replace');
 if(k==='captureFail')calls.shot();
 if(k==='modeFail')calls.profile();
 if(k==='galleryFail'){if(view38==='viewer'||view38==='movie')back38();else goto38('album',0,'replace')}
};
// 编号样例只在生成首屏时使用指定条件。后续点击和正常游玩仍用玩家的设置。
function preset38(key,value,open){
 const original=settings[key];settings[key]=value;
 try{return open()}finally{settings[key]=original}
}
function visit38(k,still=false){
 if(!bySample38(k))return goto38('board',null,'clear');
 if(view38!=='board'){purge38();view38=''}
 exitStudy38();study38();gift38='';sample38=k;trail=[];const u=user38();
 const show=(v,a)=>goto38(v,a,'replace'),reader=d=>show('reader',d||dialog38()),pref38=j=>show('settings',j),vault=(save=0)=>preset38('记住上次页码',1,()=>show('vault',save));
 const askExit=quit=>{reader();preset38(quit?'退出前确认':'回标题前确认',1,()=>home38(quit))};
 const ch=(r,s,i=0)=>{Object.assign(u,{r,s,at:i});show('map')};
 const result=(j,gift='')=>{ending38=j;gift38=gift;watch38='story';show('result')};
 if(k==='winterCG'){show('album',0);calls.viewArt(0);return}
 if(k==='roundDark')return reader(question38(3,{image:'bg13b'}));
 if(restore39(k,u,show,reader))return;
 if(k==='opening'){show('title');return pop('opening','开始之前','<p>建议佩戴耳机。显示自动存档标记时，请勿退出游戏。</p>',action38('close','start','进入标题'))}
 if(k==='title')return show('title');
 if(k==='story')return reader({...dialog38(),notes:[]});if(k==='note')return reader();
 if(k==='chapter'||k==='passage'||k==='loading')return transition38(k==='chapter'?'第一章　橱窗里的雪':k==='passage'?'第二章　黄昏的商店街':'正在载入',()=>reader(),2100);
 if(k==='sidebar'||k==='auto'||k==='skip'||k==='clean'){reader();return handle(({sidebar:'quickMenu',auto:'tool:1',skip:'tool:2',clean:'tool:7'})[k])}
 const counts={round3:3,round7:7,roundLong:7,one:1,two:2,three:3,four:4,five:5,six:6,seven:7,suggest:3,wordy:7};
 if(counts[k]){
  const d=question38(counts[k]);if(k==='wordy'||k==='roundLong')d.options=['就在这里等她回来，然后再一起去车站','沿着商店街慢慢走，一直走到那家书店','留在橱窗前，再等一会儿','去天桥的另一头看看雪景','折回刚才路过的咖啡店，买两杯热可可','站在屋檐下，等这场突如其来的雪停下来','问问她，今天还想不想一起去看电影'];return reader(d)
 }
 if(k==='flow'||k==='flowHelp'||k==='wheel'||k==='branch'||k==='gold'||k==='both'||k==='fast'||k==='catalog'){
  if(k==='catalog')choice='全通关进度';show('map');
  if(k==='flowHelp')calls.reference();if(k==='wheel')guide38();if(['branch','gold','both'].includes(k))branch38(4,k!=='branch');if(k==='fast')calls.fast38();if(k==='catalog')catalog38(true);return
 }
 if(k==='extra')return ch(8,0);
 if(k==='ota'){(u.unlocked??=new Set()).add('8/9');ch(8,9,1);return branch38(1)}
 if(k.startsWith('skPath')){
  const n=+k.slice(6);if(n<=7){u.gate39=2;return ch(n,0,entry38(n))}
  const [r,s]=[[1,1],[8,0],[1,4]][n-8];return ch(r,s)
 }
 if(['load','save','empty','overwrite','memo','autoBank','quickBank','erase','fromTitle','twelve','locked','noThumb','sideA','sideB','sideC'].includes(k)){
  if(k.startsWith('side'))look38='ABC'.indexOf(k.at(-1));
  if(k==='empty')u.indices[0]=3;if(k==='locked')u.indices[0]=1;
  if(k==='noThumb')u.db[0][0].thumb=false;
  if(k==='autoBank')u.b=2;if(k==='quickBank'||k==='twelve')u.b=1;
  if(k==='twelve'){look38=1;sceneCopy38[3]=val('快速档数量');settings['快速档数量']=3;u.indices[1]=11;u.db[1][11]={...u.db[0][0]}}
  vault(k==='fromTitle'?2:+['save','overwrite','empty','locked'].includes(k));
  if(k==='overwrite')preset38('覆盖前确认',1,storeAction38);if(k==='memo')calls.edit38();if(k==='erase')calls.remove();return
 }
 if(k==='quick'||k==='quicksaved'||k==='quickread'||k==='quickAsk'||k==='autosaved'){
  reader();if(k==='autosaved'){preset38('自动存档',1,()=>auto38(1));say('自动存档完成　'+id38(2,newest38(2)));return}
  if(k==='quickAsk')return quick38(true,true);
  if(k==='quickread')return preset38('读取前确认',0,()=>quick38(true));
  return preset38('覆盖前确认',0,()=>quick38())
 }
 if(k==='resume'){show('title');return preset38('读取前确认',1,continue38)}
 if(['log','favorite','emptyFav','voiceTry'].includes(k)){
  if(k==='emptyFav')u.likes.clear();show('logs',+(k==='favorite'||k==='emptyFav'));if(k==='voiceTry')speak38(u.logs[0]);return
 }
 if(['capture','postcard','snapped'].includes(k)){shotHTML38='';shot38=dialog38();plainShot=k==='postcard';show('shot');if(k==='snapped')calls.snap38();return}
 if(/^pref\d$/.test(k))return pref38(+k.at(-1));
 if(k==='progress'){pref38(7);return switchProgress(1)}
 if(k==='reset'){pref38(0);return reset(false)}
 if(k==='motion'){pref38(8);return showMotion()}
 if(k==='foley'){pref38(3);return showTones()}
 if(k==='conflict'||k==='binding'){pref38(6);device=0;bind(0);if(k==='conflict')assignKey(keybinds[0][1]);return}
 if(['album','recall','music','movies','voices','albumFew','albumAll','viewer','emptySongs','shelfHelp','replay'].includes(k)){
  if(k==='albumAll')choice='全通关进度';
  show('album',({recall:1,replay:1,music:2,emptySongs:2,movies:3,voices:4,albumFew:5,albumAll:5,shelfHelp:5})[k]||0);
  if(k==='viewer'||k==='replay')calls.viewArt(1);if(k==='emptySongs'){u.songs.clear();calls.only38()}if(k==='shelfHelp')calls.reference();return
 }
 if(k==='help'){reader();return calls.reference()}
 if(k==='return'||k==='quit')return askExit(k==='quit');
 if(/^ed[1-7]$/.test(k)||k==='lastED')return runED38(k==='lastED'?7:+k.at(-1),'story',still,k==='lastED');
 if(others38[k])return runED38(k,'story',true);
 if(k.endsWith('Nav'))return result(k.slice(0,-3));
 if(k==='benefit'||k==='aiReward'||k==='end')return result(({benefit:1,aiReward:5,end:7})[k]);
 if(k==='all'){u.clears=new Set(people);return show('all')}
 if(rewards38[k])return result(1,k);
 if(issues38[k]){
  if(['broken','loadFail','saveFail','nowhere'].includes(k)){if(k==='broken')u.db[0][0].bad=true;vault(k==='saveFail'?1:k==='nowhere'?3:0)}
  else if(k==='restoreFail')show('title');
  else if(k==='configFail'||k==='modeFail')pref38(7);
  else if(k==='galleryFail')show('album',0);
  else if(k==='voiceFail'||k==='favFail')show('logs',0);
  else{if(k==='noQuick')u.db[1].fill(null);reader()}
  return problem38(k)
 }
 if(k==='newcg'){reader();return say('新 CG 已收录到鉴赏模式')}
 if(k==='epilogue')return reader({...dialog38(2),title:'条件后记',role:0,actor:'',image:'bg14b'});
 if(['dialog','largeText','pgSky','pgEnd','pgChoice'].includes(k)){
  const d=dialog38(2);if(k==='largeText')d.style={'对话字号':40,'行间距':22};if(k==='pgEnd')d.leaf=100;if(k==='pgChoice')d.options=opts38;return reader(d)
 }
 if(k==='longTitle'||k==='latinTitle')return reader({...dialog38(1),title:k==='longTitle'?'序章～那一年冬天，我们在柳木原的商店街等到了第一场雪～':'Ｕｎｄｅｒ　ｔｈｅ　Ｉｎｎｏｃｅｎｔ　Ｓｋｙ'});
 if(k==='oneNote'||k==='newNote'){reader(dialog38(k==='oneNote'?1:0));if(k==='newNote'){const t=setTimeout(()=>drawRead38(dialog38(1)),2300);onLeave=()=>clearTimeout(t)}return}
 const scenes={daySky:['bg02','asu01'],nightSky:['bg13b','asu01'],loneSky:['bg13',''],lightSky:['asu21b',''],darkSky:['miy14',''],contrastSky:['bg14b','asu01',{'高对比度':1}],milkSky:['bg13a','asu01',{'对话框颜色':1}]};
 if(scenes[k]){const [image,actor,style]=scenes[k];return reader({...dialog38(2),role:k==='loneSky'?0:1,image,actor,style})}
 throw new Error('未登记的界面 '+k)
}
routes38.reader='点击画面或按 Enter 推进。右键或 Esc 打开快捷菜单，Space 隐藏，L 看历史，P 截图。F5 / F6 存读档，F7 / F8 快存快读。选项出现时自动和快进停止。';
const start38=params.get('sample')||params.get('view')||document.body.dataset.start;
if(start38==='board')goto38('board');else if(document.body.dataset.start==='load'&&!params.has('sample')&&!params.has('view'))goto38('vault',0);else visit38(bySample38(start38)?.key||'title',params.get('still')==='1');
