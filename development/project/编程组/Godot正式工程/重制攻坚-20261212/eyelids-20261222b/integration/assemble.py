"""Cumulative shader and atlas overlays on blink05. Run without --emit to verify."""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import baseline as b
import tiles

scope = b.reuse('scope','18878ee91e9b12d1ff35e88d9993fbff1d9a3e83ac10ea9d42b28cef5668d91c')
assert sys.modules.setdefault('scope',scope) is scope
old = b.reuse('assemble','f5fa5d495a82527ea14e306dbfbade3eec786f37bd1e0f4b37bd1a06b091d32e')
sys.path.insert(0,str(b.HERE))
assert old.b is b and old.tiles is tiles and old.scope is scope
assert len(old.SLOTS)==200 and old.PROGRAMS=={'paired','soft_lids','basic','paper','custom'}
release, assembly, verify, changed = old.release, old.assembly, old.verify, old.changed


def check_output_directory(path):
    assert b.WORK.is_absolute() and b.WORK.drive.upper()=='E:'
    assert path.resolve()==path and path.is_relative_to(b.WORK), path
    assert os.name=='nt' and b.WORK.resolve()==b.WORK


def read(version, validate_payload=True):
    folder = b.HERE / release(version)
    meta = b.load(folder/'manifest.json')
    assert meta['base']==b.PIN and meta['version']==version and meta['base_manifest']==b.OLD_MANIFEST
    assert b.sha((folder/'delta.json').read_bytes())==meta['delta_sha256']
    report = b.load(folder/'delta.json')
    assert report['base']==b.PIN and report['version']==version
    if validate_payload:
        files=b.files.copy()
        root=b.WORK/version/'project'
        check_output_directory(root)
        assert set(meta['files'])=={f.relative_to(root).as_posix() for f in root.rglob('*') if f.is_file()}
        for path, digest in meta['files'].items():
            assert path.startswith(b.PREFIX)
            key=path[len(b.PREFIX):]
            blob=(root/path).read_bytes()
            assert b.sha(blob)==digest and files[key]!=blob
            files[key]=blob
        verify(files,report.get('panels',{}))
    return meta,report


def write(version,prev,payload,meta,delta,emit):
    small=b.HERE/version
    large=b.WORK/version/'project'
    check_output_directory(large)
    assert not (small/'project').exists()
    for name,blob in payload.items():
        output=large/name
        check_output_directory(output)
        # One immutable copy of each unchanged asset on E:. Never link live
        # or historical packs, shader inputs or unrelated working trees.
        if emit and prev and not output.exists():
            older=b.WORK/prev/'project'/name
            check_output_directory(older)
            if older.exists() and older.read_bytes()==blob:
                output.parent.mkdir(parents=True,exist_ok=True)
                output.hardlink_to(older)
        b.save(output,blob,emit)
    b.save(small/'delta.json',b.pack(delta),emit)
    b.save(small/'manifest.json',b.pack(meta),emit)
    assert {p.name for p in small.iterdir()}=={'manifest.json','delta.json'}
    assert read(version)==(meta,delta)


def run(version,skin,detail,previous,emit):
    b.verify_installed()
    revisions = {name:release(rev) for name,rev in [('skin',skin),('detail',detail)] if rev!='-'}
    assert revisions
    data, sources, owners, proofs, report = assembly(revisions)
    current = changed(proofs,{})
    assert current['slots']==sorted(map(int,owners)) and set(current['slots'])<=old.SLOTS-{0}
    previous_sha=b.OLD_MANIFEST
    previous_proofs={}
    if previous:
        assert release(previous)<version
        _, earlier=read(previous)
        previous_sha=b.sha((b.HERE/previous/'manifest.json').read_bytes())
        previous_proofs=earlier['signatures']
    else:
        assert version=='r01'
    incremental=changed(proofs,previous_proofs)
    delta=dict(version=version,base=b.PIN,previous=previous or 'blink05',previous_manifest=previous_sha,
               owners=owners,signatures=proofs,incremental=incremental,**current)
    if report:
        delta['panels']=report
    payload={b.PREFIX+n:blob for n,blob in data.items() if b.files[n]!=blob}
    assert incremental['slots'] and payload
    meta={k:b.meta[k] for k in ('gallery','story','motion_cards','patched','remaining')}
    meta.update(version=version,base=b.PIN,base_manifest=b.OLD_MANIFEST,sources=sources,
                delta_sha256=b.sha(b.pack(delta)),files={k:b.sha(v) for k,v in payload.items()})
    for rel,digest in sources.items():
        root=b.T if '/project/' in rel else b.HERE.parent
        assert b.sha((root/rel).read_bytes())==digest
    write(version,previous,payload,meta,delta,emit)
    print(version,'manifest',b.sha(b.pack(meta)),'delta',meta['delta_sha256'])
    print('Cumulative scopes',len(current['gallery']),len(current['story']),len(current['cards']))
    print('Incremental gallery',[r['slot'] for r in incremental['gallery']])
    print('Incremental story',incremental['uses'])
    print('Changed files',sorted(payload))
    return meta


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('version',type=release)
    ap.add_argument('skin')
    ap.add_argument('detail')
    ap.add_argument('--previous',type=release)
    ap.add_argument('--emit',action='store_true')
    run(**vars(ap.parse_args()))
