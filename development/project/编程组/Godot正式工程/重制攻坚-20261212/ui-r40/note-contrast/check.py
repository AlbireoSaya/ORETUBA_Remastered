from build import HERE,v
import private as runner,argparse,sys,json
runner.TASK=HERE
rev,label,case=sys.argv[1:4]
runner.private(argparse.Namespace(revision=rev,label=label,probe='bubble.gd',personal=False,legacy=False,resume='ring11m-save',case=case,actions=[],timeout=90))
d=json.loads((v.RUNS/label/'result.json').read_bytes())
print(d)
assert d['ok'] and all(x==0 for x in d['frames'].values())
