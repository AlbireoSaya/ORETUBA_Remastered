import sys,argparse,shutil,json
from pathlib import Path
task=Path(__file__).resolve().parent
sys.path.insert(0,str(task.parent/'release'))
import private as v
v.TASK=task
base=v.environment
def seed(root,args):
    env,profile=base(root,args)
    if args.case in ('natural','normal','enabled','immediate'):
        active=profile/'formal-saves-cleared'
        for f in (v.RUNS/'post1-save/roaming'/v.seat.PROFILE/'formal-saves-cleared').glob('profile.?.save'):
            shutil.copyfile(f,active/f.name)
        assert len(list(active.glob('profile.?.save')))==2
        if args.case=='enabled':
            (active/'settings.cfg').write_text('[formal_ui]\nskip_seen_movies=true\n','utf8')
    if args.case=='damaged':
        (profile/'formal-saves-cleared/profile.a.save').write_bytes(b'bad-test-profile')
    return env,profile
v.environment=seed
rev,prefix=sys.argv[1:3]
for case in sys.argv[3:]:
    tag=prefix+'-'+case
    assert case in ('damaged','staged','empty','saved','instant','logo','handoff','natural','normal','enabled','immediate','early','cancel','change','quit')
    v.private(argparse.Namespace(revision=rev,label=tag,probe='final.gd',personal=case in ('early','cancel','change'),legacy=False,resume='last8-save' if case in ('saved','staged') else None,case=case,actions=[],timeout=650 if case=="natural" else 95))
    print(json.loads((v.RUNS/tag/'result.json').read_bytes()).get('events',[]),flush=True)
