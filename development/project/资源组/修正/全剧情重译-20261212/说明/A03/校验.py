from pathlib import Path
import csv,hashlib,json,re,sys
D=Path(__file__).resolve().parent
W=D.parents[1]/'译稿/ota'
P=next(p for p in D.parents if (p/'Galgame.md').exists())/'临时/全剧情重译资料-20261211-r01'
B=P/'02_工程双语与成品对照/项目六源双语/scene_ota.jsonl'
J=lambda f:list(map(json.loads,f.read_text('utf-8-sig').splitlines()))
H=lambda b:hashlib.sha256(b).hexdigest()
S={r['script']:r for r in J(B)}
C=lambda n:(W/(n+'.txt')).read_bytes().decode('utf-8').splitlines()
def L(n,i):return C(n)[i-1]
PACKS={'A02':[n for n in S if n.startswith(('11_4','11_5','11_6'))]+['51_1']+[n for n in S if n.startswith(('21_1a','21_2a','21_2b','21_2c','21_2d','21_2e'))],
'A03':['21_2f','21_3a','21_3b']+[n for n in S if n.startswith('12_')]+['52_1'],
'A04':[n for n in S if n.startswith('13_')]+['53_1'],
'A05':[n for n in S if n.startswith('14_')]+['54_1'],
'A06':[n for n in S if n.startswith(('22_','23_','24_'))],
'A07':[n for n in S if n.startswith(('31','32','33','34','41','42','50','61','62','63','64','sc','sr'))]}
N=PACKS[D.name]
assert len({n for nn in PACKS.values()for n in nn})==sum(map(len,PACKS.values()))==len(S)-14
names=['source\tscript\tid\tjp\tcn\tnote']
rows=['script\tslots\traw_jp\tvoiced\tcn_chars\tblank\tmax_chars\tcn_sha256\tjp_sha256\ttob_sha256\tscene_sha256']
terms={'針生':'针生','羽田君':'羽田君','羽田先輩':'羽田前辈','高内':'高内','美空学園':'美空学院','針生先輩':'针生前辈','森里':'森里','鷹志':'鹰志','明日香':'明日香','小鳩':'小鸠','咲夜':'咲夜','柳木原':'柳木原','佐久間':'佐久间','小鳩ちゃん':'小鸠酱','こばっちゃん':'小鸠鸠','リンダ':'琳达','タマちゃん':'小玉','いつだってプリズム':'永远都是棱镜','チャコ':'小昌','ハリュー・クロード':'哈里·库洛德','ハリウッド':'好莱坞','グレタガルド':'格雷塔迦露德','ハラダ':'原田','モンキホーテ':'孟吉可德','鴨志田':'鸭志田','松崎':'松崎','ヨージ':'小鹰志','やったね':'太好啦','鷲介':'鹫介','鳳凰寺':'凤凰寺','成田':'成田','千歳':'千岁','亜衣':'亚衣','隼人':'隼人','八重桜':'八重樱','アレキサンダー':'亚历山大','日和子':'日和子','美咲':'美咲'}
slots=voice=raw=blank=chars=0
menu={q['scene']:q for q in J(P/'02_工程双语与成品对照/项目原位与路线/正文对位/OTA选择补齐.jsonl') if q['scene']in N}
for n in N:
 s=S[n];f=W/(n+'.txt');j=P/'01_日文原稿/OTA'/(n+'.jsonl');t=P/'04_原脚本与旧译索引/OTA/原脚本'/(n+'.tob')
 rr=J(j);data=t.read_bytes();cc=C(n);labels={}
 assert len(rr)==len(cc)==len(s['lines'])==s['line_count'],n
 assert not f.read_bytes().startswith(b'\xef\xbb\xbf') and b'\r' not in f.read_bytes() and (not cc or f.read_bytes().endswith(b'\n'))
 if s['title_variants']:
  assert s['title_jp']==rr[0]['jp']==s['title_variants'][0]['jp'] and len(s['title_variants'])==1,n
  names.append('\t'.join(['ota',n,rr[0]['id'],rr[0]['jp'],cc[0],'标题元数据与正文 seq 1 同步']))
 for i,(r,c,g) in enumerate(zip(rr,cc,s['lines']),1):
  a=r['jp']or''
  assert i==g['seq']and all((g[k]or'')==(r[k]or'')for k in ('voice','speaker_jp','jp')),(n,i,'对位')
  if a:
   assert c and data.startswith(a.encode('cp932'),r['offset']),(n,i,'原位')
   assert not any(x in a for x in ('\\','\n','\r','\t')),(n,i,'控制符')
  else:
   assert n in menu and i>=len(rr)-1,(n,i)
   z=menu[n]['prompt']
   if i==len(rr)-1:
    assert z and z['legacy']['seq']==i and c and data.startswith(z['jp'].encode('cp932'),z['source']['offset'])
   else:assert not c
  assert not re.search(r'[\t「」『』ぁ-ヿ　,!?:;\\]|(?<!…)…(?!…)|(?<!—)—(?!—)',c) and c==c.strip(),(n,i,c)
  assert all(c.count(x)==c.count(y) for x,y in ('“”','‘’','《》','（）')),(n,i,c)
  if a.startswith('「') !=c.startswith('“') or a.startswith('『') !=c.startswith('‘'): print('Q',n,i,c[:32])
  if any((v not in c and k in a)for k,v in terms.items()):print('T',n,i,','.join(k for k,v in terms.items()if k in a and v not in c),c[:35])
  if r['speaker_jp']:labels.setdefault((r['speaker_jp'],g['speaker']),[]).append(str(i))
 for (jp,zh),indices in labels.items():names.append('\t'.join(['ota',n,'speaker:'+','.join(indices),jp,zh,'工程名字框，未写进正文']))
 v=sum(bool(r['voice']) for r in rr);z=sum(bool(r['jp'])for r in rr);u=sum(map(len,cc))
 rows.append('\t'.join(map(str,[n,len(cc),z,v,u,cc.count(''),max(map(len,cc),default=0),H(f.read_bytes()),H(j.read_bytes()),H(data),H(json.dumps(s,ensure_ascii=False,sort_keys=True).encode())])))
 slots+=len(rr);raw+=z;voice+=v;blank+=cc.count('');chars+=u
if menu:
 supp=list(csv.DictReader((D/'补充.tsv').read_text('utf8').splitlines(),delimiter='\t'))
 for r in supp:
  n=r['script'];pos=int(r['id'].split(':')[1]);t=P/'04_原脚本与旧译索引/OTA/原脚本'/(n+'.tob')
  assert n in N and t.read_bytes().startswith(r['jp'].encode('cp932'),pos) and r['cn']
  if r['note'].startswith('提示'):assert r['cn']==L(n,menu[n]['prompt']['legacy']['seq'])
if D.name=='A02':
 for a,b in [('21_2a','11_3a'),('21_2b','11_3b0')]:
  ref={r['voice']:r for r in S[b]['lines'] if r['voice']}
  match=0
  for r in S[a]['lines']:
   other=ref.get(r['voice'])
   if other:
    if r['jp']==other['jp']:
     assert L(a,r['seq'])==L(b,other['seq']),(a,r['seq'],other['seq']); match+=1
    else: print('异文同声',a,r['seq'],b,other['seq'])
  print('同声同文逐字相等',a,b,match)
 assert L('21_1a',63)==L('21_1a',222) and '味噌乐园'in L('21_1a',192) and '乐园'in L('21_1a',200)
 assert '愿世界和平。' in L('11_4a',51) and '太好啦！'in L('11_5b',207)
 assert '孙女'in L('11_4b',59) and '辛苦了'in L('11_5b',122)
 assert all('不知寸分'in L('11_5b',i)for i in [104,106,199])
 assert all('我一直都想帮上'in L('11_5c',i)for i in [35,51])
 assert '扣分'in L('11_5c',112) and '给我自己加分'in L('11_5c',120)
 assert '明日——香！'in L('11_6a',64) and '我姓林——'in L('11_4a',55)
 assert L('21_2b',7)==L('21_2b',20) and L('21_2a',30)==L('21_2d',7)[1:-1]
 assert '恋爱少女'in L('21_2c',119) and '跟踪狂'in L('21_2c',119) and '还没到'in L('21_2e',21)
if D.name=='A03':
 assert len(supp)==7 and [len([x for x in supp if x['script']==n and x['note'].startswith('选项')])for n in menu]==[2,2]
 assert b'SYU1546\0' in (P/'04_原脚本与旧译索引/OTA/原脚本/12_4c0.tob').read_bytes()[19134:19151]
 ref={r['voice']:r for r in S['11_4a']['lines'] if r['voice']}
 match=0
 for r in S['21_3a']['lines']:
  o=ref.get(r['voice'])
  if o and o['jp']==r['jp']:
   assert L('21_3a',r['seq'])==L('11_4a',o['seq']),(r['seq'],o['seq'])
   match+=1
  elif o:print('异文同声',r['seq'],o['seq'])
 print('同声同文逐字相等',match)
 assert L('12_1c',62)==L('12_1d',52)
 assert L('12_1d',85)==L('12_1e',389) and L('12_1d',87)==L('12_1e',392)
 assert all(L('12_4c1',i)==L('12_4c2',i+8)for i in range(14,23))
 assert '《WING QUEST》'in L('12_3b',10) and '我们世界的蓝本'in L('12_3b',17)
 assert L('12_3b',190)=='愿世界和平。'
 assert '不是什么坏事' in L('12_1e',389) and '３０厘米'in L('12_4d',19) and '２０厘米'in L('12_5a',14)
 assert '我来付——刺啦！'in L('12_4c0',103) and '小千哥哥'in L('12_2a',59)
 assert all('汰架示君'in L(n,i)for n,i in [('12_2a',26),('12_2b',19)])
 assert all('原田同学'in L('12_2f',i)for i in [174,175,177])
 assert all('嬉皮笑脸'in L('12_2c',i)for i in [23,59,62,63])
 assert '妙不可言'in L('12_2d',42) and '妙不可言'in L('12_4b',26)
 assert all('把人推开也是一种温柔'in L('12_3b',i)for i in [88,95])
print(D.name,'scenes',len(N),'slots',slots,'raw',raw,'voice',voice,'empty',blank,'chars',chars,'meta',len(names)-1,'menu',len(menu))
if '--save'in sys.argv:
 for name,lines in [('标题与名字框-r01.tsv',names),('全场-r01.tsv',rows)]:
  with (D/name).open('x',encoding='utf-8',newline='\n')as fp:fp.write('\n'.join(lines)+'\n')
