"""Validate control samples, comparison hashes, and the sole confirmed paper-plane viewport PNG offline."""
import hashlib,json,re,sys
from PIL import Image
from pathlib import Path
root=Path.cwd()/'临时/翼重制攻坚-20261212/H8/tests'
rev,sha=sys.argv[1:3]
if not (re.fullmatch('r[0-9]+',rev) and re.fullmatch('[0-9a-f]{64}',sha)):raise ValueError('Expected version and SHA-256')
prior='a15cfeb98c0e37c3d92e0d7ba00d38eca3a0b2aaa5252080d53007d7db68506a'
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
    require(checks['reset'] and checks['leave_hover'] and checks['compass'],'legacy states')
    return dict(run=name,pck=pck,checks=len(checks),facts=result['facts'],receipt=digest(run/'receipt.json'),events=digest(run/'events.jsonl'),launcher=r['launcher'],probe=r['probe'],desktop=r['desktop_name'])
ref=inspect('r01-duo','duo',prior,'r01')
require(digest(root/'verified-r01.json')=='58d799e45417db36508083f6d1b1474f9d0292375c4eb826aa27df5096a88a69','baseline verification')
old=read(root/'verified-r01.json')
require(ref==old['candidate'],'baseline receipt')
trial=inspect(rev+'-repeat','duo',sha,rev)
require(ref['desktop']!=trial['desktop'],'desktop reuse')
d=root/trial['run']
pack=root.parent/'pack'/rev
delta=read(pack/'delta.json')
require(delta==read(d/'receipt.json')['delta'] and digest(pack/'Wingless.pck')==sha==delta['pck'] and delta['base']==prior,'delta binding')
require(len(delta['changed'])==3 and 'flowchart/art/guide_duos/kobato.png.import' in delta['changed'],'import')
asset_key='flowchart/art/guide_duos/kobato.png'
require(delta['source'][asset_key]=='d86b9c47ff158710b0164e238290737d1a944b20ba291fbf560562cdc5b94383','paper plane asset')
require(delta['textures']==digest(pack/'assets/textures.json'),'import receipt')
texture=read(pack/'assets/textures.json')[asset_key]
require(texture['sha256']==delta['source'][asset_key] and delta['after'][texture['path']]==texture['ctex'],'import texture')
require(set(trial['facts'])==set(ids+['free','kobato','render_comparison']),'hero coverage')
def compare_png(path,expected):
    with Image.open(path) as frame:
        require(frame.size==(1280,960) and frame.mode=='RGBA' and frame.format=='PNG',path)
        require(hashlib.sha256(frame.crop((324,407,548,631)).tobytes()).hexdigest()==expected,'viewport comparison '+str(path))
    return digest(path)
for key in ids+['free']:
    require(ref['facts'][key]==trial['facts'][key],'baseline pixels or control mismatch for '+key)
    if key in ids:
        require(compare_png(root/ref['run']/(key+'.png'),trial['facts'][key]['center_sha'])==old['shots'][key],'baseline screenshot '+key)
require(len({v['center_sha'] for k,v in trial['facts'].items() if k!='render_comparison'})==8,'duplicate central render')
require(not list(d.glob('*.png')),'no duplicate screenshot')
for key in ids+['kobato']:
    row=trial['facts'][key]
    require(row['texture']=='res://flowchart/art/guide_duos/'+key+'.png' and not row['shader'] and not row['hover'],'duo source '+key)
    require(row['chip_tooltip']=='' and row['mipmaps']>0 and row['tex_filter']==4 and row['stretch']==5,'preview '+key)
c=read(d/'result.json')['checks']
require(all(c[tag] for tag in ('confirmed_kobato','art_unchanged','selection_change_only_on_chip','paper_plane_box','restored_compass')),'confirmed preview')
new=trial['facts']['kobato']
require(new['center_sha']!=ref['facts']['kobato']['center_sha'] and new['name']=='羽田小鸠','Kobato replacement')
# The first run compared the entire square. This includes a rotating ticket.
# Keep the rejected run and its one confirmed PNG explicitly separate.
first=root/(rev+'-duo')
r=read(first/'receipt.json')
f=read(first/'result.json')
rejected=[k for k,v in f['checks'].items() if not v]
require(r['pck']==sha==digest(first/'host/Wingless.pck') and r['delta']==delta and r['report']==f,'original binding')
require(not r['ok'] and r['returncode']==7 and rejected==['preview_matches_choice'] and f['checks']['shot_kobato'],'original failure')
require(r['desktop_owned'] and r['desktop_closed'] and r['cleanup_ok'] and r['desktop_mode']=='private' and not r['timed_out'],'original desktop')
require(r['probe']==digest(first/'host/observe.gd') and r['launcher']==digest(first/'executed.py'),'original test')
require(r['desktop_name'] not in (ref['desktop'],trial['desktop']) and Path(f['user'])==first/'roaming/Wingless/Candidate-20261212-RC02','original isolation')
require({file.stem for file in first.glob('*.png')}=={'kobato'},'original image count')
comparison=trial['facts']['render_comparison']
require({k:v for k,v in trial['facts'].items() if k!='render_comparison'}==f['facts'],'identical hover samples')
require(comparison['preview_sha']==new['center_sha']!=comparison['selected_sha'],'expected ticket appearance difference')
shots={'kobato':compare_png(first/'kobato.png',comparison['selected_sha'])}
with Image.open(first/'kobato.png') as full:
    require(hashlib.sha256(full.tobytes()).hexdigest()==comparison['selected_rgba'],'identical confirmed full frame')
events=[json.loads(line) for line in (d/'events.jsonl').read_text('utf8').splitlines()]
coords=next(ev['pixels'] for ev in events if ev['event']=='difference')
require(len(coords)==comparison['changed'] and len(set(map(tuple,coords)))==len(coords) and comparison['opaque_conflicts']==0,'difference record')
require(all(318<=x<349 and 600<=y<645 for x,y in coords),'differences outside lower-left ticket')
source=Path(__file__).resolve().parent.parent/'project'/asset_key
require(digest(source)==delta['source'][asset_key],'source image')
with Image.open(source) as art:
    alpha=art.getchannel('A')
    for x,y in coords:
        require(alpha.getpixel((int((x-318+.5)*alpha.width/236),int((y-409+.5)*alpha.height/236)))==0,'non-transparent pixel changed')
initial=dict(run=first.name,pck=sha,ok=False,failed=rejected,receipt=digest(first/'receipt.json'),events=digest(first/'events.jsonl'),png=shots['kobato'],selected_rgba=comparison['selected_rgba'])
report={'shots':shots,'rev':rev,'pck':sha,'baseline':ref,'candidate':trial,'initial':initial}
out=root/('verified-'+rev+'.json')
if out.exists():require(read(out)==report,'record drift')
else:
    with out.open('x',encoding='utf8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
print(out.name,digest(out),ref['checks'],trial['checks'],shots)


