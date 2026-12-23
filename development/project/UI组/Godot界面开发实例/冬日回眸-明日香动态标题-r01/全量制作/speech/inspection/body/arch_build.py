"""Assemble the two guarded arch attachments in an isolated source overlay."""
from arch import examine,SAME
from measure import HERE,T,sha,read,json_value
from symbol_bounds import save
import json,difflib

FRONT='c5a84d07dd06b7e629febf11910ec04430084bc2c5b697fb600523b1dbe785fc'
BACK='2be3041b6c8a5bf43cc955335c827a7d0376dc4172e9ed17afb25f6445a2d678'
BASE=T/'speech/inspection/body/face03'
OUT=BASE.parent/'arch01'


def build():
    assert sha(BASE/'slot.gd')==FRONT and sha(BASE/'display.gdshader')==BACK
    checks=examine()
    old=(BASE/'slot.gd').read_text('utf8')
    lines=['# Only these two wider canvases lack the highest part of the hair arc.',
           '# Each entry pairs the issued drawing with a whole arc from the identical pose.',
           'const ARCH := {']
    for key,data in checks.items():
        assert data['best']==data['nominal'] and data['best'][0]<2 and data['best'][1]<12
        assert abs(data['projected_left']-1119.65752)<.001 and abs(data['projected_top']+27.09285)<.001
        lines.append('\t"'+key+'": ["'+data['identity']+'", "'+data['ref']+'",')
        lines.append('\t\t"'+data['donor']+'", '+str(data['donor_region'][0])+'],')
    lines+=['}', 'const ARCH_ZOOM := 0.8500824']
    dev=old.replace('var _crowns := {}','\n'.join(lines)+'\nvar _crowns := {}')
    dev=dev.replace('\tif not item.animated or not AFFECTED.has(item.id)', '''	if item.animated and ARCH.has(item.id):
		var pair: Array = ARCH[item.id]
		if row.get("sha256", "") == pair[0] and row.get("file", "") == "res://motion/assets/%s.blob" % pair[0] \\
				and item.native == Vector2(2560, 1440) and item.pivot.is_equal_approx(Vector2(1275.6, 1429.17)) \\
				and absf(item.zoom - 0.7086633) < 0.000001:
			_attach_crown(item, pair[1], pair[2], Rect2i(pair[3], 0, 218, 24))
		return
	if not item.animated or not AFFECTED.has(item.id)''')
    dev=dev.replace('''	if not _crowns.has(id):
		var donor''','''	var bounds := Rect2i(424,0,144,11) if lr else Rect2i(408,0,256,29)
	if _attach_crown(item, id, digest, bounds):
		item.zoom = 1032.0 / (1210.0 if lr else 1228.0)


func _attach_crown(item: Drawing, id: String, digest: String, bounds: Rect2i) -> bool:
	if not _crowns.has(id):
		var donor''')
    dev=dev.replace('''		if not donor:
			return''','''		if not donor or not Rect2i(Vector2i.ZERO, donor.get_size()).encloses(bounds):
			return false''')
    dev=dev.replace('''		var bounds := Rect2i(424,0,144,11) if lr else Rect2i(408,0,256,29)
		tip.texture''','''		tip.texture''')
    dev=dev.replace('''	item.set_meta(&"crown",id)
	item.zoom = 1032.0 / (1210.0 if lr else 1228.0)''','''	item.set_meta(&"crown",id)
	return true''')
    dev=dev.replace('''			var extent := tip.texture.get_size()
			var a :=''','''			var extent := tip.texture.get_size()
			if ARCH.has(_shown.id):
				# The full drawing uses 1214 rows, projected to 1032 screen pixels.
				# Position the source in the target's native space before applying
				# the same two local motion samples as the original drawing.
				var ratio := ARCH_ZOOM / _shown.zoom
				var edge := Vector2(_shown.pivot.x - 130.0 * ratio, 0.0)
				var right := edge + Vector2(extent.x * ratio, 0.0)
				var origin: Vector2 = edge + _rig.offset_at(edge)
				var axis: Vector2 = (right + _rig.offset_at(right) - origin) / extent.x
				var normal := Vector2(-axis.y, axis.x)
				var rise := 1214.0 - _shown.pivot.y / ratio
				tip.transform = Transform2D(axis, normal, origin - normal * rise)
				continue
			var a :=''')
    assert dev.count('_attach_crown(')==3
    assert dev.split('func request(')[1]==old.split('func request(')[1]
    OUT.mkdir(exist_ok=True)
    patch=''.join(difflib.unified_diff(old.splitlines(True),dev.splitlines(True),fromfile='face03/slot.gd',tofile='arch01/slot.gd'))
    return dict(base=FRONT,shader=BACK,after=save(OUT/'slot.gd',dev),diff=save(OUT/'slot.gd.diff',patch),inputs=checks)


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(build(),ensure_ascii=False,default=json_value))
