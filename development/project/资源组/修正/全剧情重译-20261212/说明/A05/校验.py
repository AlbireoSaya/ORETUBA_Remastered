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
N=PACKS['A05']+PACKS['A06']+PACKS['A07']
assert len({n for nn in PACKS.values()for n in nn})==sum(map(len,PACKS.values()))==len(S)-14
names=['source\tscript\tid\tjp\tcn\tnote']
rows=['script\tslots\traw_jp\tvoiced\tcn_chars\tblank\tmax_chars\tcn_sha256\tjp_sha256\ttob_sha256\tscene_sha256']
terms={'針生':'针生','羽田君':'羽田君','羽田先輩':'羽田前辈','高内':'高内','美空学園':'美空学院','針生先輩':'针生前辈','森里':'森里','鷹志':'鹰志','明日香':'明日香','小鳩':'小鸠','咲夜':'咲夜','柳木原':'柳木原','佐久間':'佐久间','小鳩ちゃん':'小鸠酱','こばっちゃん':'小鸠鸠','リンダ':'琳达','タマちゃん':'小玉','いつだってプリズム':'永远都是棱镜','チャコ':'小昌','ハリュー・クロード':'哈里·库洛德','ハリウッド':'好莱坞','グレタガルド':'格雷塔迦露德','ハラダ':'原田','モンキホーテ':'孟吉可德','鴨志田':'鸭志田','松崎':'松崎','ヨージ':'小鹰志','やったね':'太好啦','鷲介':'鹫介','鳳凰寺':'凤凰寺','成田':'成田','千歳':'千岁','亜衣':'亚衣','隼人':'隼人','八重桜':'八重樱','アレキサンダー':'亚历山大','日和子':'日和子','美咲':'美咲'}
terms.update({'プリンセス・ダヴ':'妲朴小公主','風見ヶ丘':'风见之丘','羽田邸':'羽田家','羽田さん':'羽田同学','成田工務店':'成田工务店','キューちゃん':'鸠酱','パル':'芳春','京ちゃん':'小京','鷲介さん':'鹫介先生','日和子さん':'日和子小姐','仮統合':'假统合','カズ君':'阿和君','亜衣ぽん':'小亚衣','トシローさん':'俊郎先生','ワンツッスッホ':'汪次嘶吼','シャイニングウィザード':'闪耀魔术师','バニィＤ':'巴尼Ｄ','プラチナ':'普纳奇纳','さわこ':'泽子','ホーク':'霍克','アリス':'爱丽丝','コンドル':'空多奴','アスカ姫':'阿斯嘉公主','ファルコン':'法卢空'})
slots=voice=raw=blank=chars=0
menu={q['scene']:q for q in J(P/'02_工程双语与成品对照/项目原位与路线/正文对位/OTA选择补齐.jsonl') if q['scene']in N}
for n in N:
 s=S[n];f=W/(n+'.txt');j=P/'01_日文原稿/OTA'/(n+'.jsonl');t=P/'04_原脚本与旧译索引/OTA/原脚本'/(n+'.tob')
 rr=J(j);data=t.read_bytes();cc=C(n);labels={}
 assert len(rr)==len(cc)==len(s['lines'])==s['line_count'],n
 assert not f.read_bytes().startswith(b'\xef\xbb\xbf') and b'\r' not in f.read_bytes() and (not cc or f.read_bytes().endswith(b'\n'))
 if s['title_variants']:
  tv=s['title_variants'];assert len(tv)==1
  idx=next(i for i,jp in enumerate(rr)if jp['offset']==tv[0]['offset']and jp['jp']==tv[0]['jp']==s['title_jp'])
  assert idx+1=={'sc_05':104,'sc_06':93}.get(n,1),n
  names.append('\t'.join(['ota',n,rr[idx]['id'],rr[idx]['jp'],cc[idx],f'标题元数据与正文 seq {idx+1} 同步']))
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
  quotes=re.sub(r"(?<=[Ａ-Ｚａ-ｚ])’(?=[Ａ-Ｚａ-ｚ ]|$)",'',c)
  assert all(quotes.count(x)==quotes.count(y) for x,y in ('“”','‘’','《》','（）')),(n,i,c)
  assert re.findall('[？！]{2,}',a)==re.findall('[？！]{2,}',c),(n,i,'叠标')
  assert (a.startswith(('「','“'))==c.startswith('“'))and(a.startswith('『')==c.startswith('‘')),(n,i,'引号')
  assert a.count('～')+a.count('〜')<=c.count('～'),(n,i,'波浪号')
  if 'マクロコスモス' in a:assert ('宏观大宇宙'if '大宇宙マクロコスモス'in a else '宏观世界')in c
  for k,v in terms.items():
   if v in c or k not in a:continue
   if k=='ヨージ'and '羽田Yōji'in c:continue
   if k=='小鳩'and(n,i)in [('14_1b',233),('14_6d',118),('14_7a',22),('24_5b',31)]:continue
   if k=='日和子さん'and n=='22_2a'and i==125 and '日和子同学'in c:continue
   if k=='アリス'and 'リアリスト'in a:continue
   raise AssertionError((n,i,'专名',k,c[:40]))
  if r['speaker_jp']:
   label={'ヨッくん':'小约','ぱ':'Ｎ','ぱね':'牛','キッカワ':'吉川','やったね！':'太好啦！','まさとし':'真稔','タカシ':'汰架示','まさと？':'真聪？','まさと':'真聪'}.get(r['speaker_jp'],g['speaker'])
   assert label,(n,i)
   labels.setdefault((r['speaker_jp'],label),[]).append(str(i))
 for (jp,zh),indices in labels.items():names.append('\t'.join(['ota',n,'speaker:'+','.join(indices),jp,zh,'候选名字框，未写进正文']))
 v=sum(bool(r['voice']) for r in rr);z=sum(bool(r['jp'])for r in rr);u=sum(map(len,cc))
 rows.append('\t'.join(map(str,[n,len(cc),z,v,u,cc.count(''),max(map(len,cc),default=0),H(f.read_bytes()),H(j.read_bytes()),H(data),H(json.dumps(s,ensure_ascii=False,sort_keys=True).encode())])))
 slots+=len(rr);raw+=z;voice+=v;blank+=cc.count('');chars+=u
if menu:
 supp=list(csv.DictReader((D/'补充.tsv').read_text('utf8').splitlines(),delimiter='\t'))
 for r in supp:
  n=r['script'];pos=int(r['id'].split(':')[1]);t=P/'04_原脚本与旧译索引/OTA/原脚本'/(n+'.tob')
  assert n in N and t.read_bytes().startswith(r['jp'].encode('cp932'),pos) and r['cn']
  if r['note'].startswith('提示'):assert r['cn']==L(n,menu[n]['prompt']['legacy']['seq'])
delta=list(csv.DictReader((D/'前包差量-r01.tsv').read_text('utf8').splitlines(),delimiter='\t'))
assert {r['script']for r in delta}=={'11_4b','12_1b','12_4c0','21_3b'}
for r in delta:
 n=r['script'];i=int(r['seq']);before=(D/'修前'/(n+'.txt')).read_bytes();after=(W/(n+'.txt')).read_bytes()
 assert H(before)==r['before_sha256']and H(after)==r['after_sha256']and S[n]['lines'][i-1]['jp']==r['jp']
 a=before.decode().splitlines();assert a[i-1]==r['before'];a[i-1]=r['after']
 assert a==C(n) and len(a)==S[n]['line_count'] and re.findall('[？！]{2,}',r['jp'])==re.findall('[？！]{2,}',r['after'])
assert L('sc_06',93)==L('63_1b',1)and L('sc_08',38)==L('sc_08',41)
assert '嗡啾嗡'in L('41_4',48)and '愿世界和平。'in L('42_2',70)and '汪次嘶吼'in L('14_5b',19)
assert '羽田爱'in L('61_1c',67)and '我一直都想帮上'in L('42_2',80) and '太好啦！'in L('sc_08',71)
assert '小约'in L('14_7a',198) and '小鸣小姐'in L('50_1',79)
snap={q['script']:q['cn_sha256']for rev in ('A01/全场-r04.tsv','A02/全场-r02.tsv','A03/全场-r01.tsv','A04/全场-r01.tsv')for q in csv.DictReader((D.parent/rev).read_text('utf8').splitlines(),delimiter='\t')}
assert set(snap)==set(S)-set(N)
assert all(snap[r['script']]==r['before_sha256']for r in delta)
snap.update({r['script']:r['after_sha256']for r in delta})
assert all(H((W/(n+'.txt')).read_bytes())==h for n,h in snap.items())
assert slots==2002+7306 and len(menu)==15 and len(supp)==59
assert sum(map(lambda n:len(C(n)),S))==18213 and len(S)==172
assert all(len(C(n))==S[n]['line_count']for n in S)
print('changes',len(delta),'all',len(S),18213,'menu events',len(supp))
print(D.name,'scenes',len(N),'slots',slots,'raw',raw,'voice',voice,'empty',blank,'chars',chars,'meta',len(names)-1,'menu',len(menu))
if '--save'in sys.argv:
 for name,lines in [('标题与名字框-r01.tsv',names),('全场-r01.tsv',rows)]:
  with (D/name).open('x',encoding='utf-8',newline='\n')as fp:fp.write('\n'.join(lines)+'\n')
