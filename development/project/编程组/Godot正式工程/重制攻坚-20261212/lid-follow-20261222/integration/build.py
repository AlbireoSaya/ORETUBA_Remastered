"""Cumulative, minimal overlay against the installed rev12 release."""
import argparse, sys, re, json
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import inventory as b
M=b.M
C,L,S,X,Y=[M+s for s in ('contract.gd','links.json','surface.gd','index.json','lids.json')]
def revision(name):
    assert re.fullmatch('r[0-9]{2}',name)
    return name
def replace(out,member,old,new):
    assert out[member].count(old)==1,(member,old[:150])
    out[member]=out[member].replace(old,new)
def bind(out,member,child):
    if out[child]!=b.F[child]:
        replace(out,member,b.sha(b.F[child]).encode(),b.sha(out[child]).encode())
def withdraw(out):
    links=deepcopy(b.links)
    for slot in b.retired:
        for group in ['gallery','gallery_scope']:
            del links[group][b.picture[slot]]
    for use in b.removed:
        del links['story'][str(use)]
    assert links['prelude']==b.links['prelude'] and len(links['story'])==381
    out[L]=b.pack(links)
    before=','.join(f'{u}:true' for u in sorted(map(int,b.links['story']))).encode()
    after=','.join(f'{u}:true' for u in sorted(map(int,links['story']))).encode()
    replace(out,C,before,after)
    assert set(re.findall(rb'([0-9]+):true',out[C]))=={k.encode() for k in links['story']}
    return {k:[r for r in rows if r['slot'] not in b.retired] for k,rows in b.records.items()}
def assemble(version,previous=None,eyes=None,details=None,paired=None,emit=False):
    assert int(version[1:])==(1 if not previous else int(previous[1:])+1)
    if previous:
        prior=b.HERE/previous
        previous_manifest=b.sha((prior/'manifest.json').read_bytes())
        assert b.sha((prior/'delta.json').read_bytes())==b.load(prior/'manifest.json')['delta_sha256']
        old=b.load(prior/'delta.json')
    else:
        old={'slots':[],'signatures':{}}
        previous_manifest=b.MANIFEST
    out=b.F.copy()
    sources={f'integration/{n}':b.sha((b.HERE/n).read_bytes()) for n in ('inventory.py','baseline.json')}
    records=withdraw(out)
    revisions={k:v for k,v in [('eyes',eyes),('details',details),('paired',paired)] if v}
    signatures={}
    if version!='r01':
        import merge
        signatures=merge.apply(out,sources,revisions)
    else:
        assert not revisions
    for child in ('basic','paired','custom','soft_lids','live','aloft'):
        bind(out,S,M+child+'.gdshader')
    for child in (L,X,Y,S,M+'paper.gdshader'):
        bind(out,C,child)
    for key in (L,X,Y):
        assert len(out[key])<1048576
    changed={k:v for k,v in out.items() if b.F.get(k)!=v}
    if version=='r01':
        assert set(changed)=={L,C}
    assert [len(records[k]) for k in b.groups]==[225,381,10]
    assert [sum(bool(r['eyes']) for r in records[k]) for k in b.groups]==[168,297,10]
    assert len({b.titles[r['slot']] for r in records['gallery']})==127
    slots=sorted(set(map(int,signatures))|b.retired)
    diff=set(old['slots'])^set(slots)
    diff.update(int(s) for s in signatures if signatures[s]!=old['signatures'].get(s))
    dest=b.OUT/version/'project'
    assert dest==dest.resolve() and b.OUT.drive.upper()=='E:'
    for key,blob in changed.items():
        path=dest/key
        assert path==path.resolve() and path.is_relative_to(dest)
        if previous and emit and not path.exists():
            earlier=b.OUT/previous/'project'/key
            if earlier.is_file() and earlier.read_bytes()==blob:
                path.parent.mkdir(parents=True,exist_ok=True)
                path.hardlink_to(earlier)
        b.save(path,blob,emit)
    assert {k.relative_to(dest).as_posix() for k in dest.rglob('*') if k.is_file()}==changed.keys()
    delta=b.pack(dict(base=b.PIN,version=version,previous=previous or 'rev12',
                   previous_manifest=previous_manifest,groups=127,static_slots=sorted(b.retired),removed_uses=sorted(b.removed),
                   slots=slots,incremental={'slots':sorted(diff)},revisions=revisions,signatures=signatures,**records))
    manifest=b.pack(dict(base=b.PIN,base_manifest=b.MANIFEST,version=version,sources=sources,
                    files={k:b.sha(v) for k,v in changed.items()},delta_sha256=b.sha(delta),gallery=225,story=381,groups=127))
    b.save(b.HERE/version/'delta.json',delta,emit)
    b.save(b.HERE/version/'manifest.json',manifest,emit)
    print(version,'manifest',b.sha(manifest),'delta',b.sha(delta),'incremental',sorted(diff))
    print('changed',list(changed))
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('version',type=revision)
    for k in ('previous','eyes','details','paired'):
        ap.add_argument('--'+k,type=revision)
    ap.add_argument('--emit',action='store_true')
    assemble(**vars(ap.parse_args()))

