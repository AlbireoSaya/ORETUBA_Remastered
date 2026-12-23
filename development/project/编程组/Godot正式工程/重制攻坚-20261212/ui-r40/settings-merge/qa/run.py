"""Isolated scene host using existing guarded runner and unmodified media."""
import argparse,sys,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
UI=HERE.parents[1]
sys.path[:0]=[str(UI/'choice-visibility/release'),str(UI/'release')]
import choice_release as prior
import private as v
from parasol_release import read
BASE='7492da1cce59e504a4e4fa16b60c4f0aec98f749b0186db62a5cb421306841e5'
SHARED=v.RUNS
v.TASK=HERE
v.RUNS=v.ROOT/'临时/Wingless-Settings-20261220/qa'
v.HOST=v.RUNS/'host'
v.OLD=SHARED
assert v.RUNS.resolve(strict=True)==v.RUNS and v.HOST.resolve()==v.HOST

def candidate(revision):
    if revision=='choice01':
        path,pin=prior.candidate(revision)
        assert pin==BASE
        return path,pin
    sys.path.insert(0,str(HERE.parent/'release'))
    import settings_release
    return settings_release.candidate(revision)
v.candidate=candidate

def seed(source,label,story):
    dest=v.RUNS/v.name(label+'-donor')/'roaming'/v.seat.PROFILE
    assert not dest.exists()
    src=(v.RUNS/v.name(source)/'roaming'/v.seat.PROFILE)
    assert src.resolve(strict=True)==src and all(p.resolve()==p for p in src.rglob('*'))
    if story:
        old=SHARED/'last8-save'/'roaming'/v.seat.PROFILE
        assert old.resolve(strict=True)==old and all(p.resolve()==p for p in old.rglob('*'))
        assert read(SHARED/'last8-save/result.json')['frames']['body']['line']==['s01_01a.sob','line-13']
        shutil.copytree(old,dest,ignore=shutil.ignore_patterns('shader_cache','logs','settings.cfg'))
        shutil.copyfile(src/'settings.cfg',dest/'formal-saves-cleared/settings.cfg')
    else:
        shutil.copytree(src,dest,ignore=shutil.ignore_patterns('shader_cache','logs'))
    assert 'all_ages=true' in (dest/'content-rating.cfg').read_text(encoding='utf8')
    v.emit(v.RUNS/(label+'-donor')/'seed.json',{str(p.relative_to(dest)):v.digest(p) for p in dest.rglob('*') if p.is_file()})
    return label+'-donor'

def run(revision,label,case='baseline',resume=None):
    if resume:resume=seed(resume,label,case=='story')
    assert not (v.RUNS/v.name(label)).exists()
    v.private(argparse.Namespace(revision=revision,label=label,installed=False,case=case,
        actions=[],probe=('baseline.gd' if case in ['baseline','legacy'] else ('restart.gd' if case=='restart' else 'merged.gd')),timeout=160,personal=True,legacy=False,resume=resume))
    assert v.digest(v.HOST/'override.cfg')==v.BASE['override.cfg']
    assert not (v.HOST/v.PACK).exists() and not (v.HOST/'r40_probe.gd').exists()
    assert (v.HOST/'Wingless.exe').samefile(SHARED/'host/Wingless.exe')
if __name__=='__main__':run(*sys.argv[1:])



