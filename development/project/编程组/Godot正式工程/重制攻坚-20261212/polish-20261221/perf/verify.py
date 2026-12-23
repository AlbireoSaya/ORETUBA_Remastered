"""Verify the two probes and the exact frame that contained each first composition."""
from profile import *
from statistics import median
from collections import Counter
here=h/'r01'
file='formal/portrait_reuse.gd'
m=json.loads((here/'r01.json').read_bytes())
source=base()[file];new=(here/'project'/file).read_bytes()
assert m['scripts'][file]=={'prior':sha(source),'result':sha(new)}
assert new.split(b'static var _live')[0]==source.split(b'static var _live')[0]
assert b'profile()' not in new and b'_perf' not in new
assert b'if _recent.size() > 4:' in new
rows=[];receipt={}
for code,dirname,sub,probe in [('before','before01','before',modify(source.decode())),('after','after01','after',modify(new.decode(),source.decode()))]:
 data=(tmp/'profile'/sub/'project'/file).read_bytes()
 assert probe.encode()==data
 path=tmp.parent/'qa'/dirname/'bench/result.json';j=json.loads(path.read_bytes());assert j['ok'] and not j['errors']and j['all_ages']
 assert j['checks']['finished'] and all(v['hit']for v in j['visits'].values())
 v=j['visits']['ot'];assert v['loaded'] and v['restored']['where']==v['settled']['where']
 p=j['perf'];events=p['events'];assert len(events)==44 and all(e['used']for e in events)
 composed=[e for e in events if 'compose'in e]
 matches=[e for e in events if 'compose' not in e]
 assert len(composed)==4 and len(matches)==40
 assert all(any(e['key']==a['key'] and e['prior']==a['prior'] and e['texture']==a['texture'] for a in composed)for e in matches)
 frames={frame[0]:frame for v0 in j['visits'].values()for frame in v0['draws']}
 samples={}
 for e in composed:
  fr=frames[e['frame']];assert e['at']+e['total']<=fr[1] and e['at']>=fr[1]-fr[2]
  samples[e['key']]=dict(use=e['id'],scene=e['scene'],frame=fr[0],line=fr[3],frame_us=fr[2],read_us=e['read'],join_us=e['join'],total_us=e['total'])
 rows.append(samples)
 receipt[code]=dict(probe=sha(data),bench=sha(path.read_bytes()),package=j['pin'],first=samples,hit_count=len(matches),hit_median_us=median(e['total'] for e in matches),hit_max_us=max(e['total']for e in matches),restore_us=v['restore_return']-v['restore_start'])
 if code=='after':
  comparisons=p['raster']
  assert {c['key']for c in comparisons}==set(samples)
  for c in comparisons:
   assert c['ok'] and c['samples']
   for old_digest,new_digest,a,b,s,t in c['samples']:assert len(old_digest)==64 and old_digest==new_digest and a==b and s==t
  receipt['pixel_equal_pieces']=sum(len(c['samples'])for c in comparisons)
before,after=rows;assert before.keys()==after.keys()
for k in before:
 for key in ['use','scene','line']:assert before[k][key]==after[k][key]
 assert after[k]['total_us']<before[k]['total_us']
receipt['total_us']=[sum(e['total_us']for e in section.values())for section in rows]
receipt['asset_sites_unchanged']=True
receipt['candidate']=sha((here/'r01.json').read_bytes())
receipt['unit']='microsecond'
result=(json.dumps(receipt,indent=2,ensure_ascii=False)+'\n').encode()
put(here/'comparisons.json',result)
print(sha(result),receipt['total_us'],receipt['pixel_equal_pieces'])
print([(code,receipt[code]['hit_median_us'],receipt[code]['hit_max_us'],receipt[code]['restore_us']) for code in ['before','after']])
