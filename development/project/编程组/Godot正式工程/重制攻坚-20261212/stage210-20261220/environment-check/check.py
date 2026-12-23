from pathlib import Path
import sys,json,hashlib,re,struct,collections
from collections import Counter
y=Path(__file__).resolve().parents[2];r=y/'stage210-20261220';j=y/'jump211-20261220';gal=y/'gallery-20261220'
u=Path('临时/Wingless-Stage210-20261220');ju=Path('临时/Wingless-Jump211-20261220');gt=Path('临时/Wingless-Gallery-20261220');tr=Path('临时/Wingless-PortraitReuse-20261220/release2')
def js(q):return json.loads(q.read_bytes())
def sha(q):return hashlib.sha256(q.read_bytes()).hexdigest()
a=js(r/'assessment/audit.json');side=js(gal/'side/audit.json');scope=js(ju/'coverage/scope-r03.json')
fd=Path('成品/我们没有翅膀 重制版/formal_data')
def ot(tag):return js(fd/('presentation-ot-'+tag+'-v1.json'))
def fields(v):return list(v)[:28]if isinstance(v,dict)else [len(v),fields(v[0])if v and isinstance(v[0],dict)else ''] if isinstance(v,list)else type(v).__name__
ch=js(ju/'coverage/chapters-r01.json')

names=['np_r10_presentation','ota_original_stage','ota_stage_ops','ota_stage_background_cross','ot_stage_cg_span','ot_approx_background_effects','ot_background_effects','ot_stage_effects_adapter','ot_approx_transition_adapter','ot_effect_reference_context','ot_lighting_write_capabilities','gallery_recall','player','presentation','presentation_stage']
prefix='formal/'
def code(path):
 wanted={prefix+n+'.gd'for n in names}
 obj={}
 with path.open('rb')as f:
  header=f.read(112);assert header[:4]==b'GDPC'
  f.seek(struct.unpack_from('<Q',header,32)[0])
  for _ in range(struct.unpack('<I',f.read(4))[0]):
   name=f.read(struct.unpack('<I',f.read(4))[0]).rstrip(b'\0').decode()
   off,n,digest,flags=struct.unpack('<QQ16sI',f.read(36))
   if name in wanted:
    ix=f.tell();f.seek(off+112);raw=f.read(n);f.seek(ix)
    assert not flags and hashlib.md5(raw).digest()==digest
    obj[Path(name).stem]=raw
 return obj
now=code(tr/'portrait02/Wingless.pck')
prev=code(ju/'release/jump02/Wingless.pck')

assert sys.flags.isolated and __debug__
assert sha(r/'assessment/audit.json')=='00591799def1af5987f30525e335e962053489344452855c9dceed42e8d76c9d'
assert set(now)==set(prev)==set(names)
def fc(v):
 split=re.split(rb'(?m)^func (\w+)\(',v);return {k.decode():b for k,b in zip(split[1::2],split[2::2])}
def same(script,selected):
 left,right=fc(now[script]),fc(prev[script]);assert all(k in left and left[k]==right[k]for k in selected)
same('ota_original_stage',['_transition','_complete_display','_display_phase','_wait_display','set_effects_enabled','clear','restore'])
for key in ['np_r10_presentation','ot_stage_cg_span','ot_approx_background_effects','gallery_recall','player','presentation','ot_lighting_write_capabilities']:assert now[key]==prev[key]
np=fc(now['np_r10_presentation']);ota=fc(now['ota_original_stage'])
assert b'_flash.color = Color.TRANSPARENT' in np['reset']and b'_clear_captured()'in np['reset']and b'_film.color = Color.TRANSPARENT'in np['reset']
assert b'visual_effects_enabled'in np['_color_effect']and b'_flash.color = Color.TRANSPARENT'in np['_color_effect']
assert b'_job.clear()'in ota['clear']and b'_pages[index] = _blank()'in ota['clear'] and b'milliseconds <= 0.0'in ota['_transition']
targets={v['key']for v in a['scenes']}|{'OT:s04_08a.sob','OT:s03_24.sob'}
assert len(targets)==45 and not targets-set(ch)
ot0={q[3:]for q in targets if q.startswith('OT:')}
items=[(q['scene'],q['id'],q['args']['flag'],q['args']['value'])for q in ot('lighting-writes')['writes']if q['scene']in ot0]
cues=[(s0['scene'],q['id'],q['args']['flag'],q['args']['value'])for s0 in ot('lighting-cues')['scenes']if s0['scene']in ot0 for b0 in s0['before']for q in b0['actions']if q['command']=='ot.source_lighting_write']
assert Counter(items)==Counter(cues)
totals={}
for tag in ['source-visual-program','whole-owner-program','inherited-owner-program','opening-owner-program']:
 seen=Counter()
 for v in ot(tag)['scenes']:
  if v['scene']not in ot0:continue
  for row in v['actions']:
   for op in row['operations']:
    if op['method']not in ['background_effect','stage_visual','transition','transition_wait']:continue
    name=op['args'].get('op',op['method'])
    if op['method']=='stage_visual'and name!='flash':continue
    if op['method']=='background_effect':assert name.encode() in now['ot_approx_background_effects']
    seen[name]+=1
 totals[tag]=dict(seen)
codes=(34,35,91,93,94,97,101)
for n in codes:assert re.search(rb'^\t\t'+str(n).encode()+rb'\s*:',now['ota_original_stage'],re.M)
rx=rb'"origin"\s*:\s*\{[^{}]{0,500}?"site"\s*:\s*(\{[^{}]+\})'
root=fd/'ota-compiled-r01';ota0={};assert side['counts']['OTA']['white']==8
for entry in js(root/'manifest.json')['scenes']:
 if 'OTA:'+entry['scene']not in targets:continue
 payload=(root/entry['file']).read_bytes();assert hashlib.sha256(payload).hexdigest()==entry['sha256']
 numeric=set()
 for site in re.findall(rx,payload):
  off=re.search(rb'"offset"\s*:\s*(\d+)',site);op=re.search(rb'"opcode"\s*:\s*(34|35|91|93|94|97|101)\b',site)
  if off and op:numeric.add((int(off[1]),int(op[1])))
 expected={(q['at'],q['op'])for e in side['cases']if e['scene']==entry['scene']for q in e['trace']if q['op']in codes}
 assert expected<=numeric
 ota0[entry['scene']]=dict(Counter(n for _,n in numeric))
assert len(ota0)==23
trace=[q for e in side['cases']for q in e['trace']]
assert Counter(q['op']for q in trace if q.get('end_black')in [1200,1000])=={97:10,'np.call._FadeScene':2}
assert sum(q['op']=='np.call._Flash'for q in trace)==14
run0=js(gt/'recall/summary-v2.json')['cases'];assert len(run0)==27
for rn in {u0['run']for u0 in run0.values()}:
 h=js(gt/'recall'/rn/'recall/result.json');assert h['ok'] and not h['errors']and h['recall']['masked']
later=js(j/'coverage/summary-r01.json')['outstanding']['later_only_outside_owners']
watch={k:n for k,n in later.items()if k in targets}
pending=[v for k in watch for v in ch[k]['r07_backgrounds']if v['location']=='absent'and not v['default_suppress']and not v['alias_registered']]
assert len(pending)==sum(watch.values())==11 and all(v['rating_hit']for v in pending)
record={'release':js(tr/'portrait02/delta.json')['pck'],'scope':dict(Counter(k.split(':')[0]for k in targets)),'ot_lighting_writes_and_cues':len(items),'ot_separate_views':totals,'ota_unique_control_sites':ota0,'side_original_controls':{'OTA':[8,1,10],'NP':[9,1,14,2]},'reuse_cases':len(run0),'old_late_only_excluded':watch}
p=u/'environment-check/result.json';v=json.dumps(record,ensure_ascii=False,sort_keys=True,indent=2)
if '--save'in sys.argv:
 with p.open('x',encoding='utf8')as f:f.write(v)
if p.exists():assert js(p)==json.loads(v)
print(record['scope'],record['ot_lighting_writes_and_cues'],record['release'],totals['source-visual-program'])
