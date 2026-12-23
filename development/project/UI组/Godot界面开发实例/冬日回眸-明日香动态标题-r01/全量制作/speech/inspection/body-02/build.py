"""Build a single isolated source candidate against the signed body-01 slot."""
from pathlib import Path
import difflib
import json
import sys
import hashlib

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'body'))
from measure import T,read,roster,sha
from audit_families import ARMS

ROOT=T/'speech/inspection'
INPUT=ROOT/'body/face04/slot.gd'
DST=ROOT/'body-02'
PIN='62adbc74d57320bb551a6cf71952897ac8f1ea67e926c3f61fa1cbf128417b14'
ALLOWED={'c14x':['c03x','c12x'],'c15x':['c01x','c16x'],'e14x':['e10x']}
ID='portrait:hiy_'


def build():
    assert sha(INPUT)==PIN
    src=INPUT.read_text('utf8')
    rows,profiles,_=roster()
    matches=['# Exact peers of the three relabelled close-ups. Other revisions keep the pose delay.',
             'const ARM_EXPRESSIONS := {']
    for main,others in ALLOWED.items():
        for n in others:
            a,b=ID+main,ID+n
            assert ARMS[a][0]==rows[b]['pose_id']
            assert profiles[a]['body']==profiles[b]['body']
            matches.append(f'\t"{b}": ["{a}", "{rows[b]["sha256"]}"],')
    matches.append('}')
    insert='\n'.join(matches)+'\n'
    pred='''	if ARM_POSE.has(a.id) != ARM_POSE.has(b.id):
		var fixed := a if ARM_POSE.has(a.id) else b
		var peer := b if fixed == a else a
		return fixed.has_meta(&"arm_variant") and peer.get_meta(&"arm_peer", "") == fixed.id \\
			and fixed.actor == peer.actor and not fixed.actor.is_empty() and fixed.camera == "特写" \\
			and fixed.camera == peer.camera and fixed.outfit == peer.outfit and not fixed.outfit.is_empty() \\
			and fixed.native == peer.native and fixed.pivot == peer.pivot and fixed.zoom == peer.zoom \\
			and fixed.body == peer.body
'''
    frame='''	elif ARM_EXPRESSIONS.has(item.id):
		var link: Array = ARM_EXPRESSIONS[item.id]
		if row.get("eligible", false) and row.get("sha256", "") == link[1] \\
				and row.get("file", "") == "res://motion/assets/%s.blob" % link[1] \\
				and item.pose == ARM_POSE[link[0]][0]:
			item.set_meta(&"arm_peer", link[0])
'''
    margin='''	# Only the five aligned close-ups have a small left cheek mark outside this box.
	if _shown.has_meta(&"arm_variant") != _prior.has_meta(&"arm_variant"):
		area = area.grow_side(SIDE_LEFT, 48.0)
'''
    edits=[('const WAIT := 0.150',insert,False),
           ('func _same_body(a: Drawing, b: Drawing) -> bool:\n',pred,True),
           ('\t\titem.set_meta(&"arm_variant", true)\n',frame,True),
           ('\tvar area := _shown.region.merge(before)\n',margin,True)]
    final=src
    for token,addition,after in edits:
        assert final.count(token)==1
        final=final.replace(token,token+addition if after else addition+token)
    return src,final


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    before,after=build()
    diff=''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),
         'body-01/slot.gd','body-02/slot.gd'))
    for name,content in [('slot.gd',after),('slot.gd.diff',diff)]:
        where=DST/name
        with where.open('xb') as dest:
            dest.write(content.encode())
        print(name,sha(where))
