"""Build two diagnostic candidates from the pinned source. Never changes the base."""
from __future__ import annotations

from pathlib import Path
import sys
import json
import argparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import probe as p

ADAPTER = "formal/ot_approx_transition_adapter.gd"
POSE = "motion/actors/poses.gd"
IDENTITY = p.F / "identity"
ACTORS = p.I / "actors/poses01/project"
POSE_SHA = "fb5ae714661feaa0527fd66ad9175f5b446a4956452164cc86b3e827e60806cd"
ID_SEAL = "ae645ebf5a7bdc4fb1fd4b422748cd61abe5c203b6e7217a54d7e0a100920cd3"
GUARD = '''
const PoseMode := preload("res://motion/actors/poses.gd")
const PUBLISH_AGE := &"_portrait_publish_ms"
var _pose_owner: int = -1
var _pose_age: int = 0
var _pose_deadline: int = 150

# A complete page may step only when all visible changes are verified poses.
# In particular, never turn an unrelated background transition into a cut.
func _pose_plan(recipe: Dictionary, prior: Dictionary, following: Dictionary,
		location: Dictionary, catalog) -> Dictionary:
	if recipe.get("kind") != "cross" or not _same(prior.get("background"),following.get("background")):
		return {}
	var bg: Dictionary = prior.get("background",{})
	var args: Dictionary = bg.get("args",{})
	if bg.is_empty() or args.has("source_noise") or not args.get("ot_approx_bg_effects",{}).is_empty():
		return {}
	if effects != null and not effects._state(bg).is_empty():
		return {}
	var left: Dictionary = prior.get("layers",{})
	var right: Dictionary = following.get("layers",{})
	if left.is_empty() or left.size() != right.size():
		return {}
	var order: Array = _ordered_layers(left)
	if order != _ordered_layers(right):
		return {}
	var prefix: int = 0
	var bodies: int = 0
	for slot: Variant in order:
		var a: Dictionary = left[slot]
		var b: Dictionary = right[slot]
		if a.has("motion") or b.has("motion") or a.get("opacity",1.0) != 1.0 or b.get("opacity",1.0) != 1.0:
			return {}
		var x: Dictionary = a.get("asset",{})
		var y: Dictionary = b.get("asset",{})
		if x.is_empty() or y.is_empty() or x.has("ot_portrait_effect_word") or y.has("ot_portrait_effect_word"):
			return {}
		if _same(x,y):
			# A restored viewport can leave sub-pixel roundoff on the captured front.
			if _target_rect(a,Vector2.ONE,false) != _target_rect(b,Vector2.ONE,false) or a.get("clip_to_canvas",false) != b.get("clip_to_canvas",false):
				return {}
			if bodies == 0:
				prefix += 1
			continue
		var before := _asset_texture(x,catalog)
		var after := _asset_texture(y,catalog)
		if not before is ImageTexture or not after is ImageTexture:
			return {}
		if PoseMode.pair(location,x,Vector2i(before.get_size()),y,Vector2i(after.get_size())) != "pose":
			return {}
		bodies += 1
	if bodies == 0:
		return {}
	return {"prefix":prefix,"bodies":bodies}


func _publish(chapter, catalog, owner: int) -> bool:
	if owner != _pose_owner:
		return chapter._install(active.new_frame,catalog)
	var nested: bool = stage.has_meta(PUBLISH_AGE)
	var prior: Variant = stage.get_meta(PUBLISH_AGE) if nested else null
	stage.set_meta(PUBLISH_AGE,_pose_age)
	var ok: bool = chapter._install(active.new_frame,catalog)
	if nested:
		stage.set_meta(PUBLISH_AGE,prior)
	else:
		stage.remove_meta(PUBLISH_AGE)
	return ok

'''


def replace(text, old, new):
    assert text.count(old) == 1, (old[:140], text.count(old))
    return text.replace(old, new)


def inject(source, variant):
    assert variant in ("reuse", "canvas")
    s = replace(source, "func _init(host, background_effects = null)", GUARD + "func _init(host, background_effects = null)")
    s = replace(s, "if not chapter._install(active.new_frame,catalog):", "if not _publish(chapter,catalog,int(event.owner)):")
    s = replace(s, "func _show_pages(old_page:Dictionary,new_page:Dictionary,mask:Image,recipe:Dictionary,catalog)->void:\n\t_clear_render()",
                """func _show_pages(old_page:Dictionary,new_page:Dictionary,mask:Image,recipe:Dictionary,catalog,pose:Dictionary={})->void:
	_clear_render()
	if not pose.is_empty():
		_pose_owner = int(active.owner)
		_pose_deadline = mini(150,int(recipe.duration_ms))""")
    s = replace(s, "func _clear_render()->void:", """func _clear_render()->void:
	_pose_owner = -1
	_pose_age = 0""")
    s = replace(s, '\tmaterial.set_shader_parameter("phase",phase)', '''	var displayed := phase
	if not active.is_empty() and _pose_owner == int(active.owner):
		_pose_age = int(sample.elapsed_ms)
		displayed = 0.0 if _pose_age < _pose_deadline else 1.0
	material.set_shader_parameter("phase",displayed)''')
    s = replace(s, "func _prepare_page(frame:Dictionary,catalog)->Dictionary:",
                "func _prepare_page(frame:Dictionary,catalog,pose:Dictionary={},first:bool=false)->Dictionary:")
    for old, new, spec in [("old", "incoming", "recipe"), ("restored.old_frame", "restored.new_frame", "recipe")]:
        s = replace(s, f"\tvar old_page:=_prepare_page({old},catalog)\n\tvar new_page:=_prepare_page({new},catalog)",
                    f"""\tvar pose := _pose_plan({spec},{old},{new},location,catalog)
	var old_page:=_prepare_page({old},catalog,pose,true)
	var new_page:=_prepare_page({new},catalog,pose,false)
	pose.erase("base")""")
    assert s.count("_show_pages(old_page,new_page,m.image,recipe,catalog)") == 2
    s = s.replace("_show_pages(old_page,new_page,m.image,recipe,catalog)", "_show_pages(old_page,new_page,m.image,recipe,catalog,pose)")
    if variant == "canvas":
        s = replace(s, "\tvar needs_canvas:bool=effects!=null", """	# Keep the original static path for unsupported renderers.
	var prepared_pose:bool = not pose.is_empty() and DisplayServer.get_name() != "headless"
	var needs_canvas:bool=prepared_pose or effects!=null""")
        s = replace(s, "pose:Dictionary={},first:bool=false)->Dictionary:", "pose:Dictionary={},_first:bool=false)->Dictionary:")
        s = s.replace('\n\tpose.erase("base")', '')
    else:
        s = replace(s, "var image:=_compose(frame,catalog,raster)", "var image:=_compose(frame,catalog,raster,pose,first)")
        s = replace(s, "func _compose(frame:Dictionary,catalog,raster:Vector2i=CANVAS)->Image:",
                    "func _compose(frame:Dictionary,catalog,raster:Vector2i=CANVAS,pose:Dictionary={},first:bool=false)->Image:")
        s = replace(s, """	var out:=Image.create_empty(raster.x,raster.y,false,Image.FORMAT_RGBA8)
	out.fill(Color.BLACK)
	var bg:Dictionary=frame.get("background",{})
	if not bg.is_empty():""", """	# Scope this prefix to the two already admitted pages in this submission.
	# Never skip revalidating the real source on reuse.
	var out: Image = pose.get("base",null) if not first else null
	var shared: bool = out != null and out.get_size() == raster
	var bg:Dictionary=frame.get("background",{})
	if shared:
		if _asset_texture(bg.get("asset",{}),catalog) == null:return null
	else:
		out=Image.create_empty(raster.x,raster.y,false,Image.FORMAT_RGBA8)
		out.fill(Color.BLACK)
	if not shared and not bg.is_empty():""")
        s = replace(s, """	for slot:Variant in _ordered_layers(layers):
		var layer:Dictionary=layers[slot]
		var im:=_asset_image""", """	var count: int = 0
	var matched: int = int(pose.get("prefix",-1))
	for slot:Variant in _ordered_layers(layers):
		var layer:Dictionary=layers[slot]
		if first and count == matched and raster.x*raster.y <= 1920*1440:
			pose["base"] = out.duplicate()
		count += 1
		if shared and count <= matched:
			if _asset_texture(layer.get("asset",{}),catalog) == null:return null
			continue
		var im:=_asset_image""")
    return s


def adapter(variant):
    base = (p.BASE / ADAPTER).read_bytes()
    pins = {row["path"]: row["sha256"] for row in map(json.loads, (p.I / "base/members.jsonl").read_text("utf8").splitlines())}
    assert p.sha(base) == pins[ADAPTER]
    mod = inject(base.decode("utf-8-sig"), variant)
    assert p.parser.parse(mod).data == "start"
    return mod


def measure(s):
    s = replace(s, "extends RefCounted", 'extends RefCounted\nconst StreamDiag := preload("res://' + p.HELPER + '")')
    s = replace(s, "var _pose_age: int = 0", "var _pose_age: int = 0\nvar sdiag_submit_us: int = 0")
    s = replace(s, "\tvar receipt:=port.clock.submit(recipe,flags,input)", """	var receipt:=port.clock.submit(recipe,flags,input)
	sdiag_submit_us = Time.get_ticks_usec()
	StreamDiag.add("submit."+str(recipe.kind)+"."+str(receipt.status),Time.get_ticks_usec(),int(recipe.get("duration_ms",-1)))
	StreamDiag.add("candidate.pure" if not pose.is_empty() else "candidate.original",Time.get_ticks_usec(),int(pose.get("prefix",-1)))""")
    for no,line in enumerate(GUARD.splitlines()):
        if line.strip() == "return {}":
            prior = GUARD.splitlines()[no-1]
            prefix = line[:len(line)-len(line.lstrip())]
            s = replace(s, prior+"\n"+line, prior+"\n"+prefix+f'StreamDiag.add("declined.{no+1}",Time.get_ticks_usec())\n'+line)
    s = replace(s, '\tmaterial.set_shader_parameter("phase",displayed)', """	var shown: String = "old" if displayed <= 0.0 else ("new" if displayed >= 1.0 else "mixed")
	StreamDiag.add("phase."+str(int(sample.progress))+"."+shown,sdiag_submit_us,int(sample.elapsed_ms))
	material.set_shader_parameter("phase",displayed)""")
    s = replace(s, "\tstage.set_meta(PUBLISH_AGE,_pose_age)", """	StreamDiag.add("publish.age",Time.get_ticks_usec(),_pose_age)
	stage.set_meta(PUBLISH_AGE,_pose_age)""")
    s = replace(s, "\tif sample.final_frame_ready:", """	if sample.final_frame_ready:
		StreamDiag.add("phase.final",Time.get_ticks_usec(),int(sample.elapsed_ms))""")
    s = replace(s, "\tvar viewport:=SubViewport.new()", """	StreamDiag.add("page.viewport",Time.get_ticks_usec(),page.raster.x*page.raster.y)
	var viewport:=SubViewport.new()""")
    s = replace(s, "\t\treturn ImageTexture.create_from_image(page.image)", """		StreamDiag.add("page.image",Time.get_ticks_usec(),page.image.get_width()*page.image.get_height())
		return ImageTexture.create_from_image(page.image)""")
    s = replace(s, "\t\treturn cache[key]", """		StreamDiag.add("page.hit",Time.get_ticks_usec())
		return cache[key]""")
    for fn in "_asset_image _asset_texture _paint _compose _prepare_page _show_pages begin_source reset restore _pose_plan _publish _apply_event".split():
        s = p.meter_function(s, fn, "transition")
    assert p.parser.parse(s).data == "start"
    return s


def attachments():
    seal = IDENTITY / "seals/r01.json"
    assert p.sha(seal.read_bytes()) == ID_SEAL
    files = json.loads(seal.read_bytes())["files"]
    bundle = {}
    for path, meta in files.items():
        root = IDENTITY / "project"
        if p.sha((root / path).read_bytes()) != meta["sha256"]:
            root = IDENTITY / "history/r01"
        payload = (root / path).read_bytes()
        assert p.sha(payload) == meta["sha256"], path
        bundle[path] = payload
    helper = (ACTORS / POSE).read_bytes()
    assert p.sha(helper) == POSE_SHA
    print("poses.gd sha256",p.sha(helper))
    assert p.parser.parse(helper.decode("utf-8-sig")).data == "start"
    bundle[POSE] = helper
    return bundle


def package(variant):
    data = p.generate()
    data[ADAPTER] = measure(adapter(variant)).encode("utf8")
    data.update(attachments())
    return data


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("variant", choices=("reuse", "canvas"))
    cli.add_argument("--seal")
    cli.add_argument("--parse-only",action="store_true")
    ns = cli.parse_args()
    mod = adapter(ns.variant)
    print("candidate", ns.variant, p.sha(mod.encode("utf8")))
    if ns.parse_only:
        assert not ns.seal
        measure(mod)
        return
    data = package(ns.variant)
    if not ns.seal:
        return
    sys.path.insert(0,str(p.F/"release"))
    from motion_pack import diagnostic
    path = diagnostic("streaming",ns.seal,data)
    delta = json.loads(path.with_name("delta.json").read_bytes())
    assert delta["diagnostic"] and not delta["publishable"] and delta["pck"] == p.sha(path.read_bytes())
    print(ns.seal,delta["pck"],delta["bytes"])


if __name__ == "__main__":
    main()
