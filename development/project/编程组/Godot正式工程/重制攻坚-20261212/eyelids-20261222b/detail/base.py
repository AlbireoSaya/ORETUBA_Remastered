"""Cumulative shader fragments against the installed 05 frame."""
from pathlib import Path
import hashlib, json

HERE=Path(__file__).resolve().parent
OLD=HERE.parents[1]/'eyelids-20261222/integration/r05'
EVENTS=OLD/'project/motion/events'
PIN='ea50d6224dd6e93f86c3829d0e64484488ac973095261fee7a067c84e15cff55'
sha=lambda raw:hashlib.sha256(raw).hexdigest()
assert sha((OLD/'manifest.json').read_bytes())==PIN
scope=json.loads((HERE.parent/'integration/baseline.json').read_bytes())
assert scope['base']=='f61cef88f72b51373cf7bd7b14ffaad3a6be51e232466ce3bcecf31cb30ed06f'
programs={}
for r in scope['gallery']+scope['story']:
    programs.setdefault(r['slot'],set()).update(r['programs'])


def read(name):
    filename=name+'.gdshader'
    data=(EVENTS/filename).read_bytes()
    assert sha(data)==json.loads((OLD/'manifest.json').read_bytes())['files']['motion/events/'+filename]
    return data.decode()


def section(name,header):
    v=read(name)
    assert v.count(header)==1
    ix=v.index(header)
    end=v.index('\n    }',ix)+6
    return v[ix:end]


def edit(slots,program,before,after):
    assert all(program in programs[s] for s in slots)
    return dict(slots=sorted(slots),files=[program+'.gdshader'],before=before,after=after)


def emit(tag,rows):
    touched=set()
    for file in sorted({x for r in rows for x in r['files']}):
        src=read(file.split('.')[0])
        edits=[]
        for row in rows:
            if file not in row['files']:continue
            old,new=row['before'],row['after']
            assert old and old!=new and src.count(old)==1,(file,old[:80])
            pos=src.index(old)
            edits.append((pos,pos+len(old),new))
            touched.update(row['slots'])
        prev,parts=0,[]
        for start,end,new in sorted(edits):
            assert start>=prev,(file,start,prev)
            parts.extend((src[prev:start],new))
            prev=end
        v=''.join(parts)+src[prev:]
        assert v.count('(')==v.count(')') and v.count('{')==v.count('}')
        print(file,len(v)-len(src))
    f=HERE/tag/'edits.json'
    f.parent.mkdir(exist_ok=True)
    raw=(json.dumps(rows,ensure_ascii=False,indent=2)+'\n').encode()
    if not f.exists():
        with f.open('xb') as stream:stream.write(raw)
    assert f.read_bytes()==raw
    print(tag,sha(raw),len(touched),sorted(touched))
