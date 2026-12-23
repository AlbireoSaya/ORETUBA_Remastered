"""Create an isolated slot candidate next to the body evidence, never in a project."""
from pathlib import Path
import difflib
import sys
from measure import HERE, S, T, roster, sha

SLOT='a92e9993d3ce4c823803db4ee44506b69b93227ca99df8d9f9ed74f3e1763aa8'
BLOCK='''# Opaque inline asset IDs are cross-checked against the issued table.
const Art := preload("res://motion/asset_io.gd")
const AFFECTED := {
LIST
}
const LR := "LR_DONOR"
const CHI := "CHI_DONOR"
var _crowns := {}
'''


FRAME='''func _frame(item: Drawing, row: Dictionary) -> void:
	if not item.animated or not AFFECTED.has(item.id) or row.get("sha256","")!=AFFECTED[item.id]:
		return
	if item.id.begins_with("portrait:men"):
		item.zoom = 1092.0 / 1200.0
		return
	var lr := item.id.begins_with("portrait:lr")
	var id := "portrait:lr201" if lr else "portrait:chi01"
	var digest := LR if lr else CHI
	if not _crowns.has(id):
		var donor := Art.image({"id":id,"eligible":true,"sha256":digest,
			"file":"res://motion/assets/"+digest+".blob"})
		if not donor:
			return
		var tip := Sprite2D.new()
		tip.centered = false
		tip.show_behind_parent = true
		# The last sampled row goes behind the original opaque edge.
		var bounds := Rect2i(424,0,144,11) if lr else Rect2i(408,0,256,29)
		tip.texture = ImageTexture.create_from_image(donor.get_region(bounds))
		tip.hide()
		add_child(tip)
		_crowns[id] = tip
	item.set_meta(&"crown",id)
	item.zoom = 1032.0 / (1210.0 if lr else 1228.0)


func _align_crowns() -> void:
	var id: String = _shown.get_meta(&"crown","")
	for key: String in _crowns:
		var tip: Sprite2D = _crowns[key]
		tip.visible = not _original and _rig!=null and key==id
		if tip.visible:
			var extent := tip.texture.get_size()
			var a := Vector2(_shown.pivot.x - (72.0 if key=="portrait:lr201" else 50.0), 0.0)
			var b := a + Vector2(extent.x,0.0)
			var p: Vector2 = a + _rig.offset_at(a)
			var ax: Vector2 = (b + _rig.offset_at(b) - p) / extent.x
			var ay := Vector2(-ax.y, ax.x)
			tip.transform = Transform2D(ax,ay,p-ay*(extent.y-1.0))


'''


def make():
    rows,profiles,saved=roster()
    template=HERE.parents[1]/'project/motion/actors/slot.gd'
    assert sha(template)==SLOT
    source=template.read_text('utf8')
    donor=rows['portrait:lr201']
    assert donor['eligible'] and donor['size']==[1072,1224] and donor['file']=='res://motion/assets/'+donor['sha256']+'.blob'
    codes='men02 men02a men02b lr201d lr201f lr201g lr201h lr201i chi01d chi01e chi01f chi01g chi01h'.split()
    wanted={'portrait:'+k:rows['portrait:'+k]['sha256'] for k in codes}
    keys=',\n'.join('\t"'+k+'":"'+h+'"' for k,h in wanted.items())
    candidate=source.replace('var _wire := false\n','var _wire := false\n'+BLOCK.replace('LR_DONOR',donor['sha256']).replace('CHI_DONOR',rows['portrait:chi01']['sha256']).replace('LIST',keys))
    candidate=candidate.replace('func request(',FRAME+'func request(')
    candidate=candidate.replace('\tadd_child(item)','\t_frame(item, row)\n\tadd_child(item)')
    candidate=candidate.replace('\t\t_rig.sample(_last, _raised)','\t\t_rig.sample(_last, _raised)\n\tif not _crowns.is_empty():\n\t\t_align_crowns()')
    work=T/'speech/inspection/body/fit02'
    work.mkdir(parents=True,exist_ok=True)
    for filename,data in [('slot.gd',candidate),('slot.diff',''.join(difflib.unified_diff(source.splitlines(True),candidate.splitlines(True),fromfile='speech/project/motion/actors/slot.gd',tofile='fit02/slot.gd')))]:
        path=work/filename
        assert not path.exists()
        path.write_bytes(data.encode('utf8'))
        print(filename,sha(path))


if __name__=='__main__':
    if not __debug__: raise ValueError('Assertions required')
    make()
