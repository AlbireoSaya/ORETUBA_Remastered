"""Map earlier measured evidence onto build03. Do not relabel old runs as new runs."""
from packed_clock import *
from collections import Counter
import argparse,json
root=TMP/'setdelta03/r01'
assert sha(root/'summary.json')=='08cb09b285bd28510d7a08911a3d084fdfe73a28d0e12536e6a0228d16a063b9'
base=load(root/'summary.json')
for k,h in base['rows'].items():assert sha(root/k)==h
scope=RELEASE.parent/'renderer/eyes'
def readjson(path,expected):
    assert sha(path)==expected
    return load(path)
def notes(p):return list(map(json.loads,p.read_bytes().splitlines()))
def signed(name):
    receipt=load(RELEASE/name/'pack-read.json')
    path=RELEASE/('build03' if name=='setdelta03' else 'build01')/'staged.json'
    return readjson(path,receipt['receipt'])
rows=notes(root/'regions.jsonl')
current=signed('setdelta03'); old=signed('set08')
assert current['pack']==base['pack']and old['pack']==base['before']
assert current['source'].keys()==old['source'].keys()
assert {k:v for k,v in current['source'].items()if old['source'][k]!=v}==base['delta_files']
def pair(ver,pack):
    a=scope/(ver+'-separation.json'); b=scope/(ver+'-special.json')
    common=load(a);special=load(b)
    assert special['source_actor'] in pack['source'].values()
    assert special['files'][a.name]==sha(a)
    for path,dig0 in (common['signed']|special['files']).items():
        assert sha(scope/path)==dig0
        name=Path(path).name
        if name in ('speech-safety.json',a.name):continue
        key=('motion/portraits/'if name=='index.json'else 'motion/faces/')+name
        assert pack['source'][key]==dig0
    for name,dig0 in common['lip_files'].items():
        assert pack['source']['motion/faces/'+name]==dig0
    assert special['speech']==common['lip_files']['speech.json']
    frag=next(scope/k for k in common['signed']if k.endswith('/portrait.gdshader'))
    return common['rows'],special['items'],frag.read_bytes().split(b'void fragment()')[-1],{p.name:sha(p)for p in (a,b)}
a,b,fragment,h1=pair('full02',old)
c,d,fragment2,h2=pair('blinkwide76',current)
assert a==c and b==d and fragment==fragment2
assert b'base.rgb = speech_pixel' in fragment and len(c)==1872 and len(d)==15
common={z[1]for z in c}
assert len(common)==967 and not common.intersection(d)
for gap,uid,eye,axis,(left,right,y,l,r,top)in c:
    f=max(left-r,l-right) if axis=='horizontal'else top-y
    assert axis in ('horizontal','vertical') and gap>0 and abs(f-gap)<.00021
for uid,(kind,y,top,gap)in d.items():assert gap>0 and abs(top-y-gap)<.00021
reports=RELEASE/'reports'
lin=readjson(reports/'build03-lineage.json',base['lineage'])
mov=readjson(reports/'build03-eye-moving.json',lin['natural_sha'])
align=readjson(reports/'build03-eye-alignment.json',lin['alignment_sha'])
for item,n in ((mov,30),(align,6)):
    assert item['old']==old['pack']and item['final']==current['pack']
    assert item['phases']==n and not item['control_differences']and item['observed']==983
    assert all(v['pack']in (item['final'],item['old']) for v in item['origin'].values())
assert mov['changed'].keys()==align['changed'].keys()
affected=set(mov['changed']);checked=set(mov['rows'])
assert set(align['rows'])>=checked and len(align['rows'])==1667
assert len(affected)==958 and len(checked)==983
assert not affected-(common|d.keys())
assert common|d.keys()<=checked
assert {r['id']for r in rows if r['cells']}==set(lin['changed_mouths'])<=affected
assert all(not (r['active_count']or r['live_count']or r['near_count']or r['expanded_count']or r['outside_eye'])for r in rows)
measured={r['id']for r in rows}
assert len(measured)==60
oldcert=readjson(TMP/'set08/r01/boundaries.json','a875c0a9bf7ce4c4f95c4eaf23c825800804723a56abacb434df4921b135ae69')
tracks=TMP/'tracks05/r01';small=TMP/'small03/r01'
tr=readjson(tracks/'package.json','73da3269900c11dd184d5abcadfa5c85a47d4ac66f6d5c10e7adcd5d004c9073')
sm=readjson(small/'package.json','a27d70b6c684bf8b3ab7a8853908b26d3fae8a2a82da61333cf18e4a6d308f22')
assert old['pack']==tr['pack']==sm['pack']
full_ids=set(readjson(tracks/'lines/summary.json',tr['summary'])['metrics'])
short=readjson(small/'manifest.json',sm['main'])
assert sha(small/'tracks.jsonl')==short['tracks_sha']
short_ids={z['id']for z in notes(small/'tracks.jsonl')}
silenced=set(oldcert['held_or_unvoiced'])
assert len(full_ids)==35 and len(short_ids)==11 and len(silenced)==14
assert len(full_ids&short_ids)==1
assert full_ids|short_ids|silenced|{'portrait:extra_hiy_003_v167'}==measured
group=Counter()
for uid in align['rows']:
    group[('seven_retested'if uid in measured else 'prior_only')+'_'+('eye_changed'if uid in affected else 'eye_control'if uid in checked else 'outside_cohort')]+=1
result=dict(script=sha(Path(__file__)),source=sha(root/'summary.json'),pack=base['pack'],before=base['before'],paired_tables=h1|h2,
   align=lin['alignment_sha'],moving=lin['natural_sha'],eye_changed=len(affected),eye_control=len(checked-affected),
   mouth_source_equal=True,fragment_equal=True,common_eyes=len(c),common_profiles=len(common),special_profiles=len(d),common_changed=len(common&affected),
   special_changed={k:d[k][-1]for k in sorted(d.keys()&affected)},unpaired_eye_control=sorted(checked-(common|d.keys())),
   min_axis={ax:min(x for x in c if x[3]==ax)for ax in ('horizontal','vertical')},
   seven_new=len(measured),seven_old_only=len(set(align['rows'])-measured),groups=dict(group),all_previous_line_representatives_sampled=True,
   prior_only=dict(lines=tr['utterances'],frames=tr['frames'],weak_replay=sm['frames']),old_masks=sorted(silenced))
cli=argparse.ArgumentParser(description=__doc__);cli.add_argument('--check',action='store_true')
blob=serial(result)
persist(root,{'reuse.json':blob},cli.parse_args().check)
print(digest(blob),dict(group))

