from pathlib import Path as P
import json,csv,hashlib,re,sys
s=P(__file__).resolve().parent; d=s.parents[1]; t=d/'译稿/otr'
root=next(a for a in s.parents if (a/'Galgame.md').exists())
z=root/'临时/全剧情重译资料-20261211-r01';j=z/'01_日文原稿/OTR';e=z/'02_工程双语与成品对照/项目六源双语/scene_otr.jsonl'
rd=lambda f:f.read_text('utf-8-sig')
js=lambda f:[json.loads(x)for x in rd(f).splitlines()]
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
E={x['script'][5:]:x for x in js(e) if x['script'].startswith('s03c_')}
E={x['script'][5:]:x for x in js(e) if x['script'].startswith('s03c_')}; J=lambda a:js(j/('s03c_'+a+'.jsonl')); R=lambda a:json.loads(rd(P('临时/r-full-scene-bundles-20261028-01/bundles/s03c_'+a+'/records.json')))['records'];
g=z/'02_工程双语与成品对照/项目原位与路线/正文对位/原场增量.jsonl';A={x['scene'][5:-4]:x for x in js(g) if x['scene'][5:-4]in list(E)[13:24]};O=lambda a:js(z/f"01_日文原稿/OT/s03c_{a}.jsonl");
import csv,collections
sm={l['script'][5:]:l for l in csv.DictReader(rd(s/'补充.tsv').splitlines(),delimiter='\t')if 'op127' in l['note']}
def amap(a):
 u={r['seq']:r for r in O(a)}
 paths=[(a,len(J(a))),(a,1)]+[(a,i+1)for i,x in enumerate(J(a)) if x['jp'] and x['kind']!='title']
 if a=='04b':paths.extend([('04b1',i)for i in range(2,65)])
 assert len(paths)==len(A[a]['rows'])
 for (b1,k),r in zip(paths,A[a]['rows']):
  row=u[r['seq']];o=row['jp'];jap=J(b1)[k-1];q=sm[a]['jp'] if k==1 else jap['jp']
  cn=sm[a]['cn']if k==1 else rd(t/f's03c_{b1}.txt').splitlines()[k-1]
  yield r,row,b1,k,o,jap,q,cn
import io
fix={
 ('02f',54):'“噗哈哈！皇帝，这玩意儿真够劲，俺眼前都出现成田酱的幻觉了哟～！”',
 ('04b',1):'翔的噩梦（Ｃ）／黑色的暗火（Ｃ）／失恋',
 ('04b',3):sm['04b']['cn']+'随后，隼人在街上和亚衣说了几句话，可是……',
 ('04b',1279):'亚衣出乎意料地爽快，点了点头。说实话，俺松了口气。'}
variant={('03b',445):('意地らしい','いじらしい','用字不同，都是体贴得让人心疼'),('03b',565):('Ｒ－ウイング','Ｒ－ウィング','组织名异写，均为Ｒ翼'),('03b',775):('｣','」','半角闭引，中文收束同位'),('03c',675):('なんか','何か','疑问词假名与汉字，指双方说法错位'),('03e',11):('さんしー','さん、しー','OT 数操相连，R 三四间添顿号'),('04a',353):('いつもに増して','いつにも増して','两版均比平常轻'),('04b',363):('羽田鷹志','羽田タカシ','写形不同，均是被照看的羽田鹰志本人'),('04c',211):('そのまままに','そのままに','OT 原有衍字，头没动，视线移开')}
data=[];logs=[];extras=[];sources={};split=[]
attrs={(i['scene'][5:-4],i['seq']):i for i in js(g.parent/'OT增量台词附属.jsonl')if i['scene'][5:-4] in A}
assert len(A)==10
sig=lambda w:hashlib.sha256(w).hexdigest()
def source(u,h):
 if u not in sources:
  v=(root/u).read_bytes();assert sig(v)==h;sources[u]=v
 return sources[u]
for a,x in A.items():
 v=source(x['original']['file'],x['original']['sha256']); chunks={sig(r[i:]):r[i:] for r in v.split(b'\0') for i in (0,1,2) if len(r)>i}
 start=len(data);fcount=ctrl=ending=0
 for r,row,b1,k,o,p,q,cn in amap(a):
  seq=r['seq'];assert row['pc']==r['source_address'] and row['index']==r['index']
  u=r if 'file' in r else x; obj=source(u['file'],u['file_sha256']); raw=obj[r['offset']:r['offset']+r['length']]
  assert sig(raw)==r['sha256'];ld=json.loads(raw)
  assert ld['seq']==seq and ld['addr']==row['pc'] and ld['idx']==row['index']
  assert o.encode('cp932') in chunks[r['source_raw_sha256']]
  assert ld.get('jp',ld.get('body','').removesuffix('$'))==o.removesuffix('$')
  pref='<8>\\' if o.startswith('<8>\\') else '';end='$' if o.endswith('$')else ''
  cleaned=o.removeprefix(pref).removesuffix(end)
  key=(a,seq);desc=[];target=k
  if k==1:
   target=sm[a]['id'];desc=['回访简介独立原位，不播入首槽']
  elif r['kind']=='title':desc=['标题同文，按 OT 原后缀']
  elif a!=b1:desc=['同文指向 s03c_'+b1+'，OT 自然续行，无选择']
  else:desc=['正文同文']
  if key in [('03c',52),('03c',60)]:
   byte_string=chunks[r['source_raw_sha256']]
   sp,vi=byte_string.decode('cp932').split('$&')[0].removeprefix('#').split('\\')
   attr=attrs[key]
   assert sp==p['speaker_jp']==attr['speaker_jp'] and vi==p['voice']==attr['voice']['voice_id']
   assert byte_string.startswith(bytes.fromhex('23834e835c')) and row['speaker_jp']=='ク�'
   split.append(['s03c_'+a,seq,row['id'],v.index(byte_string),byte_string[:23].hex(),sp,attr['speaker_cn'],vi,b1,k,'据原 SOB 和 OT增量台词附属，勿套 01 单字节误拆'])
   desc+=['名框与声轨由 SOB 和 OT增量台词附属核回']
  else:
   assert row['speaker_jp']==p['speaker_jp']
   if key!=('02f',54):assert row['voice']==p['voice']
  if key in fix:
   assert cleaned!=q
   cn=fix[key]
   if key==('02f',54):
    assert p['voice']!=row['voice']
    desc=['OT 保留未指明的“这玩意儿”，声轨 '+row['voice']+'，R 版改作酒 '+p['voice']];fcount+=1
   elif seq==1:
    assert cleaned==q+'／失恋';desc=['OT 标题含第三节失恋，R 拆出另一题名']
   elif seq==3:
    assert cleaned==q+'その後、隼人は街で亜衣と話をするが……。';desc=['OT 回访末多街头亚衣句，按 OT 全文，不用 R 版 04b1 详述']
   else:
    assert cleaned.replace('亜衣','香田')==q;desc=['指向 s03c_04b1，OT 用名字亚衣，R 用姓香田']
  elif key in variant:
   left,right,note=variant[key];assert cleaned!=q and cleaned.replace(left,right)==q,(key,cleaned,q)
   desc=[note]
   if key==('03e',11):cn=cn.replace('三，四','三四')
  else:assert cleaned==q,(a,seq,cleaned,q)
  if 'file'in r:desc+=['原文包旁白，text_field=body']
  if pref:cn=pref+cn;ctrl+=1;desc+=['保留原 OT 前缀']
  if end:ending+=1;desc+=['原尾 $ 由指令层保留']
  assert cn and cn.count('“')==cn.count('”') and not re.search('[ぁ-ヿ]',cn)
  data.append(['s03c_'+a,seq,row['id'],target,cn,'，'.join(desc)])
  if key in fix or cleaned!=q or 'file' in r:extras.append(['s03c_'+a,seq,row['id'],b1,k,row['voice'],p['voice'],o,q,cn])
 logs.append(['s03c_'+a,len(data)-start,fcount,ctrl,ending,x['original']['sha256'],sha(z/f'01_日文原稿/OT/s03c_{a}.jsonl')])
assert len(data)==1715 and len({tuple(y[:3])for y in data})==1715
assert len(split)==2
for nm,head,items in [('OT名框声轨拆分','script|原OT seq|id|sob_str_offset|raw_prefix_hex|speaker_jp|speaker_cn|voice_id|otr_script_suffix|otr_seq|说明',split),('OT增量','script|原OT seq|id|otr_seq|cn|处理说明',data),('OT增量异文及特殊行','script|原OT seq|id|otr_script_suffix|otr_seq|ot_voice|otr_voice|ot_jp|otr_jp|cn',extras),('OT增量校验','script|rows|voice_variants|prefix|terminal_dollar|sob_sha256|ot_jp_sha256',logs)]:
 buf=io.StringIO();out=csv.writer(buf,delimiter='\t',lineterminator='\n');out.writerow(head.split('|'));out.writerows(items)
 f=s/(nm+'.tsv')
 if f.exists():assert rd(f)==buf.getvalue()
 else:f.write_text(buf.getvalue(),encoding='utf-8',newline='\n')
 print(nm,len(items),sha(f))
print('matched OT row, source blob, address, seq, raw sha and R speaker for all rows',*[sum(g[k]for g in logs)for k in range(1,5)],'index',sha(g))

