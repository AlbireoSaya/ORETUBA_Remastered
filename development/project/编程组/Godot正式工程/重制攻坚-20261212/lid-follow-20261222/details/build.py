"""Rebuild or check an isolated immutable details overlay on rev12."""
from reference import *
from pocket import build
from edits import edits
import argparse
import re
import sys

dump=lambda value:(json.dumps(value,sort_keys=False,ensure_ascii=False,indent=2)+'\n').encode()


def main(version,emit):
    assert re.fullmatch(r'r[0-9]{2}',version) and sys.dont_write_bytecode and __debug__
    assert not (T/version).is_symlink() and (T/version).resolve()==T/version
    def write(file,blob):
        if emit and not file.exists():
            file.parent.mkdir(parents=True,exist_ok=True)
            with file.open('xb') as f:
                f.write(blob)
        assert file.read_bytes()==blob,file
        return sha(blob)
    buf=bytearray()
    patches={}
    calibration=[]
    for n in selected:
        c=build(Card(n))
        b=c.raw.tobytes()
        assert c.raw.shape==c.before.shape and len(b)==c.patch['bytes']
        assert np.all(c.raw[...,3]>=c.before[...,3])
        assert sha(b)!=c.patch['digest'] and c.key not in patches
        patches[c.key]=dict(c.patch,offset=len(buf),digest=sha(b))
        buf.extend(b)
        calibration.append(dict(slot=n,key=c.key,gallery=c.gallery['config'],story=c.plot['config'],
                                original=c.patch['digest'],updated=sha(b),eyes=c.notes))
    programs={}
    shader_edits=edits()
    for change in shader_edits:
        for name in change['files']:
            text=programs.setdefault(name,payload(name).decode())
            assert text.count(change['before'])==1
            text=text.replace(change['before'],change['after'])
            assert text.count('{')==text.count('}') and text.count('(')==text.count(')')
            programs[name]=text
    report={'version':version,'base':pin,'manifest':base['manifest'],'slots':list(selected),
            'patch':write(HERE/version/'patch.json',dump(patches)),
            'edits':write(HERE/version/'edits.json',dump(shader_edits)),
            'atlas':write(T/version/'project/motion/events/iris.bin',buf),
            'calibration':calibration,'sources':{}}
    for p in sorted(HERE.glob('*.py')):
        report['sources'][p.name]=write(T/version/'source'/p.name,p.read_bytes())
    receipt=write(HERE/version/'checks.json',dump(report))
    print(version,receipt,len(buf),len(patches),sum(len(v['eyes']) for v in calibration),report['atlas'])


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('version')
    cli.add_argument('--emit',action='store_true')
    args=cli.parse_args()
    main(args.version,args.emit)
