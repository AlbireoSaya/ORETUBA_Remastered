"""No-argument deployed smoke test. No launch without both the installed hashes and the seat ticket."""
from pathlib import Path
import sys, argparse, re, json, hashlib
HERE=Path(__file__).resolve().parent
if not (__debug__ and sys.dont_write_bytecode and sys.flags.isolated and HERE.drive.upper()=='X:'):
    raise SystemExit('Use python -B -I -X utf8 on X')
sys.path.insert(0,str(HERE))
entry=HERE/'publish.py'
if entry.resolve(strict=True)!=entry or hashlib.sha256(entry.read_bytes()).hexdigest()!='f92712276fcc4c60fa26a1083e437faf30f747662c4121f1e8a5c65fa38ef928':
    raise SystemExit('transaction source drift')
import publish
from publish import b
from statics import g,h,require,plain,pinned,canonical,digest,sha,ROOT,GAME,OUT,PACK,BASELINE
DOC=g.f.DOC
code=h.R/'installed09.py'
pinned(code,'8e50b1bdde8b99656d2cb1259af0819f180bce1cb089a70dfc129567f11634ca')
import installed09 as old
require(old.f is h.f and Path(old.__file__)==code and old.PCK==g.s.OLDER['base'] and old.GAME==GAME,'unexpected runner')
def bind(a):
    require(re.fullmatch(r'rev[0-9]{2}',a.label) and all(re.fullmatch('[a-f0-9]{64}',x) for x in (a.plan,a.pck,a.delta)),'invalid release')
    def case_dir(name):
        require(re.fullmatch('installed-'+a.label+r'(?:-[0-9]{2})?',name),'invalid case')
        return plain(OUT,directory=True)/name
    pins=old.PINS|{code:digest(code),HERE/'statics.py':b.BUILDER,b.src:b.prior.BUILDER,b.prior.src:b.previous.BUILDER,
              b.previous.src:b.v2.BUILDER,entry:digest(entry),b.S/'release/revision.py':digest(b.S/'release/revision.py'),
              b.prior.PRE/'rev59/delta.json':b.BASE,b.prior.PRE/'rev59/plan.json':b.PARENT,
              b.previous.PRE/'rev12/delta.json':b.prior.BASE,b.previous.PRE/'rev12/plan.json':b.prior.PARENT,
              b.L/'integration/baseline.json':b.prior.SCOPE,
              b.r.SRC:digest(b.r.SRC),b.r.PRIOR_DIR/'sweep16/delta.json':b.previous.BASE,b.r.PRIOR_DIR/'sweep16.plan.json':b.previous.PARENT,
              b.r.old_builder.LAST/'blink_v2.py':digest(b.r.old_builder.SRC),
              b.r.old_builder.LAST/'blink.py':digest(b.r.old_builder.LAST/'blink.py'),b.r.old_builder.PRIOR_DIR/'blink05/delta.json':b.r.old_builder.BASE,
              b.r.old_builder.PRIOR_DIR/'blink05.plan.json':b.r.old_builder.PARENT,b.r.old_builder.LAST/'timing.py':b.r.old_builder.PRIOR['builder'],
              b.v1.D/'eyelids.py':b.e.BUILDER,b.e.OUT/'eyelids07/delta.json':'ce05ec38851c112a5f4fbea14ce17bfe3a68141ce67f0bfa960629d87547331b',
              b.e.OUT/'eyelids07.plan.json':'ddbdc19f3e117a153dc802335499473d639e2cba0dae5223741269effead8da2',
              b.e.D/'polish_v3.py':g.BUILDER,g.OUT/'polish03/delta.json':b.e.BASE,g.OUT/'polish03.plan.json':b.e.PARENT,g.s.GALLERY_PATH/'delta.json':g.s.GALLERY,g.j.S/'stage_release.py':g.s.BUILDER,g.J/'jump02_release.py':g.j.BUILDER,
              g.j.OUT/'jump02/delta.json':g.p.BASE,g.j.OUT/'jump02.plan.json':g.p.PARENT,
              g.P/'portrait_release.py':g.p.BUILDER,g.p.OUT/'portrait01/delta.json':g.c.BASE,g.p.OUT/'portrait01.plan.json':g.c.PARENT,
              g.C/'cast_release.py':g.c.BUILDER,g.c.OUT/'portrait02/delta.json':g.BASE,g.c.OUT/'portrait02.plan.json':g.PARENT,
              g.s.OUT/'stage01/delta.json':g.j.BASE,g.s.OUT/'stage01.plan.json':g.j.PARENT,HERE/'installed.py':digest(HERE/'installed.py'),
              h.HERE/'hotfix.py':h.BUILDER,g.s.BASE_PATH/'delta.json':g.s.BASE,h.HERE/'base.json':h.BASE,h.HERE/'fast.json':'97849429773ea6892199b0aeddedae285ec1cc2b42886c09312bd4e09115fc1d',
              h.U/'pck40.py':'398bdb9f9579b18543d70cc0665560bf6f5d0fd3fbc840b9bbc58c3bb5ac74b7'}
    def inspect(name,*,require_live=True):
        case_dir(name)
        for path,pin in pins.items():require(digest(path)==pin,'dependency drift '+path.name)
        request,out=h.plan_file(a.label),OUT/a.label
        delta=pinned(out/'delta.json',a.delta)
        meta=json.loads(delta)
        require(meta['label']==a.label and meta['pck']==a.pck and meta['plan_sha256']==a.plan and
                meta['base']==h.PIN and meta['builder']==b.BUILDER and meta['format']=='wingless-static10-delta/1' and meta['root']==b.BASE,'candidate identity')
        pinned(request,a.plan)
        control={'bytes':meta['bytes'],'sha256':a.pck}
        require(g.facts(out/PACK)==control,'candidate changed')
        current=g.pub.inventory(GAME)
        h.inventory(current)
        if not require_live and current==BASELINE:return None,'baseline-only'
        target=BASELINE|{PACK:control}
        g.pub.compare(target,current)
        for k in (g.EXE,PACK,DOC,old.ASSET):plain(GAME/k,single=True)
        publish.reserve(a,False)
        require(b.archived(a)==meta and pinned(b.PRE/a.label/'delta.json',a.delta)==delta and
                h.f.DATA==digest(h.f.BASE/'data.json') and old.baseline.original()['override.cfg']==BASELINE['override.cfg'],'archive/controls mismatch')
        return {'format':'wingless-static10-live-smoke/1','label':a.label,'case':name,'delta':a.delta,'plan':a.plan,
                'pck':a.pck,'base':h.PIN,'root':b.BASE,'target':target,'data':h.f.DATA,'runner':pins[HERE/'installed.py'],
                'dependencies':{(p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else p.as_posix()):v for p,v in pins.items()},'actions':old.ACTIONS,'profile':old.PROFILE.as_posix(),
                'args':[str(GAME/g.EXE)],'probe':None},'installed'
    old.LABEL,old.PCK,old.DELTA,old.PLAN=a.label,a.pck,a.delta,a.plan
    old.RUNS,old.CANDIDATE=OUT,OUT/a.label
    old.case_dir,old.inspect=case_dir,inspect
    return a.case or 'installed-'+a.label
def main():
    cli=argparse.ArgumentParser(allow_abbrev=False)
    cli.add_argument('label')
    for k in ('plan','delta','pck'):cli.add_argument('--'+k,required=True)
    cli.add_argument('--case')
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument('--seat')
    mode.add_argument('--replay')
    mode.add_argument('--require-installed',action='store_true')
    a=cli.parse_args()
    case=bind(a)
    proof,view=old.inspect(case,require_live=a.require_installed or a.seat is not None or a.replay is not None)
    if view!='installed':
        print('baseline-only. NOT RUN. No ticket until installed.')
        return
    out=old.case_dir(case)
    if a.replay is not None:
        require(pinned(out/'verdict.json',a.replay)==old.receipt(out,proof),'verdict mismatch')
        print('verified replay',a.replay)
    elif a.seat is not None:old.execute(proof,a.seat)
    else:
        pin=sha(canonical(proof))
        old.approved(proof,pin)
        print('installed',case,'seat-ticket',pin)
if __name__=='__main__':main()
