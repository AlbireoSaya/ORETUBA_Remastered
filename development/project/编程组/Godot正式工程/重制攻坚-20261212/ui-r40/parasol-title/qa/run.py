"""Run the existing r40 exclusive desktop in a new archive. Never point at real profiles."""
import argparse
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'release'))
import parasol_release as rel
import private as v
from assess import assess

PREVIOUS = v.RUNS
v.RUNS = rel.RUNS.parent / 'qa'
v.TASK = HERE
v.candidate = rel.candidate
assert v.HOST == PREVIOUS / 'host' and v.RUNS != PREVIOUS
DONOR = PREVIOUS / 'last8-save'
PROFILE = v.seat.PROFILE


def seed(label, case):
    folder = v.RUNS / label / 'roaming' / PROFILE
    if case == 'saved':
        source = DONOR / 'roaming' / PROFILE
        assert all(p.resolve() == p for p in source.rglob('*')) and source.resolve() == source
        assert 'all_ages=true' in (source / 'content-rating.cfg').read_text(encoding='utf8')
        assert rel.read(DONOR / 'result.json')['frames']['body']['line'] == ['s01_01a.sob', 'line-13']
        shutil.copytree(source, folder, ignore=shutil.ignore_patterns('shader_cache', 'logs'))
    else:
        folder.mkdir(parents=True)
        (folder / 'content-rating.cfg').write_text('[content]\nall_ages=true\n', encoding='utf8')
        setting = {'muted':'operation_sound=false', 'quiet':'ui_volume=0.20',
                   'nohover':'hover_sound=false','zero':'ui_volume=0.0'}[case]
        (folder / 'settings.cfg').write_text('[formal_ui]\n'+setting+'\n', encoding='utf8')
    v.emit(v.RUNS / label / 'seed.json', {str(p.relative_to(folder)):v.digest(p)
                                       for p in folder.rglob('*') if p.is_file()})
    return label


def run(revision, prefix, case):
    installed = case == 'installed'
    label = v.name(prefix+'-'+case)
    v.RUNS.mkdir(exist_ok=True)
    assert v.RUNS.resolve() == v.RUNS
    dest = v.RUNS / label
    assert not dest.exists(), dest
    resume = seed(v.name(label+'-seed'), case) if case in ('saved','muted','nohover','quiet','zero') else None
    # Windows post messages only for the installed no-argument smoke run. The
    # regular private runner mutes that isolated profile at game level.
    actions = '12:snap=ready .4:click=171,840 .9:snap=quit .3:click=950,628'.split() if installed else []
    print('Starting', label, flush=True)
    v.private(argparse.Namespace(revision=revision, label=label, actions=actions, installed=installed,
             probe=None if installed else 'parasol.gd', case=case, personal=True, legacy=False,
             resume=resume, timeout=55 if installed else 95))
    assert not (v.HOST/v.PACK).exists() and not (v.HOST/'r40_probe.gd').exists()
    assert v.digest(v.HOST/'override.cfg') == v.BASE['override.cfg']
    report = assess(dest, case, DONOR, HERE)
    v.emit(dest / 'assertions.json', report)
    print(label, report['ok'], 'issues', report['issues'], flush=True)
    return report['ok']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('prefix')
    parser.add_argument('cases', nargs='+', choices=['cold','menus','saved','start','audio','quiet','muted','nohover','zero','early','installed'])
    args = parser.parse_args()
    outcomes = [run(args.revision, args.prefix, case) for case in args.cases]
    raise SystemExit(0 if all(outcomes) else 1)
