"""Build an independent Godot 4.7 release PCK from r10 plus the r40 source tree."""
import argparse, collections, fnmatch, hashlib, json, re, runpy, struct
from pathlib import PurePosixPath
from r40paths import ENGINE, HERE, PACK, PIN, R10, RUNS, TASK, digest, emit, name, sha

UID = '.godot/uid_cache.bin'
DISPLAY = {'window_settings.gd','formal/ui/h12_sides.gdshader'}
PROJECT = TASK/'project'
FIXED = {'project.binary', *DISPLAY, '.godot/extension_list.cfg'}
HEROES = ('asuka','kyo','hiyoko','naru','misaki','kobato','ai')
STICKER_DIR = 'flowchart/art/chapter_stickers/'
RESERVED = ('system/assets/samples/', 'system/sample/', *(STICKER_DIR+k+'.png' for k in HEROES))

def parse(data):
    assert data[:4] == b'GDPC' and struct.unpack_from('<5IQ',data,4)==(4,4,7,2,2,112)
    index, = struct.unpack_from('<Q',data,32)
    assert index%16==0 and 112<=index<=len(data)-4
    count, = struct.unpack_from('<I',data,index)
    pos = index+4
    found = {}
    extents = []
    for i in range(count):
        n, = struct.unpack_from('<I',data,pos)
        assert n%4==0 and 0<n<4096
        raw = data[pos+4:pos+4+n]
        key = raw.rstrip(b'\0').decode('utf8')
        assert key and key==PurePosixPath(key).as_posix() and not key.startswith(('/', '../'))
        assert '..' not in PurePosixPath(key).parts and not any(c in key for c in '\\\0:')
        assert key not in found and len(raw)-len(raw.rstrip(b'\0'))<4
        pos += n+4
        off, size, md5, flags = struct.unpack_from('<QQ16sI',data,pos)
        assert flags==0 and off%16==0 and 112+off+size<=index
        chunk = data[112+off:112+off+size]
        assert hashlib.md5(chunk).digest()==md5, key
        found[key] = chunk
        extents.append((112+off,112+off+size))
        pos+=36
    cursor=112
    for start,end in sorted(extents):
        assert cursor<=start and not any(data[cursor:start])
        cursor=end
    assert pos==len(data) and not any(data[cursor:index])
    assert list(found)==sorted(found) and len({k.casefold() for k in found})==count
    return found

def encode(header, members):
    out=bytearray(header[:112])
    directory=bytearray(struct.pack('<I',len(members)))
    for key,payload in sorted(members.items()):
        k=key.encode()
        k+=bytes(-len(k)%4)
        directory.extend(struct.pack('<I',len(k))+k)
        directory.extend(struct.pack('<QQ16sI',len(out)-112,len(payload),hashlib.md5(payload).digest(),0))
        out.extend(payload)
        out.extend(bytes(-len(out)%16))
    struct.pack_into('<Q',out,32,len(out))
    return bytes(out+directory)

def uid_entries(data):
    count, = struct.unpack_from('<I', data,0)
    pos = 4
    result = []
    for i in range(count):
        uid,n=struct.unpack_from('<QI',data,pos)
        chunk=data[pos:pos+12+n]
        path=chunk[12:].decode('utf8')
        assert path.startswith('res://') and n<4096
        result.append((uid,path[6:],chunk))
        pos+=12+n
    assert pos==len(data)
    return result

def original():
    data=R10.read_bytes()
    assert sha(data)==PIN
    members=parse(data)
    assert len(members)==868
    # Reuse the signed-off backend reader and cross-check every r10 member.
    records=runpy.run_path(str(ENGINE/'backend-20261216/build.py'))['slot'](R10)
    assert records.keys()==members.keys()
    for k,(off,_,size,digest16) in records.items():
        assert data[off:off+size]==members[k] and hashlib.md5(members[k]).digest()==digest16
    return data[:112],members

def overlay(includes,excludes):
    found={}
    for path in PROJECT.rglob('*'):
        assert path.resolve()==path and not path.is_symlink()
        if path.is_dir():
            continue
        key=path.relative_to(PROJECT).as_posix()
        if (includes and not any(fnmatch.fnmatchcase(key,c) for c in includes)) or any(
                 fnmatch.fnmatchcase(key,c) for c in excludes):
            continue
        assert key not in FIXED and key!=UID and not key.startswith(('.','tests/'))
        assert path.suffix.lower() in {'.gd','.gdshader','.png','.pcm','.jpg','.tres','.ttf','.webp','.wav','.ogg','.svg','.json'},key
        payload=path.read_bytes()
        assert payload and not key.endswith(('probe.gd','trace.gd')),key
        if path.suffix in {'.gd','.gdshader','.tres'}:
            assert b'\0' not in payload and not re.search(r'(?i)[a-z]:[/\\](?:ZCode |CodeX_|E盘暂存)',payload.decode('utf8')),key
        found[key]=payload
    return found

def logical(key):
    return key.removesuffix('.remap').removesuffix('.import')

def verify_refs(members):
    keys=set(members)|{logical(k) for k in members}
    targets=set()
    for path,payload in members.items():
        if path.endswith(('.gd','.gdshader')):
            matches=re.findall(rb'''\bpreload\s*\(\s*["']res://([^"']+)["']''',payload)
        elif path.endswith(('.remap','.import')):
            matches=re.findall(rb'''(?m)^path(?:\.\w+)?\s*=\s*"res://([^"]+)"''',payload)
        else:
            continue
        for b in matches:
            ref=b.decode()
            targets.add(ref)
            assert ref in keys,(path,ref)
    return len(targets)

def build(label, includes=(), excludes=(), removal=None):
    assert name(label)!='r10'
    source_header, old=original()
    updates=overlay(includes,excludes)
    new={**old,**updates}
    dropped={}
    uids=[]
    if removal:
        assert not includes and not excludes
        from retire import mapper, verify_dynamic, check_refs
        policy=json.loads(removal.read_bytes())
        assert policy['source']==PIN and policy['overlay']=={k:sha(v) for k,v in updates.items()}
        dropped=policy['removed']
        assert set(dropped)<=old.keys()-updates.keys()-FIXED-{UID}
        protected={dest for k,paths in mapper(old).items() if k.startswith(RESERVED) for dest in paths}
        assert not protected & dropped.keys() and not check_refs(new,dropped)
        for key,rule in dropped.items():
            assert not key.startswith(RESERVED) and sha(new[key])==rule['sha256'] and rule['reason']
            del new[key]
        keep=[]
        retired={logical(k) for k in dropped}
        for uid,path,raw in uid_entries(old[UID]):
            if path in retired:
                uids.append([uid,path])
            else:
                keep.append(raw)
        new[UID]=struct.pack('<I',len(keep))+b''.join(keep)
        assert not set(k for _,k,_ in uid_entries(new[UID])) & retired
        assert verify_dynamic(new)==policy['retained_dynamic']
    assert all(new[k]==old[k] for k in FIXED)
    target_count=verify_refs(new)
    data=encode(source_header,new)
    folder=RUNS/label
    folder.mkdir()
    pack=folder/PACK
    with pack.open('xb') as f:
        f.write(data)
    actual=parse(pack.read_bytes())
    assert new==actual and digest(pack)==sha(data)
    assert overlay(includes,excludes)==updates, 'Source changed during build'
    report={'base':PIN,'pck':sha(data),'bytes':len(data),'items':len(actual),'builder':digest(HERE/'pck40.py'),
            'references':target_count,'overlay':{k:sha(v) for k,v in updates.items()},
            'includes':includes,'excludes':excludes,'removed':dropped,'uid_removed':uids,
            'added':{k:{'after':sha(v),'size':len(v)} for k,v in actual.items() if k not in old},
            'changed':{k:{'before':sha(old[k]),'after':sha(v),'previous':len(old[k]),'size':len(v)}
                       for k,v in actual.items() if k in old and old[k]!=v},
            'unchanged':sum(k in old and v==old[k] for k,v in actual.items())}
    assert report['items']==len(old)-len(dropped)+len(report['added'])
    emit(folder/'delta.json',report)
    emit(folder/'inventory.json',{k:[len(v),sha(v)] for k,v in actual.items()})
    print(label,report['pck'],report['bytes'],report['items'],len(report['added']),len(report['changed']),len(dropped))
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('label')
    parser.add_argument('--include',action='append',default=[])
    parser.add_argument('--exclude',action='append',default=[])
    parser.add_argument('--remove',help='pinned removal manifest in ui-r40/release')
    args=parser.parse_args()
    if args.remove:
        assert (HERE/args.remove).resolve().parent==HERE
    build(args.label,args.include,args.exclude,HERE/args.remove if args.remove else None)
