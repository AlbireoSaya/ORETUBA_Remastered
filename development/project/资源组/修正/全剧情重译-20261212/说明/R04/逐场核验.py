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
scenes=list(E)[42:]
zh={};stats=[];problems=[];old=[];names=[]
sub=list(csv.DictReader(rd(s/'补充.tsv').splitlines(),delimiter='\t'))
assert len(sub)==13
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
  for st,cn in [('コーダイン','科达因'),('フレイムバーズ','火烈鸟'),('グロリアス','GLORIOUS'),('カズ君','阿和君'),('アルバトロス','信天翁大厦'),('隼人君','隼人君'),('チケドン','奇肯多'),('伽楼羅','迦楼罗'),('パル','芳春'),('Ｒ－ウイング','Ｒ翼'),('Ｒ－ウィング','Ｒ翼'),('ヘテロクロミア','异色瞳'),('翔','翔'),('鳳翔','凤翔'),('ガルーダ','伽鲁炟'),('ファルコン','法卢空'),('ハヤブサ','隼'),('ハリュー','哈里'),('ホーク','霍克'),('風見が丘','风见之丘'),('奈落','奈落'),('鷲介','鹫介'),('世界が平和でありますように','愿世界和平'),('小鳩','小鸠'),('亜衣','亚衣'),('森里','森里'),('フレイムバカーズ','火烈傻鸟'),('カンナビス','可娜碧丝'),('ナカダ','仲田'),('ナカタ','中田'),('タナカ','田中'),('ナカノ','中野'),('卒業文集','毕业纪念册'),('恩ティー','恩Ｔ'),('瑠樺','榴桦'),('亜衣ぽん','小亚衣'),('鳳凰寺カケル','凤凰寺翔'),('グローヴ','格罗夫'),('グローブ通り','格罗夫街'),('メンマ','面魔'),('ヤナポリ広場','柳警广场'),('便利屋','万事屋'),('ＬＲさん','ＬＲ先生'),('左右田さん','左右田先生'),('チケドンさん','奇肯多先生'),('御影クリヤ','御影栗谷'),('ハードボイルド','硬汉'),('佐久間君','佐久间君'),('カラオケ','卡拉ＯＫ'),('大輔','大辅'),]:
   if st in q and cn not in y:problems.append((a,k,st,q,y))
  if l['cn'].startswith('<8>'):old.append([name,k,pos,l['cn'][:4],q[:8],'原 TOB 和日文 jp 无此串，保留旧译前缀供技术核验'])
  if l['speaker_jp']: names.append([name,k,pos,l['speaker_jp'],{'声':'声音','女芸人':'女谐星'}.get(l['speaker_jp'],l['speaker']),l['voice']])
 for g in sub:
  if g['script']==name:
   p=int(g['id'].split(':')[1]);q=g['jp'].replace(r'\n','\n').encode('cp932');assert v[p:p+len(q)]==q
 stats.append([name,len(x),sum(not h['jp']for h in u),sum(h['kind']=='title'for h in u),sum(bool(h['voice'])for h in u),max(map(len,w)),sha(f),sha(orig),sha(raw)])
def line(a,k):return zh[a][k-1]
assert all('胸垫' in line('13a',i) for i in [210,212,213])
assert '大姐' in line('13a',210) and '小——姐' in line('13a',212) and '小亚衣' in line('13a',213)
assert '想做好事就得趁早' in line('14a',14)
assert '山本' in line('14a',48) and line('14a',94).count('中田')==2 and '中田' in line('14a',95)
assert '柳警广场' in line('14b',40)
assert all('还挺松软' in line('15a',i)for i in [22,23,25,26,27,31,111,119])
assert '还没开门呢' in line('15a',78)
assert '那当然行啊' in line('16a',79)
assert '阿和君' in line('16b',7)
assert line('16c',22)==line('16c',67) and line('16c',22)[:-2]==line('16c',178)[:-2]
assert '请她吃' in line('16c',141) and '我请她吃' in line('16c',143)
assert '柳警广场' in line('17a',46) and '柳警广场' in line('17b',4) and '柳警广场'in line('17c',2)
assert '面魔' in line('17c',82) and all('香田亚衣的汉子' in line('17c',i) for i in [190,195])
assert all('没天理呀喂' in line(a,i)for a,i in [('15a',88),('17c',165),('17c',196)])
assert '阿和君，你别忘了，隼人可是我男朋友' in line('18a',98)
assert '别的姑娘'in line('18a',152)
assert '火烈傻鸟' in line('19a',87) and '自己让一步' in line('19a',126)
assert '亚衣' in line('19a',144) and '亚衣' in line('19a',148)
assert line('19a',135).startswith(line('19a',147)) and line('20a',47).startswith(line('19a',147))
assert '《仰仗师恩》' in line('20a',13)and '《萤之光》' in line('20a',13) and '给你送便当' in line('20a',41)
assert '可奈' in sub[-1]['jp'] and '可菜' in sub[-1]['cn'] and '青春片' in line('20a',97)
assert all(x['cn'].count(r'\n')==x['jp'].count(r'\n')for x in sub)
assert '亚衣酱' in line('20a',57) and '德拉库拉的德拉' in line('16c',14) and '十元硬币那么一块' in line('19a',90)
assert '嫩得发青' in line('15a',104) and '最合脚的尺码'in line('16c',105) and '你家跟阿姨' in line('18a',93)
assert '以前跟鹰志同过班' in line('19a',50) and '还上着课'in line('19a',78) and line('19a',104).count('前辈')==2 and '你冷不防'in line('19a',139)
for h in problems:print(*h)
assert not problems
for name,head,lines in [('逐场校验','script slots null title voice maxlen cn_sha256 jp_sha256 tob_sha256',stats),('旧译专有前缀','script seq offset legacy_prefix jp_start note',old),('名框','script seq offset speaker_jp display voice',names)]:
 f=s/(batch+name+'.tsv');buf='\t'.join(head.split())+'\n'+''.join('\t'.join(map(str,r))+'\n'for r in lines)
 if '--freeze' in sys.argv:
  if f.exists():assert rd(f)==buf
  else:f.write_text(buf,'utf-8',newline='\n')
print('instances',len(scenes),'slots/blank/title/voice',*[sum(r[n]for r in stats)for n in range(1,5)],'legacy_prefix',len(old),'names',len(names),'review',len(problems),'baseline',sha(e))
