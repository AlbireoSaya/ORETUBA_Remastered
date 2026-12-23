"""Isolated before/after instrumentation. No live replacement API."""
from pathlib import Path
import sys, hashlib, json, argparse, os, re, shutil
Q=Path(__file__).resolve().parent
B=Q.parent
P=B.parent/'portrait-reuse-20261220/release2'
p=P/'cast_release.py'
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and Q.drive.upper()=='X:' and p.resolve(strict=True)==p and hashlib.sha256(p.read_bytes()).hexdigest()=='7a71ea0b2b792eef13da9b81e4e3c0a1e4bc3c0a3b4173da6d73d66ba715e033'):
    raise SystemExit('invalid base')
sys.path.insert(0,str(P))
import cast_release as c
from cast_release import ROOT,pinned,sha,digest,canonical,pk,require,emit,plain,GAME,PACK
T=ROOT/'临时/Wingless-Polish-20261221'
OUT=plain(T/'release',directory=True)
for key in ('TEMP','TMP','TMPDIR'):os.environ[key]=str(plain(T/'qa/temp',directory=True))
PIN='09e79587b54e95d1a6a9eb6a68cc8ae888d421998aaa7762a701580af8d1dc34'
REUSE='formal/portrait_reuse.gd'
STORE='formal/unified_picture_store.gd'
def build():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('label')
    parser.add_argument('phase',choices=('before','after'))
    parser.add_argument('--reuse',required=True)
    parser.add_argument('--store')
    parser.add_argument('--final',default='')
    a=parser.parse_args()
    require(re.fullmatch(a.phase+'[0-9][0-9]',a.label),'label')
    require(a.phase=='after' or not a.store,'store')
    require(re.fullmatch(r'([a-z0-9_-]+/)*',a.final),'label')
    base=pinned(c.OUT/'portrait02'/PACK,PIN,shared=True)
    require(digest(GAME/PACK)==PIN and shutil.disk_usage(OUT).free>len(base)*4,'live drift or low space')
    original=pk.parse(base)
    require(len(original)==882 and pk.verify_refs(original)==518,'source count')
    sample=plain(T/'perf/profile'/a.phase/'project',directory=True)
    changes={REUSE:pinned(sample/REUSE,a.reuse)}
    if a.store:
        control=sample/STORE if (sample/STORE).is_file() else B/'perf'/a.final/'project'/STORE
        changes[STORE]=pinned(control,a.store)
    for k,v in changes.items():
        require(v and original[k]!=v and b'\0' not in v and all(k not in x['code'] and k!=s for s,x in c.h.fast.items()),'source protection')
    require(b'func profile(' in changes[REUSE] and b'get_ticks_usec(' in changes[REUSE],'no timing')
    out=OUT/a.label
    require(not os.path.lexists(out),'existing case')
    after=pk.encode(base,original|changes)
    mapped=pk.parse(after)
    require(mapped==original|changes and pk.verify_refs(mapped)==518,'unexpected delta')
    obj={'label':a.label,'format':'profile-only','phase':a.phase,'source':digest(Path(__file__).resolve()),'pck':sha(after),'base':PIN,'overlay':{k:sha(v) for k,v in changes.items()}}
    out.mkdir()
    emit(out/PACK,after)
    emit(out/'delta.json',canonical(obj))
    print(a.label,obj['pck'],digest(out/'delta.json'))
if __name__=='__main__':build()
