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
K=list(E)[42:]
def save(n,h,r):
 out=io.StringIO();w=csv.writer(out,delimiter='\t',lineterminator='\n');w.writerow(h.split());w.writerows(r)
 p=s/(n+'.tsv')
 if p.exists():assert rd(p)==out.getvalue()
 else:p.write_text(out.getvalue(),'utf-8',newline='\n')
 print(p.name,len(r))
n=[];sites=[]
for a in K:
 q=R(a);p=J(a);ms=[l for l in q if l['opcode']==12]
 assert len(ms)==sum(l['kind']!='title' for l in p) and [l['items'][0]['value']for l in ms]==list(range(len(ms)))
 raw=(z/f'04_原脚本与旧译索引/OTR/原脚本/s03c_{a}.tob').read_bytes()
 for r in q:
  assert hashlib.sha256(raw[r['start']:r['end']]).hexdigest()==r['raw_sha256'],(a,r['start'])
 for k,m in enumerate(ms[1:],2):
  x=p[k-1];prev=q[m['ordinal']-1];end=q[m['ordinal']+1]
  assert end['opcode']==16 and m['condition']['kind']==end['condition']['kind']=='always'
  name,voice=[v['text']for v in prev['items']]if prev['opcode']==25 else ('','')
  assert [name,voice]==[x['speaker_jp'],x['voice']],(a,k)
  sites.append(['s03c_'+a,k,prev['start'] if name else '',x['offset'],m['start'],end['start'],end['end'],name,voice])
 assert len(ms)-1==sum(x['opcode']==16 for x in q)
 titles=[l for l in q if l['opcode']==18]
 assert [l['items'][0]['text']for l in titles]==[l['jp']for l in p if l['kind']=='title']
 jmp=[l for l in q if l['opcode']==8 and l['items'][-1]['text']]
 for l in jmp:
  assert len(titles)==len(jmp)==1 and l['condition']['kind']=='always'
  mark=''
  n.append(['s03c_'+a,ms[0]['start'],ms[-1]['start'],len(ms),next(l['start']for l in q if l['opcode']==127),mark,','.join(str(m['start']) for m in titles),l['start'],l['items'][-1]['text'],'直达'])
save('首槽标题与转场','script op12_0 op12_last op12_count op127 title_gate op18 op8 next branch',n)

assert len(sites)==1972 and sum(bool(r[-1])for r in sites)==639 and sum(bool(r[-2])for r in sites)==1134
save('显示等待与恢复','script seq op25 literal op12 op16 resume speaker_jp voice',sites)
for u,v in zip(n,n[1:]):assert u[-2].lower()==v[0]
assert n[-1][-2]=='S03_23A'
p=[]
for a in K:
 for k,(x,c,y)in enumerate(zip(J(a),E[a]['lines'],rd(t/f's03c_{a}.txt').splitlines()),1):
  if re.search('ナカ[タダノ]|タナカ|ヤマモト|中田|可菜ちゃん|亜衣ちゃん|亜衣ぽん|コーダアイルド|ハードボイルド|ありえんてぃー|カズ君|フレイムバカーズ|佐久間君|御影クリヤ|ＬＲさん|ＬＲさーん|チケドンさん|左右田さん|パルっ玉|便利屋|ヤナポリ広場',x['jp']):
   p.append(['s03c_'+a,k,x['offset'],x['voice'],x['speaker_jp'],x['jp'],y])
save('专名与口误','script seq offset voice name jp cn',p)
o=js(z/'01_日文原稿/OTV/S03C_20A.jsonl')
a=next(l for l in o if l['id']=='Task100:Text:1')
b=next(l['items'][-1]['text']for l in R('20a') if l['opcode']==127)
assert a['jp'].replace(r'\n','')==b.replace('\n','').replace('可奈','可菜')
assert J('13a')[32]['speaker_jp']=='女生徒'and J('13a')[37]['speaker_jp']=='亜衣'
assert [x['voice'] for x in J('16c')if x['jp'].startswith('「いや、今回は喋るぞ')]==['MEN5018A','MEN5018B','MEN5018C']
assert [(a,k)for a in E for k,r in enumerate(J(a),1) if r['speaker_jp']=='隼人' and '亜衣' in r['jp']]==[('19a',144),('19a',148)]
