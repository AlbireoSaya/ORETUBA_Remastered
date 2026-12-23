"""Test a tightly scoped speech renderer override. Always restore the private snapshot."""
from overlay import *
def test(label,directory,checks,base_hash,other):
    assert re.fullmatch('[a-z0-9_-]+',label) and re.fullmatch('[a-z0-9_-]+',directory)
    assert guard.app_idle() and not (U/label).exists()
    folder=U.parent/'renderer'/directory
    assert folder.resolve()==folder and folder.parent==U.parent/'renderer'
    for rel,h in checks.items():
        assert physical(folder/rel) and (folder/rel).resolve().parent==folder and sha(folder/rel)==h
    settings='motion/faces/speech.json'
    before=read(U/'overlay.json')
    assert before['overlay'][settings]==base_hash
    cards=read(COMBO/settings)
    overrides=read(folder/'trial.json')
    assert overrides and set(overrides)<=set(cards)
    cards.update(overrides)
    targets=list(dict.fromkeys(list(overrides)+['portrait:'+key for key in other]))
    file=U/'selections'/(label+'.json')
    assert not file.exists()
    dump(file,targets)
    data={settings:json.dumps(cards,ensure_ascii=False,separators=(',',':')).encode()}
    for name in ['speech.gd','speech.gdshaderinc']:
        if name in checks:data['motion/faces/'+name]=(folder/name).read_bytes()
    old={k:(COMBO/k).read_bytes()for k in data}
    settings_raw=(U/'overlay.json').read_bytes()
    for k,raw in old.items():
        assert physical(COMBO/k) and (COMBO/k).stat().st_nlink==1
        assert sha(COMBO/k)==before['overlay'][k]
        archive=U/'history'/(sha(COMBO/k)+Path(k).suffix)
        if not archive.exists():put(archive,raw)
        assert sha(archive)==sha(COMBO/k)
    try:
        delta=read(U/'overlay.json')
        for k,raw in data.items():
            put(COMBO/k,raw)
            delta['overlay'][k]=sha(COMBO/k)
            archive=U/'history'/(sha(COMBO/k)+Path(k).suffix)
            if not archive.exists():put(archive,raw)
            assert sha(archive)==sha(COMBO/k)
        delta['trial']={'folder':directory,'pins':checks,'base':base_hash,'ids':list(overrides)}
        dump(U/'overlay.json',delta)
        dispatch(label,'visible,target')
    finally:
        for k,raw in old.items():
            put(COMBO/k,raw)
            assert sha(COMBO/k)==before['overlay'][k]
        put(U/'overlay.json',settings_raw)
        assert read(U/'overlay.json')==before
if __name__=='__main__':
    assert sys.argv[1]=='lift01'
    test('lift01','r03e',{'speech.gd':'52e92c62c9e129e3e5cb176032d4475182a05b410207972a764b8f49e990f433',
        'speech.gdshaderinc':'f15ba68e1e31efc7743ceaa466eeac7eb70a6b54a804c864f72d8b391273196d',
        'trial.json':'a649ea900ea121a169d23d2fa415bedc0e228d95f02c3876c681bea3edf6af13'},
        'bbffde852e2afc36a91c5c882402f5d243a06463915ebde99e55497f77cb919a',
        'hiy07c ban01 bok01 asu02 asu02j asu02c ban01e ban01h ban01a ai_01 men01'.split())

