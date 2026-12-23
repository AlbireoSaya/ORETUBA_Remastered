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
for i,rev in enumerate(('fast09','rings11','rings11','fast09')):
    tag='cmp11-'+str(i)
    v.private(argparse.Namespace(revision=rev,label=tag,probe='paired.gd',personal=False,legacy=False,resume=None,case='immediate',actions=[],timeout=55))
    print(rev,json.loads((v.RUNS/tag/'result.json').read_bytes()),flush=True)
