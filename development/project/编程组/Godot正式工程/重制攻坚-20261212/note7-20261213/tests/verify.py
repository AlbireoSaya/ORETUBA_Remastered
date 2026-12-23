"""Verify the two independent private windows from the workspace root."""
import hashlib,json
from pathlib import Path
root=Path.cwd()/'临时/翼重制攻坚-20261212/F6/tests'
pck='3360d50adfaca7a5819cd0d306b1bcde2567518af0dd36c74b08271439cc524a'
def digest(file):
    with file.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(file):return json.loads(file.read_bytes())
def require(ok):
    if not ok:raise ValueError(mode)
cases={}
for mode in ('natural','question'):
    d=root/('r01-'+mode)
    r=read(d/'receipt.json')
    f=read(d/'result.json')
    require(r['ok'] and r['report']==f and r['mode']==mode and r['rev']=='r01')
    require(r['pck']==pck==digest(d/'host/Wingless.pck')==r['delta']['pck'])
    require(r['probe']==digest(d/'host/observe.gd') and r['launcher']==digest(d/'executed.py'))
    require(r['desktop_owned'] and r['desktop_name'].startswith('d77_private_') and r['desktop_closed'] and r['cleanup_ok'])
    require(not r['observer_errors'] and not r['timed_out'] and not r['launch_error'] and r['returncode']==0 and r['windows'])
    require(f['checks'] and all(v is True for v in f['checks'].values()) and f['size']==[1280,960])
    require(Path(f['user'])==d/'roaming/Wingless/Candidate-20261212-RC02')
    facts=f['facts']
    first=facts['first']
    second=facts.get('second',first)
    active=[row for row in f['frames'] if row[0]==second]
    require(len(active)==facts['samples'] and all(a[4]+1==b[4] for a,b in zip(active,active[1:])))
    require(7000<=facts['retired']<7200 and 3000<facts['after_3s']<4000)
    require(any(row[0]==first and row[3].endswith('/line-17') for row in f['frames']))
    require(any(row[0]==first and row[3].endswith('/line-19') and 3000<=row[1]<3500 and row[2]>.99 for row in f['frames']))
    require(any(6400<t<6650 and alpha>.99 for _,t,alpha,_,_ in active))
    fade=[t for _,t,alpha,_,_ in active if t>6640 and 0<alpha<1]
    require(fade)
    if mode=='natural':require(any(t<250 and 0<alpha<1 for _,t,alpha,_,_ in active))
    else:require(second>first+3000 and facts['past_original']>=7300 and f['checks']['original_detail'] and f['checks']['new_survives'])
    cases[mode]=dict(receipt=digest(d/'receipt.json'),events=digest(d/'events.jsonl'),checks=len(f['checks']),facts=facts,fade_samples=[fade[0],fade[-1]],probe=r['probe'],launcher=r['launcher'])
report={'rev':'r01','pck':pck,'checks':sum(c['checks'] for c in cases.values()),'cases':cases}
out=root/'verified-r01.json'
if out.exists():require(read(out)==report)
else:
    with out.open('x',encoding='utf8') as s:json.dump(report,s,ensure_ascii=False,indent=2)
print(report['checks'],digest(out))
