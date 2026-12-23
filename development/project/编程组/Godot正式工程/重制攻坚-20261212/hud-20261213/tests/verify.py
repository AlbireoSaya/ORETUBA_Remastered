"""Run once from workspace root after private release-template probes. No image decoding."""
import hashlib,json,re,sys
from pathlib import Path
root=Path.cwd()/'临时/翼重制攻坚-20261212/G7/tests'
rev,sha=sys.argv[1:3]
if not (re.fullmatch('r[0-9]+',rev) and re.fullmatch('[0-9a-f]{64}',sha)):raise ValueError('version')
def digest(file):
    with file.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(file):return json.loads(file.read_bytes())
def require(ok):
    if not ok:raise ValueError(mode)
mode='package'
pck=root.parent/'pack'/rev/'Wingless.pck'
delta=read(pck.parent/'delta.json')
require(sha==digest(pck)==delta['pck'] and delta['base']=='3360d50adfaca7a5819cd0d306b1bcde2567518af0dd36c74b08271439cc524a')
cases={}
names=set()
for mode in ('sky','sticker','school','verify'):
    d=root/(rev+'-'+mode)
    r=read(d/'receipt.json')
    f=read(d/'result.json')
    require(r['ok'] and r['report']==f and r['mode']==mode and r['rev']==rev)
    require(r['pck']==sha==digest(d/'host/Wingless.pck') and r['delta']==delta)
    require(r['probe']==digest(d/'host/observe.gd') and r['launcher']==digest(d/'executed.py'))
    require(r['desktop_mode']=='private' and r['desktop_owned'] and r['desktop_name'].startswith('d77_private_') and r['desktop_closed'] and r['cleanup_ok'])
    names.add(r['desktop_name'])
    require(not r['observer_errors'] and not r['timed_out'] and not r['launch_error'] and r['returncode']==0 and r['windows'])
    require(not re.search('(?:SCRIPT ERROR|ERROR):',(d/'game.log').read_text('utf-8',errors='replace')))
    require("'--audio-driver','Dummy'" in (d/'executed.py').read_text('utf-8'))
    checks=f['checks']
    require(checks and all(v is True for v in checks.values()) and f['size']==[1280,960])
    require(Path(f['user'])==d/'roaming/Wingless/Candidate-20261212-RC02')
    require(Path(r['media'])==root.parents[1]/'B2/release/rc02b/test-host')
    facts=f['facts']
    frames=f['frames']
    shots={q.stem:digest(q) for q in sorted(d.glob('*.png'))}
    require(shots and all(checks['image_'+tag] for tag in shots))
    if mode=='sky':
        require(checks['clean'] and checks['hidden'] and checks['quick_menu'] and checks['restored'] and checks['locked'] and 'sky' in shots)
    elif mode=='sticker':
        ids={'asuka','kyo','hiyoko','naru','ai','kobato','misaki'}
        require(all(set(facts[group])==ids for group in ['gallery','voices','wheel']))
        require(all(checks['pick_'+key] and checks['route_'+key] for key in ids))
        require(facts['kyo']['stripe']==[0,0,5,60] and facts['kyo']['pixels']==300 and checks['hover_asuka'])
        require({'voices','flow','guide','chosen','asuka','gallery','endings'}<=shots.keys())
    elif mode=='school':
        require(len(frames)==facts['count'] and facts['actions']==sum(row[2]=='action' for row in frames)>0)
        require(all(a[0]+1==b[0] for a,b in zip(frames,frames[1:])) and all(all(row[5:9]) for row in frames))
        require(not facts['flips'] and not facts['hidden'] and facts['final'].endswith('/line-79') and frames[-1][3].endswith('/line-101'))
        require({'log','school'}<=shots.keys() and checks['log_asuka'] and checks['post_transition_interactive'])
    else:
        require(checks['hover_focus'] and checks['replay'] and facts['choice_signals']==[-1,1] and {'active','replay'}<=shots.keys())
        require(all(row[0]==facts['first'] for row in frames) and all(a[4]+1==b[4] for a,b in zip(frames,frames[1:])))
        require(7000<=facts['retired']<7200 and any(6400<t<6650 and a>.99 and loc.endswith('/line-19') for _,t,a,loc,_ in frames))
        require(any(t>6640 and 0<a<1 for _,t,a,_,_ in frames) and any(t<250 and 0<a<1 for _,t,a,_,_ in frames))
    cases[mode]=dict(receipt=digest(d/'receipt.json'),events=digest(d/'events.jsonl'),checks=len(checks),facts=facts,shots=shots,probe=r['probe'],launcher=r['launcher'])
require(len(names)==4)
report={'rev':rev,'pck':sha,'checks':sum(c['checks'] for c in cases.values()),'cases':cases}
out=root/('verified-'+rev+'.json')
if out.exists():require(read(out)==report)
else:
    with out.open('x',encoding='utf8') as s:json.dump(report,s,ensure_ascii=False,indent=2)
print(report['checks'],digest(out))

# Follow-up evidence stays separate from the frozen four-run summary.
mode='mip'
d=root/(rev+'-mip')
r=read(d/'receipt.json')
f=read(d/'result.json')
require(r['ok'] and r['rev']==rev and r['mode']==mode and r['report']==f and r['delta']==delta)
require(sha==digest(d/'host/Wingless.pck')==r['pck'])
require(r['probe']==digest(d/'host/observe.gd') and r['launcher']==digest(d/'executed.py'))
require(r['desktop_owned'] and r['desktop_name'].startswith('d77_private_') and r['desktop_name'] not in names and r['desktop_closed'] and r['cleanup_ok'])
require(r['returncode']==0 and not r['observer_errors'] and r['windows'] and not r['timed_out'] and not r['launch_error'])
require(Path(f['user'])==d/'roaming/Wingless/Candidate-20261212-RC02' and f['size']==[1280,960])
require(f['facts']['driver']=='opengl3' and set(f['facts']['textures'])==ids and all(v is True for v in f['checks'].values()))
for key,t in f['facts']['textures'].items():
    require(f['checks']['wheel_binding_'+key] and f['checks']['chain_'+key] and f['checks']['binding_'+key])
    require(t['image_mips'] and t['levels']==t['rid_levels']==max(t['dimensions']).bit_length()-1 and t['filter']==4)
print('mip',len(f['checks']),digest(d/'receipt.json'),{k:v['tex_mips'] for k,v in f['facts']['textures'].items()})
