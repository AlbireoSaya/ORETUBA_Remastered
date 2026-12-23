"""Minimal like-for-like observers for combined04 and the direct-slot experiment."""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import offline
from offline import plan,r
from prepare import p,ADAPTER,replace
PICTURES = "formal/unified_picture_store.gd"
STORE_HASH = "903d318dbea3aeea6db208f6cb31e65883acf3200fbf99086221d8b3d17344a9"
DIAG = p.CLOCK+'''

static func memory(label: String) -> void:
	add("textures."+label,Time.get_ticks_usec(),RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TEXTURE_MEM_USED))
	add("video."+label,Time.get_ticks_usec(),RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED))


static func surface(label: String,node: TextureRect,age: int) -> void:
	if not is_instance_valid(node) or not node.visible:
		add("surface."+label+".missing",Time.get_ticks_usec(),age)
		return
	var animated := node.get_node_or_null(^"MotionPortrait")
	var visible_body := animated != null and animated.visible and node.self_modulate.a == 0.0
	add("surface."+label+(".animated" if visible_body else ".static"),Time.get_ticks_usec(),age)
'''


def instrument(raw,direct):
    basic = raw.decode("utf8")
    s=replace(basic,"extends RefCounted",'extends RefCounted\nconst StreamDiag := preload("res://'+p.HELPER+'")')
    s=replace(s,'\tvar plan := _pose_plan(recipe,old,incoming,location,spec,catalog,false)',
              '''	StreamDiag.memory("admitted")
	var plan := _pose_plan(recipe,old,incoming,location,spec,catalog,false)
	StreamDiag.add("plan.pure" if plan.get("pure",false) else "plan.fallback",Time.get_ticks_usec())''')
    s=replace(s,"\tvar receipt:=port.clock.submit(recipe,flags,input)",'''	var receipt:=port.clock.submit(recipe,flags,input)
	StreamDiag.add("submit."+str(recipe.kind)+"."+str(receipt.status),Time.get_ticks_usec(),int(recipe.get("duration_ms",-1)))''')
    s=replace(s,"\tvar viewport:=SubViewport.new()",'''	StreamDiag.add("page.viewport",Time.get_ticks_usec(),page.raster.x*page.raster.y)
	var viewport:=SubViewport.new()''')
    s=replace(s,"\tvar visual:=_material_sample(sample)",'''	var visual:=_material_sample(sample)
	var age: int = int(sample.elapsed_ms)
	var label: String = str(age)
	StreamDiag.memory("sample."+label)
	StreamDiag.add("display."+label,Time.get_ticks_usec(),effect_pages.size())
	if sample.final_frame_ready:
		StreamDiag.add("clock.final",Time.get_ticks_usec(),age)''')
    if direct:
        s=replace(s,'\t_direct_slot = proposal','''	StreamDiag.add("page.direct",Time.get_ticks_usec())
	_direct_slot = proposal''')
        s=replace(s,'\t\t\tif use_new and not _pose_new:\n\t\t\t\t_switch_direct()', '''			if use_new and not _pose_new:
				_switch_direct()
			var before: TextureRect = _direct_slot.old
			var after: TextureRect = _direct_slot.temporary
			var visible_nodes: int = int(before.visible) + int(is_instance_valid(after) and after.visible)
			StreamDiag.add("only_body."+str(visible_nodes),Time.get_ticks_usec(),_pose_age)
			StreamDiag.surface("new" if use_new else "old",after if use_new else before,_pose_age)''')
        for n,row in enumerate(plan.DIRECT.splitlines()):
            if row.strip()=="return false":
                prior=plan.DIRECT.splitlines()[n-1]
                indent=row[:len(row)-len(row.lstrip())]
                s=replace(s,prior+"\n"+row,prior+"\n"+indent+f'StreamDiag.add("decline.{n+1}",Time.get_ticks_usec())\n'+row)
    s=replace(s,'\tvar ok: bool = chapter._install(active.new_frame,catalog)', '''	StreamDiag.add("publish.age",Time.get_ticks_usec(),_pose_age)
	var ok: bool = chapter._install(active.new_frame,catalog)
	for key: String in _pose_slots:
		StreamDiag.surface("committed",stage._sprite_nodes.get(key),_pose_age)
	StreamDiag.memory("commit")''')
    names = "_pose_plan _asset_texture _prepare_page _make_effect_page _show_pages _material_sample _clear_render _publish begin_source restore reset draw".split()
    if direct:
        names += ["_retain_slot","_switch_direct","_release_direct","_layout_direct"]
    for name in names:
        s = p.meter_function(s,name,"transition")
    return s.encode("utf8")


def generate(direct):
    assert r.sha(r.TMP/'slot-offline-r01.json')=='b4ffb5312d49003cc74cee2bd2edc31e7f396c1d0aa908a59a2cd405c9f64bfd'
    info = offline.invariants()
    assert info["release"] == offline.BASE
    raw = offline.CODE.read_bytes() if direct else plan.SOURCE.read_bytes()
    payload = instrument(raw,direct)
    store = p.BASE/PICTURES
    assert r.sha(store)==STORE_HASH
    assert all(PICTURES not in row["code"] and ADAPTER not in row["code"] for row in r.read(r.I/"performance/chains01.json").values())
    assert all(PICTURES not in r.read(seal)["files"] for seal in (offline.L/"seals").glob("*.json"))
    src = store.read_text("utf8")
    assert "metrics_peek" not in src
    src = replace(src, "extends RefCounted", 'extends RefCounted\nconst StreamDiag := preload("res://'+p.HELPER+'")')
    src += '\nfunc metrics_peek() -> Dictionary:\n\treturn StreamDiag.totals.duplicate(true)\n'
    overlay={PICTURES:src.encode("utf8"),ADAPTER:payload,p.HELPER:DIAG.encode("utf8")}
    for path,data in overlay.items():
        assert p.parser.parse(data.decode("utf8")).data=="start",path
    return overlay


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("case",choices=["control","direct"])
    cli.add_argument("--seal")
    ns=cli.parse_args()
    overlay=generate(ns.case=="direct")
    print("delta",ns.case,{k:p.sha(v)[:12]for k,v in overlay.items()})
    if ns.seal:
        sys.path.insert(0,str(p.F/"release"))
        from motion_pack import diagnostic
        path=diagnostic("streaming",ns.seal,overlay,parent=offline.L/"Wingless.pck",parent_sha256=offline.BASE)
        result=r.read(path.with_name("delta.json"))
        assert result["pck"]==r.sha(path) and result["base"]==offline.BASE and result["diagnostic"] and not result["publishable"]
        print(ns.seal,result["pck"],result["bytes"])


if __name__=="__main__":
    main()
