from pathlib import Path as P
import json,csv,hashlib,re,sys
s=P(__file__).resolve().parent; d=s.parents[1]; t=d/'译稿/otr'
root=next(a for a in s.parents if (a/'Galgame.md').exists())
z=root/'临时/全剧情重译资料-20261211-r01';j=z/'01_日文原稿/OTR';e=z/'02_工程双语与成品对照/项目六源双语/scene_otr.jsonl'
rd=lambda f:f.read_text('utf-8-sig')
js=lambda f:[json.loads(x)for x in rd(f).splitlines()]
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
E={x['script'][5:]:x for x in js(e) if x['script'].startswith('s03c_')}
batch='优先' if '--first' in sys.argv else '完整'
scenes=['01d','01d1','01d2','01e'] if batch=='优先' else '01a 01b 01c 01d 01d1 01d2 01e 02a 02b 02c1 02c2 02d 02e'.split()
zh={};stats=[];problems=[];old=[];names=[]
sub=list(csv.DictReader(rd(s/'补充.tsv').splitlines(),delimiter='\t'))
assert len(sub)==16
for a in scenes:
 name='s03c_'+a;orig=j/(name+'.jsonl'); raw=z/('04_原脚本与旧译索引/OTR/原脚本/'+name+'.tob');v=raw.read_bytes()
 f=t/(name+'.txt');u=js(orig);x=E[a]['lines'];w=zh[a]=rd(f).splitlines()
 assert len(u)==len(x)==len(w),(a,len(u),len(x),len(w))
 for k,(h,l,y) in enumerate(zip(u,x,w),1):
  q=h['jp'];pos=h['offset'];assert q==l['jp'] and l['seq']==k and bool(q)==bool(y) and l['speaker_jp']==h['speaker_jp'] and l['voice']==h['voice'],(a,k)
  if q:assert v[pos:pos+len(q.encode('cp932'))].decode('cp932')==q,(a,k,pos)
  if q.startswith(('「','“'))!=y.startswith('“') or q.endswith(('」','”'))!=y.endswith('”') or any(y.count(p)!=y.count(r)for p,r in ['“”','‘’','（）','《》']) or re.search(r'[\u3040-\u30ff\u3000「」『』!?,.\t]|(?<!—)—(?!—)|(?<!…)…(?!…)',y) or y!=y.strip():problems.append((a,k,'标点',y))
  if y.count('～')!=q.count('～')+q.count('〜'):problems.append((a,k,'拖音',q,y))
  if re.search(r'[<>\\\n\[\]{}$%]',q+y):problems.append((a,k,'控制符',q,y))
  for st,cn in [('コーダイン','科达因'),('フレイムバーズ','火烈鸟'),('グロリアス','GLORIOUS'),('カズ君','阿和君'),('ＬＲさん','ＬＲ先生'),('佐久間君','佐久间君'),('望月君','望月君'),('便利屋','万事屋'),('シスコン','姐妹控'),('鳳翔','凤翔'),('鳳凰寺カケル','凤凰寺翔'),('アルバトロス','信天翁大厦'),('隼人君','隼人君'),('チケドン','奇肯多'),('伽楼羅','迦楼罗'),('パル','芳春'),('Ｒ－ウイング','Ｒ翼'),('Ｒ－ウィング','Ｒ翼'),('ヘテロクロミア','异色瞳'),('翔','翔'),('小鳩','小鸠'),('亜衣','亚衣'),('森里','森里'),('グローヴ','格罗夫')]:
   if st in q and cn not in y:problems.append((a,k,st,q,y))
  if l['cn'].startswith('<8>'):old.append([name,k,pos,l['cn'][:4],q[:8],'原 TOB 和日文 jp 无此串，保留旧译前缀供技术核验'])
  if l['speaker_jp']: names.append([name,k,pos,l['speaker_jp'],l['speaker'] if l['speaker_jp']!='声' else '声音',l['voice']])
 for g in sub:
  if g['script']==name:
   p=int(g['id'].split(':')[1]);q=g['jp'].encode('cp932');assert v[p:p+len(q)]==q
 stats.append([name,len(x),sum(not h['jp']for h in u),sum(h['kind']=='title'for h in u),sum(bool(h['voice'])for h in u),max(map(len,w)),sha(f),sha(orig),sha(raw)])
assert zh['01d1'][13:27]==zh['01d2'][9:23]
assert '还挺松软' in zh['01d'][45] and '还挺松软' in zh['01e'][19]
for a,k,val in [('01d2',2,'“不行。”'),('01d2',7,'“……这样啊。”'),('01d2',20,'“香田，味噌汤给你。”'),('01d2',22,'“都不热了！”')]:assert zh[a][k-1]==val
assert '戳眼和平手势'in zh['01e'][128]
if batch=='完整':assert '戳眼和平手势'in zh['01a'][12]
for h in problems:print(*h)
assert not problems
def slot(a,i):return zh[a][i-1]
assert '算什么温柔' in slot('01d',71)
assert '一看你这副德性就来气' in slot('01e',109)
assert all('论坛' in q['cn']for q in sub if q['script']=='s03c_01c')
if batch=='完整':
 assert '把人推开也是一种温柔' in slot('01a',52)
 assert '兄妹' not in slot('02b',175) and '姐姐还是妹妹' in slot('02c1',2) and '是有个妹妹' in slot('02c2',2)
 assert slot('02b',104).endswith('跟俺也——') and slot('02b',105).startswith('——有关系')
 assert '金元宝' not in slot('02b',130) and '棒棒糖' in slot('02b',132)
 assert slot('02c1',19)==slot('02c2',21) and '网吧吧' not in slot('02c1',19)
 assert all('玛特利亚' not in slot('02b',x)for x in range(22,25))
 for a,i,cn in [('01a',15,'声音'),('01a',17,'亚衣'),('01e',40,'声音'),('01e',42,'巴尼Ｄ'),('02b',17,'男声Ａ'),('02b',21,'男声Ｂ'),('02b',22,'男声Ｃ'),('02b',28,'奇肯多'),('02b',29,'巴尼Ｄ'),('02b',30,'ＬＲ２００１'),('02d',41,'变态'),('02d',49,'变态'),('02d',51,'变态'),('02d',53,'咲夜')]:
  assert next(x[4]for x in names if x[0]=='s03c_'+a and x[1]==i)==cn
for name,head,lines in [('逐场校验','script slots null title voice maxlen cn_sha256 jp_sha256 tob_sha256',stats),('旧译专有前缀','script seq offset legacy_prefix jp_start note',old),('名框','script seq offset speaker_jp display voice',names)]:
 f=s/(batch+name+'.tsv');buf='\t'.join(head.split())+'\n'+''.join('\t'.join(map(str,r))+'\n'for r in lines)
 if '--freeze' in sys.argv:
  if f.exists():assert rd(f)==buf
  else:f.write_text(buf,'utf-8',newline='\n')
print('instances',len(scenes),'slots/blank/title/voice',*[sum(r[n]for r in stats)for n in range(1,5)],'legacy_prefix',len(old),'names',len(names),'review',len(problems),'baseline',sha(e))
