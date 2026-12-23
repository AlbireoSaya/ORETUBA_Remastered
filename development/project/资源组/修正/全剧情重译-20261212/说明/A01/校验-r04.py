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
PACKS['A01']=[n for n in S if n.startswith(('11_1','11_2','11_3'))]
N=PACKS[D.name]
prior,suffix=('r03','r04') if D.name=='A01' else ('r01','r02')
old={r['script']:r for r in csv.DictReader((D/('全场-'+prior+'.tsv')).read_text('utf8').splitlines(),delimiter='\t')}
assert set(old)==set(N)
for r in (D/('材料-'+prior+'.sha256')).read_text('utf8').splitlines():
 hash_,name=r.split('  ',1)
 assert H((D/name).read_bytes())==hash_
diff=['source\tscript\tseq\tfile_offset\tvoice\tjp\tbefore\tafter']
files=['script\tbefore\tafter\tdiff_count\tbefore_sha256\tafter_sha256']
delta=0
assert len({n for nn in PACKS.values()for n in nn})==sum(map(len,PACKS.values()))==len(S)
names=['source\tscript\tid\tjp\tcn\tnote']
rows=['script\tslots\traw_jp\tvoiced\tcn_chars\tblank\tmax_chars\tcn_sha256\tjp_sha256\ttob_sha256\tscene_sha256']
terms={'針生':'针生','羽田君':'羽田君','羽田先輩':'羽田前辈','高内':'高内','美空学園':'美空学院','針生先輩':'针生前辈','森里':'森里','鷹志':'鹰志','明日香':'明日香','小鳩':'小鸠','咲夜':'咲夜','柳木原':'柳木原','佐久間':'佐久间','小鳩ちゃん':'小鸠酱','こばっちゃん':'小鸠鸠','リンダ':'琳达','タマちゃん':'小玉','いつだってプリズム':'永远都是棱镜','チャコ':'小昌','ハリュー・クロード':'哈里·库洛德','ハリウッド':'好莱坞','グレタガルド':'格雷塔迦露德','ハラダ':'原田','モンキホーテ':'孟吉可德','鴨志田':'鸭志田','松崎':'松崎','ヨージ':'小鹰志','やったね':'太好啦','鷲介':'鹫介','鳳凰寺':'凤凰寺','成田':'成田','千歳':'千岁','亜衣':'亚衣','隼人':'隼人','八重桜':'八重樱','アレキサンダー':'亚历山大','日和子':'日和子','美咲':'美咲'}
slots=voice=raw=blank=chars=0
menu={q['scene']:q for q in J(P/'02_工程双语与成品对照/项目原位与路线/正文对位/OTA选择补齐.jsonl') if q['scene']in N}
for n in N:
 s=S[n];f=W/(n+'.txt');j=P/'01_日文原稿/OTA'/(n+'.jsonl');t=P/'04_原脚本与旧译索引/OTA/原脚本'/(n+'.tob')
 rr=J(j);data=t.read_bytes();cc=C(n);labels={}
 keep=D/('Q03-A改前-'+prior)/f.name
 prev=keep if keep.is_file() else f
 assert H(prev.read_bytes())==old[n]['cn_sha256']
 assert H(j.read_bytes())==old[n]['jp_sha256'] and H(json.dumps(s,ensure_ascii=False,sort_keys=True).encode())==old[n]['scene_sha256']
 before=prev.read_text('utf8').splitlines()
 assert len(before)==len(cc) and before[0]==cc[0]
 changes=0
 for ix,(a,z,rawrow) in enumerate(zip(before,cc,rr),1):
  if a!=z:
   assert rawrow['jp']
   diff.append('\t'.join(['ota',n,str(ix),str(rawrow['offset']),rawrow['voice'] or '',rawrow['jp'],a,z]))
   changes+=1
 if changes:
  files.append('\t'.join([n,str(keep.relative_to(D)),str(f.relative_to(D.parents[1])),str(changes),H(prev.read_bytes()),H(f.read_bytes())]))
  delta+=changes
 assert bool(changes)==keep.is_file()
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
 assert '扣分'in L('11_5c',112) and '男朋友'in L('11_5c',112) and '女朋友给自己加分'in L('11_5c',120)
 assert '明日——香！'in L('11_6a',64) and '我姓林——'in L('11_4a',55)
 assert L('21_2b',7)==L('21_2b',20) and L('21_2a',30)==L('21_2d',7)[1:-1]
 assert '恋爱少女'in L('21_2c',119) and '跟踪狂'in L('21_2c',119) and '还没到'in L('21_2e',21)
for n in N:
 for r,c in zip(S[n]['lines'],C(n)):
  a=r['jp'] or ''
  if '学級委員' in a:assert '班委' in c
  if '先輩方' in a:assert '前辈' in c
  if '奈落' in a:assert '奈落深处'in c
  if r['speaker_jp']in('バニィＤ','咲夜')and re.search('(?<!この)俺(?!様|ら|たち)',a):assert '俺'in c,(n,r['seq'])
if D.name=='A01':
 assert '舅舅舅妈' in L('11_2a',9) and '舅舅'in L('11_3d2',68)
 assert '毕业纪念册'in L('11_2b',77) and '栗山君'in L('11_2c',33)
 assert '不到Ｄ'in L('11_3b1',25) and all('前辈'in L('11_3b0',i)for i in [28,29,30])
 assert all('Yōji'in L('11_2a',i)for i in [77,85])
 assert '第二天清晨'in L('11_1a',11) and delta==6
 assert '三个人'in L('11_3b1',36) and '咱们仨'not in L('11_3b1',36)
 assert '洛克巴'in L('11_3d2',27) and all('ＲＯＣ－ＢＩＲＤ'in L('11_3d2',i)for i in (21,28))
 assert all('俺'in L('11_2c',i)for i in [134,138]) and '俺请他俩'in L('11_3b1',31)
 assert {tuple(x.split('\t')[1:3])for x in diff[1:]}=={('11_2c','134'),('11_2c','138'),('11_3b1','30'),('11_3b1','31'),('11_3b1','36'),('11_3d2','27')}
else:
 assert '若不经常'in L('21_1a',12) and delta==28
 assert all('渡来前辈'in L('21_1a',i)for i in [120,121,126])
 assert all('好朋友'in L('21_1a',i)for i in [91,95,236])
 assert all('稍微辣一点儿'in L('21_1a',i)for i in [91,93])
assert len(files)==4
print('改动',len(files)-1,delta)
print(D.name,'scenes',len(N),'slots',slots,'raw',raw,'voice',voice,'empty',blank,'chars',chars,'meta',len(names)-1,'menu',len(menu))
if '--save'in sys.argv:
 for name,lines in [('按位差量-'+suffix+'.tsv',diff),('变化文件-'+suffix+'.tsv',files),('全场-'+suffix+'.tsv',rows)]:
  with (D/name).open('x',encoding='utf-8',newline='\n')as fp:fp.write('\n'.join(lines)+'\n')
