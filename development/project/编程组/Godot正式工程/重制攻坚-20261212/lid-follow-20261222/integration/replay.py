"""Recompute a pinned candidate from rev12 and all its input revisions.
This does not start the game or write to the installed version."""
import sys, re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import inventory as b
import build,verify

def check(label):
 assert re.fullmatch(r'r\d\d',label) and int(label[1:])>=1
 anchor=b.MANIFEST
 previous='rev12'
 old={}
 for n in range(1,int(label[1:])+1):
  version=f'r{n:02d}'
  f=b.HERE/version
  manifest=b.load(f/'manifest.json')
  delta=b.load(f/'delta.json')
  assert manifest['version']==delta['version']==version
  assert manifest['base']==delta['base']==b.PIN and manifest['base_manifest']==b.MANIFEST
  assert manifest['delta_sha256']==b.sha((f/'delta.json').read_bytes())
  assert delta['previous']==previous and delta['previous_manifest']==anchor
  assert delta['static_slots']==[981] and delta['removed_uses']==[81463,81508]
  assert [len(delta[g]) for g in b.groups]==[225,381,10]
  now=delta['signatures']|{'981':'static'}
  assert set(map(int,now))==set(delta['slots'])
  changed={int(k) for k in now.keys()|old.keys() if old.get(k)!=now.get(k)}
  assert sorted(changed)==delta['incremental']['slots'],n
  anchor=b.sha((f/'manifest.json').read_bytes())
  previous=version
  old=now
 build.assemble(label,None if label=='r01' else delta['previous'],**delta['revisions'])
 print('chain verified',label,anchor)
 if '--pck' in sys.argv:
  verify.verify(label,False)
if __name__=='__main__':
 check(sys.argv[1])

