"""Godot Variant scene bank. One independently checked frame per original document."""
from paths import *
from compression import zstd
from concurrent.futures import ThreadPoolExecutor
NAME='WinglessStory.wdb'
def sources():
    originals=json.loads((QA/'documents.json').read_bytes())
    all_files=json.loads((QA/'source.json').read_bytes())
    paths=set(originals)
    paths.update(k for k in all_files if k.startswith('formal_data/执行稿/r07/scenes/') and k.endswith('.json'))
    paths.update(['formal_data/执行稿/r07/manifest.json','formal_data/image-library/index.json',
        'formal_data/audio-exact-byte-aliases.json'])
    assert paths <= all_files.keys()
    return sorted(paths),originals

def compile_db(label):
    from host import unit
    lower_priority()
    check_root()
    paths,originals=sources()
    save_json(QA/'source-documents.json',paths)
    source=QA/'runs'/label
    if not (source/'result.json').exists():unit('database',label)
    stats=json.loads((source/'result.json').read_bytes())
    assert stats['ok'] and stats['db']['rows']==len(paths)
    index=json.loads((source/'index.json').read_bytes())
    assert set(paths)==set(index)
    blocks=(source/'blocks.dat').read_bytes()
    def convert(k):
        n,rawsha,start,compressed,decoded,expected=index[k]
        if k in originals:
            assert originals[k][:2]==[n,rawsha]
        assert digest(SRC/k)==rawsha and n==(SRC/k).stat().st_size
        frame=blocks[start:start+compressed]
        raw=zstd.decompress(frame)
        assert len(raw)==decoded and expected==sha(raw)
        z=zstd.compress(raw,level=15)
        if len(z)>=len(frame):z=frame
        assert zstd.decompress(z)==raw
        return k,z
    blob=bytearray(b'WFO-VARIANT-1\0\0\0')
    catalog={}
    with ThreadPoolExecutor(4) as ex:
        for k,z in ex.map(convert,paths,buffersize=12):
            n,rawsha,_,_,decoded,expected=index[k]
            catalog[k]=[n,rawsha,len(blob),len(z),decoded,sha(z),int(k in originals)]
            blob.extend(z)
    safe_write(GAME/NAME,blob)
    save_json(QA/'bank.json',catalog)
    print('Compiled and verified',len(catalog),len(blob),sha(blob),flush=True)

if __name__=='__main__':compile_db(sys.argv[1])
