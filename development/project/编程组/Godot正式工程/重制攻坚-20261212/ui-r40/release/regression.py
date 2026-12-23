"""Drive a single release candidate by real control input and require business receipts."""
import argparse, json
from private import private
from r40paths import RUNS, digest, emit, name, sha

def run(rev, tag, commands, personal=False, resume=None, legacy=False, noargs=False, timeout=100, installed=False):
    args=argparse.Namespace(revision=rev,label=tag,actions=commands.split(),probe=None if noargs else 'frames',
                            case='regression',personal=personal,resume=resume,legacy=legacy,timeout=timeout,installed=installed)
    private(args)
    folder=RUNS/tag
    launch=json.loads((folder/'launch.json').read_bytes())
    terminal=json.loads((folder/'terminal.json').read_bytes())
    assert terminal['pck']==launch['pck'] and terminal['log']
    if noargs:
        assert len(launch['args'])==1 and launch['probe'] is None
        return terminal
    report=json.loads((folder/'result.json').read_bytes())
    assert report['ok'] and [x[1] for x in report['events']]==[x[1] for x in launch['actions']]
    from PIL import Image, ImageStat
    for key,row in report['frames'].items():
        assert row['saved']==0
        with Image.open(folder/(key+'.jpg')) as frame:
            assert str(frame.size)==row['size'] and max(ImageStat.Stat(frame).stddev)>12
    return report['frames']

def launch(rev, tag, installed=False):
    # This run has no engine options, no user arguments and no test autoload.
    # Exit must come from the game's own title/confirmation buttons, not WM_CLOSE.
    # Wait for cold startup handoff. Native viewport runs measured up to 15 s.
    return run(rev,tag,'23:click=1296,935 1:key=0x1b 1:click=1296,935 1:click=950,628',
               noargs=True,personal=True,timeout=55,installed=installed)

def menus(rev, tag):
    data=run(rev,tag,
        '1:snap=notice .1:wait=title .6:snap=title .2:click=1296,935 .6:snap=confirm '
        '.2:pad=1 .6:snap=back .1:key=F11 1:snap=window .2:click=1104,938 .8:snap=settings '
        '.2:key=Escape .6:snap=closed .2:click=528,938 .7:snap=load .2:key=Escape .6:snap=after '
        '.2:click=912,938 1:snap=gallery .2:key=Escape .7:snap=fromgallery '
        '.2:click=720,938 1:snap=flow .2:key=Escape .7:snap=fromflow '
        '.2:click=385,145 .7:snap=products .1:status=line .4:snap=status '
        '.1:status=clear .4:snap=cleared .2:key=Escape .55:snap=returning .1:quit',personal=True)
    labels=['开始游戏','继续游戏','读取存档','流程图','鉴赏模式','系统设置','退出游戏']
    buttons=[r for r in data['title']['buttons'] if r[0] in ['Button'+str(i) for i in range(1,8)]]
    assert [r[2] for r in buttons]==labels and [r[3] for r in buttons]==[False,True,False,False,False,False,False]
    assert data['title']['size']=='(1920, 1080)' and data['window']['size']=='(1280, 960)'
    assert data['confirm']['confirm'] and data['confirm']['focus'].endswith('/Cancel')
    assert not data['back']['confirm'] and data['back']['focus'].endswith('/Button7')
    assert data['settings']['overlay']=='Settings' and data['closed']['focus'].endswith('/Button6')
    assert data['load']['overlay']=='Slots' and data['load']['storage']['rows']==6 and data['after']['focus'].endswith('/Button3')
    assert data['gallery']['overlay'] and not data['fromgallery']['overlay']
    assert data['flow']['overlay'] and not data['fromflow']['overlay']
    assert set(data['products']['products'])=={'main','prelude-intake'}
    initial,active,closed=(data[key]['panel'] for key in ('products','status','cleared'))
    assert initial['centered'] and active['centered'] and closed['centered']
    assert active['fits'] and active['single_line'] and not initial['single_line'] and not closed['single_line']
    assert active['height']-initial['height']>=59.99 and abs(closed['height']-initial['height'])<.01
    assert not data['returning']['products'] and data['returning']['title']
    assert data['returning']['focus'].endswith('/Button1')
    return data

def save(rev,tag):
    data=run(rev,tag,
        '.1:wait=title .6:snap=title .2:click=144,938 .1:wait=start 1:snap=body '
        '.1:key=F5 .7:snap=panel .2:slot=2 .5:snap=selected .1:submit .45:snap=confirm .2:accept .1:wait=saved '
        '.6:snap=written .2:key=Escape .5:snap=returned .1:quit')
    body=data['body']
    assert body['kind']=='line' and body['domain']=='cleared' and body['playing']
    assert data['panel']['storage']['rows']==6 and data['selected']['storage']['key']=='slot-02'
    assert data['selected']['storage']['mode']=='save' and data['written']['latest']=='slot-02'
    assert data['returned']['line']==body['line'] and not data['returned']['overlay']
    return data

def resume(rev,tag,donor,via_continue):
    expected=json.loads((RUNS/name(donor)/'result.json').read_bytes())['frames']['body']
    entry=('.2:click=336,938 ' if via_continue else
           '.2:click=528,938 .8:snap=load .2:slot=2 .6:snap=selected .2:submit ')
    data=run(rev,tag,'.1:wait=title .6:snap=title '+entry+'.6:accept .1:wait=line 1:snap=restored .1:quit',
             resume=donor)
    assert any(b[0]=='Button2' and not b[3] for b in data['title']['buttons'])
    if not via_continue:
        assert data['selected']['storage']['key']=='slot-02' and data['selected']['storage']['mode']=='load'
    actual=data['restored']
    assert all(expected[k]==actual[k] for k in ['domain','line','kind','content'])
    assert actual['playing'] and not actual['overlay']
    return data

def legacy(rev,tag):
    data=run(rev,tag,'.1:wait=title .6:snap=title .2:click=336,938 .7:accept .1:wait=start .7:snap=restored .1:quit',
             legacy=True)
    assert data['title']['latest']=='auto-02' and data['restored']['playing'] and data['restored']['kind']=='line'
    return data

def execute(rev,tag,suite,donor):
    if suite in ('launch','installed'):
        result=launch(rev,tag,suite=='installed')
    elif suite=='menus':
        result=menus(rev,tag)
    elif suite=='save':
        result=save(rev,tag)
    elif suite in ('load','continue'):
        result=resume(rev,tag,donor,suite=='continue')
    elif suite=='legacy':
        result=legacy(rev,tag)
    else:
        raise ValueError(suite)
    output=RUNS/tag
    emit(output/'assertions.json',{'case':suite,'script':digest(RUNS_SCRIPT),'ok':True,'donor':donor,
        'launch':digest(output/'launch.json'),'terminal':digest(output/'terminal.json'),
        'result':digest(output/'result.json') if suite not in ('launch','installed') else None})

from pathlib import Path
RUNS_SCRIPT=Path(__file__)
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('revision')
    cli.add_argument('tag')
    cli.add_argument('suite',choices=['launch','installed','menus','save','load','continue','legacy'])
    cli.add_argument('--donor')
    a=cli.parse_args()
    execute(a.revision,a.tag,a.suite,a.donor)
