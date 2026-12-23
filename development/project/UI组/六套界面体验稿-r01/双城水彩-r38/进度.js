'use strict';
const examples38=[
 ['橱窗里的雪',1,'bg13a','asu01','「等到零点的钟声一响，我们就去初诣。\n　今年，我想许个跟去年不一样的愿望。」','去神社之前'],
 ['藏在书页里的话',3,'hiy10','','「下次见面的时候，再把这本书还给我吧。」','日和子的约定'],
 ['黄昏的商店街',4,'nar10a','','「喂，你看，这孩子是不是很可爱？」',''],
 null,
 ['留到明天的礼物',2,'miy06','','「猜猜看，盒子里装的是什么？」','选项前'],
 ['格雷塔迦露德',0,'bg63','','越过那座桥，就能看见城堡了。',''],
 ['晴空之下',1,'asu21b','','「鹰志君，你也抬头看看呀。」',''],
 ['站前的晚风',0,'bg14b','','夜风吹散了街边的喧闹。',''],
 ['午休时分',5,'ai_33','','「要不要也尝尝这个？」',''],
 ['小小画家',6,'kob61','','「哥哥，还没有画完呢。」',''],
 ['午后的教室',7,'mis51','','她靠在窗边，安静地闭上了眼睛。',''],
 ['街角的咖啡店',0,'bg47b','','咖啡的香气从门缝里飘了出来。','']
];
const bankNames=['手动','快速','自动'], layouts38=['大图','网格','时间'],capacity38=()=>[120,[1,3,6,12][val('快速档数量')],6], stamp38=x=>[x.getFullYear(),num(x.getMonth()+1),num(x.getDate())].join('.')+'　'+num(x.getHours())+':'+num(x.getMinutes());
function startSet38(alt){
 const db=[Array(120).fill(null),Array(12).fill(null),Array(6).fill(null)];
 for(let b=0;b<3;b++)for(let j=0;j<[12,5,4][b];j++){
  const k=(j+(alt?6:0)+b*2)%12,d=examples38[k];if(!d)continue;
  const [title,role,image,actor,text,memo]=d;
  const t=Date.UTC(2026,11,17,13,48)-(alt?4:0)*86400000-[0,21000000,42200000][b]-[0,271,1550,1600,2740,2950,3200,4600,4700,5000,5400,6000][j]*60000;
  db[b][j]={title,role,image,actor,text,memo:alt?'':memo,t,stamp:stamp38(new Date(t)),elapsed:num(12-Math.floor(j*.84))+':'+num((94-j*7)%60)+':'+num((75-j*3)%60),fav:!alt&&(j===0||j===4),lock:!b&&j===1,thumb:true}
 }
 return {db,b:0,indices:[0,0,0],mark:0,record:null,logs:[],likes:new Set(alt?[]:[0,2]),pics:new Set(alt?[]:[0,4]),songs:new Set(alt?[]:[0,2,4]),read:new Set([0,1]),goal:alt?3:1,decisions:{},stage:[0,0,4],latest:[0,0,7],r:0,s:0,at:4,zoom:1};
}
const sets38=[startSet38(false),startSet38(true)],user38=()=>sets38[+(choice!=='我的进度')];
let look38=clamp(+(params.get('layout')||2)-1,0,2)||0,writing38=false,titleOnly=false,blocked38=false,byTime38=true;
let seq38=Date.UTC(2026,11,18,13,47);
const id38=(b,n)=>['','Q','A'][b]+(b?num(n+1):pad38(n+1));
const current38=()=>{const u=user38(),b=u.b,i=u.indices[b];return {u,b,i,d:u.db[b][i],id:id38(b,i)}};
function sorted38(b){
 const db=user38().db[b],ids=Array.from({length:capacity38()[b]},(_,i)=>i);
 if(look38===2&&byTime38)ids.sort((x,y)=>(db[y]?.t||0)-(db[x]?.t||0));
 return ids
}
function newest38(b){
 const arr=user38().db[b].slice(0,capacity38()[b]);return arr.reduce((z,x,i)=>x&&!x.bad&&x.t>(arr[z]?.t||0)?i:z,-1)
}
function flags38(d,fresh){
 return (fresh?'<b class="fresh">最新</b>':'')+(d?.fav?'<i class="faved">'+icon('heart')+'</i>':'')+(d?.lock?icon('lock'):'')
}
const when38=d=>d.stamp.slice(5),personName=d=>cast[d.role]?.[0]||'共通';
function reason38(d,b){
 if(!writing38)return !d?'空档位，暂无进度可读取':d.bad?'该档位已损坏，请选择其他进度':'';
 return titleOnly?'从标题画面进入时只能读档':blocked38?'当前场景无法存档':b===2?'自动档由系统管理，仅供读取':d?.lock?'已保护，解除保护后才能覆盖':''
}
function drawStore38(){
 const u=user38(),b=u.b;
 u.indices[b]=clamp(u.indices[b],0,capacity38()[b]-1);
 const {i,d,id}=current38(),ids=sorted38(b),pg=Math.floor(ids.indexOf(i)/6),count=Math.ceil(ids.length/6),newest=newest38(b),why=reason38(d,b);
 const headline=head38(writing38?'保存进度':'读取进度',writing38?'Save':'Load',
 group38('存读切换',[btn('mode:1','save','存档',writing38?'chosen':'',titleOnly?'disabled title="从标题进入，仅可读取"':'aria-pressed="'+writing38+'"'),tab38('mode:0','读档',!writing38,'load')],'segments modes'));
 const top=`<div class="sub38">${group38('存档类型',bankNames.map((n,j)=>tab38('bank38:'+j,n,b===j)),'brush38')}
 <div class="subtools">${look38===2?btn('chrono','swap',byTime38?'按时间':'按档号'):''}${btn('recent','clock','最新档','',newest<0?'disabled':'')}${I('open:settings:7','settings','存档与进度设置')}
 ${group38('切换布局',layouts38.map((n,j)=>I('layout:'+j,['list','grid','time'][j],n+'视图　'+(j+1),look38===j?'chosen':'','aria-pressed="'+(j===look38)+'"')),'segments layouts')}</div></div>`;
 const cells=ids.slice(pg*6,pg*6+6).map(j=>{
  const slot=u.db[b][j],a=id38(b,j),active=j===i;
  const title=slot?.bad?'存档损坏':slot?.title||'空档位';
  const info=slot?esc(personName(slot)):'',art=art38(slot),no='<i class="num38">'+a+'</i>',flags='<span class="flags">'+flags38(slot,newest===j)+'</span>';
  const line=`<span class="cardcopy"><b>${esc(title)}</b><small>${slot?(look38===1?info+'　·　':'')+when38(slot):'尚未保存'}</small></span>`;
  const body=look38===0?no+art+line+flags:look38===1?art+no+line+flags:
   `<span class="date38">${slot?'<strong>'+slot.stamp.slice(-5)+'</strong><small>'+slot.stamp.slice(0,10)+'</small>':no}</span>
   <i class="dot38"></i>${art}<span class="cardcopy"><small>${slot?a+'　'+info:''}</small><b>${esc(title)}</b></span>
   <span class="memory38">${slot?'<span>'+esc(slot.memo||'')+'</span><small>'+esc(slot.text.replace(/\s/g,''))+'</small>':''}</span>
   <span class="duration">${slot?icon('clock')+slot.elapsed:''}</span>${flags}`;
  return B('pick:'+j,body,'slot38 '+(active?'chosen ':'')+(!slot?'empty38':''),a+'　'+title+(slot?.lock?'　已保护':'')+(slot?.fav?'　已收藏':''),'aria-pressed="'+active+'"')
 }).join('');
 const pageBtns=`<nav class="numbers38" aria-label="档位翻页">${I('turn:-1','left','上一页','',!pg?'disabled':'')}
 ${B('pages',num(pg+1)+' <small>/　'+num(count)+'</small>'+icon('down'),'page38','页码直达',count===1?'disabled':'')}${I('turn:1','right','下一页','',pg+1===count?'disabled':'')}</nav>`;
 const brief=d?`<div class="lead38"><h2>${esc(d.title)}</h2><span>${personName(d)}</span><small>${icon('clock')}${d.elapsed}</small></div>
 <p class="quote38">${esc(d.text)}</p>`:`<div class="lead38"><h2>空档位</h2></div><p class="quote38">${writing38?'在这里保存当前阅读位置。':titleOnly?'从标题进入时只能读取已有存档。':b===2?'下一次自动保存时会使用空档位。':'切换到存档，即可在这里记录阅读进度。'}</p>`;
 const tip=b===2?'自动档只读':!d?'空档位，保存后可编辑':d.bad?'损坏的档位无法编辑':'', lock=tip?'disabled title="'+tip+'"':'', tools=`<div class="edits38">
 ${btn('edit38','edit',esc(d?.memo||'添加备注'),'memo38',lock)}
 ${btn('fav38','heart',d?.fav?'已收藏':'收藏',d?.fav?'liked':'',lock)}
 ${btn('protect',d?.lock?'lock':'unlock',d?.lock?'解除保护':'保护','',lock)}
 ${I('remove','trash',d?.lock?'已保护，不能删除':b===2?'自动档只读':!d?'空档位':'删除存档','remove38',!d||b===2||d.lock?'disabled':'')}</div>`;
 const foot=foot38(pageBtns,(why?'<span class="why38">'+esc(why)+'</span>':'')+action38('write',writing38?'save':'load',(writing38?'保存':'读取')+'　'+id,why),look38===0?'':tools);
 const detail=look38===0?`<article class="hero38">${art38(d)}<div class="stamp38">${id}　 ${d?.stamp||''}</div>${brief}${tools}</article>`:
 look38===1?`<div class="digest38"><span>${id}　${d?d.stamp.slice(0,10):''}</span>${d?'<span>'+icon('clock')+d.elapsed+'</span>':''}<p>${esc(d?.text||'此处还没有存档。')}</p>${d?I('detail38','full','展开存档详情'):''}</div>`:'';
 paint38(headline+top+'<div class="stage38"><section class="slots38">'+cells+'</section>'+detail+'</div>'+foot,'vault38 look'+look38)
}
handlers.vault=arg=>{
 if(arg!==undefined){
  writing38=arg===1;titleOnly=arg===2;blocked38=arg===3;
  if(!val('记住上次页码')){user38().indices=[0,0,0];user38().b=0}
 }
 drawStore38()
};
function write38(b,i,keep=true){
 const u=user38(),old=u.db[b][i];if(old?.lock)return false;
 const record=record38(),t=seq38+=60000;
 u.db[b][i]={...record,t,stamp:stamp38(new Date(t)),elapsed:'12:42:08',fav:keep&&old?.fav||false,memo:keep&&old?.memo||'',thumb:!!val('保存画面缩略图')};
 u.indices[b]=i;return true
}
function auto38(kind){
 if(!(val('自动存档')&kind)||blocked38&&view38==='vault')return;
 const u=user38(),i=(newest38(2)+1)%6;write38(2,i,false)
}
function read38(d,id){
 if(!d||d.bad)return;
 const u=user38(),snapshot=structuredClone(d);
 transition38('正在读取　'+id,()=>{u.record=snapshot;if(snapshot.stage)u.stage=[...snapshot.stage];trail=[];goto38('reader',snapshot,'replace')})
}
function storeAction38(){
 const {d,b,i,id}=current38();if(reason38(d,b))return;
 const run=()=>{
  if(!writing38)return read38(d,id);
  if(write38(b,i)){drawStore38();say('已保存到 '+id);fx('save')}
 };
 if(writing38&&d&&val('覆盖前确认'))ask38('覆盖存档 '+id+'？','「'+d.title+'」将被当前阅读位置替换，原有备注和收藏会保留。','覆盖存档',run);
 else if(!writing38&&val('读取前确认'))ask38('读取存档 '+id+'？','从「'+d.title+'」继续。当前尚未保存的进度将丢失。','读取存档',run);
 else run()
}
function quick38(load=false,force=false){
 const u=user38(),n=capacity38()[1],j=newest38(1);
 if(load){
  if(j<0)return problem38('noQuick');
  const use=()=>read38(u.db[1][j],id38(1,j));
  return force||val('读取前确认')?ask38('快速读取 '+id38(1,j)+'？','从「'+u.db[1][j].title+'」继续。当前未保存的进度将丢失。','快速读取',use):use()
 }
 if(view38==='vault'&&(titleOnly||blocked38))return say('当前无法保存');
 const i=Array.from({length:n},(_,k)=>(j+1+k)%n).find(k=>!u.db[1][k]?.lock);
 if(i===undefined)return say('快速档均已保护，请先解除保护');
 const ok=()=>{write38(1,i,false);if(view38==='vault')drawStore38();say('快速存档完成　'+id38(1,i));fx('save')};
 if(u.db[1][i]&&val('覆盖前确认'))ask38('覆盖快速档 '+id38(1,i)+'？','该档位的进度与备注会一起替换。','覆盖',ok);else ok()
}
Object.assign(calls,{
 mode:v=>{if(titleOnly&&+v)return;writing38=!!+v;drawStore38()},
 layout:v=>{look38=+v;drawStore38()},chrono:()=>{byTime38=!byTime38;drawStore38()},
 bank38:b=>{user38().b=+b;drawStore38()},
 pick:i=>{const u=user38();u.indices[u.b]=+i;drawStore38();focus38('pick:'+i)},
 recent:()=>{const b=user38().b,j=newest38(b);if(j>=0)calls.pick(j)},
 turn:n=>{const {b,i}=current38(),ids=sorted38(b);calls.pick(ids[clamp(Math.floor(ids.indexOf(i)/6)+Number(n),0,Math.ceil(ids.length/6)-1)*6])},
 pages:()=>{const {b,i}=current38(),ids=sorted38(b),pg=Math.floor(ids.indexOf(i)/6);
  pop('pages','选择页码','<div class="pageGrid">'+Array.from({length:Math.ceil(ids.length/6)},(_,j)=>tab38('pageGo:'+ids[j*6],num(j+1),pg===j)).join('')+'</div>',btn('close','','取消'));focus38('pageGo:'+ids[pg*6])},
 pageGo:j=>{dismiss();calls.pick(j)},
 protect:()=>{const {b,d}=current38();if(d&&b!==2){d.lock=!d.lock;drawStore38();say(d.lock?'已保护，不能覆盖或删除':'已解除保护')}},
 fav38:()=>{const {b,d}=current38();if(d&&b!==2&&!d.bad){d.fav=!d.fav;drawStore38()}},
 edit38:()=>{const {b,d,id}=current38();if(!d||b===2)return;pop('memo','存档备注　'+id,'<textarea id="memo38" aria-label="存档备注" maxlength="48" placeholder="写下想记住的事…">'+esc(d.memo)+'</textarea><small>最多 48 个字符</small>',btn('close','','取消')+action38('memoOK','check','保存备注'));$('#memo38').select()},
 memoOK:()=>{const d=current38().d;if(!d||panel!=='memo')return;d.memo=$('#memo38').value.trim();dismiss();drawStore38()},
 remove:()=>{const {b,i,id,u,d}=current38();if(d&&!d.lock&&b!==2)ask38('删除存档 '+id+'？','「'+d.title+'」及其备注将一并删除。此操作无法撤销。','删除',()=>{u.db[b][i]=null;drawStore38();say('已删除 '+id)})},
 write:storeAction38
});
routes38.vault='按 1 / 2 / 3 切换大图、网格与时间视图。方向键选档，翻页键切页，点击页码可直达。选择档位后用右下角按钮确认。F7 快存，F8 快读。自动档只读，受保护档位不可覆盖或删除。';
hotkeys.vault=e=>{
 const {i,b}=current38(),ids=sorted38(b),step=look38===1?3:1;
 if('123'.includes(e.key))handle('layout:'+(+e.key-1));
 else if(e.key.startsWith('Arrow'))handle('pick:'+ids[clamp(ids.indexOf(i)+({ArrowLeft:-1,ArrowRight:1,ArrowUp:-step,ArrowDown:step})[e.key],0,ids.length-1)]);
 else if(e.key.startsWith('Page'))handle('turn:'+(e.key==='PageUp'?-1:1));
 else if(e.key==='Enter')handle('write');
 else if(e.key==='F7'||e.key==='F8')quick38(e.key==='F8');
 else return false;return true
};
document.addEventListener('wheel',e=>{if(view38!=='vault'||panel||e.ctrlKey||!e.deltaY)return;e.preventDefault();if(performance.now()-(calls.wheelAt||0)>230){calls.wheelAt=performance.now();handle('turn:'+Math.sign(e.deltaY))}},{passive:false});


calls.detail38=()=>{
 const {d,id}=current38();if(!d)return;
 pop('detail','存档详情　'+id,`<div class="detail38">${art38(d)}<div><h2>${esc(d.title)}</h2><p>${esc(personName(d))}　·　${d.elapsed}</p><small>${d.stamp}</small><p>${esc(d.memo)}</p></div></div><p class="detailWords">${esc(d.text)}</p>`,btn('close','back','返回档位','primary'),'wide38')
};
