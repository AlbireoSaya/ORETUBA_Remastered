import csv,json,hashlib
from pathlib import Path as P
s=P(__file__).resolve().parent
d=s.parents[1]
t=d/'译稿/otr'
z=next(a for a in s.parents if (a/'Galgame.md').exists())/'临时/全剧情重译资料-20261211-r01'
a='s03c_01d2'
r=z/'04_原脚本与旧译索引/OTR'
read=lambda f:f.read_text('utf-8-sig')
readj=lambda f:[json.loads(l) for l in read(f).splitlines()]
raw=(r/f'原脚本/{a}.tob').read_bytes()
rec=json.loads(read(r/f'亚衣线独立对照/{a}_原版指令记录.json'))
assert rec['record_count']==103 and rec['parse_status']=='lossless_structural'
assert hashlib.sha256(raw).hexdigest()=='4288593096d2fae9e3913436c4f50a8a79a691b71f120cc8af8546653aa2abd3'
rows=rec['records']
jp=readj(z/f'01_日文原稿/OTR/{a}.jsonl')
eng=next(k for k in readj(z/'02_工程双语与成品对照/项目六源双语/scene_otr.jsonl') if k['script']==a)['lines']
cn=read(t/(a+'.txt')).splitlines()
assert len(cn)==len(eng)==len(jp)==24
prod=json.loads(read(z/'02_工程双语与成品对照/Windows成品/formal_data/执行稿/r07/scenes/OTR-080575f3464bf37c3096.json'))
assert [u['id'] for u in prod['steps'] if u['kind']=='line']==['site-line-2140']
mapping=[]
for i,r in enumerate(rows):
 if r['opcode']!=16:continue
 o=rows[i-1]; assert o['opcode']==12 and o['end']==r['start']
 k=o['items'][0]['value'];u=jp[k]; e=eng[k];begin=u['offset']
 assert u['index']==e['index']==k==len(mapping)+1 and e['seq']==k+1
 assert raw[begin:o['start']].decode('cp932')==u['jp']==e['jp']
 prev=rows[i-2];speaker=voice=arm=''
 if prev['opcode']==25:
  assert prev['end']==begin
  arm=prev['start'];speaker,voice=[x['text'] for x in prev['items']]
 assert speaker==u['speaker_jp']==e['speaker_jp'] and voice==u['voice']==e['voice']
 assert o['condition']['kind']==r['condition']['kind']=='always'
 mapping.append(['otr',a,k+1,k,arm,begin,o['start'],r['start'],r['end'],speaker,voice,u['jp'],cn[k],'site-line-2140' if r['start']==2140 else ''])
assert len(mapping)==22 and mapping[-1][8]==3834
out=s/'拒绝支22次显示.tsv'
import io
buf=io.StringIO();w=csv.writer(buf,delimiter='\t',lineterminator='\n')
w.writerow('source script seq index op25 literal op12 op16 resume speaker_jp voice jp cn existing_r07'.split())
w.writerows(mapping)
if out.exists():assert read(out)==buf.getvalue()
else:out.write_text(buf.getvalue(),encoding='utf-8',newline='\n')
print(len(mapping),'display waits,',sum(bool(x[10]) for x in mapping),'voices, sha256',hashlib.sha256(out.read_bytes()).hexdigest())
