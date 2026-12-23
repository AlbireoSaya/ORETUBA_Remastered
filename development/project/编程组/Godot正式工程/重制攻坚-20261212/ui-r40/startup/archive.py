"""Store the transient diagnostic PCKs as byte-reproducible deltas from c01."""
from build import pk,v,BASE
import zipfile,sys,json
from publish import facts
LABELS=('diagTracePck','det01','det03','fast01','fast02','fast03','fast04','fast05','fast06','fast07')
ARCHIVE=v.RUNS/'startup-experiments.zip'
def restore(z,raw,label):
    index=json.loads(z.read('index.json'))
    meta=index['revisions'][label]
    assert index['base']==v.sha(raw)==BASE
    m=pk.parse(raw)
    for k,h in meta['overlay'].items():
        assert k in m
        m[k]=z.read(h)
        assert v.sha(m[k])==h
    out=pk.encode(raw,m)
    assert v.sha(out)==meta['pck']
    return out
def archive():
    src,pin=v.candidate('c01')
    assert pin==BASE
    raw=src.read_bytes()
    base=pk.parse(raw)
    index={'base':pin,'revisions':{}}
    seen=set()
    with zipfile.ZipFile(ARCHIVE,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for label in LABELS:
            path,identity=v.candidate(label)
            members=pk.parse(path.read_bytes())
            assert members.keys()==base.keys()
            diff={}
            for k,content in members.items():
                if content==base[k]:continue
                assert k.endswith('.gd')
                h=v.sha(content)
                if h not in seen:
                    z.writestr(h,content)
                    seen.add(h)
                diff[k]=h
            index['revisions'][label]={'pck':identity,'overlay':diff}
        z.writestr('index.json',json.dumps(index))
    report={'archive':facts(ARCHIVE),'redundant':{}}
    with zipfile.ZipFile(ARCHIVE) as z:
        assert z.testzip() is None
        for label in LABELS:
            p,pin=v.candidate(label)
            assert restore(z,raw,label)==p.read_bytes()
            assert p.resolve(strict=True)==p==v.RUNS/label/v.PACK and p.stat().st_nlink==1
            report['redundant'][label]=facts(p)
    v.emit(ARCHIVE.with_suffix('.json'),report)
    print('reconstituted byte for byte',len(LABELS),report['archive'])
if __name__=='__main__':
    if sys.argv[1]=='pack':archive()
    else:
        assert sys.argv[1] in LABELS
        dest=v.RUNS/v.name(sys.argv[2])
        assert not dest.exists() and dest.name.startswith('replica-')
        dest.mkdir()
        with zipfile.ZipFile(ARCHIVE) as z:
            raw=restore(z,v.candidate('c01')[0].read_bytes(),sys.argv[1])
        (dest/v.PACK).write_bytes(raw)
        v.emit(dest/'delta.json',{'pck':v.sha(raw)})
