# -*- coding: utf-8 -*-
"""复算成品中的正文与鉴赏文件归属，合成不含原文、图片及音频的离线统计总览。"""
from pathlib import Path
import csv, hashlib, json, re, sqlite3
from collections import defaultdict, Counter
from functools import lru_cache
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
F=ROOT/'成品/我们没有翅膀 重制版/formal_data'
G=F/'gallery-catalog/index.json'
I=F/'image-library'

def obj(path):
    return json.loads(path.read_bytes())

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def check(ok,why):
    if not ok:
        raise ValueError(why)

def inventory():
    ar=obj(F/'age-rating-r01.json')
    check(ar['gallery_catalog_sha256']==digest(G),'分级规则与画廊版本不符')
    catalog=obj(G)
    protected=set(ar['gallery_entries'])
    rows=[row for row in catalog['pictures'] if row['id'] in protected]
    pictures={row['label'].lower():row for row in rows}
    check(len(protected)==len(rows)==len(pictures) and all(v['kind']=='cg' for v in rows),'鉴赏标签缺失或冲突')
    index=obj(I/'index.json')
    keys=set(ar['gallery_assets'])
    refs=defaultdict(set)
    context=defaultdict(set)
    for scene in index['scenes']:
        doc=I/scene['file']
        check(digest(doc)==scene['sha256'],str(doc))
        for item in obj(doc)['selections']:
            req=item['request']
            key=req['asset_key']
            if key not in keys:
                continue
            parts=(item.get('rendition') or {}).get('parts',[])
            for part in parts:
                refs[key].add(part['sha256'])
                context[part['sha256']].add(req['source']+':'+req['scene'])
    entries={r['sha256']:r for r in index['objects']}
    origin=ROOT/'工具/五源素材索引/asset-index.sqlite3'
    db=sqlite3.connect(origin.as_uri()+'?mode=ro&immutable=1',uri=True)
    resolved={}; requests=defaultdict(list)
    try:
        for key,values in refs.items():
            sha,=values
            if key.startswith('np-'):
                names={r[0].lower() for r in db.execute("SELECT name FROM asset WHERE source='NP' AND asset_key=?",(key,))}
                label,=names
            else:
                label=key.rsplit('/',1)[-1].rsplit(':',1)[-1].lower().removesuffix('.elg').removeprefix('e_')
            check(resolved.setdefault(label,sha)==sha,'同一编号有多份正文图 '+label)
            requests[label].append(key)
    finally:
        db.close()
    check(resolved.keys()==pictures.keys() and len(set(resolved.values()))==len(rows),'有鉴赏图与运行图未唯一配对')
    check(not set(resolved.values()) & {x['image']['sha256'] for x in rows},'两套文件有相同负载，须重新核算')
    recalls={x['source']+':'+x['scene']:x for x in catalog['recalls'] if x['id'] in ar['recall_entries']}
    ota=F/'ota-compiled-r01'
    calls={}
    for row in obj(ota/'manifest.json')['scenes']:
        sid='OTA:'+row['scene']
        if ar['scenes'].get(sid,{}).get('basis')!='original_adult_bonus_group':
            continue
        doc=obj(ota/row['file'])
        for s in doc['steps']:
            if s['kind']=='jump':
                target=s['target']
                calls[sid]=target['source']+':'+target['scene']
            if s['kind']=='dispatch':
                ids={'OTA:'+m for m in re.findall(r'\bsc_\d\d\b',json.dumps(s['args'],ensure_ascii=False))}
                if ids:
                    dest,=ids
                    calls[sid]=dest
    def owner(s):
        visited=set()
        while s in calls:
            check(s not in visited,'循环跳转 '+s)
            visited.add(s); s=calls[s]
        return s if s in recalls else None
    check(len(calls)==12 and len(set(map(owner,calls)))==7,'附加故事入口变化')
    def verify(path,sha):
        check(digest(path)==sha,'图片文件摘要有变 '+str(path))
        return path.stat().st_size
    data=[]; groups=set()
    for label,pic in pictures.items():
        sha=resolved[label]; info=entries[sha]; image=pic['image']
        run=verify(I/info['path'],sha); small=verify(F/image['file'],image['sha256'])
        check(run==info['bytes'],'正文图字节数不符')
        owners={owner(s) for s in pic['visits']}-{None}
        key,=owners
        group=re.fullmatch(r'([A-Z]+_?[0-9]+)([A-Z]{1,2})?',label.upper())
        gid=(group[1],tuple(pic['sources']),tuple(image['size']),tuple(pic['routes'])) if group else pic['id']
        groups.add(gid)
        data.append(dict(id=key,code=label.upper(),group=group[1]+'·'+'+'.join(pic['sources']) if group else pic['id'],width=info['raster_size'][0],height=info['raster_size'][1],run=run,album=small,sha=sha,original=image['sha256'],refs=sorted(requests[label]),visits=pic['visits'],alias=key not in pic['visits']))
    check(len(groups)==len({i['group'] for i in data})==62 and len(recalls)==26 and len(data)==219,'鉴赏口径变更，需复核')
    check({v['id'] for v in data}==set(recalls),'回想映射未闭合')
    return data,recalls,calls

def read_tsv(path):
    with (HERE/path).open('r',encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f,delimiter='\t'))

ROLE_NAMES={'asuka':'渡来明日香','kyo':'山科京','hiyoko':'玉泉日和子','naru':'凤鸣','kobato':'羽田小鸠','other':'其他'}
def tables():
    rows,recs,calls=inventory()
    entries=[]
    for i,(key,rec) in enumerate(recs.items(),1):
        parents=[]
        cur=key
        while cur in calls.values():
            cur,=[x for x,y in calls.items() if y==cur]
            parents.insert(0,cur)
        entries.append(dict(no=i,id=key,role=ROLE_NAMES[rec['routes'][0]],source=rec['source'],parents=parents))
    check(len({r['id'] for r in rows})==26 and len({r['group'] for r in rows})==62,'分组校验失败')
    check(Counter(Counter(r['group'] for r in rows).values())=={1:5,2:3,3:8,4:46},'差分数变化')
    check(sum(r['alias'] for r in rows)==7 and sum(len(r['refs']) for r in rows)==221,'关联数变化')
    check(len({(x['width'],x['height']) for x in rows})==3,'尺寸类型有变')
    check(sum(i['run'] for i in rows)==601096390 and sum(i['album'] for i in rows)==126861288,'字节数变化')
    check(len({(r['id'],r['group']) for r in rows})==62,'分组横跨两项')
    return dict(rows=rows,entries=entries)

TEMPLATE=r'''<!doctype html>
<html lang="zh-Hans"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>我们没有翅膀 重制版 · R-18 场景与画面统计</title>
<style>
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;color:#19383a;background:#f5f6f3;font:15px/1.7 "Microsoft YaHei UI","Noto Sans SC",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1208px;margin:auto;padding:30px 34px 56px}header,section,footer{margin:0 auto 24px}h1,h2,p{margin:0}h1{font-size:clamp(26px,3.1vw,38px);font-weight:650;letter-spacing:.02em;margin:10px 0 8px}h2{font-size:20px;letter-spacing:.02em}p{margin-top:8px}.over{font-size:13px;letter-spacing:.07em;color:#386c6d;display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;border-bottom:1px solid #b0c9c6;padding-bottom:12px}.sub,small{color:#556e70}a{color:#0c6767;text-underline-offset:4px}a:hover{color:#934426}header p{max-width:990px}
#kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:#3b6464;color:#fff;border-radius:14px;overflow:hidden}
.m{background:#123f42;padding:20px 24px}.m span{display:block;color:#cae2db;font-size:13px}.m b{font-size:36px;letter-spacing:-.03em;line-height:1.3}.m i{font-size:14px;font-style:normal;margin-left:8px;color:#ecbd95}
.paper{background:white;border:1px solid #dde5e2;border-radius:14px;padding:21px 24px}
.tools,.bar,.files{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.tools{margin:16px 0}.bar{justify-content:space-between}.files{column-gap:20px;margin-top:12px}
button,input,select{background:white;font:inherit;font-size:14px;border:1px solid #bbcfcc;color:inherit;padding:7px 12px;border-radius:7px}
input{min-width:170px;flex:1}button,select{cursor:pointer}button:hover{background:#e7f4ef}button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #dfab75}.dark{color:white;background:#196861;border-color:#196861}.dark:hover{background:#124f4c}#result{font-size:14px;color:#356260;margin:8px 0 13px;min-height:24px}
.scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px;white-space:nowrap;text-align:right}td,th{padding:10px 10px;border-bottom:1px solid #e5edeb}th{background:#edf4f1;font-weight:500;color:#466460}th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left}tr:hover td{background:#f4f9f7}td:first-child{font-weight:600}.src{font-weight:400;font-size:12px;color:#587773;margin-left:7px}code{font-family:Consolas,monospace;font-size:13px}
.chip{font-weight:500;border:0;padding:3px 8px;background:#e7f4ef;border-radius:5px}.ico{color:#ac582f;font-weight:500}.widthbar{display:inline-block;background:#5f9b95;height:6px;border-radius:4px;vertical-align:middle;margin-right:8px}
.detail td{text-align:left!important;white-space:normal;background:#f5f8f6!important;font-weight:400!important;padding:14px 16px}.detgrp{display:inline-block;margin:6px 12px 0 0;background:#fff;border:1px solid #dbe6e0;padding:5px 10px;border-radius:6px;font-size:13px}.detgrp b{margin-right:8px;color:#16554f}ul{margin:10px 0 0;padding-left:20px}li+li{margin-top:7px}footer{font-size:13px;color:#536f70}summary{cursor:pointer;font-weight:600}#list .detail small{display:block;margin-top:6px}
@media(max-width:790px){main{padding:18px 12px}#kpis{grid-template-columns:repeat(2,1fr)}.m,.paper{padding:14px}.m b{font-size:29px}.m i{display:block;margin:0}.tools{gap:6px}.files{row-gap:8px}.bar{gap:5px}}
@media print{body{background:white;font-size:12px}.tools,button:not(.chip),.files{display:none}main{padding:0}#kpis .m,#kpis .m *{background:white;color:#173a39}.paper{padding:8px}.scroll{overflow:visible}td,th{padding:3px 5px;font-size:11px}tr{break-inside:avoid}}
</style></head><body><main>
<header><div class="over"><b>我们没有翅膀　重制版</b><span>Windows 成品　/　2026.12.18</span></div>
<h1>R-18 场景与画面统计</h1>
<p>按玩家可进入的回想统计，共有 26 项。其中 7 项有附加故事前后衔接。下表把附加故事与它实际调用的回想放在一起，支持按角色、来源和图片编号查询。页面只含统计和资源编号。</p>
</header>
<section id="kpis">
<div class="m"><span>独立回想</span><b>26</b><i>项</i><span>本篇 13 · 后日谈 10 · 短篇 3</span></div>
<div class="m"><span>分级脚本</span><b>43</b><i>份</i><span>19 份整段 · 24 份按区间</span></div>
<div class="m"><span>鉴赏画组</span><b>62</b><i>组</i><span>60 个基础编号 · 219 张图</span></div>
<div class="m"><span>两套现有 CG 文件</span><b>694.23</b><i>MiB</i><span>正文 573.25 · 鉴赏 120.98</span></div>
</section>
OVERALLTEXT
<section class="paper"><div class="bar"><h2>按角色统计</h2><small>选择角色可筛选下方回想</small></div>
<div class="scroll"><table><thead><tr><th>角色</th><th>画面张数</th><th>本篇</th><th>后日谈</th><th>短篇</th><th>回想</th><th>画组</th><th>行数</th><th>有声行</th><th>语音时长</th><th>正文 MiB</th><th>鉴赏 MiB</th></tr></thead><tbody id="roles"></tbody></table></div></section>
<section class="paper" id="records"><div class="bar"><h2>逐项查看</h2><small>点击编号展开画组与脚本</small></div>
<div class="tools"><select id="role" aria-label="角色"><option value="">全部角色</option></select><select id="source" aria-label="来源"><option value="">全部来源</option><option value="OT">本篇 OT</option><option value="OTA">后日谈 OTA</option><option value="NP">明日香短篇 NP</option></select>
<input type="search" id="query" placeholder="角色、脚本或 CG 编号" aria-label="搜索"><select id="sort" aria-label="排序"><option value="no">鉴赏顺序</option><option value="n">画面最多</option><option value="lines">正文最长</option><option value="voiced">有声行最多</option><option value="seconds">配音最长</option><option value="groups">画组最多</option><option value="run">正文图最大</option></select>
<button id="reset">清除筛选</button><button class="dark" id="download">导出所选范围的逐图表</button></div>
<div id="result" aria-live="polite"></div>
<div class="scroll"><table><thead><tr><th>回想</th><th>入口编号</th><th>脚本数</th><th>正文行</th><th>有声行</th><th>字符</th><th>语音时长</th><th>画组</th><th>张数</th><th>正文 MiB</th><th>鉴赏 MiB</th></tr></thead><tbody id="list"></tbody></table></div>
<noscript>本页需要 JavaScript 进行筛选。也可以直接打开同目录下的逐项统计表。</noscript></section><section class="paper"><h2>从脚本数到回想数</h2>
<p>本篇有 13 个回想，另有 4 个脚本只需单列文字替换或闪回。后日谈有 3 段正篇、7 条附加故事和 1 个含蒙太奇的脚本。明日香短篇有 3 个回想。全年龄专属的两条个人线未在这份分级目录下单列回想。</p>
<ul><li><b>回想菜单显示 27 项。</b>其中《奈落往事》为运行时追加的共通幕间，不在分级目录的 26 项中。</li>
<li><b>43 份脚本。</b>26 个回想对应的脚本，加 12 个附加故事衔接脚本和 5 个零星分级脚本。12 个衔接脚本最终分别调用 7 个已有回想。附加故事的头尾也计入分级覆盖量。</li>
<li><b>49 个分级单元。</b>19 份按整份保护，另外 24 份共 30 个区间。区间按起点和列举的步骤统计，不含恢复点。短篇有整份标记和显式区间，按运行时优先级只计显式区间。</li>
<li><b>11 处零星区间。</b>本篇 6 处文字替换、1 处闪回，后日谈 4 处蒙太奇保护区间。相邻区间可能来自同一次画面演出。另有一条 KOB21C 在 s04_08a.sob 中的资源记录，未把它计成新场。</li>
<li><b>62 个画组。</b>每组 1 / 2 / 3 / 4 张的分别有 5 / 3 / 8 / 46 组。ASU16、HIY16 因来源不同各分两组。画组用于鉴赏编号，不能直接当作需要制作的动画模型数。</li>
<li><b>219 张图。</b>根据访问记录，212 张可以直接归入回想，另外 7 张按附加故事的调用关系归到对应条目。编号仅用于查找。本页按图归属汇总，未断言回想入口能播放其附加故事的所有画面。</li>
</ul></section>
<section class="paper"><h2>现有美术文件占用</h2>
<p>正文图中有 185 张 1920 × 1440、24 张 1920 × 1080、10 张 1600 × 1200。鉴赏原图中有 195 张 800 × 600、24 张 1280 × 720。按文件摘要分别清点，正文与鉴赏没有相同文件。</p>
<p>454 个资源标识中，152 个是旧路径，81 个是同一资源的另一种写法。余下 221 个键中有两对共用正文图。按 SHA-256 合并后，正文图共 601,096,390 字节，鉴赏图共 126,861,288 字节。这里只计算这两套图的文件长度，不包含语音、背景、缓存，也不代表未来动画的新增体积。</p>
<p class="sub">完整表可导出图片编号、所属条目、访问记录、两套图的文件摘要和实际字节数。1 MiB = 1,048,576 字节。</p>
</section>
<section class="paper" id="notes"><h2>统计明细与依据</h2><div class="files">LINKFILES</div><p>数据来自本机成品的分级、鉴赏、图片库和已编译脚本。未启动主游戏，未逐场播放。画组、脚本、回想是不同口径，不能相加。没有以台词或配音推算玩家实际阅读时间。</p></section>
<footer>我们没有翅膀 重制版　/　离线统计　·　数据基准 2026 年 12 月 18 日</footer>
</main><script id="dataset" type="application/json">INVENTORYDATA</script>
<script>
'use strict';
const $=id=>document.getElementById(id), database=JSON.parse($('dataset').textContent),rows=database.rows,entries=database.entries;
const mib=n=>(n/1048576).toFixed(2),sum=(rows,k)=>rows.reduce((x,v)=>x+v[k],0),count=(a,k)=>a.filter(r=>r.source===k).length;
const duration=s=>[Math.floor(Math.round(s)/3600),Math.floor(Math.round(s)%3600/60),Math.round(s)%60].map(x=>String(x).padStart(2,'0')).join(':');
const fmt=(arr,key)=>sum(arr,key).toLocaleString('zh-CN');
const names=Array.from(new Set(entries.map(e=>e.role)));
const groupBy=(arr,k)=>arr.reduce((d,row)=>{(d[row[k]]??=[]).push(row);return d},{});
const all=entries.map(e=>{
 const pic=rows.filter(i=>i.id===e.id);
 return {...e,pic,n:pic.length,groups:new Set(pic.map(z=>z.group)).size,run:sum(pic,'run'),album:sum(pic,'album')};
});
function roleTable(){
 const stat=names.map(role=>{const part=all.filter(e=>e.role===role);return {role,part,n:sum(part,'n')}});
 const mx=Math.max(...stat.map(t=>t.n));let tab='';
 for(const r of stat){const part=r.part;
 const option=document.createElement('option');option.value=r.role;option.textContent=r.role;$('role').appendChild(option);
 tab+='<tr><td><button class="chip" data-who="'+r.role+'">'+r.role+'</button></td><td><span class="widthbar" style="width:'+Math.round(112*r.n/mx)+'px"></span>'+r.n+'</td><td>'+count(part,'OT')+'</td><td>'+count(part,'OTA')+'</td><td>'+count(part,'NP')+'</td><td>'+part.length+'</td><td>'+sum(part,'groups')+'</td><td>'+fmt(part,'lines')+'</td><td>'+fmt(part,'voiced')+'</td><td>'+duration(sum(part,'seconds'))+'</td><td>'+mib(sum(part,'run'))+'</td><td>'+mib(sum(part,'album'))+'</td></tr>';
 }
 $('roles').innerHTML=tab;
}
function selected(){
 const key=$('query').value.trim().toLowerCase(),field=$('sort').value;
 return all.filter(r=>(!$('role').value||r.role===$('role').value)&&(!$('source').value||r.source===$('source').value)&&([r.role,r.id,...r.parents,...r.pic.flatMap(t=>[t.code,t.group,...t.visits])].join(' ').toLowerCase().includes(key))).sort((x,y)=>field==='no'?x.no-y.no:y[field]-x[field]||x.no-y.no);
}
function display(){
 const sel=selected();
 $('result').textContent=sel.length+' 项回想　'+fmt(sel,'lines')+' 行　'+fmt(sel,'voiced')+' 有声行　'+duration(sum(sel,'seconds'))+'　'+sum(sel,'groups')+' 个画组　'+sum(sel,'n')+' 张图　 ·　正文 '+mib(sum(sel,'run'))+' MiB　鉴赏 '+mib(sum(sel,'album'))+' MiB';
 let content='';
 for(const e of sel){
  const ref=e.id.split(':').pop(),grouped=groupBy(e.pic,'group');
  const tag=String(e.no).padStart(2,'0'), ids='part'+e.no;
  content+='<tr><td><button data-open="'+ids+'" class="chip" aria-expanded="false" aria-controls="'+ids+'">＋ '+tag+'　'+e.role+'</button></td><td><code>'+ref+'</code><span class="src">'+e.source+'</span></td><td>'+(e.parents.length+1)+'</td><td>'+e.lines+'</td><td>'+e.voiced+'</td><td>'+e.chars.toLocaleString('zh-CN')+'</td><td>'+duration(e.seconds)+'</td><td>'+e.groups+'</td><td>'+e.n+'</td><td>'+mib(e.run)+'</td><td>'+mib(e.album)+'</td></tr>';
  let details='<b>'+e.id+'</b>';
  if(e.parents.length)details+='<small>调用顺序　'+[...e.parents.map(p=>p.slice(4)),ref].join('　→　')+'　·　入口脚本 '+e.entryLines+' 行，附加前后段 '+e.attached+' 行</small>';
  details+='<div>'+Object.keys(grouped).sort().map(g=>'<span class="detgrp"><b>'+g+'</b>'+grouped[g].map(z=>z.code+(z.alias?'*':'')).sort().join('　')+'</span>').join('')+'</div>';
  if(e.source==='NP')details+='<small>明日香短篇本项有 '+e.missing+' 个原始缺失配音请求，未计入实存音频。</small>';
  if(e.pic.some(v=>v.alias))details+='<small>* 该图仅由附加故事的访问记录归入，回想脚本本身没有直接访问记录。</small>';
  content+='<tr class="detail" id="'+ids+'" hidden><td colspan="11">'+details+'</td></tr>';
 }
 $('list').innerHTML=content||'<tr><td colspan="11">没有匹配条目，请清除筛选后重试。</td></tr>';
}
function clearAll(){for(const k of ['role','source','query'])$(k).value='';$('sort').value='no'}
$('roles').addEventListener('click',ev=>{const r=ev.target.dataset.who;if(r){clearAll();$('role').value=r;display();$('records').scrollIntoView()}});
$('list').addEventListener('click',ev=>{const id=ev.target.dataset.open;if(id){const el=$(id);el.hidden=!el.hidden;ev.target.setAttribute('aria-expanded',String(!el.hidden));ev.target.textContent=(el.hidden?'＋':'－')+ev.target.textContent.slice(1)}});
$('reset').addEventListener('click',()=>{clearAll();display()});
for(const k of ['role','source','query','sort'])$(k).addEventListener('input',display);
$('download').addEventListener('click',()=>{
 const base=[['回想序号','角色','来源','脚本','图号','鉴赏组','正文宽','正文高','正文字节','鉴赏字节','关联','访问记录','正文资源键','正文 SHA-256','鉴赏 SHA-256']];
 for(const e of selected())for(const t of e.pic)base.push([e.no,e.role,e.source,e.id,t.code,t.group,t.width,t.height,t.run,t.album,t.alias?'附加故事':'直接',t.visits.join(' / '),t.refs.join(' / '),t.sha,t.original]);
 const url=URL.createObjectURL(new Blob(['\uFEFF'+base.map(r=>r.join('\t')).join('\r\n')],{type:'text/tab-separated-values;charset=utf-8'}));
 const link=document.createElement('a');link.href=url;link.download='分级画面统计-'+(base.length-1)+'张.tsv';link.click();setTimeout(()=>URL.revokeObjectURL(url),1500)
});
roleTable();display();
</script></body></html>'''

def generate():
    content=tables()
    detail=read_tsv('回想.tsv')
    scripts=read_tsv('分级脚本.tsv')
    totals=lambda rows,k:sum(int(t[k]) for t in rows)
    check(len(detail)==26 and len(scripts)==43, '统计表行数有变')
    for entry in content['entries']:
        link,=[t for t in detail if t['recall_id'].removeprefix('recall:')==entry['id'] or t['scene']==entry['id']]
        match=[s for s in content['rows'] if s['id']==entry['id']]
        check(int(link['pictures'])==len(match) and int(link['groups'])==len(set(s['group'] for s in match)),entry['id'])
        entry.update(lines=int(link['lines']),chars=int(link['chars']),voiced=int(link['voiced_lines']),seconds=float(link['voice_seconds']),entryLines=int(link['entry_lines']),attached=int(link['attached_lines']),missing=int(link['np_misses']))
        check(set(link['scenes'].split('|'))==set(entry['parents']+[entry['id']]),entry['id']+' 连接错误')
    for key in ['lines','chars','voiced_lines']:
        check(totals(detail,key)==sum(int(t[key]) for t in scripts if t['scene'] in {a for e in content['entries'] for a in [e['id']]+e['parents']}),key)
    stats=obj(HERE/'统计.json')
    total=stats['total']
    check((total['voice_files'],total['voice_bytes'],total['lines'],total['np_misses'])==(3069,190323330,8082,271),'语音或行数有变化')
    refs={r['asset']:r for r in read_tsv('鉴赏图.tsv')}
    for r in content['rows']:
        check(refs[r['code']]['recall_id']=='recall:'+r['id'] and refs[r['code']]['image_sha256']==r['original'],r['code'])
    files=['统计说明.md','回想.tsv','分级脚本.tsv','连续区间.tsv','附加故事连接.tsv','附加脚本顺序.tsv','归并计量.tsv','画组.tsv','鉴赏图.tsv','分类汇总.tsv','语音文件.tsv','正文行计量.tsv','边界与语音差异.tsv','统计.json','输入清单.tsv']
    links=''.join('<a href="'+fn+'">'+fn+'</a>' for fn in files if (HERE/fn).exists())
    info=('<section class="paper"><h2>分级覆盖的正文</h2><p>全部 43 份脚本中共计 '
        +f"<b>{totals(scripts,'lines'):,} 行</b>、{totals(scripts,'chars'):,} 个非空白字符和 {totals(scripts,'voiced_lines'):,} 个有声行。"
        +f"下方 26 项含各自衔接故事，合计 {totals(detail,'lines'):,} 行。另外 {totals(scripts,'lines')-totals(detail,'lines')} 行属于独立文字替换，单列在分级脚本表中。"
        +'</p><p><b>3,069 份实存配音</b>合计 4 小时 42 分 14 秒，181.51 MiB。明日香短篇有 271 个无原件的请求，未计入有效时长。配音与两套 CG 共占 875.74 MiB。</p><p class="sub">计数按分级范围内的稿件行去重，字符含标点。有声行只计有实际文件绑定的行。同稿件的重复印字不重复加总。语音文件数、时长及核算范围见统计说明。</p></section>')
    text=TEMPLATE.replace('LINKFILES',links).replace('INVENTORYDATA',json.dumps(content,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')).replace('OVERALLTEXT',info)
    (HERE/'总览.html').write_text(text,encoding='utf8')
    print('回想',len(detail),'脚本',len(scripts),'正文',totals(scripts,'lines'),'有声',totals(scripts,'voiced_lines'),'链接',links.count('<a '))

if __name__=='__main__':
    generate()

