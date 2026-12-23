"""Retire only rejected scratch encodings of this run, after the original has verified."""
from build import *
def restore():
    check_root()
    _,_,src=pck()
    art=json.loads((QA/'art.json').read_bytes())
    kept=raw_exceptions(src)
    jobs={k:r for k,r in art.items() if Path(k).stem in kept}
    assert len(jobs)==7 and not any(r[6] in kept for r in art.values())
    for k,r in jobs.items():
        dest=GAME/k
        old=dest.with_suffix('.webp')
        assert k.startswith(IMAGE_ROOTS) and dest.suffix=='.png' and dest.resolve()==dest
        assert (SRC/k).is_file() and digest(SRC/k)==dest.stem
        safe_write(dest,(SRC/k).read_bytes())
        assert digest(dest)==dest.stem and dest.stat().st_nlink==1
        if old.exists():
            assert old.resolve()==old and old.is_relative_to(GAME) and old.stat().st_nlink==1 and digest(old)==r[5]
            old.unlink()
    save_json(QA/'retained-ot.json',jobs)
    print(len(jobs),sum(r[0] for r in jobs.values()),sum(r[4] for r in jobs.values()))
if __name__=='__main__':restore()
