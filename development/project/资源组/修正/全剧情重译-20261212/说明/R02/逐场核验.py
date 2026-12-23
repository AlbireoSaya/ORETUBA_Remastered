from pathlib import Path as P
import json,csv,hashlib,re,sys
s=P(__file__).resolve().parent; d=s.parents[1]; t=d/'译稿/otr'
root=next(a for a in s.parents if (a/'Galgame.md').exists())
z=root/'临时/全剧情重译资料-20261211-r01';j=z/'01_日文原稿/OTR';e=z/'02_工程双语与成品对照/项目六源双语/scene_otr.jsonl'
rd=lambda f:f.read_text('utf-8-sig')
js=lambda f:[json.loads(x)for x in rd(f).splitlines()]
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
E={x['script'][5:]:x for x in js(e) if x['script'].startswith('s03c_')}
batch='完整'
scenes=list(E)[13:24]
zh={};stats=[];problems=[];old=[];names=[]
sub=list(csv.DictReader(rd(s/'补充.tsv').splitlines(),delimiter='\t'))
assert len(sub)==11
for a in scenes:
 name='s03c_'+a;orig=j/(name+'.jsonl'); raw=z/('04_原脚本与旧译索引/OTR/原脚本/'+name+'.tob');v=raw.read_bytes()
 f=t/(name+'.txt');u=js(orig);x=E[a]['lines'];w=zh[a]=rd(f).splitlines()
 assert len(u)==len(x)==len(w),(a,len(u),len(x),len(w))
 for k,(h,l,y) in enumerate(zip(u,x,w),1):
  q=h['jp'];pos=h['offset'];assert q==l['jp'] and l['seq']==k and bool(q)==bool(y) and l['speaker_jp']==h['speaker_jp'] and l['voice']==h['voice'],(a,k)
  if q:assert v[pos:pos+len(q.encode('cp932'))].decode('cp932')==q,(a,k,pos)
  if q.startswith(('「','“'))!=y.startswith('“') or q.endswith(('」','”'))!=y.endswith('”') or any(y.count(p)!=y.replace('ｔ’ｓ','ｔｓ').count(r)for p,r in ['“”','‘’','（）','《》']) or (re.search(r'[\u3040-\u30ff\u3000「」『』!?,.\t]|(?<!—)—(?!—)|(?<!…)…(?!…)',y) and y not in ('…','………')) or y!=y.strip():problems.append((a,k,'标点',y))
  assert y.count('♪')==q.count('♪'),(a,k)
  if y.count('～')!=q.count('～')+q.count('〜'):problems.append((a,k,'拖音',q,y))
  if re.search(r'[<>\\\n\[\]{}$%]',q+y):problems.append((a,k,'控制符',q,y))
  for st,cn in [('コーダイン','科达因'),('フレイムバーズ','火烈鸟'),('グロリアス','GLORIOUS'),('カズ君','阿和君'),('アルバトロス','信天翁大厦'),('隼人君','隼人君'),('チケドン','奇肯多'),('伽楼羅','迦楼罗'),('パル','芳春'),('Ｒ－ウイング','Ｒ翼'),('Ｒ－ウィング','Ｒ翼'),('ヘテロクロミア','异色瞳'),('翔','翔'),('鳳翔','凤翔'),('ガルーダ','伽鲁炟'),('フレイムバーズ','火烈鸟'),('ファルコン','法卢空'),('ハヤブサ','隼'),('ハリュー','哈里'),('ホーク','霍克'),('風見が丘','风见之丘'),('奈落','奈落'),('鷲介','鹫介'),('世界が平和でありますように','愿世界和平'),('小鳩','小鸠'),('亜衣','亚衣'),('森里','森里'),('グローヴ','格罗夫')]:
   if st in q and cn not in y:problems.append((a,k,st,q,y))
  if l['cn'].startswith('<8>'):old.append([name,k,pos,l['cn'][:4],q[:8],'原 TOB 和日文 jp 无此串，保留旧译前缀供技术核验'])
  if l['speaker_jp']: names.append([name,k,pos,l['speaker_jp'],l['speaker'] if l['speaker_jp']!='声' else '声音',l['voice']])
 for g in sub:
  if g['script']==name:
   p=int(g['id'].split(':')[1]);q=g['jp'].encode('cp932');assert v[p:p+len(q)]==q
 stats.append([name,len(x),sum(not h['jp']for h in u),sum(h['kind']=='title'for h in u),sum(bool(h['voice'])for h in u),max(map(len,w)),sha(f),sha(orig),sha(raw)])
assert zh['03b'][242]==zh['03b'][244]==zh['03b'][246]
assert zh['03b'][194]==zh['04b'][165] and zh['03b'][196]==zh['04b'][170]
assert '一块儿犯傻的朋友' in zh['04b1'][37]
assert zh['04c'][139:142]==['“所以，俺想好了。俺要退出。”','“退出？什么意思？”','“就是俺要消失。”']
assert '舅舅' in zh['04c'][11] and '安静点干活' in zh['05a'][6]
assert '伽鲁炟' in zh['03b'][216] and '伊丹迦楼罗' in zh['03b'][216] and '信天翁大厦' in zh['03b'][84]
assert '挺软的' in zh['04b1'][61] and '《冲吧，青春》' in zh['03b'][262] and '《冲吧，青春》' in zh['05a'][53]
assert all('论坛' in zh[a][k-1] for a,k in [('02f',81),('03b',173),('05a',32)])
assert '万事屋'in zh['05a'][24] and '戳眼和平手势'in zh['02f'][128]
assert '分离性身份障碍' in zh['04b'][76] and '这个被一群' in zh['04b'][90] and '从没放过我一刻'in zh['04b'][92]
assert '想揍我' in zh['04b'][168] and '想宰了我' in zh['04b'][172] and '身下'in zh['04b'][177]
for h in problems:print(*h)
assert not problems
for name,head,lines in [('逐场校验','script slots null title voice maxlen cn_sha256 jp_sha256 tob_sha256',stats),('旧译专有前缀','script seq offset legacy_prefix jp_start note',old),('名框','script seq offset speaker_jp display voice',names)]:
 f=s/(batch+name+'.tsv');buf='\t'.join(head.split())+'\n'+''.join('\t'.join(map(str,r))+'\n'for r in lines)
 if '--freeze' in sys.argv:
  if f.exists():assert rd(f)==buf
  else:f.write_text(buf,'utf-8',newline='\n')
print('instances',len(scenes),'slots/blank/title/voice',*[sum(r[n]for r in stats)for n in range(1,5)],'legacy_prefix',len(old),'names',len(names),'review',len(problems),'baseline',sha(e))
