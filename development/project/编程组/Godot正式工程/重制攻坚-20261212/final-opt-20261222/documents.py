"""Compress independent scene documents. Preserve the original bytes and all in-game pins."""
from paths import *
from compression import zstd
from collections import Counter
ROOTS=('formal_data/image-library/scenes/', 'formal_data/presentation-media/',
       'formal_data/ota-compiled-r01/scenes/', 'formal_data/manuscript-r01/scenes/',
       'prelude-source/integration/full-pack/scenes/')
def main():
    check_root()
    lower_priority()
    inv=json.loads((QA/'source.json').read_bytes())
    table={}
    count=Counter()
    for k,n in inv.items():
        if not k.startswith(ROOTS) or not k.endswith('.json') or n<4096:continue
        raw=(SRC/k).read_bytes()
        assert len(raw)==n and isinstance(json.loads(raw),(list,dict))
        assert n<16*1024**2
        data=zstd.compress(raw,level=13)
        assert zstd.decompress(data)==raw
        if len(data)+1024>=n:continue
        safe_write(GAME/(k+'.zst'),data)
        table[k]=[n,sha(raw),len(data),sha(data)]
        count[next(r for r in ROOTS if k.startswith(r))]+=n-len(data)
    print(len(table),sum(count.values()),count)
    save_json(QA/'documents.json',table)
if __name__=='__main__': main()
