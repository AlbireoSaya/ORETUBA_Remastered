"""Source, compiler and capture ownership for an isolated one-script CG update."""
from overlay import U,WIN,SD,sha,read,guard,physical,ASSET_PIN,PACK_PIN
from handover import observed

FIRST='ddd6963293bdcf8175a59e4c5f228180835c3d272798fc1bf2b5451e54c32685'
STAGE='51fe4abb8a99ff6d97a4825f24404cbe6e2332e5ba47bc95ea4dc2c70d662b54'
INVENTORY='fc2fb5bd558ba534a224377ab4247269e06b5327a90628cff9369785718b007c'
ROOT=U/'build01'
CLASS='motion/cg/surface.gd'
COMPILED=CLASS+'c'
# These cases never select any event illustration. Refuse unlisted command strings,
# alternate capture names, and any difference elsewhere in either package.
LOCAL={
    'blinkfinal':'landmarks,naturaleyes,target,packed',
    'blinkextra':'landmarks,naturaleyes,target,packed',
    'blinkcourse01':'landmarks,naturaleyes,target,packed',
    'blinkcourse02':'landmarks,naturaleyes,target,packed',
    'parts04':'landmarks,alignment,packed',
    'set08':'visible,all,packed',
    'tracks05':'tracks,har,alllines,packed',
    'panelblinkfinal':'panelblink,packed',
    'small03':'tracks,target,reflect,packed',
    'stageblinkfinal':'stageblink,packed',
}

def delta(base,new,key):
    assert set(base)==set(new) and {k for k in base if base[k]!=new[k]}=={key}
    return {'file':key,'before':base[key],'after':new[key],'other_equal':len(base)-1}

def package_for(stage,group,candidate,installed):
    """Only the selected pack is moved. Historical proof packs never follow this rule."""
    assert group==stage['tag'] and group in ('build01','build02','build03','build04')
    assert stage['test']=='lock'+group[-2:] and stage['prior']==PACK_PIN!=stage['pack']
    directory='Windows' if group=='build01' else 'Windows-'+group
    assert candidate==U/directory/'AsukaMotion.pck' and candidate.parent.name==directory
    assert candidate.parent.resolve()==candidate.parent and candidate.parent.is_dir()
    assert installed==WIN/'AsukaMotion.pck' and installed!=candidate
    # observed() rejects aliases, hard links, non-files and broken links.
    pending=observed(candidate)
    if pending is None:
        assert observed(installed)==stage['pack']
        return installed
    assert pending==stage['pack'] and observed(installed)==PACK_PIN
    return candidate

def connect(final):
    if final['tag']=='build04':
        from patch04 import frozen03, connect as extend
        return extend(final,connect(frozen03()))
    if final['tag']=='build03':
        from eye_release import third,frozen2,P2
        return third(final,_prior(frozen2(),P2))
    from overlay import NEXT,BASE_PACK,PACKAGE_GROUP
    return _prior(final,package_for(final,PACKAGE_GROUP,NEXT,BASE_PACK))

def _prior(final,target):
    assert sha(ROOT/'staged.json')==STAGE and sha(ROOT/'inventory.json')==INVENTORY
    pack=target if final['tag']=='build01' else U/'Windows/AsukaMotion.pck'
    assert physical(pack) and pack.resolve()==pack and sha(pack)==FIRST
    older=read(ROOT/'staged.json')
    assert older['pack']==FIRST
    if final['pack']==FIRST:
        assert final==older
        return None
    assert final['tag']=='build02'
    assert physical(target) and target.resolve()==target and final['pack']==sha(target) and target!=pack
    stage=U/final['tag']
    assert stage.resolve()==stage and stage.parent==U and final==read(stage/'staged.json')
    assert final['assets']==older['assets']==ASSET_PIN
    assert final['audio']==older['audio'] and final['exe']==older['exe']
    previous=read(ROOT/'inventory.json')
    now=read(stage/'inventory.json')
    assert guard.inventory(pack)==previous and guard.inventory(target)==now
    src=delta(older['source'],final['source'],CLASS)
    binary=delta(previous,now,COMPILED)
    code=delta(older['scripts'],final['scripts'],CLASS)
    for side in ['before','after']:
        assert code[side]==binary[side]['sha256']
    assert len(older['source'])==345 and len(previous)==322
    return dict(reference_pack=FIRST,reference_stage=STAGE,reference_inventory=INVENTORY,
        target_pack=final['pack'],target_stage=sha(stage/'staged.json'),target_inventory=sha(stage/'inventory.json'),
        source=src,compiled=binary,code=code,assets=ASSET_PIN,common_audio=len(older['audio']))

def origin(label,final,proof):
    d=U/label
    meta=read(d/'pack-read.json')
    if proof and 'third_update' in proof:
        from patch04 import inherited,PAIR,EXTRA_PAIR
        if label in (PAIR,EXTRA_PAIR) or meta['sha256']!=final['pack']:
            return inherited(label,final,proof)
    if meta['sha256']==final['pack']:
        assert meta['receipt']==sha(U/final['tag']/'staged.json')
        return final
    if proof and 'second_update' in proof and meta['sha256']!=FIRST:
        from eye_release import old_group
        return old_group(label,proof,meta)
    assert proof and proof['reference_pack']==meta['sha256']==FIRST
    assert label in LOCAL and read(d/'actual.json')['case']==LOCAL[label]
    assert proof['target_pack']==final['pack'] and meta['assets']==ASSET_PIN and meta['receipt']==STAGE
    cmd=read(d/'actual.json')['cmd']
    assert cmd[cmd.index('--main-pack')+1]==str(U/'Windows/AsukaMotion.pck')
    return read(ROOT/'staged.json')

