"""Validate control samples, comparison hashes, and six raw viewport PNGs offline."""
import hashlib,json,re,struct,sys
from pathlib import Path
root=Path.cwd()/'临时/翼重制攻坚-20261212/H8/tests'
rev,sha=sys.argv[1:3]
if not (re.fullmatch('r[0-9]+',rev) and re.fullmatch('[0-9a-f]{64}',sha)):raise ValueError('Expected version and SHA-256')
prior='62a2bccd7876c519238cbe3d1d0813b9133cb082d5c1e4c3e8dcd25af63f6f71'
ids=['asuka','kyo','misaki','hiyoko','naru','ai']
def read(path):
    return json.loads(path.read_bytes())
def digest(path):
    with path.open('rb') as file:return hashlib.file_digest(file,'sha256').hexdigest()
def require(value,reason):
    if not value:raise ValueError(reason)
def inspect(name,mode,pck,version):
    run=root/name
    r=read(run/'receipt.json')
    result=read(run/'result.json')
    checks=result['checks']
    require(r['ok'] and r['rev']==version and r['report']==result and r['mode']==mode and result['size']==[1280,960],name)
    require(r['probe']==digest(run/'host/observe.gd') and r['launcher']==digest(run/'executed.py'),'test host')
    require(r['pck']==pck==digest(run/'host/Wingless.pck')==r['delta']['pck'],'package')
    require(r['desktop_mode']=='private' and r['desktop_owned'] and r['desktop_name'].startswith('d77_private_') and r['desktop_closed'] and r['cleanup_ok'],'private desktop')
    require(Path(r['media'])==root.parents[1]/'B2/release/rc02b/test-host' and Path(result['user'])==run/'roaming/Wingless/Candidate-20261212-RC02','isolation')
    require("'--audio-driver','Dummy'" in (run/'executed.py').read_text('utf-8'),'audio')
    require(r['returncode']==0 and r['windows'] and not any(r[k] for k in ('observer_errors','launch_error','timed_out')),'launcher')
    require(not re.search('(?:SCRIPT ERROR|ERROR):',(run/'game.log').read_text('utf8',errors='replace')),'Godot errors')
    require(result['ok'] and checks and all(v is True for v in checks.values()),'control checks')
    events=[json.loads(line) for line in (run/'events.jsonl').read_text('utf8').splitlines()]
    require(not any(ev['event']=='FAIL' for ev in events),'intermediate failure')
    choices=[event for event in events if event['event']=='choice']
    order=ids+['kobato',''] if mode=='duo' else ['kobato','']
    require([entry['hero'] for entry in choices]==[entry['selected'] for entry in choices]==order,'target changes')
    require(checks['reset'] and checks['leave_hover'] and checks['single'] and checks['compass'],'legacy states')
    return dict(run=name,pck=pck,checks=len(checks),facts=result['facts'],receipt=digest(run/'receipt.json'),events=digest(run/'events.jsonl'),launcher=r['launcher'],probe=r['probe'],desktop=r['desktop_name'])
ref=inspect('hf5-reference','reference',prior,'r02')
trial=inspect(rev+'-duo','duo',sha,rev)
require(ref['desktop']!=trial['desktop'],'desktop reuse')
d=root/trial['run']
require(set(trial['facts'])==set(ids+['free','kobato']),'hero coverage')
for key in ('free','kobato'):
    require(ref['facts'][key]==trial['facts'][key],'baseline pixels or control mismatch for '+key)
require(len({v['center_sha'] for v in trial['facts'].values()})==8,'duplicate central render')
require({f.stem for f in d.glob('*.png')}==set(ids),'screenshots')
shots={}
for key in ids:
    row=trial['facts'][key]
    require(row['texture']=='res://flowchart/art/guide_duos/'+key+'.png' and not row['shader'] and not row['hover'],'duo source '+key)
    require(row['chip_tooltip']=='' and row['mipmaps']>0,'preview '+key)
    file=d/(key+'.png')
    with file.open('rb') as stream:header=stream.read(24)
    require(header[:8]==bytes.fromhex('89504e470d0a1a0a') and struct.unpack('>II',header[16:])==(1280,960),'PNG '+key)
    shots[key]=digest(file)
report={'shots':shots,'rev':rev,'pck':sha,'baseline':ref,'candidate':trial}
out=root/('verified-'+rev+'.json')
if out.exists():require(read(out)==report,'record drift')
else:
    with out.open('x',encoding='utf8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
print(out.name,digest(out),ref['checks'],trial['checks'])

