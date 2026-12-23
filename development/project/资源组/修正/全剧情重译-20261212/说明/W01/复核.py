"""在 Galgame 根运行 python -X utf8 <本文件>。仅做 W01 静态复核，默认不改任何文件。"""
from pathlib import Path
from hashlib import sha256
import json, re, difflib, csv, sys, io

D = Path(__file__).resolve().parent
P = D.parents[1]
T = P/'译稿/ot'
Z = Path('临时/全剧情重译资料-20261211-r01')
base = Z/'02_工程双语与成品对照/项目六源双语/scene_ot.jsonl'
b = P.parents[2]
keys = ('s02_01a','s02_02a','s02_03a','s02_03b','s02_03c','s02_03d','s02_03e')
files=[base,P/'00_重译工作说明.md',b/'交接/2026-12-11_重制版剧情翻译整改交接.md']
files += [d/n for d in (Path('.zcode/skills/galgame-translation'),b/'作品skill',Z/'03_参考文档/翻译规范/OT',Z/'03_参考文档/翻译规范/Prelude') for n in ('SKILL.md','术语表.md')]
def rd(f):return f.read_text('utf-8-sig')
def js(f):return [json.loads(x) for x in rd(f).splitlines()]
def sha(f):return sha256(f.read_bytes()).hexdigest()
def encode(t):return t.replace('\\','\\\\').replace('\n','\\n')
def norm(x):return x['jp'].strip().removesuffix('$')
def cnread(f):
 a=f.read_bytes().decode('utf8')
 assert '\r' not in a and a.endswith('\n') and not a.startswith('\ufeff')
 return a[:-1].split('\n')
names={'水がめ':'水瓶','水':'水','ウェイトレス':'女服务员','鷲介':'鹫介','カケル':'翔','いづみ':'泉','日和子':'日和子','いづみ？':'泉？','男性編集者':'男编辑','優':'优','紀奈子':'纪奈子','英里子':'英里子','狩男':'狩男','鷲介＆英里子':'鹫介＆英里子'}
cn={k:cnread(T/(k+'.txt')) for k in keys}
lines={x['script']:x for x in js(base) if x['script'] in keys}
assert tuple(lines)==keys
report=['script\tslots\traw\tascii_excluded\textra\tvoices\tctrl\tjp_breaks\totp_match\totp_total\tsha256']
supp=[['source','script','id','jp','cn','note']]
meta=[['source','script','seq','id','type','jp','cn','note']]
grp=[]
for k in keys:
 f=Z/'01_日文原稿/OT'/(k+'.jsonl')
 fp=Z/'01_日文原稿/Prelude'/(k[1:]+'.jsonl')
 files.extend([f,fp])
 r=js(f); pre=js(fp); L=lines[k]['lines']; V=cn[k]
 ids={(a['lineno'],a['index']):a for a in L}
 assert len(ids)==len(L)==len(V)==lines[k]['line_count']
 n=[];sp=set();extra=[];ctrl=0;jpbreak=0
 for row in r:
  idx=(row['seq'],row['index'])
  if idx not in ids:
   if row['kind']=='ascii':continue
   assert re.fullmatch(r'　…+。\$',row['jp'])
   supp.append(['ot',k,row['id'],row['jp'],norm(row),f"在 seq {len(n)} 后单独推进。行首全角空格、终止 $ 仅存日稿字段。"])
   extra.append(row['pc']);continue
  a=ids[idx]; v=V[a['seq']-1];j=a['jp'];n.append(a['seq'])
  assert a['seq']==len(n)
  assert j==row['jp'].removesuffix('$') and row['speaker_jp']==a['speaker_jp'] and row['voice']==a['voice']
  assert v and v==v.strip() and not a['empty_slot'] and not re.search(r'[\t　「」『』ぁ-ヿ.,!?;:]|(?<!…)…(?!…)|(?<!—)—(?!—)|\\(?![n\\])(?<!\\\\)',v), (k,n[-1],v)
  x=v.replace('\\\\','\\').replace('\\n','\n')
  assert re.findall(r'<-?\d+>\\?',j)==re.findall(r'<-?\d+>\\?',x) and j.count('\\')==x.count('\\') and j.count('\n')==x.count('\n')
  ctrl+=len(re.findall(r'<-?\d+>',j));jpbreak+=j.count('\n')
  for z in ('☆','♪','×'):assert j.count(z)==v.count(z)
  assert j.count('「')+j.count('“')==v.count('“')==v.count('”'), (k,n[-1],j,v)
  assert v.count('‘')==v.count('’') and v.count('《')==v.count('》') and v.count('（')==v.count('）')
  if '『' in j:assert v.count('‘')+v.count('《')>=j.count('『')
  for z,h in {'グレタガルド':'格雷塔迦露德','アレキサンダー':'亚历山大','フリッキー５':'弗利奇５','メンズフリーズ':'男士冻结','米田さん':'米田小姐','シュウちゃん':'小鹫','カケルくん':'翔君','たまひよ':'玉日和','ほほえみジェノサイド':'微笑屠杀','千歳さん':'千岁先生','紀奈子さん':'纪奈子同学','英里子さん':'英里子同学','マスター':'老板','鷲介':'鹫介','英里子':'英里子','翔':'翔','カケル':'翔','ギャル':'辣妹','先生':'老师','千歳':'千岁','日和子':'日和子','店長':'店长','玉泉':'玉泉','軽部':'轻部','米田':'米田','紀奈子':'纪奈子','望月':'望月','鳳凰寺':'凤凰寺'}.items():
   assert z not in j or h in v, (k,n[-1],z,h,v)
  if len(n)==1:
   assert j==lines[k]['title_jp']
   meta.append(['ot',k,1,row['id'],'title',j,v,'标题变体与正文同槽，不增显示。'])
  if row['choice_group_size']:
   meta.append(['ot',k,len(n),row['id'],'choice',j,v,'原稿选择串，同时在工程 lines 和 choices 中。未验跳转。'])
  if a['speaker_jp'] not in sp and a['speaker_jp']:
   q=a['speaker_jp'];sp.add(q)
   meta.append(['ot',k,len(n),row['id'],'speaker',q,names[q],'本场该名框首现。'+('双版仅此一处提前露名，暂按原位。' if k.endswith('03b') and q=='日和子' else '')])
 assert n==list(range(1,len(V)+1))
 assert extra=={'s02_01a':[2840,3116],'s02_02a':[59928,60112,60480,61124],'s02_03b':[27488]}.get(k,[])
 a0=[norm(q) for q in r if q['kind']!='ascii'];a1=[norm(q) for q in pre if q['kind']!='ascii']
 m=difflib.SequenceMatcher(None,a0,a1,autojunk=False)
 hits=sum(x.size for x in m.get_matching_blocks())
 report.append('\t'.join(map(str,[k,len(n),len(r),len(r)-len(n)-len(extra),len(extra),sum(bool(y['voice']) for y in L),ctrl,jpbreak,hits,len(a1),sha(T/(k+'.txt'))])))
assert len(supp)==8 and sum(map(len,cn.values()))==1235
A,B,C,E,F,G,H=[cn[k] for k in keys]
assert B[268][1:-1]==C[171][2:-2]
assert B[215]==B[218]
assert B[5]==C[2] and '弗利奇５可是跨越时空的传奇啊' in C[45] and '弗利奇５可是跨越时空的传奇啊' in H[23]
assert E[213].split('对')[-1].rstrip('。”') in G[54]
assert E[-2:]==['听教练的','不听教练的'] and '多摩泉'==H[188].strip('“”。') and '玉泉日和子'==H[190].strip('“”。')
assert '小鹫' in H[193] and '闪淫' in H[234] and '海胆海胆' in H[26] and '青胎记' in A[36]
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
print('W01 1235 slots / 7 extra stops /',len(meta)-1,'metadata rows checked')
