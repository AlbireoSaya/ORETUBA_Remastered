import csv,hashlib,json
from pathlib import Path as P
s=P(__file__).resolve().parent
d=s.parent
w=d.parents[1]
t=w/'译稿/ot'
f=P('临时/全剧情重译资料-20261211-r01/02_工程双语与成品对照/项目六源双语/scene_ot.jsonl')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def base(line):return line.split('  ',1)
def lookup(n):return t/(n+'.txt')
original=d/'冻结.sha256'
assert sha(original)=='dfa22ee2f6937c54a72123e702cb6d8af08d748196b1bc6be7698a18fcb8a261'
patches={'s01_08d0':(23,'万兔丝吼','汪次嘶吼','同场19同口令'),'s01_14e':(67,'羽田宅','羽田家','作品表羽田邸')}
if __name__=='__main__':
 previous={w/name:h for h,name in map(base,original.read_text('utf8').splitlines())}
 backup={lookup(n):s/'旧版'/lookup(n).relative_to(w) for n in patches}
 for p,h in previous.items():assert sha(backup.get(p,p))==h,p
 sc={a['script']:a['lines']for a in map(json.loads,f.open(encoding='utf8')) if a['script'] in patches}
 delta=list(csv.DictReader((s/'差量.tsv').open(encoding='utf8'),delimiter='\t'))
 assert len(delta)==len(patches)
 for n,(seq,old,new,why) in patches.items():
  p=lookup(n)
  b=backup[p]
  before=b.read_text('utf8').splitlines()
  current=p.read_text('utf8').splitlines()
  k=seq-1
  assert len(before)==len(current)==len(sc[n])
  assert [j for j,ab in enumerate(zip(before,current))if ab[0]!=ab[1]]==[k]
  assert before[k].count(old)==1 and before[k].replace(old,new)==current[k]
  assert b.read_bytes().replace(old.encode(),new.encode())==p.read_bytes()
  row=next(v for v in delta if v['script']==n)
  assert [row[u]for u in 'seq jp before after before_sha256 after_sha256'.split()]==[str(seq),sc[n][k]['jp'],before[k],current[k],sha(b),sha(p)]
 assert all(lookup('s01_08d0').read_text('utf8').splitlines()[k-1].startswith('“汪次嘶吼！') for k in (19,23))
 assert all(not any(old in p.read_text('utf8')for _,old,_,_ in patches.values()) for p in t.glob('s01_*.txt'))
 v=d/'冻结-r02.sha256'
 if v.exists():
  for h,name in map(base,v.read_text('utf8').splitlines()):assert sha(w/name)==h,name
 print('原清单所列',len(previous),'两处差量均通过')
