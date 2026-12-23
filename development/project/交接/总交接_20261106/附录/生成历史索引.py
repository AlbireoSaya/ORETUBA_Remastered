"""本次交接的只读资料索引器；只在此交接目录生成附录，不启动工程。"""
from pathlib import Path
import os, re, json, hashlib
from datetime import datetime, timezone, timedelta

ROOT = Path(r'E:\ZCode Workspace\Galgame')
BASE = ROOT / '工程' / '我们没有翅膀——格雷塔迦露德与柳木原'
OUT = Path(__file__).resolve().parent
STAMP = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')

def read(p):
    return p.read_text(encoding='utf-8-sig', errors='replace')

def link(p):
    return f'[{p.name}](<{p.as_posix()}>)'

def section(text, label, limit=350):
    m = re.search(r'^##\s*'+re.escape(label)+r'[^\n]*\n(.*?)(?=^##\s|\Z)',text,re.M|re.S)
    s = m.group(1) if m else ''
    s = re.sub(r'\s+',' ',s).strip().replace('|','｜')
    return s[:limit] + ('…' if len(s)>limit else '')

def walk(root):
    for d, ds, fs in os.walk(root, followlinks=False):
        kept=[]
        for n in ds:
            p=Path(d)/n
            try:
                if getattr(p.lstat(),'st_file_attributes',0)&0x400: continue
            except OSError: continue
            if n in {'node_modules','.git','assets','cache','savedata','__pycache__','游戏本体','解包','成品','总交接_20261106'}: continue
            if n.startswith('candidate-overlay-'): continue
            kept.append(n)
        ds[:]=kept
        for n in fs: yield Path(d)/n

def meta(p):
    s=p.stat()
    return {'path':str(p),'relative':str(p.relative_to(ROOT)), 'bytes':s.st_size,'modified':datetime.fromtimestamp(s.st_mtime,timezone(timedelta(hours=8))).isoformat(timespec='seconds')}

records=[]; other=[]
for p in sorted((ROOT/'工程记录').glob('*.md')):
    t=read(p)
    related=bool(re.search(r'我们没有翅膀|俺たちに翼はない|ORETUBA|Lucifen|lucifen|ISSUE-20261011-02|Apeiria|DSH|DeepSeek|子代理|dsh-acpx|原作忠实|四版本',p.name+'\n'+t))
    item=meta(p)
    item.update(title=next((s.lstrip('# ').strip() for s in t.splitlines() if s.startswith('#')) ,p.stem),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),purpose=section(t,'任务目的'),conclusion=section(t,'自检与技术结论',500),related=related)
    (records if related else other).append(item)

lines=['# 工程记录全量导航（与本项目或本会话工具链相关）','',f'生成于 {STAMP}。共 {len(records)} 份。此表是原记录的检索导航；标题、旧结论和摘要不等于当前验收，现状以主文档和专题文档为准。未删旧记录。','', '| 日期 / 记录 | 原任务目的（摘录） |','| --- | --- |']
for x in records: lines.append(f"| {link(Path(x['path']))} | {x['purpose'] or '见原记录'} |")
(OUT/'工程记录全量导航.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')

docs=[]; code=[]
roots=[BASE,ROOT/'工程'/'我们没有翅膀R',ROOT/'工程'/'我们没有翅膀 After Story',ROOT/'工程'/'我们没有翅膀',ROOT/'工程'/'涅布＊普拉斯',ROOT/'工程'/'我们没有翅膀PSV',ROOT/'工程'/'我们没有翅膀 前奏诗']
for root in roots:
    if not root.exists(): continue
    for p in walk(root):
        if p.suffix.lower()=='.md':
            x=meta(p); t=read(p)
            x['headings']=[s[:180] for s in t.splitlines() if re.match(r'^#{1,3} ',s)][:100]
            docs.append(x)
        elif p.suffix.lower() in {'.py','.tjs','.cpp','.h','.bat','.cmd','.ps1'} and any(k in p.parts for k in ['工具','原作忠实层','原作语义','krkr']):
            code.append(meta(p))

tasks=[]
ir=ROOT/'子代理工作区'/'ISSUE-20261011-02'
for p in sorted(ir.iterdir()):
    if not p.is_dir() or getattr(p.lstat(),'st_file_attributes',0)&0x400: continue
    x=meta(p)
    x['entry_files']=[q.name for q in p.iterdir() if q.is_file() and q.suffix.lower() in {'.md','.json','.txt'} and not re.search(r'auth|credential|secret|api.?key|connection',q.name,re.I)][:60]
    tasks.append(x)

catalog={'snapshot_beijing':STAMP,'scope':'本项目、源作品与本会话工具链的索引；不表示所有原始记录已逐句人工复审','records':records,'other_workspace_records_count':len(other),'documents':docs,'code':code,'task_directories':tasks}
(OUT/'资料目录.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
for name,items in [('历史文档目录',docs),('源码与工具目录',code)]:
    ls=[f'# {name}','',f'快照：{STAMP}；共 {len(items)} 项。排除了素材、游戏本体、候选镜像与 junction，原路径只读。','', '| 文件 | 字节 |','| --- | ---: |']
    ls += [f"| {link(Path(x['path']))} | {x['bytes']} |" for x in items]
    (OUT/(name+'.md')).write_text('\n'.join(ls)+'\n',encoding='utf-8')
ls=['# ISSUE-20261011-02 任务目录导航','',f'快照：{STAMP}；共 {len(tasks)} 个顶层任务目录。目录存在仅证明留有任务现场，不证明任务通过。','', '| 目录 | 顶层说明 / 状态入口 |','| --- | --- |']
ls += [f"| [{Path(x['path']).name}](<{Path(x['path']).as_posix()}>) | {'、'.join(x['entry_files']).replace('|','｜')} |" for x in tasks]
(OUT/'任务目录导航.md').write_text('\n'.join(ls)+'\n',encoding='utf-8')
print(json.dumps({'records':len(records),'other_records':len(other),'documents':len(docs),'code':len(code),'task_directories':len(tasks),'output':str(OUT)},ensure_ascii=False))
