"""CHOICE-SCENE-01. Run the exact PCK via the existing exclusive private Windows runner."""
import argparse, json, os, sys, shutil
from pathlib import Path
HERE = Path(__file__).resolve().parent
UI = HERE.parents[1]
sys.path[:0] = [str(UI/'parasol-title/release'),str(UI/'release')]
import parasol_release as old
import private as v
BASE='d00e84b15aaef9853e543d1be7e42574fdeec38aace1434e2ab8d50091175bd8'
SHARED = v.RUNS
v.TASK = HERE
v.RUNS = v.ROOT/'临时/Wingless-Choice-20261220/qa'
v.HOST = v.RUNS/'host'
v.OLD = SHARED  # prepare_host links the existing runner EXE & DLLs. Private override is a new file.
assert v.RUNS.resolve(strict=True) == v.RUNS and v.HOST.resolve() == v.HOST
DONOR = SHARED/'last8-save'

def seed(hover):
    key='donor-hover' if hover else 'donor'
    dst=v.RUNS/key/'roaming'/v.seat.PROFILE
    src=DONOR/'roaming'/v.seat.PROFILE
    assert src.resolve()==src and all(p.resolve()==p for p in src.rglob('*'))
    assert old.read(DONOR/'result.json')['frames']['body']['line']==['s01_01a.sob','line-13']
    assert 'all_ages=true' in (src/'content-rating.cfg').read_text(encoding='utf8')
    if not dst.exists():
        shutil.copytree(src,dst,ignore=shutil.ignore_patterns('shader_cache','logs'))
        settings=dst/'formal-saves-cleared/settings.cfg'
        if hover:
            with settings.open('a',encoding='utf8') as stream:stream.write('\ntoolbar_mode="悬停"\n')
        v.emit(v.RUNS/key/'seed.json',{str(p.relative_to(dst)):v.digest(p) for p in dst.rglob('*') if p.is_file()})
    assert old.read(v.RUNS/key/'seed.json')=={str(p.relative_to(dst)):v.digest(p) for p in dst.rglob('*') if p.is_file()}
    return key

def run(revision,label,case):
    if revision=='parasol02':
        v.candidate=old.candidate
        assert old.candidate(revision)[1]==BASE
    else:
        sys.path.insert(0,str(HERE.parent/'release'))
        import choice_release
        v.candidate=choice_release.candidate
    assert not (v.RUNS/v.name(label)).exists()
    v.private(argparse.Namespace(revision=revision,label=label,installed=False,case=case,
        actions=[],probe={'hover':'hover.gd','navigation':'navigation.gd'}.get(case,'scene.gd'),timeout=175,personal=True,legacy=False,resume=seed(case=='hover')))
    assert v.digest(v.HOST/'override.cfg')==v.BASE['override.cfg']
    assert not (v.HOST/v.PACK).exists() and not (v.HOST/'r40_probe.gd').exists()
    assert (v.HOST/'Wingless.exe').samefile(SHARED/'host/Wingless.exe')
    print('Completed', label, flush=True)

if __name__=='__main__':
    run(*sys.argv[1:])

