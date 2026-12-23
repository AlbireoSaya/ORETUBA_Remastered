"""Repeat the installed, no-arguments smoke with explicit HWND-only BitBlt.
Only the owned visible window provided by the private runner is ever sampled.
Do not treat any output with a flat colour fill as visual evidence.
"""
import argparse
import sys
from run import v, rel, HERE
from assess import read, digest, compare, viewport
import numpy as np

def bitblt(window, out):
    assert window['title']==v.seat.TITLE and window['visible'] and window['hwnd']
    image=v.seat.BASE['capture'](window,'bitblt')
    if image is None:return {'method':None}
    if image.size==(1920,1082):
        image=image.crop((0,0,1920,1080))
    image.save(out)
    return {'method':'bitblt','size':list(image.size),'non_black_bbox':image.getbbox()}

def test(revision,prefix):
    pck,pin=rel.candidate(revision)
    label=v.name(prefix+'-installed')
    directory=v.RUNS/label
    assert not directory.exists() and digest(v.GAME/v.PACK)==pin
    actions='12:snap=ready .4:click=171,840 .9:snap=quit .3:key=0x1b .8:click=171,840 .8:click=950,628'.split()
    original=v.seat.capture
    try:
        v.seat.capture=bitblt
        v.private(argparse.Namespace(revision=revision,label=label,actions=actions,installed=True,
                  probe=None,case='installed',personal=True,legacy=False,resume=None,timeout=55))
    finally:
        v.seat.capture=original
    terminal=read(directory/'terminal.json')
    launch=read(directory/'launch.json')
    assert terminal['pck']==pin==digest(v.GAME/v.PACK)==digest(pck)
    assert not terminal['timed_out'] and terminal['returncode']==0 and terminal['desktop_closed']
    assert launch['args']==[str(v.GAME/'Wingless.exe')] and launch['probe'] is None
    assert terminal['log'] and not terminal['errors'] and len(terminal['stages'])==6
    assert launch['host_override']==digest(v.GAME/'override.cfg')==v.BASE['override.cfg']
    report={'pck':pin,'native_launch_exit':True,'desktop_closed':True,'probe':False,
            'screens':{},'inputs':{p.name:digest(p) for p in [HERE/'installed.py',directory/'launch.json',directory/'terminal.json']}}
    checks={}
    for tag in ('ready','quit'):
        f=directory/(tag+'.png')
        a=viewport(f)
        report['screens'][tag]={'sha256':digest(f),'std_dev':round(float(a.std()),5),
             'distinct_red':int(np.unique(a[:,:,0]).size),'distinct_green':int(np.unique(a[:,:,1]).size)}
    report['capture_differs']=report['screens']['ready']['sha256']!=report['screens']['quit']['sha256']
    report['visual']=compare(directory,HERE,lambda value,label:checks.update({label:bool(value)}))
    report['visual_checks']=checks
    report['native_visual_ok']=report['capture_differs'] and all(checks.values())
    report['paired_same_pck']={}
    for tag in ('c02-cold','c02-saved'):
        folder=v.RUNS/tag
        record=read(folder/'assertions.json')
        assert record['ok'] and record['pck']==pin and record['screens']['title.png']==digest(folder/'title.png')
        report['paired_same_pck'][tag]={'pck':pin,'assertions':digest(folder/'assertions.json'),'title.png':digest(folder/'title.png')}
    v.emit(directory/'verification.json',report)
    print({k:v for k,v in report.items() if k not in ('paired_same_pck','visual','inputs')})

if __name__=='__main__':test(*sys.argv[1:])
