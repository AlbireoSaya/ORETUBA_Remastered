"""Store the exact PCM16 produced by this engine's signed int32 RIFF importer.
The 32-bit source never leaves SRC. A projection can only enter the game after
a byte-for-byte comparison with every AudioStreamWAV loaded by the Godot SDK.
"""
from paths import *
from concurrent.futures import ThreadPoolExecutor
import re,struct
from compression import zstd
from sound_test import transform
from pcm import restore
import numpy as np

DIR=QA/'mixer'
TRIAL=DIR/'candidate.json'
RECEIPT=QA/'mix-approved.json'
DONE=QA/'mix-installed.json'

def get(path):
    return json.loads(path.read_bytes())

def sources():
    rows={k:v for k,v in get(QA/'waves.json').items() if v[5]==32}
    assert len(rows)==443 and sum(v[0] for v in rows.values())==139612272
    assert all(re.fullmatch(r'formal_data/media/[0-9a-f]{2}/[0-9a-f]{64}\.wav',k) and Path(k).stem[:2]==Path(k).parent.name for k in rows)
    return rows

def encode(item):
    k,row=item
    original=(SRC/k).read_bytes()
    assert sha(original)==Path(k).stem and len(original)==row[0]
    channels,rate,bits,frames=row[3:7]
    assert struct.unpack_from('<HHIIHH',original,20)==(1,channels,rate,rate*4*channels,4*channels,32)
    assert len(original)==44+frames*4*channels
    # Preserve signed high words. Do not resample, normalize or dither.
    words=np.frombuffer(original,'<i4',offset=44)
    samples=(words>>16).astype('<i2').tobytes()
    header=bytearray(original[:44])
    struct.pack_into('<I',header,4,len(samples)+36)
    struct.pack_into('<IHH',header,28,rate*2*channels,2*channels,16)
    struct.pack_into('<I',header,40,len(samples))
    converted=bytes(header)+samples
    wire=zstd.compress(bytes(header)+transform(converted,0,2,'b'),level=9)
    assert restore(zstd.decompress(wire))==converted
    return k,[len(wire),sha(wire),len(converted),sha(converted),bytes(header).hex()],wire

def prepare():
    check_root()
    lower_priority()
    assert not DONE.exists()
    saved={}
    with ThreadPoolExecutor(3) as pool:
        for k,row,wire in pool.map(encode,sources().items(),buffersize=8):
            safe_write(DIR/(Path(k).stem+'.bin'),wire)
            saved[k]=row
    save_json(TRIAL,saved)
    print('Mixer candidate',len(saved),sum(r[0] for r in sources().values()),sum(r[1] for r in sources().values()),sum(r[0] for r in saved.values()))

def validated():
    rows=sources()
    assert digest(TRIAL)==get(RECEIPT)['directory']
    data=get(TRIAL)
    assert rows.keys()==data.keys()
    return data

def approved():
    if not DONE.is_file():return {}
    entry=get(DONE)
    assert entry['approval']==digest(RECEIPT) and entry['files']==443
    return validated()

def install(run):
    from deploy import idle
    check_root()
    idle()
    assert re.fullmatch('[a-z0-9]+',run) and not DONE.exists()
    tested=QA/'runs'/run/'result.json'
    trial=get(tested)
    assert trial['mode']=='mixcheck' and trial['ok'] and not trial['errors']
    proof=trial['converted']
    assert proof['matches']==443 and proof['headers']==443 and proof['words']==34898195 and proof['refused']==443
    private=get(tested.with_name('private.json'))
    assert private['returncode']==0 and private['desktop_owned'] and private['desktop_closed'] and private['cleanup_ok']
    assert proof['directory']==digest(TRIAL)
    assert proof['verified']==sorted(Path(k).stem for k in sources())
    assert digest(QA/'runtime.delta.pck')==trial['delta']
    save_json(RECEIPT,{'directory':digest(TRIAL),'comparison':digest(tested),'run':run,'delta':trial['delta']})
    current=sources()
    actions=[]
    for k,row in validated().items():
        candidate=DIR/(Path(k).stem+'.bin')
        target=GAME/(k+'.zst')
        assert target.is_relative_to(GAME) and target.resolve()==target and target.stat().st_nlink==1
        prior=digest(target)
        assert prior in (current[k][2],row[1]) and digest(SRC/k)==Path(k).stem
        if prior!=row[1]:
            assert candidate.is_relative_to(DIR) and candidate.resolve()==candidate and candidate.stat().st_nlink==1
            assert digest(candidate)==row[1]
            actions.append((candidate,target,prior,row[1]))
    idle()
    for source,target,old,pin in actions:
        assert digest(source)==pin and digest(target)==old
        os.replace(source,target)
        assert digest(target)==pin
    result={'approval':digest(RECEIPT),'files':len(current),'saved':sum(r[1] for r in current.values())-sum(r[0] for r in validated().values())}
    save_json(DONE,result)
    print(result)

if __name__=='__main__':
    if sys.argv[1:]==['prepare']:prepare()
    elif len(sys.argv)==3 and sys.argv[1]=='install':install(sys.argv[2])
    else:raise SystemExit("prepare | install TEST")
