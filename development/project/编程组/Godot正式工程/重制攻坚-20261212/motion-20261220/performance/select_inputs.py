"""Pin per-owner inputs without re-encoding shipping scripts.

Dry comparison is the default. The explicit --write path is reserved for an
approved handoff. It only creates new files beneath the performance module.
The bridge recipe is evidence and never goes in the production list.
"""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from pathlib import Path
from diagnose import BASE, HERE, I, F, sha
from validator_chains import audit, overlay

SHARED = {
    'hub':('startup','system/hub.gd'),
    'opening':('startup','formal/main_opening_preparation.gd'),
    'poses':('streaming','formal/ot_approx_transition_adapter.gd')
}
CAT='formal/presentation_catalog.gd'
PIC='formal/unified_picture_store.gd'
SESSION='formal/session.gd'
BRIDGE=('formal/player.gd','formal/presentation.gd')
ALLOWED={CAT,PIC,SESSION}|{row[1] for row in SHARED.values()}


def checked(root,path,digest):
    assert re.fullmatch('[0-9a-f]{64}',digest)
    file=(root/path).resolve(strict=True)
    assert file.is_relative_to(root.resolve(strict=True))
    raw=file.read_bytes()
    assert sha(raw)==digest, path
    return raw


def read_only(base,trial,key):
    # Extract exactly one already tested lookup from the larger trial. All
    # other bytes, including selection and admission, must be identical.
    marker, end=(
        (b'# Owner thread only, after the caller',b'static func open(')
        if key==CAT else (b'# Caller must already hold the active',b'func _existing('))
    assert trial.count(marker)==trial.count(end)==base.count(end)==1
    body=trial[trial.index(marker):trial.index(end)]
    assert not any(q in body for q in [b'.erase(',b'_existing(',b'_remember(',b'FileAccess.',b'load(',b'set_meta('])
    assert body.count(b'func ')==1
    return base.replace(end,body+end)


def plan(slot=False,picture='none',owners=None,pose_trial=''):
    owners=owners or {}
    assert set(owners)<=set(SHARED)
    assert not pose_trial or ('poses' in owners and re.fullmatch('mix[0-9]+',pose_trial))
    basepins={r['path']:r['sha256'] for r in map(json.loads,(I/'base/members.jsonl').read_text('utf8').splitlines())}
    selected={}
    files={}
    patches={}
    def add(key,raw,origin):
        assert key not in selected and key in ALLOWED and raw
        orig=checked(BASE,key,basepins[key])
        assert orig!=raw
        assert not any(word in raw for word in (b'_qa_meters',b'_qa_note',b'metrics_peek',b'QA_OUT',b'__diagnostic__/'))
        files[key]=raw
        selected[key]={'sha256':sha(raw),'size':len(raw),'base':basepins[key],'origin':origin}
    if slot:
        input_pins=overlay('experiment03')
        root=HERE/'experiment03/project'
        add(SESSION,checked(root,SESSION,input_pins[SESSION]),'performance/experiment03')
        before='func _restore_slot(key: String, read: Dictionary) -> bool:'
        after=(root.parent/'bridge_trial.txt').read_text('utf8')
        old=checked(BASE,BRIDGE[0],basepins[BRIDGE[0]]).decode('utf8')
        assert old.count(before)==1 and sha(old.replace(before,after).encode('utf8'))==input_pins[BRIDGE[0]]
        patches[BRIDGE[0]]=[[before,after]]
    if picture!='none':
        assert picture in ('worker','peek')
        input_pins=overlay('experiment04')
        root=HERE/'experiment04/project'
        for key in (PIC,CAT):
            new=checked(root,key,input_pins[key])
            if picture=='peek':
                new=read_only(checked(BASE,key,basepins[key]),new,key)
            add(key,new,'performance/experiment04'+(' original' if picture=='worker' else ' lookup only'))
        if picture=='worker':
            fixes=json.loads((root.parent/'bridge_trial.json').read_bytes())
            old=checked(BASE,BRIDGE[1],basepins[BRIDGE[1]]).decode('utf8')
            assert len(fixes)==4
            for before,after in fixes:
                assert before in old
                old=old.replace(before,after,1)
            assert sha(old.encode('utf8'))==input_pins[BRIDGE[1]]
            patches[BRIDGE[1]]=fixes
    for token,pin in owners.items():
        origin,key=SHARED[token]
        if token=='poses' and pose_trial:
            origin+='/'+pose_trial
        add(key,checked(F.parent/origin/'project',key,pin),origin)
    assert files
    chains=audit({'selected':{k:sha(v) for k,v in files.items()}})
    assert all(v['experiments']['selected']['match'] for v in chains.values())
    assert not any(k in chains for k in selected)
    meta={'inputs':selected,'bridge_by_its_owner_only':patches,'raw_witnesses':{k:v['expected_raw'] for k,v in chains.items()}}
    return files,meta


def main():
    if not __debug__ or not sys.dont_write_bytecode or F.drive.upper()!='X:':
        raise RuntimeError('Use python -B in the X: workspace with assertions')
    cli=argparse.ArgumentParser()
    cli.add_argument('--slot',action='store_true')
    cli.add_argument('--picture',choices=('none','peek','worker'),default='none')
    cli.add_argument('--source',action='append',default=[])
    cli.add_argument('--poses-trial',default='')
    cli.add_argument('--write',action='store_true')
    args=cli.parse_args()
    owners=dict(entry.split('=',1) for entry in args.source)
    assert len(owners)==len(args.source)
    files,meta=plan(args.slot,args.picture,owners,args.poses_trial)
    report=(json.dumps(meta,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode('utf8')
    for name,pin in sorted(meta['inputs'].items()):
        print(name,pin['sha256'],pin['size'],pin['origin'])
    print('bridge',sorted(meta['bridge_by_its_owner_only']),'manifest',sha(report))
    if not args.write:
        return
    folder=F/'project'
    assert not (F/'production.txt').exists() and not (F/'selection.json').exists()
    folder.mkdir(exist_ok=True)
    assert folder.resolve()==F.resolve()/'project'
    # A prior isolated handoff may already have supplied the same file.
    # Preserve the signed bytes. Any changed input needs an explicit revision.
    for key,raw in files.items():
        dest=folder/key
        assert dest.resolve().is_relative_to(folder.resolve())
        if dest.exists():
            assert dest.is_file() and dest.read_bytes()==raw, key
    for key,raw in files.items():
        dest=folder/key
        dest.parent.mkdir(parents=True,exist_ok=True)
        assert dest.resolve().is_relative_to(folder.resolve())
        if not dest.exists():
            with dest.open('xb') as out:
                out.write(raw)
        assert dest.read_bytes()==raw
    with (F/'production.txt').open('xb') as out:
        out.write((''.join(k+'\n' for k in sorted(files))).encode('utf8'))
    with (F/'selection.json').open('xb') as out:
        out.write(report)


if __name__=='__main__':
    main()
