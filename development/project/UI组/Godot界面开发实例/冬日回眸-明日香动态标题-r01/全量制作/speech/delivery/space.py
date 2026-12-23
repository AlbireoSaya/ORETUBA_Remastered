"""Count retained byte lengths and hard links without reading unrelated files or deleting anything."""
from review import *
import collections
def inventory(roots):
    occurrences=collections.Counter()
    seen={}
    extras={}
    for label,root in roots.items():
        assert root.resolve()==root and root.is_dir()
        totals=collections.Counter()
        for q in root.rglob('*'):
            if q.is_symlink() or q.is_junction() or not q.is_file():continue
            st=q.stat()
            n=st.st_size
            key=(st.st_dev,st.st_ino)
            assert st.st_ino
            totals['files']+=1
            totals['logical']+=n
            if st.st_nlink>1:totals['linked']+=n
            if key not in seen:seen[key]=(n,st.st_nlink,label)
            else:assert seen[key][:2]==(n,st.st_nlink)
            occurrences[key]+=1
        extras[label]=dict(totals)
    unique=0
    duplicate=0
    external=0
    by_origin=collections.Counter()
    for key,(n,links,group)in seen.items():
        assert occurrences[key]<=links
        if occurrences[key]<links:external+=n
        else:by_origin[group]+=n
        unique+=n
        duplicate+=n*(occurrences[key]-1)
    logical=sum(t['logical'] for t in extras.values())
    assert logical==unique+duplicate and unique==external+sum(by_origin.values())
    return dict(roots=extras,logical=logical,duplicate_links=duplicate,unique=unique,
                reference_outside=external,unique_within=unique-external,first_location=dict(by_origin))
def snapshot():
    roots={'test':U,'evidence':M,'speech':SD}
    base=read(U/'baseline.json')['inputs']
    doc=read(U/'installation.json') if (U/'installation.json').exists()else {}
    source=doc.get('inputs',read(U/'overlay.json')['overlay'])
    if doc:assert not (U/'Windows/AsukaMotion.pck').exists()
    before=manifest_rows(E/'冻结清单.sha256')
    actual=inventory(roots)
    unchanged=sum(p.stat().st_size for p in WIN.iterdir()if p.name!='AsukaMotion.pck')
    assert all(sha(p)==before['Windows/'+p.name] for p in WIN.iterdir()if p.name!='AsukaMotion.pck')
    actual.update(unchanged_windows=unchanged,asset=BASE_ASSETS.stat().st_size,
        prior_pck=59070048,live_pck=BASE_PACK.stat().st_size,live_delta=BASE_PACK.stat().st_size-59070048,
        changed_program=sum((SRC/k).stat().st_size for k,h in source.items() if doc and base.get(k)!=h),
        shared_inputs=read(U/'overlay.json')['shared'],installed=bool(doc),
        roots_relative={k:v.relative_to(R).as_posix()for k,v in roots.items()},free=shutil.disk_usage(S).free,
        deleted_existing=0,unit='logical byte lengths per physical file; not allocated blocks')
    return actual
if __name__=='__main__':
    state=snapshot()
    if '--receipt' in sys.argv:
        out=U/'space.json'
        assert state['installed'] and not out.exists()
        dump(out,state)
    print(state)

