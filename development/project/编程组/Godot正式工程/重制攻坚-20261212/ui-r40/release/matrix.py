"""Run selected private passes in sequence. Retain independent successes on a failed assertion."""
import argparse, json, traceback
from private import private
from r40paths import RUNS, TASK, candidate, digest, emit, name
from regression import execute

PROBES = {
    'reading': ('reading/reading_probe.gd','reading',95),
    'actions': ('reading/actions_probe.gd','actions',110),
    'options': ('options/probe.gd','options',112),
    'restart': ('options/probe.gd','options_restart',112),
    'prelude': ('reading/prelude_probe.gd','prelude',130),
    'preopen': ('reading/prelude_probe.gd','prelude-reopen',130),
    'anchor': ('reading/prelude_probe.gd','prelude-anchor',130),
    'cross': ('reading/prelude_probe.gd','prelude-cross',130),
    'routes': ('routes/probe.gd','routes',210),
    'reopen': ('routes/probe.gd','routes-reopen',145),
    'gallery': ('collection/gallery_probe.gd','gallery',100),
    'edskip': ('collection/ed_probe.gd','skip-asuka,skip-kyo,skip-hiyoko,skip-naru,skip-ai,skip-kobato,skip-misaki',135),
    'edfirst': ('collection/ed_probe.gd','asuka,kyo,naru,ai',820),
    'edsecond': ('collection/ed_probe.gd','kobato,hiyoko,misaki',860),
}
def run(label, test, group):
    tag=name(group+'-'+test)
    if test in PROBES:
        path,case,timeout=PROBES[test]
        args=argparse.Namespace(revision=label,label=tag,actions=[],probe=path,case=case,personal=False,
                                resume={'restart':group+'-options','reopen':group+'-routes',
                                        'preopen':group+'-prelude','anchor':group+'-prelude',
                                        'cross':group+'-prelude'}.get(test),
                                legacy=False,timeout=timeout,installed=False)
        private(args)
    else:
        execute(label,tag,test,group+'-save' if test in ('load','continue') else None)

def batch(label,group,tests):
    assert len(set(tests))==len(tests)
    folder,pin=candidate(label)
    dest=RUNS/(name(group)+'-matrix.json')
    assert not dest.exists()
    ret={}
    for test in tests:
        tag=name(group+'-'+test)
        path=RUNS/tag
        if (RUNS/(group+'.cancel')).exists():
            break
        print('Starting',tag,flush=True)
        try:
            run(label,test,group)
            ret[tag]={'ok':True}
        except Exception:
            ret[tag]={'ok':False,'error':traceback.format_exc()}
            print(ret[tag]['error'][-750:],flush=True)
        if not (path/'terminal.json').is_file():
            break
        record=json.loads((path/'terminal.json').read_bytes())
        ret[tag].update(terminal=digest(path/'terminal.json'),pck=record['pck'])
        if record['pck']!=pin or not record['cleanup_ok'] or not record['desktop_closed']:
            break
        if any('Parse Error:' in line or 'Compile Error:' in line for line in record['errors']):
            break
    ok=len(ret)==len(tests) and all(r.get('ok') and r.get('pck')==pin for r in ret.values())
    emit(dest,{'revision':label,'pck':pin,'ok':ok,'cases':ret})
    return ok

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('label')
    cli.add_argument('group')
    cli.add_argument('tests',nargs='+',choices=[*PROBES,'launch','menus','save','load','continue','legacy'])
    args=cli.parse_args()
    raise SystemExit(0 if batch(args.label,args.group,args.tests) else 1)
