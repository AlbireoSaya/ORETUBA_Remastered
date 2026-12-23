"""在 Galgame 根运行 python -X utf8 <本文件>。仅做 群像 静态复核，默认不改任何文件。"""
from pathlib import Path
from hashlib import sha256
import json, re, difflib, csv, sys, io

D = Path(__file__).resolve().parent
P = D.parents[1]
T = P/'译稿/ot'
Z = Path('临时/全剧情重译资料-20261211-r01')
base = Z/'02_工程双语与成品对照/项目六源双语/scene_ot.jsonl'
b = P.parents[2]
keys = tuple(x['script'] for x in map(json.loads,base.read_text("utf-8-sig").splitlines()) if x['script'].startswith('s04_') and 's04_18a'<=x['script']<='s04_22b')
files=[base,P/'01_余稿执行方案.md',P/'00_重译工作说明.md',b/'交接/2026-12-11_重制版剧情翻译整改交接.md']
files += [d/n for d in (Path('.zcode/skills/galgame-translation'),b/'作品skill',Z/'03_参考文档/翻译规范/OT',) for n in ('SKILL.md','术语表.md')]
def rd(f):return f.read_text('utf-8-sig')
def js(f):return [json.loads(x) for x in rd(f).splitlines()]
def sha(f):return sha256(f.read_bytes()).hexdigest()
def encode(t):return t.replace('\\','\\\\').replace('\n','\\n')
def norm(x):return x['jp'].strip().removesuffix('$')
def cnread(f):
 a=f.read_bytes().decode('utf8')
 assert '\r' not in a and a.endswith('\n') and not a.startswith('\ufeff')
 return a[:-1].split('\n')
names={"小鳩":"小鸠","鷹志":"鹰志","明日香":"明日香","京":"京","蔵人":"藏人","日和子":"日和子","英里子":"英里子","狩男":"狩男","紀奈子":"纪奈子","翔":"翔","和馬":"和马","監督":"工头","ＬＲ２００１":"ＬＲ２００１","チケドン":"奇肯多","バニィＤ":"巴尼Ｄ","司会":"主持","女性アナウンサー":"女播音员","マルチネス":"马汀内斯","アリス":"爱丽丝","鳴":"鸣","春恵":"春惠","キッカワ":"吉川","三年生男子Ａ":"三年级男生Ａ","三年生男子Ｂ":"三年级男生Ｂ","三年生男子Ｃ":"三年级男生Ｃ","高内":"高内","作業員Ａ":"作业员Ａ","咲夜":"咲夜","満夜":"满夜","狂夜":"狂夜","亜衣":"亚衣","瑠樺":"榴桦","声":"声音"}
cn={k:cnread(T/(k+'.txt')) for k in keys}
lines={x['script']:x for x in js(base) if x['script'] in keys}
assert tuple(lines)==keys
report=['script\tslots\traw\tascii_excluded\textra\tvoices\tctrl\tjp_breaks\totp_match\totp_total\tsha256']
supp=[['source','script','id','jp','cn','note']]
meta=[['source','script','seq','id','type','jp','cn','note']]
for k in keys:
 f=Z/'01_日文原稿/OT'/(k+'.jsonl')
 fp=Z/'01_日文原稿/Prelude'/(k[1:]+'.jsonl')
 assert not fp.exists()
 files.append(f)
 r=js(f); pre=[]; L=lines[k]['lines']; V=cn[k]
 ids={(a['lineno'],a['index']):a for a in L}
 assert len(ids)==len(L)==len(V)==lines[k]['line_count']
 n=[];sp=set();extra=[];ctrl=0;jpbreak=0
 for row in r:
  idx=(row['seq'],row['index'])
  if idx not in ids:
   if row['kind']=='ascii':continue
   ex = norm(row).replace('　','')
   assert ex=='…………。',(k,ex)
   supp.append(['ot',k,row['id'],row['jp'],encode(ex),f"在 seq {len(n)} 后。"+'独立停顿。'])
   extra.append(row['pc']);continue
  a=ids[idx]; v=V[a['seq']-1];j=a['jp'];n.append(a['seq'])
  assert a['seq']==len(n)
  assert j==row['jp'].removesuffix('$') and row['speaker_jp']==a['speaker_jp'] and row['voice']==a['voice']
  vv=v
  if '　' in vv:
   assert (k[4:],n[-1]) in [('21b',74),('22b',371)]
   vv=vv.replace('　','')
  assert '花水木大道' not in v and '风见丘' not in v
  assert v and v==v.strip() and not a['empty_slot'] and not re.search(r'[\t　「」『』ぁ-ヿ.,!?;:]|(?<!…)…(?!…)|(?<!—)—(?!—)|\\(?![n\\])(?<!\\\\)',vv), (k,n[-1],v)
  x=v.replace('\\\\','\\').replace('\\n','\n')
  assert re.findall(r'<-?\d+>\\?',j)==re.findall(r'<-?\d+>\\?',x) and j.count('\\')==x.count('\\') and j.count('\n')==x.count('\n')
  ctrl+=len(re.findall(r'<-?\d+>',j));jpbreak+=j.count('\n')
  pos=k[4:],n[-1]
  for z in ('☆','♪'):assert j.count(z)==v.count(z)
  if pos in [('22b',103),('22b',105)]:
   assert j.count('×')=={103:3,105:4}[n[-1]] and v.count('×')==0 and '鸡巴' in v
  else:assert j.count('×')==v.count('×')
  addq=int(pos in [('18b',59),('18b',60),('20a',311)])
  assert j.count('「')+(0 if '「' in j else j.count('“'))==v.count('“')==v.count('”'), (k,n[-1],j,v)
  assert j.count('『')+(j.count('“') if '「' in j else 0)+addq==v.count('‘')+v.count('《'),(k,n[-1],j,v)
  assert v.count('‘')==v.count('’') and v.count('《')==v.count('》') and v.count('（')==v.count('）')
  if '『' in j:assert v.count('‘')+v.count('《')>=j.count('『')
  for z,h in {"玉泉":"玉泉","ブルボンヌ冴子":"布露波卢冴子","ソラ学":"美空学院","ソラガク":"美空学院","蒼穹女学院":"苍穹女子学院","ギバラ":"柳木原","花水木通り":"花水木大街","風見ヶ丘":"风见之丘","フリッキー５":"弗利奇５","アルバトロス":"信天翁大厦","ほほえみインサイド":"微笑内侧","ほほえみジェノサイド":"微笑屠杀","チケドン":"奇肯多","バニィＤ":"巴尼Ｄ","マルチネス":"马汀内斯","アリス":"爱丽丝","瑠樺":"榴桦","鳳翔":"凤翔","鳳凰寺":"凤凰寺","カケル":"翔","プラチナ":"普纳奇纳","シクヨロ":"照关","ガルーダ":"伽鲁炟","ファルコン":"法卢空","グレタガルド":"格雷塔迦露德","ハリュー・クロード":"哈里·库洛德","コーダイン":"科达因","カケルさん":"翔哥","火烈鳥":"火烈鸟","フレイムバーズ":"火烈鸟","ＹＦＢ":"ＹＦＢ","Ｒ－ウイング":"Ｒ翼","Ｒ－ウィング":"Ｒ翼","タカシ":"汰架示","うにうに":"海胆海胆","鳴ちゃんさん":"小鸣小姐","キッカワ":"踢川","鳩ちゃん":"鸠酱","パルさん":"芳春姐","パルクレープ":"芳春可丽饼","森里":"森里","和馬":"和马","猊下":"阁下","渡来先輩":"渡来学姐","花水木":"花水木","ワンツッスッホ":"汪次嘶吼","ぴょん":"啾"}.items():
   assert z not in j or h in v, (k,n[-1],z,h,v)
  if len(n)==1:
   assert j==lines[k]['title_jp']
   meta.append(['ot',k,1,row['id'],'title',j,v,'标题变体与正文同槽，不增显示。'])
  if row['choice_group_size']:
   meta.append(['ot',k,len(n),row['id'],'choice',j,v,'原稿选择串，同时在工程 lines 和 choices 中。未验跳转。'])
  if a['speaker_jp'] not in sp and a['speaker_jp']:
   q=a['speaker_jp'];sp.add(q)
   meta.append(['ot',k,len(n),row['id'],'speaker',q,names[q],'本场该名框首现。'])
 assert n==list(range(1,len(V)+1))
 assert extra=={'s04_21b':[16240,17504]}.get(k,[])
 a0=[norm(q) for q in r if q['kind']!='ascii'];a1=[norm(q) for q in pre if q['kind']!='ascii']
 m=difflib.SequenceMatcher(None,a0,a1,autojunk=False)
 hits=sum(x.size for x in m.get_matching_blocks())
 report.append('\t'.join(map(str,[k,len(n),len(r),len(r)-len(n)-len(extra),len(extra),sum(bool(y['voice']) for y in L),ctrl,jpbreak,hits,len(a1),sha(T/(k+'.txt'))])))
assert len(supp)==3 and sum(map(len,cn.values()))==1877
def get(i,n):return cn[keys[i]][n-1]
for i,n,phr in [(0,11,'羽田Yōji'),(1,153,'海胆海胆'),(2,108,'汰架示'),(4,228,'Hiyokko'),(5,77,'一百个人一起杀'),(6,121,'被子被掀飞了'),(8,219,'胸垫女朋友'),(8,220,'女朋友前面那俩字'),(8,221,'女朋友这仨字'),(8,255,'写作破夜徒，读作隼人'),(8,262,'照关'),(8,322,'掏粪翔'),(8,339,'菲尼克斯')]:
 assert phr in get(i,n),(i,n,phr,get(i,n))
assert get(1,231)==get(4,425) and get(1,232)==get(4,426)
def write_or_check(name,text):
 f=D/name
 if '--freeze' in sys.argv and not f.exists():
  with f.open('x',encoding='utf8',newline='\n') as h:h.write(text)
 assert rd(f)==text,(f,'mismatch')
for name,rows in [('补充.tsv',supp),('元数据.tsv',meta)]:
 ob=io.StringIO()
 csv.writer(ob,delimiter='\t',lineterminator='\n').writerows(rows)
 write_or_check(name,ob.getvalue())
write_or_check('自验.tsv','\n'.join(report)+'\n')
write_or_check('输入.sha256',''.join(sha(f)+'  '+str(f.resolve().relative_to(Path.cwd()))+'\n' for f in files))
print('\n'.join(report))
print('群像 1877 slots / 2 extras /',len(meta)-1,'metadata rows checked')

