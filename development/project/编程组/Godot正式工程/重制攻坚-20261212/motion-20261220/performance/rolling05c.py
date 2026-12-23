"""Prepare or verify a three-member, non-releasable overlay on combined08.
Only the original signed 08 bytes and frozen 05b code ranges may participate.
Run from the X: workspace, python -B. This program never launches the game.
"""
from __future__ import annotations
import json, os, sys, re
from pathlib import Path
from diagnose import F, HERE, I, BASE, ROOT, sha
from rolling_freeze import fixed, encode, BR, PIC, CAT, MIX, REBASED, BRIDGE9, PREV
from validator_chains import audit
from proof04 import BASE_PIN

assert __debug__ and sys.dont_write_bytecode and F.drive.upper()=='X:'
assert all(Path(os.environ[k]).resolve().is_relative_to(HERE.resolve()) for k in ['TEMP','TMP','TMPDIR'])
sys.path.insert(0,str(F.parent/'release/tools03'))
from policy03 import guard_member, AUTHORITY, f, m

NAME='experiment05c'
HERE05=HERE/NAME
PARENT=I/'release/combined08'
PARENT_PIN='20ba6bc8f34294987f291fc57b6e70a42f79a160c421a2b8ec8135da3abe9ba5'
DELTA='ce018fa110ebfb05d1ed6aa8c096a777e2c7e90120b4d23b491f3b3ebabc14ce'
RESOURCE=I/'resources/r02/WinglessMotion.assets'
RESOURCE_PIN='be9773230dd7cf4c7793a2a893de18d3e3d90daccc5f090e9bb1c73673c24e57'
FROZEN='90ad23f559d8593681bcf4e6f47ea4da022705d68512b98e85a8b5148c32d8ad'
PIN={BR:REBASED,CAT:'a95873143c4b15e5137d6e66eb8b21c3e3f41ab2c74c6f5e3808ccb692346e10',
     PIC:'36b5ff510e0de127670e5ef5f2a781c7dabafacda8d3eba499b00047c31d53b2'}
REVIEW=F/'rolling05b'
PCK=HERE05/'diagnostic/Wingless.pck'
SEAL9='0205fe70711809d47dba6f9a0190b2769cd53025e57b901e6873f0efe4d9c7ca'

def inputs():
    prior=json.loads(fixed(REVIEW/'evidence.json',FROZEN))
    old=json.loads(fixed(PARENT/'delta.json',DELTA))
    assert old['base']==BASE_PIN and old['index']==f.INDEX and old['pck']==PARENT_PIN and old['diagnostic']
    assert old['sidecars']=={RESOURCE.name:{'source':RESOURCE.relative_to(ROOT).as_posix(),'bytes':80541297,'sha256':RESOURCE_PIN}}
    assert f.digest(RESOURCE)==RESOURCE_PIN
    assert sorted(old['modules'])==sorted(mod+':'+version+':'+pin for mod,version,pin in [
        (x.split(':')[0],x.split(':')[1],sha((PARENT/'seals'/(x.split(':')[0]+'.json')).read_bytes()))
        for x in old['modules']])
    assert 'performance:mix07:'+PREV in old['modules'] and 'bridge:r09:'+SEAL9 in old['modules']
    table=m.pk.parse(fixed(PARENT/'Wingless.pck',PARENT_PIN))
    assert m.MARKER in table and sha(table[MIX])==prior['performance_inputs'][MIX]['sha256']
    assert sha(table[BR])==BRIDGE9
    assert not {CAT,PIC}&set(old['overlay'])
    assert all(sha(table[k])==row['sha256'] for k,row in old['overlay'].items())
    proposed={}
    ranges={}
    for key in [PIC,CAT]:
        actual=prior['performance_inputs'][key]
        assert sha(table[key])==actual['before']==f.index()[key]['sha256']
        trial=fixed(REVIEW/'project'/key,actual['sha256']).splitlines(True)
        original=table[key].splitlines(True)
        after=list(original)
        ranges[key]=[]
        for piece in reversed(prior['blocks'][key]['ranges']):
            if piece['purpose'] in ['site_index','live_cache']:
                continue
            assert piece['purpose'] in ['rolling_window','rolling_claim','rolling_route']
            a,b=piece['base_half_open_zero'];x,y=piece['trial_half_open_zero']
            assert sha(b''.join(original[a:b]))==piece['original_sha256']
            assert sha(b''.join(trial[x:y]))==piece['added_sha256']
            after[a:b]=trial[x:y]
            ranges[key].insert(0,piece)
        proposed[key]=b''.join(after)
        assert sha(proposed[key])==prior['blocks'][key]['hypothetical_rolling_only_sha256_never_tested']
        assert not any(tag in proposed[key] for tag in [b'_request_sites',b'peek_motion_texture',b'cached_motion_texture'])
    recipe=prior['companion_bridge_by_bridge_owner_only']['recipe_sha256']
    edits=[(a.encode(),b.encode()) for a,b in json.loads(fixed(REVIEW/'bridge_trial.json',recipe))]
    triggers=dict(edits)
    matches=list(re.finditer(b'|'.join(map(re.escape,triggers)),table[BR]))
    assert [x.group() for x in matches]==[a for a,b in edits]
    assert [table[BR][:x.start()].count(b'\n')+1 for x in matches]==[602,628,2269,2322]
    proposed[BR]=table[BR]
    for match in reversed(matches):
        before,after=match.group(),triggers[match.group()]
        assert before in after and b'if _catalog is Catalog else' in after
        proposed[BR]=proposed[BR][:match.start()]+after+proposed[BR][match.end():]
    assert {k:sha(v) for k,v in proposed.items()}==PIN
    for k,v in proposed.items():
        owner='bridge' if k==BR else 'performance'
        assert AUTHORITY[k]==owner
        guard_member(owner,k,v)
    input_pins={k:sha(v) for k,v in table.items()}
    chains=audit({'combined08':input_pins,'candidate':{**input_pins,**PIN}})
    for validator, row in chains.items():
        assert row['validator']==input_pins[validator] and validator not in PIN
        assert all(item['match'] and not item['modified'] for item in row['experiments'].values())
        assert all(k in input_pins for k in row['code'])
    verify_same=['formal/ot_approx_program.gd','formal/ot_opening_background_decode.gd',
                 'formal/player.gd','formal/session.gd','motion/asset_io.gd',MIX]
    assert all(p in table and p not in proposed for p in verify_same)
    doc={'generator':sha(Path(__file__).read_bytes()),'parent':PARENT_PIN,'parent_delta':DELTA,'source':FROZEN,
         'modules':old['modules'],'unchanged':{k:input_pins[k] for k in verify_same},'recipe_sha256':recipe,
         'candidate_only':{k:{'from':input_pins[k],'to':sha(v),'bytes':len(v),'owner':AUTHORITY[k]} for k,v in proposed.items()},
         'sidecars':old['sidecars'],'retained_rolling_only':ranges,'eligibility':chains,
         'combined_not_releasable':True,'never_run_by_generator':True}
    return table,proposed,doc

def add(path,data):
    assert path.resolve().is_relative_to(HERE05.resolve())
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('xb') as out:out.write(data)
    assert fixed(path,sha(data))==data

def verify_pack(table,proposed,doc):
    delta=(PCK.parent/'delta.json').read_bytes()
    ref=json.loads(delta)
    assert ref['base']==PARENT_PIN and ref['module']=='performance' and ref['label']==NAME
    assert ref['diagnostic'] and not ref['publishable'] and ref['overlay']==PIN
    raw=fixed(PCK,ref['pck'])
    current=m.pk.parse(raw)
    assert current.keys()==table.keys() and len(raw)==ref['bytes'] and m.pk.encode(raw,current)==raw
    changed=sorted(k for k in table if current[k]!=table[k])
    assert set(changed)==set(PIN)|{m.MARKER}
    assert all(current[k]==proposed[k] for k in PIN)
    assert json.loads(current[m.MARKER])=={k:ref[k] for k in ['base','diagnostic','label','module','overlay','publishable']}
    assert f.digest(PARENT/'Wingless.pck')==PARENT_PIN and f.digest(PARENT/'delta.json')==DELTA
    doc.update({'pck':ref['pck'],'bytes':len(raw),'delta_sha256':sha(delta),'members':len(current),
                'all_differences':changed,'unchanged_members':len(current)-len(changed),'refs':ref['refs']})
    return encode(doc)

def main():
    assert HERE05.resolve()==HERE.resolve()/NAME
    mode=sys.argv[1:]
    assert mode in ([],['--prepare'],['--verify'])
    table,proposed,doc=inputs()
    print('pinned',len(table),'fast checks',[r['chain_size'] for r in doc['eligibility'].values()])
    for k,v in sorted(proposed.items()):print(k,len(v),sha(v))
    if not mode:return
    if mode==['--prepare']:
        assert not HERE05.exists()
        for k,v in proposed.items(): add(HERE05/'project'/k,v)
        sign=m.diagnostic('performance',NAME,proposed,parent=PARENT/'Wingless.pck',parent_sha256=PARENT_PIN)
        assert sign.resolve()==PCK.resolve()
    for k,v in proposed.items():assert fixed(HERE05/'project'/k,PIN[k])==v
    receipt=verify_pack(table,proposed,doc)
    out=HERE05/'inputs.json'
    if mode==['--prepare']:add(out,receipt)
    assert fixed(out,sha(receipt))==receipt
    print('pck',doc['pck'],doc['bytes'],'delta',doc['delta_sha256'],'inputs',sha(receipt))

if __name__=='__main__':
    main()
