"""Recheck private Windows samples independently from the in-game caption."""
from pathlib import Path
from hashlib import file_digest
import json,re
root=Path.cwd()/'临时/翼重制攻坚-20261212/I9/tests'
target='我们没有翅膀 重制版 / 测试中'
profile='Wingless/Candidate-20261212-RC02'
pin='d672a5c286a76c03b1ed06f9b0f2664348140b9da8bd6283218303b84a0c8814'
base='9da50dd46afbd9ad0b8f58278e19bb089b6da62b02ba329eefd5f6d0e267db23'
pack=root.parent/'pack/r01'
def read(path):return json.loads(path.read_bytes())
def digest(path):
    with path.open('rb') as f:return file_digest(f,'sha256').hexdigest()
def require(condition,why):
    if not condition:raise ValueError(why)
delta=read(pack/'delta.json')
require(digest(pack/'Wingless.pck')==pin==delta['pck'] and delta['base']==base and delta['changed']==['project.binary'],'candidate')
require(delta['profile']==profile and delta['title']==target,'settings')
def inspect(name,initial):
    d=root/name
    r=read(d/'receipt.json')
    f=read(d/'result.json')
    require(r['pck']==pin==digest(d/'host/Wingless.pck') and r['delta']==delta and r['report']==f,'binding')
    require(r['probe']==digest(d/'host/observe.gd') and r['launcher']==digest(d/'executed.py'),'observer')
    require(r['desktop_mode']=='private' and r['desktop_owned'] and r['desktop_name'].startswith('d77_private_') and r['cleanup_ok'] and r['desktop_closed'],'desktop')
    require(not any(r[key] for key in ('timed_out','launch_error','observer_errors')) and r['returncode']==0,'exit')
    require(not re.search('(?:SCRIPT ERROR|ERROR):',(d/'game.log').read_text('utf8',errors='replace')),'log')
    require(Path(r['media'])==root.parents[1]/'B2/release/rc02b/test-host' and "'--audio-driver','Dummy'" in (d/'executed.py').read_text('utf8'),'private resources')
    user=d/'roaming'/profile
    require(Path(f['user'])==user and f['facts']['profile']==profile and f['facts']['config']==target,'application domain')
    files={p.name:p.stat().st_size for p in (user/'formal-saves').glob('*.save')}
    require(files==r['saves'] and r['save_ok'] and files['auto-01.a.save']>0 and files['profile.a.save']>0,'save files')
    require(f['ok'] and all(v is True for v in f['checks'].values()) and f['facts']['first']=='s01_01a.sob/line-13','story')
    ev=[json.loads(line) for line in (d/'events.jsonl').read_text('utf8').splitlines()]
    stages=('splash','title','story','quit')
    require(ev[-1]['event']=='confirm_quit' and all(item.get('actual',target)==target for item in ev),'exit action')
    for event in ['begin','end']:
        require([e['stage'] for e in ev if e['event']==event]==list(stages),'milestones')
    rows=r['samples']
    require(len({row['hwnd'] for row in rows})==1 and all(row['pid']==r['pid'] and row['windows']==1 for row in rows),'OS owner')
    require(all(a['ms']<=b['ms'] for a,b in zip(rows,rows[1:])),'sample order')
    first=next(i for i,row in enumerate(rows) if row['title'])
    require(all(row['phase']=='' and row['title']=='' for row in rows[:first]),'pre-caption')
    require(all(row['title']==target for row in rows[first:]),'unexpected caption')
    counts={k:sum(a['phase']==k for a in rows) for k in stages}
    require(counts==r['counts'] and min(counts.values())>=3,'samples at each stage')
    times={k:[a['ms'] for a in rows if a['phase']==k] for k in stages}
    if initial:
        require(not r['ok'] and not r['wins_ok'] and first>0,'expected initial strict check')
    else:
        require(r['ok'] and r['wins_ok'] and f['facts']['first_notice']==0,'first drawn frame')
        times['notice_first_frame']=[a['ms'] for a in rows if a['phase']=='notice_first_frame']
        require(rows[first]['ms']<min(times['notice_first_frame'])<min(times['splash']),'first frame and caption')
    return dict(run=name,ok=r['ok'],checks=len(f['checks']),receipt=digest(d/'receipt.json'),events=digest(d/'events.jsonl'),probe=r['probe'],launcher=r['launcher'],pid=r['pid'],hwnd=rows[0]['hwnd'],desktop=r['desktop_name'],first_caption_ms=rows[first]['ms'],pre_caption_empty=first,correct_samples=len(rows)-first,stage_ms=times,save_files=files,returncode=r['returncode'])
initial=inspect('r01-title',True)
candidate=inspect('r01-phase',False)
require(initial['desktop']!=candidate['desktop'],'desktop reuse')
report={'rev':'r01','pck':pin,'title':target,'profile':profile,'initial':initial,'candidate':candidate}
out=root/'verified-r01.json'
if out.exists():require(read(out)==report,'summary drift')
else:
    with out.open('x',encoding='utf8') as stream:json.dump(report,stream,ensure_ascii=False,indent=2)
print(digest(out),candidate)
