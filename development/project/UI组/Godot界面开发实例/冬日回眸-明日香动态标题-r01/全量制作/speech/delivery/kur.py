"""Isolated trial guard for KUR’s nine misclassified open-eye cards."""
from overlay import *
from trial import replace
import copy
from collections import Counter

INDEX_KEY='motion/portraits/index.json'
ORIGINAL='36dce44be302f613d7c499f788b68580ea20f0bdb06d945ca576267683951b98'
PREFIX=('portrait:kur02','portrait:kur03','portrait:extra_pre_kur02')
def scopes():
    assert sha(SRC/INDEX_KEY)==ORIGINAL
    grp={r['id']:r for r in read(SRC/INDEX_KEY)['portraits'] if r['id'].startswith(PREFIX) and r['facial'].get('occlusion')=='glasses'}
    expected=[k for k,v in grp.items() if len(v['facial']['eyes'])==2 and all(eye['condition']=='open' and eye['visible'] and not eye['blink'] and not eye['closed'] for eye in v['facial']['eyes'])]
    assert len(grp)==25 and len(expected)==9
    return grp,expected
def verify_selection(selection):
    group,allowed=scopes()
    ids=read(selection)
    assert set(ids)==set(allowed) and len(ids)==9
    return ids

TRIAL=U.parent/'renderer/eyes/kur01'
OLD_TABLE={'lids.json':'e833937c350470cfc5dc9fc3ca66a0357dc5f9f3a6d22b17e1e6816011385d62','joins.json':'364b1fa51701681a3bae747deaa60e47717fa823d1eb2c50b659261572ab069b'}
NEW_TABLE={'lids.json':'c19f16943de55301dee86d7d38de8cef025b1c38ad7ce221c10d6b0cd9989ff0','joins.json':'35f64ac4a002e7146d35d53bab886e5c45698a3a83810abc22bdd8b814462058'}
TRIAL_INDEX='60377d0ffc6a18d67c035847def095f2da13f3318064de005083de2f6b407683'
TARGET='9b8e3f31bd78b124c74b2d12879ea149d06791ccda7527bda7eed2bb90750668'
BASE={"face.gd":"739df0feb8a87ecfc487281513f105fcabdd18c44e098bf6092ed1e02e668d37","portrait.gdshader":"ad1d4b48703c643e8abf8f9ef23d3b21d5f1bfb89de86d82f9ab006e9225f209","eyes.gdshaderinc":"446add08bb54c9779826b1d9e7b2af24bbbbc2c41de4e530f902f7d184bf14d3","lids.json":"e833937c350470cfc5dc9fc3ca66a0357dc5f9f3a6d22b17e1e6816011385d62","joins.json":"364b1fa51701681a3bae747deaa60e47717fa823d1eb2c50b659261572ab069b","companion.gd":"b811ecd4b8a08097c72a35adab7a44fb00941259306381beb93673f585d78e10"}
def prove():
    group,targets=scopes()
    assert sha(TRIAL/'extra.json')==TARGET and verify_selection(TRIAL/'extra.json')==targets
    assert sha(TRIAL/'index.json')==TRIAL_INDEX
    revised=read(TRIAL/'index.json')
    expected=read(SRC/INDEX_KEY)
    found=[]
    for original,row in zip(expected['portraits'],revised['portraits'],strict=True):
        if original==row:continue
        assert original['id']==row['id'] and row['id'] in targets
        found.append(row['id'])
        face=original['facial']
        assert face['occlusion']=='glasses'
        face['occlusion']='fine'
        for e,new in zip(face['eyes'],row['facial']['eyes'],strict=True):
            assert not e['blink'] and e['visible'] and e['condition']=='open'
            e['blink']=True
            for extra in ['upper','lower','trace_quality']:
                assert extra not in e
                e[extra]=new[extra]
            assert len(e['upper'])==len(e['lower'])==29
    assert expected==revised and found==targets
    for k,h in OLD_TABLE.items():
        base=U/'history'/(h+'.json')
        assert sha(base)==h and sha(TRIAL/k)==NEW_TABLE[k]
        previous=read(base)
        trial=read(TRIAL/k)
        assert previous.items()<=trial.items() and trial.keys()-previous.keys()==set(targets)
    return group,targets
def take(name,mode):
    group,targets=prove()
    assert mode in ['before','after','natural']
    picks=targets if mode=='natural' else targets+[k for k in group if k not in targets]+['portrait:hiy03','portrait:hiy07c','portrait:asu02','portrait:aki04g']
    out=U/'selections'/(name+'.json')
    if not out.exists():
        if mode=='natural':put(out,(TRIAL/'extra.json').read_bytes())
        else:dump(out,picks)
    assert read(out)==picks and len(set(picks))==len(picks)
    files=dict(BASE)
    if mode!='before':files.update(NEW_TABLE)
    items={'motion/faces/'+k:(k if k in NEW_TABLE and mode!='before' else h+Path(k).suffix,h) for k,h in files.items()}
    if mode!='before':items[INDEX_KEY]=('index.json',TRIAL_INDEX)
    assert sha(COMBO/INDEX_KEY)==ORIGINAL
    with replace(TRIAL,items):
        dispatch(name,'landmarks,naturaleyes,target' if mode=='natural' else 'landmarks,target')
    assert sha(COMBO/INDEX_KEY)==ORIGINAL
if __name__=='__main__':
    take(*sys.argv[1:])

