"""OTR only. Compare the two displayed donor textures, not the retained storage textures."""
import argparse
import hashlib
from pathlib import Path

import combined
import isolate
import relay
import regress as base
from regress import HERE,need,sha,exact

PACK="59dcd4cbdac38c1de404040b7582e76f5fc8842eabba068d9221b9ea64d5ea97"
DELTA="f7d1f75e13945736714b65d135e2dae2b7dee74b7a34a86e34e25ac4433567bf"


def source():
    need(sha(HERE/"relay.py")=="2b53eaf9fc746f126df39e640a6e959bd5115e03e184a9b9dcb1f8b37decbba0" and
         sha(relay.EXTRA)=="bf500e871e4825a256bfb7491a92b7ce4ecbe58304ca82d78ca5d28be4163efa","original probe")
    text=relay.source().decode("utf8")
    start=text.index("\t\t\t\t\tlens.dual.append(")
    end=text.index("\t\treturn lens",start)
    body='''					var left:=_aya_surface(pair[0])
					var right:=_aya_surface(pair[1])
					var chosen:int=1 if aya._poses_changed else 0
					var held:TextureRect=pair[chosen]
					var substitute:TextureRect=pair[1-chosen]
					var copy=substitute.get_node_or_null("_PortraitLayer")
					var expected:=str(held.texture.get_instance_id())
					lens.dual.append({"a":left,"b":right,"expected":expected,
						"match":left.display==expected and right.display==expected and is_instance_valid(copy)
						and copy.donor==held and copy.target==substitute and held.get_node_or_null("_PortraitLayer")==null
						and left.rect==right.rect and substitute.self_modulate.a<.001 and held.self_modulate.a>.99})
'''
    addition='''
func _aya_surface(node:TextureRect)->Dictionary:
	var raw:=_surface(node)
	var copy=node.get_node_or_null("_PortraitLayer")
	raw.display=raw.texture
	raw.echo=false
	if is_instance_valid(copy):
		raw.echo=copy.is_visible_in_tree()
		raw.display=str(copy.base.get_instance_id()) if is_instance_valid(copy.base) else ""
	raw.viewport=str(node.get_viewport().get_instance_id())
	raw.view_size=str(node.get_viewport().size)
	return raw
'''
    return (text[:start]+body+text[end:]+addition).encode("utf8")


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("--mode",choices=("live","off"),default="live")
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    a.case="otr"
    a.sha=PACK
    a.delta=DELTA
    a.version="combined03"
    checks=isolate.configure()
    checks["scene"]=relay.inputs(a.case)
    content=source()
    combined.parse_gd(content)
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),HERE/"relay.py",HERE/"isolate.py",HERE/"combined.py",relay.EXTRA)}
    checks["trial"]["generated"]=hashlib.sha256(content).hexdigest()
    pack,side=combined.candidate(a.version,a.sha,a.mode,a.delta)
    if a.label=="audit":
        print(checks["trial"])
        return
    job,r=relay.launch(a,content,checks,pack,side)
    result=relay.inspect(job,r)
    isolate.close(job,result)
    print("CAPTURED",a.case,len(result["images"]),result["runs"]["direct"]["internally_consistent"],list(result["slots"]))


if __name__=="__main__":
    main()
