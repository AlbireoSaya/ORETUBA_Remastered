"""Move large immutable GDScript literals out of the title's parser path.

The values come directly from the exact shipped scripts, including integer
and string types. Keep order, nested frozen flags and value bytes checked
separately to avoid depending on a JSON translation.
"""
from paths import *
from overlay import edit,read
from graph import reached,deps,PLAYER,SHARED,START
from compression import zstd
import re

FOLDER=QA/'compiled-data'
PATTERN=re.compile(r'^const +(\w+) *:?= *(\[|\{|[\(]).*?(?=^(?!\s|#|\]|\}|\)))',re.M|re.S)

def members(src):
    slots={}
    for k in sorted(reached(deps(src),PLAYER+SHARED+START)):
        s=src[k].decode()
        for row in PATTERN.finditer(s+'\nEND'):
            if len(row[0])>18500:
                key=k+':'+row[1]
                slots[key]=row[0].strip()
                assert row[2]+slots[key][-1] in ['[]','{}','()'] and key.startswith('formal/')
    assert len(slots)==12
    return slots
def setup(out):
    _,_,src=pck()
    slots=members(src)
    save_json(out/'literal.json',list(slots))
    # Isolate the source expressions from any patches or cached script globals.
    for i,text in enumerate(slots.values()):
        safe_write(out/('literal_%02d.gd'%i),('extends RefCounted\n'+text+'\n').encode())

def bake(label):
    check_root()
    _,_,src=pck()
    slots=members(src)
    base=QA/'runs'/label
    report=json.loads((base/'result.json').read_bytes())
    assert report['mode']=='literals' and report['ok'] and report['literals']['count']==len(slots)
    pins={}
    packet=bytearray(b'WinglessValues1\0')
    assert len(packet)==16
    for i,(key,text) in enumerate(slots.items()):
        raw=(base/('number_%02d.bin'%i)).read_bytes()
        assert (base/('literal_%02d.gd'%i)).read_bytes()==('extends RefCounted\n'+text+'\n').encode()
        sealed=report['literals']['types'][key]
        assert sealed[0] in ('Dictionary','Array','String') and sealed[2]==0,(key,sealed)
        block=zstd.compress(raw,level=17)
        assert zstd.decompress(block)==raw
        pins[key]=[len(packet),len(block),len(raw),sha(block),sha(text.encode()),sealed[0],sealed[1]]
        packet+=block
    safe_write(FOLDER/'values.bin',packet)
    save_json(FOLDER/'pins.json',dict(source=PIN,sha=sha(packet),members=pins))
    print('Ready',len(slots),sum(len(v.encode())for v in slots.values()),len(packet))
def install(src,new):
    slots=members(src)
    table=json.loads((FOLDER/'pins.json').read_bytes())
    raw=(FOLDER/'values.bin').read_bytes()
    assert table['source']==PIN and sha(raw)==table['sha'] and set(table['members'])==slots.keys()
    for key,text in slots.items():
        off,size,expanded,sig,source,kind,locked=table['members'][key]
        assert sha(text.encode())==source and sha(raw[off:off+size])==sig
        k,name=key.split(':')
        repl=('static var %s:%s = preload("res://fast/literals.gd").read(%d,%d,%d,"%s",%s)'%
                (name,kind,off,size,expanded,sig,str(bool(locked)).lower()))
        new[k]=edit(new.get(k,src[k]).decode(),text,repl).encode()
    new['fast/literals.gd']=read('fast/literals.gd').encode()
    new['fast/values.bin']=raw
if __name__=='__main__':bake(sys.argv[1])
