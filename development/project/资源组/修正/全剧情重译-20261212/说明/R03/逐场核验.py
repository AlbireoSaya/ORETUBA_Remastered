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
scenes=list(E)[24:42]
zh={};stats=[];problems=[];old=[];names=[]
sub=list(csv.DictReader(rd(s/'补充.tsv').splitlines(),delimiter='\t'))
assert len(sub)==18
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
  for st,cn in [('コーダイン','科达因'),('フレイムバーズ','火烈鸟'),('グロリアス','GLORIOUS'),('カズ君','阿和君'),('アルバトロス','信天翁大厦'),('隼人君','隼人君'),('チケドン','奇肯多'),('伽楼羅','迦楼罗'),('パル','芳春'),('Ｒ－ウイング','Ｒ翼'),('Ｒ－ウィング','Ｒ翼'),('ヘテロクロミア','异色瞳'),('翔','翔'),('鳳翔','凤翔'),('ガルーダ','伽鲁炟'),('フレイムバーズ','火烈鸟'),('ファルコン','法卢空'),('ハヤブサ','隼'),('ハリュー','哈里'),('ホーク','霍克'),('風見が丘','风见之丘'),('奈落','奈落'),('鷲介','鹫介'),('世界が平和でありますように','愿世界和平'),('小鳩','小鸠'),('亜衣','亚衣'),('森里','森里'),('フレイムバカーズ','火烈傻鸟'),('カンナビス','可娜碧丝'),('ナカダ','仲田'),('ナカタ','中田'),('タナカ','田中'),('ナカノ','中野'),('卒業文集','毕业纪念册'),('恩ティー','恩Ｔ'),('瑠樺','榴桦'),('カズ君','阿和君'),('亜衣ぽん','小亚衣'),('鳳凰寺カケル','凤凰寺翔'),('グローヴ','格罗夫')]:
   if st in q and cn not in y:problems.append((a,k,st,q,y))
  if l['cn'].startswith('<8>'):old.append([name,k,pos,l['cn'][:4],q[:8],'原 TOB 和日文 jp 无此串，保留旧译前缀供技术核验'])
  if l['speaker_jp']: names.append([name,k,pos,l['speaker_jp'],{'声':'声音','女芸人':'女谐星'}.get(l['speaker_jp'],l['speaker']),l['voice']])
 for g in sub:
  if g['script']==name:
   p=int(g['id'].split(':')[1]);q=g['jp'].replace(r'\n','\n').encode('cp932');assert v[p:p+len(q)]==q
 stats.append([name,len(x),sum(not h['jp']for h in u),sum(h['kind']=='title'for h in u),sum(bool(h['voice'])for h in u),max(map(len,w)),sha(f),sha(orig),sha(raw)])
def line(a,k):return zh[a][k-1]
assert '我们没有翅膀' in line('06a',29) and '鹫介的熟人' in line('06a',53)
assert '小千哥哥' in line('06b',29) and all('凤凰寺翔'in line('06b',k) for k in [79,86])
assert all('怂鸡' in line('06c',k)for k in [136,138,179])
assert '这身子又不光是您一个人的' in line('06c',87)
assert '美空学院' in line('07a',40) and '女生' in line('07a',40)
assert [zh[a][-1] for a in ('08b','08c','10a')]==['学院法卢空','放学后的法卢空','青春法卢空']
assert '星期一' in line('08c',22) and '星期天' in line('08c',23)
assert '《大独裁者》' in line('09a',5) and '相扑折腰抱' in line('09a',16)
assert '火烈傻鸟' in line('09b',44) and '大鸟翔' in line('09b',44) and line('09b',80)[1:-1] in line('10a',88)
assert '阿和君' in line('10b',63) and '离队' in line('10b',50)
assert '感激' in line('11a',122) and line('10b',10)==line('11b',17)
assert '吃堡去' in line('11c',90) and '愿世界和平' in line('11b',70)
assert all('给我过来一下' in line('12b',k)for k in (2,7))
assert '是可娜碧丝' in line('12c',109) and '不是可娜碧丝' in line('12c',110)
assert all(x['cn'].count(r'\n')==x['jp'].count(r'\n')for x in sub)
assert all('戳眼和平手势' in line(a,k) for a,k in [('06c',152),('08c',68)])
assert '万事屋'in line('08a',58) and '毕业纪念册'in line('09a',41)
assert 'ＬＲ先生'in line('10b',27) and all('奇肯多先生'in line(a,k)for a,k in [('10b',27),('11c',144)])
assert '见着隼人君' in line('12a',55) and '我有了这个盼头' in line('12a',55)
assert '不到Ｄ' in line('12c',80) and line('12c',90).count('Ｃ')==2 and '胸前？可猜' in line('12c',90) and '胸前可猜' in line('12c',91)
for h in problems:print(*h)
assert not problems
for name,head,lines in [('逐场校验','script slots null title voice maxlen cn_sha256 jp_sha256 tob_sha256',stats),('旧译专有前缀','script seq offset legacy_prefix jp_start note',old),('名框','script seq offset speaker_jp display voice',names)]:
 f=s/(batch+name+'.tsv');buf='\t'.join(head.split())+'\n'+''.join('\t'.join(map(str,r))+'\n'for r in lines)
 if '--freeze' in sys.argv:
  if f.exists():assert rd(f)==buf
  else:f.write_text(buf,'utf-8',newline='\n')
print('instances',len(scenes),'slots/blank/title/voice',*[sum(r[n]for r in stats)for n in range(1,5)],'legacy_prefix',len(old),'names',len(names),'review',len(problems),'baseline',sha(e))
