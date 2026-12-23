"""项目根运行 python -X utf8 <本文件> p01 或 p02，缺省核两篇。只读核验。"""
import sys, json, hashlib, re
from pathlib import Path
r=Path(__file__).resolve().parents[2]
memo=Path(__file__).resolve().parent
out=r/'译稿/otp'
p=Path('临时/全剧情重译资料-20261211-r01')
inp=p/'01_日文原稿/Prelude'
base=p/'02_工程双语与成品对照/项目六源双语/scene_otp.jsonl'
rd=lambda f:f.read_text('utf-8-sig')
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
prefix=tuple(sys.argv[1:] or ['p01','p02'])
assert all(x in {'p01','p02'} for x in prefix)
sc={s['script']:s for s in map(json.loads,rd(base).splitlines()) if s['script'].startswith(prefix)}
assert len(sc)==sum({'p01':4,'p02':5}[x] for x in prefix)
assert sha(base)=='e16a164e8c7fe9a355bdff047121d9e0372159775ec73585a7e3b504bef6be63'
extra=set()
common={}
total,voices,ctl=0,0,0
for k,v in sc.items():
 f=out/(k+'.txt')
 jp=inp/(k+'.jsonl')
 lines=f.read_text('utf8').splitlines()
 assert f.read_bytes()==('\n'.join(lines)+'\n').encode('utf8')
 assert len(lines)==len(v['lines'])==v['line_count']
 org={z['seq']:z for z in map(json.loads,rd(jp).splitlines()) if z['kind']!='ascii'}
 controls=0
 assert not v['choices'] and v['title_jp']==v['lines'][0]['jp']
 for n,(l,c) in enumerate(zip(v['lines'],lines),1):
  x=org.pop(l['index']);j=x['jp'].removesuffix('$')
  assert n==l['seq'] and j==l['jp'] and x['voice']==l['voice'] and x['speaker_jp']==l['speaker_jp'],(k,n,'source')
  assert bool(c.strip())==bool(j.strip())==bool(not l['empty_slot']) and c==c.strip(),(k,n,'empty')
  assert c.count(r'\n')>=j.count('\n') and c.count('\\')==2*j.count('\\')+c.count(r'\n'),(k,n,'slash')
  cp=c.replace('\\\\','\\')
  assert re.findall(r'<-?\d+>\\',cp)==re.findall(r'<-?\d+>\\',j),(k,n,'control')
  if j.startswith('<'):
   assert cp.startswith(j.split('\\')[0]+'\\')
   controls+=1
  assert not re.search(r'[ぁ-ヿ「」『』　―─〜]|(?<!…)…(?!…)|(?<!—)—(?!—)',c),(k,n,c)
  for a,b in ['“”','‘’','《》','（）']:
   assert c.count(a)==c.count(b),(k,n,a,c)
  if l['speaker_jp']:
   assert re.sub(r'^<-?\d+>\\','',cp).startswith('“') and c.endswith('”'),(k,n,c)
  assert c.count('…')==j.count('…') and c.count('～')>=j.count('～') and all(c.count(t)>=j.count(t) for t in ['！？','！！']),(k,n,j,c)
  for src,dst in [('羽田君','羽田君'),('渡来さん','渡来同学'),('山科京','山科京'),('玉泉日和子','玉泉日和子'),('針生先輩','针生前辈'),('針生蔵人','针生藏人'),('鷹志','鹰志'),('ロックバード','ＲＯＣ－ＢＩＲＤ'),('瑠樺','榴桦'),('クリヤ','栗谷'),('ハリュー・クロード','哈里·库洛德'),('美空学園','美空学院'),('柳木原','柳木原'),('明度','明度'),('濃度','浓度')]:
   if src in j:assert dst in c,(k,n,src,c)
  if x['voice']:common.setdefault(x['voice'],[]).append((k,n,j,c))
  total+=1;voices+=bool(x['voice'])
 ctl+=controls
 print(k,len(lines),v['voice_count'],controls,max(map(len,lines)),sha(jp),sha(f))
 extra.update((k,x['id']) for x in org.values())
assert extra==({('p02_01a','PC:10460:0'),('p02_01a','PC:10644:0'),('p02_01b','PC:5844:0'),('p02_01b','PC:5936:0'),('p02_01b','PC:6028:0')} if 'p02' in prefix else set())
if extra:
 rows=[line.split('\t') for line in rd(memo/'补充.tsv').splitlines()[1:]]
 assert extra=={(v[1],v[2]) for v in rows if len(v)==6}
same=0
for voice,z in common.items():
 if len(z)>1:
  if len({e[2] for e in z})==1:
   assert len({e[3] for e in z})==1,(voice,z)
   same+=1
  else: print('原异文',voice,z)
print('工程槽',total,'语音标记',voices,'控制前缀',ctl,'补充',len(extra),'复用同文语音组',same)
