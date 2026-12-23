"""Build from the original I9 and compare every changed member against the installed r08 baseline."""
import sys, importlib.util, json, hashlib, difflib
from pathlib import Path
from release import OLD, HERE, WORK, BACKUP, PACK, digest
BASE = HERE.parent / 'backend-20261216'
CHECKS = HERE.parent / 'agent-checks'

def build(rev):
    if not __debug__:
        raise RuntimeError('Assertions required')
    baseline = BACKUP / PACK
    profile = json.loads((CHECKS / 'r08.json').read_bytes())
    assert digest(baseline) == OLD == profile['delta']['pck']
    spec = importlib.util.spec_from_file_location('pck_builder', BASE / 'build.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert digest(Path(mod.__file__)) == profile['delta']['builder']
    mod.HERE = HERE
    mod.build(rev)
    folder = WORK / rev
    candidate = folder / PACK
    delta = json.loads((folder / 'delta.json').read_bytes())
    profile['delta'] = delta
    profile['core'] = (folder / 'core.json').relative_to(mod.ROOT).as_posix()
    (HERE / (rev+'.json')).open('x',encoding='utf8').write(json.dumps(profile,ensure_ascii=False,indent=2))
    # Retain the I9 build receipt separately. Publication uses the incremental r08 delta.
    changed = {}
    patches = []
    src, dst = mod.slot(baseline), mod.slot(candidate)
    assert src.keys() == dst.keys()
    with baseline.open('rb') as old, candidate.open('rb') as new:
        for name, (at,pos,size,md5) in src.items():
            to,rec,n,tag = dst[name]
            old.seek(at)
            new.seek(to)
            a, b = old.read(size), new.read(n)
            assert hashlib.md5(a).digest() == md5 and hashlib.md5(b).digest() == tag
            old.seek(pos+24)
            new.seek(rec+24)
            assert old.read(4)==new.read(4)
            if a == b:
                continue
            assert name in delta['changed'] and not name.startswith('formal/ui/')
            changed[name] = dict(before=mod.sha(a),after=mod.sha(b))
            patches.extend(difflib.unified_diff(a.decode().splitlines(True),b.decode().splitlines(True),
                                                fromfile='a/'+name,tofile='b/'+name))
    (folder / 'delta.json').rename(folder / 'from-I9.json')
    (folder / 'from-r08.diff').open('xb').write(''.join(patches).encode())
    result = dict(delta,base=OLD,changed=changed,unchanged=len(src)-len(changed))
    (folder / 'delta.json').open('x',encoding='utf8').write(json.dumps(result,indent=2))
    print('Changed vs r08',sorted(changed))
if __name__=='__main__':
    build(sys.argv[1])
