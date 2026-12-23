"""Five serial private-desktop passes. A completed pass requires an independent report from each runner."""
import json, subprocess, sys, os, re
from release import HERE, ROOT, WORK, PACK, digest
from batch import emit
CHECKS=HERE.parent/'agent-checks'
CASES={
    'pass1':'trip runtime personal-early',
    'pass2':'trip menus domain',
    'pass3':'trip slots loglong',
    'pass4':'trip integrity titlelong',
    'pass5':'trip audit navigation poses independent',
}

def invoke(*args):
    result=subprocess.run([sys.executable,'-B','-X','utf8',*map(str,args)],cwd=ROOT,
        creationflags=subprocess.CREATE_NO_WINDOW,capture_output=True,encoding='utf8',
        env={**os.environ,'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8'})
    print(result.stdout.strip(),flush=True)
    if result.stderr:print(result.stderr[-1024:],file=sys.stderr,flush=True)
    result.check_returncode()
    return result.stdout.strip().splitlines()[0]

def read(path):
    return json.loads(path.read_bytes())

def terminal(m):
    assert m['desktop_owned'] and m['desktop_closed'] and m['desktop_handle_closed']
    assert m['desktop_mode']=='private' and m['desktop_name'].startswith('d77_private_')
    assert not m['observer_errors'] and not m['timed_out'] and not m['launch_error']
    assert m['returncode']==0 and m['cleanup_ok'] and not m.get('errors')
    return m['desktop_name']

def inspect(rev,group,installed=False):
    profile=HERE/(rev+'.json')
    pack=WORK/rev/PACK
    args=['--profile',profile.relative_to(ROOT)]
    if not installed:args+=['--pck',pack.relative_to(ROOT)]
    if group!='receipts':args+=['--overlay',(HERE/'project').relative_to(ROOT)]
    where=ROOT/invoke(CHECKS,group,*args)
    result=read(where/'report.json')
    assert result['group']==group and not result['problems']
    assert result['desktop']==terminal(read(where/'desktop.json'))
    return where.relative_to(ROOT).as_posix()

def run(rev,name):
    print('Starting',rev,name,flush=True)
    location=inspect(rev,'all')
    emit(WORK/rev/(name+'-catalog.json'),{'where':location})
    invoke(HERE/'batch.py',rev,name,*CASES[name].split())

def summarize(rev):
    from batch import private
    folder=WORK/rev
    pin=read(HERE/(rev+'.json'))['delta']['pck']
    assert pin==digest(folder/PACK)
    summary={'sha256':pin,'passes':{},'results':{}}
    desktops=set()
    for name,selection in CASES.items():
        static=ROOT/read(folder/(name+'-catalog.json'))['where']
        data=read(static/'report.json')
        assert data['profile']==digest(HERE/(rev+'.json')) and not data['problems'] and data['group']=='all'
        assert data['counts']['pck']==pin and data['desktop']==terminal(read(static/'desktop.json'))
        desktops.add(data['desktop'])
        suite=read(folder/(name+'.json'))
        assert suite['sha256']==pin and terminal(read(folder/('host-'+name)/'desktop.json'))==suite['desktop']
        desktops.add(suite['desktop'])
        assert list(suite['results'])==[rev+'-'+name+'-'+case for case in selection.split()]
        for label,report in suite['results'].items():
            raw=read(WORK/label/'terminal.json')
            assert raw['pck']==pin and raw['probe']==digest(WORK/label/'probe.gd')
            desktops.add(terminal(raw))
            summary['results'][label]=report
        summary['passes'][name]={'catalog':str(static.relative_to(ROOT)),'cases':selection.split(),
            'trip':suite['results'][rev+'-'+name+'-trip']['trip']}
    assert len(desktops)==2*len(CASES)+len(summary['results'])
    summary['desktops']=len(desktops)
    emit(folder/'core.json',summary)
    emit(folder/'receipt-check.json',{'where':inspect(rev,'receipts')})

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    rev,*names=sys.argv[1:]
    assert re.fullmatch(r'r[0-9]+',rev)
    for name in names or [*CASES,'summarize']:
        if name=='summarize':summarize(rev)
        else:
            assert name in CASES
            run(rev,name)
