"""Read-only check of the blink archive and refusal of out-of-scope edits."""
import argparse, sys, json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import blink_v2 as b
from blink_v2 import E, PACK, ROOT, OUT, v1, require, pinned, sha
def check(label,pin):
    v1.f.version(label)
    meta=json.loads(pinned(OUT/label/'delta.json',pin))
    before=pinned(ROOT/'临时/Wingless-Eyelids-20261221/release/eyelids07'/PACK,v1.PIN,shared=True)
    after=pinned(OUT/label/PACK,meta['pck'],shared=True)
    prior=v1.pk.parse(before)
    new=v1.pk.parse(after)
    plan,changes=b.plan(label,meta['manifest'],prior)
    require(v1.canonical(plan)==pinned(OUT/(label+'.plan.json'),meta['plan_sha256']),'plan drift')
    require(new==prior|changes and v1.delta(before,prior,after,new,plan)==meta,'archive')
    denied=[]
    def reject(tag,probe):
        try:probe()
        except ValueError as err:
            denied.append((tag,str(err)))
            return
        raise ValueError('accepted invalid test '+tag)
    reject('outside target',lambda:v1.scope(['motion/events.gd'],prior))
    reject('gallery or story links',lambda:v1.scope([E+'links.json'],prior))
    reject('undeclared atlas data',lambda:b.inspect_panels(prior,new|{E+'iris.bin':new[E+'iris.bin']+b'0'}))
    atlas=new[E+'iris.bin']
    reject('unbound pixel',lambda:b.inspect_panels(prior,new|{E+'iris.bin':bytes([atlas[0]^1])+atlas[1:]}))
    index=json.loads(new[E+'index.json'])
    key=next(iter(index['items']))
    index['items'][key]['iris_slot']=999999
    reject('changed eye slot',lambda:b.inspect_panels(prior,new|{E+'index.json':b.packed(index)}))
    reject('changed reference',lambda:b.signatures(prior,new|{E+'basic.gdshader':new[E+'basic.gdshader']+b'\n'}))
    reject('changed controller',lambda:b.signatures(prior,new|{E+'contract.gd':new[E+'contract.gd']+b'\n'}))
    print(label,'verified',meta['pck'],'panels',len(plan['panels']),'rejected',len(denied))
    for row in denied:print(*row)
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    cli.add_argument('label')
    cli.add_argument('delta_sha256')
    a=cli.parse_args()
    check(a.label,a.delta_sha256)

