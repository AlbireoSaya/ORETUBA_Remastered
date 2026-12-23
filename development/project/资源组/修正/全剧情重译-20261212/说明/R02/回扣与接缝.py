from pathlib import Path as P
import json,csv,hashlib,re,sys
s=P(__file__).resolve().parent; d=s.parents[1]; t=d/'译稿/otr'
root=next(a for a in s.parents if (a/'Galgame.md').exists())
z=root/'临时/全剧情重译资料-20261211-r01';j=z/'01_日文原稿/OTR';e=z/'02_工程双语与成品对照/项目六源双语/scene_otr.jsonl'
rd=lambda f:f.read_text('utf-8-sig')
js=lambda f:[json.loads(x)for x in rd(f).splitlines()]
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
E={x['script'][5:]:x for x in js(e) if x['script'].startswith('s03c_')}

from collections import defaultdict,Counter
import difflib,io
J=lambda a:js(j/('s03c_'+a+'.jsonl'))
R=lambda a:json.loads(rd(root/'临时/r-full-scene-bundles-20261028-01/bundles'/('s03c_'+a)/'records.json'))['records']
K=list(E)[13:24]
def save(n,h,r):
 out=io.StringIO();w=csv.writer(out,delimiter='\t',lineterminator='\n');w.writerow(h.split());w.writerows(r)
 p=s/(n+'.tsv')
 if p.exists():assert rd(p)==out.getvalue()
 else:p.write_text(out.getvalue(),'utf-8',newline='\n')
 print(p.name,len(r))
a0=next(v for v in R('02b') if v['start']==30522)['condition']['raw_hex']
assert a0==next(v for v in R('04b') if v['start']==54784)['condition']['raw_hex']
n=[]
for a in K:
 q=R(a);p=J(a);ms=[l for l in q if l['opcode']==12]
 assert len(ms)==sum(l['kind']!='title' for l in p) and [l['items'][0]['value']for l in ms]==list(range(len(ms)))
 titles=[l for l in q if l['opcode']==18]
 assert [l['items'][0]['text']for l in titles]==[l['jp']for l in p if l['kind']=='title']
 jmp=[l for l in q if l['opcode']==8 and l['items'][-1]['text']]
 for l in jmp:
  mark='' if len(titles)==1 else 'G766 @'+str(next(m['start']for m in q if m['opcode']==0 and m['condition']['raw_hex']=='fe02000000000000'))
  n.append(['s03c_'+a,ms[0]['start'],ms[-1]['start'],len(ms),next(l['start']for l in q if l['opcode']==127),mark,','.join(str(m['start']) for m in titles),l['start'],l['items'][-1]['text'],'G718＝0'if l['condition']['raw_hex']==a0 else '前支未取'if len(jmp)>1 else '直达'])
save('首槽标题与转场','script op12_0 op12_last op12_count op127 title_gate op18 op8 next branch',n)
clean=lambda v:v.removeprefix('<8>\\').removesuffix('$')
q=[]
for y in sorted((z/'01_日文原稿/OT').glob('s0[34]_*.jsonl')):
 oo=[x for x in js(y)if x.get('jp') and x['kind']in ('dialogue','narration','other')and re.search('[ぁ-ヿ一-龥！？……]',x['jp'])]
 if not oo:continue
 op=[clean(x['jp'])for x in oo]
 for a in K:
  rr=J(a)
  for p,m,k in difflib.SequenceMatcher(None,op,[i['jp']for i in rr],autojunk=False).get_matching_blocks():
   if k<3: continue
   for i in range(k):
    x=oo[p+i];h=rr[m+i]
    q.append([y.stem,x['seq'],x['id'],'s03c_'+a,m+i+1,x['voice'],h['voice'],k,hashlib.sha256(h['jp'].encode()).hexdigest()[:16]])
save('另场同段对读','ot_script ot_seq id otr_script otr_seq ot_voice otr_voice run jp_sha16',q)
print(Counter(x[0]for x in q))

