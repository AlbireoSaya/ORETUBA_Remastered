"""Try a single local scene shader in the guarded workspace and restore the old scene input."""
from overlay import *
def test(label,path,pin,options):
    assert re.fullmatch(r'eventtrial\d+',label)
    assert not (U/label).exists() and guard.app_idle()
    src=Path(path).resolve()
    assert src.is_relative_to(SD/'inspection/event') or src.is_relative_to(U.parent/'inspection/event')
    assert physical(src) and src.suffix=='.gdshader' and sha(src)==pin
    assert re.fullmatch(r'event,(?:filtered,)?range:[1-9]\d*:[1-9]\d*',options)
    key='motion/cg/paper.gdshader'
    old=read(U/'baseline.json')['inputs']
    assert sha(COMBO/key)==sha(SRC/key)==old[key] and (COMBO/key).stat().st_nlink==1 and (COMBO/key).resolve()==COMBO/key
    for srcfile in [COMBO/key,src]:
        target=U/'history'/(sha(srcfile)+'.gdshader')
        if not target.exists():put(target,srcfile.read_bytes())
        assert sha(target)==sha(srcfile)
    settings_raw=(U/'overlay.json').read_bytes()
    data=read(U/'overlay.json')
    assert key not in data['overlay'] and 'trial' not in data
    data['overlay'][key]=pin
    data['trial']={'before':old[key],'after':pin,'path':str(src.relative_to(R))}
    try:
        put(COMBO/key,src.read_bytes())
        assert sha(COMBO/key)==pin
        dump(U/'overlay.json',data)
        dispatch(label,options)
    finally:
        put(COMBO/key,(U/'history'/(old[key]+'.gdshader')).read_bytes())
        put(U/'overlay.json',settings_raw)
        assert sha(COMBO/key)==old[key]
if __name__=='__main__':test(*sys.argv[1:])

