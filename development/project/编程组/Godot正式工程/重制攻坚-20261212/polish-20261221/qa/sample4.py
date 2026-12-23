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
    parser.add_argument('owner')
    parser.add_argument('--cg',required=True)
    a=parser.parse_args()
    require(re.fullmatch('sample[0-9][0-9]',a.label) and re.fullmatch('(?:preview|r)[0-9][0-9]',a.owner),'label')
    base=pinned(c.OUT/'portrait02'/PACK,PIN,shared=True)
    require(digest(GAME/PACK)==PIN and shutil.disk_usage(OUT).free>len(base)*4,'drift or low space')
    original=pk.parse(base)
    require(len(original)==882 and pk.verify_refs(original)==518,'source count')
    cg=B/'cg'/a.owner
    meta=json.loads(pinned(cg/'manifest.json',a.cg))
    fields=meta['delta']
    scope={'motion/events.gd','motion/events/contract.gd','motion/events/links.json','motion/events/lids.json','motion/events/surface.gd','motion/events/lids.bin','motion/events/paired.gdshader','motion/events/soft_lids.gdshader','motion/events/basic.gdshader','motion/events/custom.gdshader','motion/events/paper.gdshader'}
    require(meta['base']==PIN and set(fields)==scope,'scope')
    changes={REUSE:pinned(B/'perf/r01/project'/REUSE,'bcac1fd940b0bc9a207f5531d5e45ba0ec992a00e1ef5c603b6a0dec7673e229')}
    for k,row in fields.items():
        require(row['old']==(sha(original[k]) if k in original else None),'prior')
        changes[k]=pinned(cg/'project'/k,row['new'])
    for k,v in changes.items():
        require(v and original.get(k)!=v and all(k not in x['code'] and k!=s for s,x in c.h.fast.items()),'source protection')
    out=OUT/a.label
    require(not os.path.lexists(out),'existing')
    after=pk.encode(base,original|changes)
    mapped=pk.parse(after)
    require(mapped==original|changes and pk.verify_refs(mapped)==518,'unexpected delta')
    obj={'label':a.label,'format':'preview-only','cg':a.cg,'source':digest(Path(__file__).resolve()),'pck':sha(after),'base':PIN,'overlay':{k:sha(v) for k,v in changes.items()}}
    out.mkdir()
    emit(out/PACK,after)
    emit(out/'delta.json',canonical(obj))
    print(a.label,obj['pck'],digest(out/'delta.json'))
if __name__=='__main__':build()
