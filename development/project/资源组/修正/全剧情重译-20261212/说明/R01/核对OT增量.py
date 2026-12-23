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
g=z/'02_工程双语与成品对照/项目原位与路线/正文对位/原场增量.jsonl';A={x['scene'][5:-4]:x for x in js(g) if x['scene'][5:-4]in list(E)[:13]};O=lambda a:js(z/f"01_日文原稿/OT/s03c_{a}.jsonl");
import csv,collections
sm={l['script'][5:]:l for l in csv.DictReader(rd(s/'补充.tsv').splitlines(),delimiter='\t')if 'op127' in l['note']}
def amap(a):
 u={r['seq']:r for r in O(a)}
 paths=[(a,len(J(a))),(a,1)]+[(a,i+1)for i,x in enumerate(J(a)) if x['jp'] and x['kind']!='title']
 if a=='01d':paths.extend([('01d1',i)for i in range(2,28)])
 assert len(paths)==len(A[a]['rows'])
 for (b1,k),r in zip(paths,A[a]['rows']):
  row=u[r['seq']];o=row['jp'];jap=J(b1)[k-1];q=sm[a]['jp'] if k==1 else jap['jp']
  cn=sm[a]['cn']if k==1 else rd(t/f's03c_{b1}.txt').splitlines()[k-1]
  yield r,row,b1,k,o,jap,q,cn
import io
fix={
 ('02b',63):'“噗哈！真他妈没劲啊～要俺说，戈梅跟戴特里一让人管起来，钻法律空子那一类就算完了。往后还有那么阵子，梅奇啊、艾斯啊，倒也能凑合，现在连那些都不行了吧。”',
 ('02b',69):'“要俺说啊，管它合法不合法，反正化学合成那一路都到头喽。如今市面上的‘小叉’，尽是些光让人亢奋、半点快感都没有的冰毒丸子。Ｌ的货也少了，迷幻那一套早不时兴了。”',
 ('02b',260):'“哎，一不小心吃进嘴里，是会看见些幻觉之类的，可既然是一不小心吃进嘴里的，那也定不了你的罪嘛，嘿嘿嘿。”',
 ('02d',251):'“一二三四嚯！萝莉萝莉萝——莉，孤零零的萝——莉！那小子装酷，其实迷萝莉，带着小女娃走夜路！世界三大萝莉贤人！卡罗尔、纳博科夫、八木隼人！卡罗尔、纳博科夫、八木隼——”'}
data=[];logs=[];extras=[];sources={}
assert len(A)==11
sig=lambda w:hashlib.sha256(w).hexdigest()
def source(u,h):
 if u not in sources:
  v=(root/u).read_bytes();assert sig(v)==h;sources[u]=v
 return sources[u]
for a,x in A.items():
 v=source(x['original']['file'],x['original']['sha256']); chunks={sig(r):r for r in v.split(b'\0')}
 start=len(data);fcount=ctrl=ending=0
 for r,row,b1,k,o,p,q,cn in amap(a):
  seq=r['seq'];assert row['pc']==r['source_address'] and row['index']==r['index'] and row['speaker_jp']==p['speaker_jp']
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
  if key in fix:
   assert cleaned!=q and p['voice']!=row['voice']
   cn=fix[key];desc=['OT 异文独译，保留 '+row['voice']+'，勿换成 '+p['voice']];fcount+=1
  else:
   assert p['voice']==row['voice']
   if key==('01d',163):
    assert cleaned+'」'==q;desc=['OT 原字节缺闭引，按语义补齐中文右引号']
   elif key==('02d',116):
    assert cleaned.replace('意地らしい','いじらしい')==q;desc=['意地らしい与假名同义，关爱语气']
   else:assert cleaned==q,(a,seq,cleaned,q)
  if 'file'in r:desc+=['原文包旁白，text_field=body']
  if pref:cn=pref+cn;ctrl+=1;desc+=['保留原 OT 前缀']
  if end:ending+=1;desc+=['原尾 $ 由指令层保留']
  assert cn and cn.count('“')==cn.count('”') and not re.search('[ぁ-ヿ]',cn)
  data.append(['s03c_'+a,seq,row['id'],target,cn,'，'.join(desc)])
  if key in fix or cleaned!=q or 'file' in r:extras.append(['s03c_'+a,seq,row['id'],b1,k,row['voice'],p['voice'],o,q,cn])
 logs.append(['s03c_'+a,len(data)-start,fcount,ctrl,ending,x['original']['sha256'],sha(z/f'01_日文原稿/OT/s03c_{a}.jsonl')])
assert len(data)==1196 and len({tuple(y[:3])for y in data})==1196
for nm,head,items in [('OT增量','script|原OT seq|id|otr_seq|cn|处理说明',data),('OT增量异文及特殊行','script|原OT seq|id|otr_script_suffix|otr_seq|ot_voice|otr_voice|ot_jp|otr_jp|cn',extras),('OT增量校验','script|rows|voice_variants|prefix|terminal_dollar|sob_sha256|ot_jp_sha256',logs)]:
 buf=io.StringIO();out=csv.writer(buf,delimiter='\t',lineterminator='\n');out.writerow(head.split('|'));out.writerows(items)
 f=s/(nm+'.tsv')
 if f.exists():assert rd(f)==buf.getvalue()
 else:f.write_text(buf.getvalue(),encoding='utf-8',newline='\n')
 print(nm,len(items),sha(f))
print('matched OT row, source blob, address, seq, raw sha and R speaker for all rows',*[sum(g[k]for g in logs)for k in range(1,5)],'index',sha(g))
