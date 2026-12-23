"""Materialize the exact selected overlay for the module signer, never a game directory."""
import argparse
from build import PATHS,generate
from measure import OUT, HERE, json, sha, checked, require, write_new
import re

def promote(label,manifest_hash,previous=None):
    require(re.fullmatch('[a-z][a-z0-9_-]*',label),'label')
    root=OUT/label
    info=json.loads(checked(root/'manifest.json',manifest_hash))
    require(info['candidate'] and info['context'] and set(info['files'])==set(PATHS),'incomplete candidate')
    proof=json.loads((root/'audit.json').read_bytes())
    require(proof['manifest']==manifest_hash and proof['story']==440 and proof['gallery']==74,'wrong audit')
    new={}
    current=HERE/'project'
    source,unused=generate(info['revision'],True)
    for key in PATHS:
        new[key]=checked(root/'project'/key,info['files'][key])
        require(source[key]==new[key],key)
    if previous is not None:
        prior=json.loads(checked(OUT/'candidate03/manifest.json',previous))
        for key in PATHS:
            old=checked(OUT/'candidate03/project'/key,prior['files'][key])
            require(old==(current/key).read_bytes(),key)
            if old!=new[key]:
                require(key in {'motion/events/surface.gd','motion/events/paper.gdshader','motion/events/contract.gd'},key)
    for key in PATHS:
        path=current/key
        if previous and path.read_bytes()!=new[key]:
            path.write_bytes(new[key])
        else:
            write_new(path,new[key])
        checked(path,info['files'][key])
    write_new(HERE/'production.txt',('\n'.join(PATHS)+'\n').encode())
    print(label,info['revision'],len(PATHS),sum(map(len,new.values())),manifest_hash)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('label')
    p.add_argument('manifest_hash')
    p.add_argument('--previous')
    a=p.parse_args()
    promote(a.label,a.manifest_hash,a.previous)
