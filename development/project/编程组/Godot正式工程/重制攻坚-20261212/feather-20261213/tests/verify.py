"""Verify the frozen HF2 r05 private-desktop evidence from workspace root."""
import json,hashlib
from pathlib import Path
root=Path.cwd()/'临时/翼重制攻坚-20261212/D4/tests'
rev={'r05':'579822814241dbb279c0bbdf2e6f21e47c6a9d400c735dd6cd5c15cf9952f139',
     'r04':'704c2c3afb71536eca374fa2c4acb0100b368ac54837c2ad17307c2375d04758',
     'hf1':'a14d4d6839b2f8a25b814e33dbba5e3d49793e3fcb673b595c5ab83c394ea246'}
def digest(file):
    with file.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def require(condition):
    if not condition:raise ValueError('Evidence mismatch: '+case)
summary={}
for case in ['hf1-expanded','r04-otv-fast','r04-launch','r04-ui','r04-school','r05-ui','r05-school','r05-otv','r05-menus']:
    folder=root/case
    rec=folder/'receipt.json'
    r=json.loads(rec.read_bytes())
    d=r['report']
    is_repro=case=='r04-otv-fast'
    require(rev[r['rev']]==r['pck']==digest(folder/'host/Wingless.pck'))
    require(r['probe']==digest(folder/'host/observe.gd') and r['launcher']==digest(folder/'executed.py'))
    require(r['ok']!=is_repro and r['desktop_closed'] and r['cleanup_ok'] and r['desktop_name'].startswith('d77_private_') and not r['observer_errors'] and not r['timed_out'])
    require(d==json.loads((folder/'result.json').read_bytes()) and d['size']==[1280,960] and Path(d['user'])==folder/'roaming/Wingless/Candidate-20261212-RC02')
    require([k for k,v in d['checks'].items() if not v]==(['chapter_hud'] if is_repro else []))
    facts=d['facts']
    frames=d['frames']
    require(all(a[0]+1==b[0] for a,b in zip(frames,frames[1:])))
    line=dict(receipt=digest(rec),pck=r['pck'],probe=r['probe'],launcher=r['launcher'],checks=len(d['checks']),ok=r['ok'],images={f.name:digest(f) for f in folder.glob('*.png')})
    if r['mode']=='school':
        hidden=sum(not all(t[5:9]) for t in frames)
        require(hidden==facts['hidden'] and (len(facts['flips'])==6 if case=='hf1-expanded' else not hidden))
        line.update(frames=len(frames),hidden=hidden,actions=facts['actions'],flips=facts['flips'],target=facts['text'])
    if r['mode']=='otv':
        first=next(i for i,t in enumerate(frames) if t[4]==2386 and t[6][0]==1)
        last=next(i for i,t in enumerate(frames) if t[3]=='M01_02/line-2')
        require(first<last and all(not t[9] for t in frames) and all(t[8]==is_repro for t in frames[first:last]) and frames[last][8])
        line.update(eye=facts['eye'],until_line=last-first,leak=facts['leak'])
    if r['mode']=='ui':
        require(all(t[0]==t[1] and t[4] and not t[5] and t[6]==1 for t in facts['tab_trace']))
        line.update(automatic_ms=facts['notice_ms'],tabs=facts['tab_trace'],mix=facts['tab_mix'],tip=facts['tooltip'])
    if r['mode']=='menus':line.update(gallery=facts['gallery'],receipts=facts['skip_receipts'])
    summary[case]=line
report={'r05_checks':sum(d['checks'] for k,d in summary.items() if k.startswith('r05-')),'cases':summary,'limitations':['Dummy audio','No full route playthrough','OTA notice isolated on OT background','Chapter skip inputs use a synthetic token with the session held at line 13','Only first two locked replay pages exercised','r04 UI and school screenshots reused, r05 repeated without screenshot']}
out=root/'verified-r05.json'
if out.exists():require(report==json.loads(out.read_bytes()))
else:
    with out.open('x',encoding='utf8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
print(report['r05_checks'],summary['r05-school'],summary['r05-ui']['automatic_ms'],digest(out))
