"""Create an isolated slot candidate next to the body evidence, never in a project."""
from pathlib import Path
import difflib
import sys
from measure import HERE, S, T, roster, sha

SLOT='a92e9993d3ce4c823803db4ee44506b69b93227ca99df8d9f9ed74f3e1763aa8'
BLOCK='''# Standard LR201D/F/G/H/I share the top rim with LR201 at Y+10.
# Draw its original first ten rows behind the missing part; one extra
# row meets the opaque edge, entirely outside all facial expressions.
const Art := preload("res://motion/asset_io.gd")
const SCALP := ["portrait:lr201d","portrait:lr201f","portrait:lr201g","portrait:lr201h","portrait:lr201i"]
const RIM := "DONOR_HASH"
var _tip: Sprite2D
'''


FRAME='''func _frame(item: Drawing) -> void:
	if not item.animated:
		return
	if item.id in ["portrait:men02","portrait:men02a","portrait:men02b"] and item.native==Vector2(604,1200):
		# The source ends inside the hair. Keep the entire bottom seam fixed.
		item.zoom = 1092.0 / 1200.0
	if item.id not in SCALP or item.native.y!=1200.0:
		return
	if not _tip:
		var donor := Art.image({"id":"portrait:lr201", "eligible":true, "sha256":RIM,
			"file":"res://motion/assets/"+RIM+".blob"})
		if not donor or donor.get_size()!=Vector2i(1072,1224):
			return
		_tip = Sprite2D.new()
		_tip.centered = false
		_tip.show_behind_parent = true
		_tip.texture = ImageTexture.create_from_image(donor.get_region(Rect2i(424,0,144,11)))
		_tip.hide()
		add_child(_tip)
	item.zoom = 1032.0 / 1210.0


func _align_tip() -> void:
	_tip.visible = not _original and _rig!=null and _shown.id in SCALP and _shown.native.y==1200.0
	if _tip.visible:
		var a := Vector2(_shown.pivot.x - 72.0, 0.0)
		var b := a + Vector2(144.0,0.0)
		var p: Vector2 = a + _rig.offset_at(a)
		var ax: Vector2 = (b + _rig.offset_at(b) - p) / 144.0
		var ay := Vector2(-ax.y, ax.x)
		_tip.transform = Transform2D(ax,ay,p-ay*10.0)


'''


def make():
    rows,profiles,saved=roster()
    template=HERE.parents[1]/'project/motion/actors/slot.gd'
    assert sha(template)==SLOT
    source=template.read_text('utf8')
    donor=rows['portrait:lr201']
    assert donor['eligible'] and donor['size']==[1072,1224] and donor['file']=='res://motion/assets/'+donor['sha256']+'.blob'
    candidate=source.replace('var _wire := false\n','var _wire := false\n'+BLOCK.replace('DONOR_HASH',donor['sha256']))
    candidate=candidate.replace('func request(',FRAME+'func request(')
    candidate=candidate.replace('\tadd_child(item)','\t_frame(item)\n\tadd_child(item)')
    candidate=candidate.replace('\t\t_rig.sample(_last, _raised)','\t\t_rig.sample(_last, _raised)\n\tif _tip:\n\t\t_align_tip()')
    work=T/'speech/inspection/body/fit01'
    work.mkdir(parents=True,exist_ok=True)
    for filename,data in [('slot.gd',candidate),('slot.diff',''.join(difflib.unified_diff(source.splitlines(True),candidate.splitlines(True),fromfile='speech/project/motion/actors/slot.gd',tofile='fit01/slot.gd')))]:
        path=work/filename
        assert not path.exists()
        path.write_bytes(data.encode('utf8'))
        print(filename,sha(path))


if __name__=='__main__':
    if not __debug__: raise ValueError('Assertions required')
    make()
