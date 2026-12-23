"""Isolated KUR03 plus renderer trials with pre- and post-flight source checks."""
from kur import *
from pathlib import Path
import sys
import re
ROOT_EYE=U.parent/'renderer/eyes'
KUR3='697bcac065933804bc2553fe16e13e0be2552aca6ee574e6a7555beb5648b568'
EXTENDED={'face.gd':('wide34','8ac28992d689116bd8dfc90925fdb1ef7ea07761a9040a6b80beab3d345bfcf1'),
'portrait.gdshader':('wide34','351d81aa1b2e55f92f163dddc74c3a6ffdff741d311cc90ce68863bc34cb5778'),
'eyes.gdshaderinc':('wide30','e4d7da5102bb02062201575d7c460444ba9d2ea46aa52a8ea00aeea4eb7abcfb'),
'companion.gd':('wide11','b811ecd4b8a08097c72a35adab7a44fb00941259306381beb93673f585d78e10'),
'speech.gd':('safe02','b6cbf62c3bb4ef60943c6ccdfb1f137eeb145bb6b6c221d219e78486f94c1427'),
'lids.json':('kur01',NEW_TABLE['lids.json']),
'joins.json':('measured01','aed01543471be2df6733192fd1a498c54cc02f49c444571c79ffbc5f78dbb7f1')}
def verify_kur():
    group,targets=prove()
    folder=ROOT_EYE/'kur03'
    assert sha(folder/'index.json')==KUR3
    assert sha(folder/'fields.json')=='4ee317dc2a4a7ac931c9053b797c11a78168bb872305d5fc1148b882eab20465'
    reference=read(TRIAL/'index.json')
    trial=read(folder/'index.json')
    rest=set(group)-set(targets)
    assert len(rest)==16
    for row in reference['portraits']:
        if row['id']in rest:
            assert row['facial']['occlusion']=='glasses'
            row['facial']['occlusion']='fine'
    assert trial==reference
    return folder,targets
def cache(sub,name,pin):
    src=ROOT_EYE/sub/name
    assert physical(src)and src.resolve()==src and sha(src)==pin,src
    dest=U/'history'/(pin+src.suffix)
    assert dest.resolve()==dest
    if not dest.exists():put(dest,src.read_bytes())
    assert sha(dest)==pin
    return (dest.name,pin)
def run(label,sub,plan,count,overrides=None):
    assert re.fullmatch(r'blinkwide[0-9]{2,3}',label)
    assert re.fullmatch(r'wide[0-9]{1,3}[a-z]?',sub)
    assert re.fullmatch(r'[0-9a-f]{64}',plan) and 0<count<=200
    assert all(re.fullmatch(r'[a-z]+[0-9]{1,3}[a-z]?',name) and re.fullmatch(r'[0-9a-f]{64}',pin)
               for name,pin in (overrides or {}).values())
    folder,targets=verify_kur()
    keys=ROOT_EYE/sub/'extra.json'
    ids=read(keys)
    assert sha(keys)==plan and len(ids)==len(set(ids))==count and all(k.startswith('portrait:')for k in ids)
    if sub=='wide34':assert set(targets).isdisjoint(ids)
    select=U/'selections'/(label+'.json')
    if not select.exists():put(select,keys.read_bytes())
    assert sha(select)==plan
    assert not (overrides or {}).keys()-EXTENDED.keys()
    files=EXTENDED|(overrides or {})
    items={'motion/faces/'+k:cache(v[0],k,v[1])for k,v in files.items()}
    items[INDEX_KEY]=('index.json',KUR3)
    assert sha(COMBO/INDEX_KEY)==ORIGINAL
    with replace(folder,items):dispatch(label,'landmarks,naturaleyes,target')
    assert sha(COMBO/INDEX_KEY)==ORIGINAL
if __name__=='__main__':
    label=sys.argv[1]
    if label=='blinkwide29':
        run(label,'wide34','3e16d5a8b612f929c335dc2ca111566db5305f9771fcb35c52b2c2c76f4f2a70',20)
    elif label=='blinkwide30':
        run(label,'wide24','47ec3d25d40abf9816602de369785bbaad429e8f7fb3be731448c1d80ebbf70e',26,{'portrait.gdshader':('wide35','9c5130eacdf5b549a8eb29637ea0f84d3610494338a65d2027112324c33f25d2')})
    elif len(sys.argv)>5:
        overrides={}
        for part in sys.argv[5:]:
            name,folder,pin=part.split('=')
            assert name in EXTENDED and name not in overrides
            overrides[name]=(folder,pin)
        run(label,sys.argv[2],sys.argv[3],int(sys.argv[4]),overrides)
    else:
        raise ValueError(label)

