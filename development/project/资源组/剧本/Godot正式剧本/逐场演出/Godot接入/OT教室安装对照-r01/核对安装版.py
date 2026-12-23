from pathlib import Path
import hashlib, json, sys, collections
from PIL import Image
root=Path.cwd()
project=root/"工程/我们没有翅膀——格雷塔迦露德与柳木原"
ot=project/"资源组/剧本/Godot正式剧本/逐场演出/OT"
data=root/"成品/我们没有翅膀_Godot试玩/formal_data"
catalog=project/"资源组/游戏资源库/五源定稿候选/统一取件-r09"
sys.path.insert(0,str(catalog))
from service_library import Library
lib=Library(catalog)
name="s01_02a.sob"
def read(path):return json.loads(path.read_text(encoding="utf-8-sig"))
def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def patch(filename):return next(v for v in read(data/filename)["scenes"] if v["source"]=="OT" and v["scene"]==name)
def actions(slots):return [(slot["anchor"],a) for slot in slots["before"] for a in slot["actions"]]
scene_file=next((ot/"各场").glob("*01_02a*.json"))
scene=read(scene_file)
by_key=collections.defaultdict(list)
for item in scene["asset_uses"]:by_key[(item["site"],item["key"])].append(item)
table=read(data/"presentation-visual-chapter01-media-v2.json")["assets"]
visual=patch("presentation-visual-chapter01-v2.json")
aud=patch("presentation-audio-chapter01.json")
result=[]
for anchor,a in actions(visual):
    if a["command"]!="ot.chapter01_visual":continue
    pc=a["origin"]["site"]["offset"]
    args=a["args"]
    keys={k:args[k] for k in ["asset_key","rule"] if k in args}
    for field,key in keys.items():
        matches=by_key[pc,key]
        result.append({"anchor":anchor,"pc":pc,"action_id":a["id"],"field":field,"key":key,"operation":args["op"],"original_use_ids":[v["use_id"] for v in matches],"binding":table.get(key)})

from functools import lru_cache
sha=lru_cache(None)(sha)
def physical(uri):
    assert uri.startswith("res://media/"),uri
    return data/uri.removeprefix("res://")
@lru_cache(None)
def texture(main_path,patch_path=None,rect=None):
    with Image.open(main_path) as im:
        pixels=im.convert("RGBA")
    if patch_path:
        with Image.open(patch_path) as im:
            patch_image=im.convert("RGBA")
        x,y,right,bottom=rect
        assert patch_image.size==(right-x,bottom-y)
        assert 0<=x<right<=pixels.width and 0<=y<bottom<=pixels.height
        pixels.paste(patch_image,rect)
    return list(pixels.size),hashlib.sha256(pixels.tobytes()).hexdigest()

for row in result:
    old=row.pop("binding")
    # Two cue-specific lookup names carry the original key in the bound descriptor.
    use,=by_key[row["pc"],old["asset_key"]]
    ref=lib.resolve(use["use_id"])
    assert ref["source"]=="OT" and ref["scene"]==name and ref["site"]==row["pc"] and ref["asset_key"]==old["asset_key"]
    row["original_use_ids"]=[use["use_id"]]
    row["role"]=use["role"]
    old_path=physical(old["files"]["main"])
    assert old["operation"]=="file" and sha(old_path)==old_path.stem
    dims,old_px=texture(old_path)
    parts={p["part"]:p for p in ref["parts"]}
    for part in parts.values():
        assert sha(part["path"])==part["sha256"]
    if ref["operation"]=="file":new_size,new_px=texture(parts["main"]["path"])
    else:
        assert ref["operation"]=="replace_rgba",ref["operation"]
        new_size,new_px=texture(parts["base"]["path"],parts["patch"]["path"],tuple(ref["composition"]["patch_rect"]))
    assert old["geometry"]["raster_size"]==dims and ref["geometry"]["raster_size"]==new_size
    row["installed"]={"uri":old["files"]["main"],"sha256":sha(old_path),"rgba_sha256":old_px,"raster":dims,"size":old["geometry"]["native_size"],"origin":old["geometry"]["native_origin"]}
    row["r09"]={"id":ref["canonical_id"],"operation":ref["operation"],"rgba_sha256":new_px,"raster":new_size,"size":ref["geometry"]["native_size"],"origin":ref["geometry"]["native_origin"],"parts":{}}
    for part in parts.values():
        wanted=part["sha256"]
        on_disk=data/"media"/wanted[:2]/part["path"].name
        row["r09"]["parts"][part["part"]]={"sha256":wanted,"r09_path":part["relative_path"],"present_by_digest_in_install_media":on_disk.is_file() and sha(on_disk)==wanted}
    row["comparison"]="same_rgba_and_raster" if (new_size,new_px)==(dims,old_px) else ("different_raster" if new_size!=dims else "different_rgba_same_raster")
    row["native_geometry_equal"]=(old["geometry"]["native_size"],old["geometry"]["native_origin"])==(ref["geometry"]["native_size"],ref["geometry"]["native_origin"])
import struct
from compression import zstd
def packed_modules(path, names):
    data=path.read_bytes()
    assert data[:4]==b"GDPC" and struct.unpack_from("<I",data,4)[0]==4
    base,index=struct.unpack_from("<QQ",data,24)
    count,=struct.unpack_from("<I",data,index)
    ptr=index+4
    modules={}
    for _ in range(count):
        size,=struct.unpack_from("<I",data,ptr); ptr+=4
        key=data[ptr:ptr+size].rstrip(b"\0").decode("utf-8");ptr+=size
        pos,length=struct.unpack_from("<QQ",data,ptr)
        md5=data[ptr+16:ptr+32];ptr+=36
        if key not in names:continue
        body=data[base+pos:base+pos+length]
        assert hashlib.md5(body).digest()==md5
        modules[key]=body
    assert set(modules)==set(names)
    return modules

package=data.parent/"Wingless.pck"
expected_literals={
    "formal/session_cues.gdc":["presentation-visual-chapter01-v2.json","presentation-audio-chapter01.json"],
    "formal/chapter01_visual.gdc":["presentation-visual-chapter01-media-v2.json"],
    "formal/presentation_catalog.gdc":["presentation-media-index-visual-v2.json","main","base","replace_rgba"],
}
mods=packed_modules(package,list(expected_literals))
packed={}
for key,raw in mods.items():
    assert raw[:4]==b"GDSC"
    size=struct.unpack_from("<I",raw,8)[0]
    tokens=zstd.decompress(raw[12:]) if size else raw[12:]
    assert not size or len(tokens)==size
    assert all(word.encode() in tokens for word in expected_literals[key])
    packed[key]={"sha256":hashlib.sha256(raw).hexdigest(),"table_or_field_literals":expected_literals[key]}
assert not (data/"presentation-media-aliases-r01.json").exists()
manifest_path=data/"执行稿/r07/manifest.json"
manifest=read(manifest_path)
scene_row=next(v for v in manifest["scenes"] if v["source"]=="OT" and v["scene"]==name)
installed_scene=manifest_path.parent/scene_row["file"]
assert sha(installed_scene)==scene_row["sha256"]==visual["scene_sha256"]==aud["scene_sha256"]
scenedata=read(installed_scene)
ids={s["id"] for s in scenedata["steps"]}
assert all(anchor in ids for anchor,_ in actions(aud)+actions(visual))
assert all(v in ids for v in visual["suppress"]+aud["suppress"])
for filename in ["presentation-visual-chapter01-v2.json","presentation-audio-chapter01.json"]:
    assert read(data/filename)["scene_tree_sha256"]==manifest["scene_tree_sha256"]
music=read(ot/"教室配乐原录-r01/教室配乐原录.json")["events"]
stops={v["pc"]:v for v in read(ot/"教室配乐停曲-r01/六处停曲.json")["stops"]}
assert len(actions(aud))==len(music)==15
audio_rows=[]
for (anchor,action),ev in zip(actions(aud),music):
    pc=ev["pc"];args=action["args"];source=ev["operation"]["args"]
    orig=next(c for c in scene["calls"] if c["pc"]==pc)
    assert action["origin"]["site"]["offset"]==pc and action["origin"]["source_sha256"]==scene["source_sha256"]
    assert action["command"]=="audio.ot_source_bgm" and args["call_return_pc"]==orig["call_return_pc"] and args["after_cleanup_pc"]==orig["after_cleanup_pc"]
    assert args["source_gate"]["flag"]==905 and args["source_gate"]["equals"]==0
    row={"pc":pc,"installed_step":action["id"],"before":anchor,"operation":args["operation"],"source_gate":args["source_gate"]}
    if "request" in source:
        assert source["request"]==args["operation"] and source["fade_ms"]==args["fade_ms"]
        assert orig["exact_guard"]["gate"]==args["source_gate"]["at"] and orig["exact_guard"]["resume"]==args["source_gate"]["skip_to"]
        row["source_fade_ms"]=args["fade_ms"]
    if args["operation"]=="play":
        assert args["track"]==source["track"] and args["loop_enabled"]==bool(source["loop_flag"])
        for ab in ["intro","loop"]:
            ref=ev["bgm_"+ab];bound=lib.resolve(ref["use_id"])
            file=physical(args[ab]);assert sha(file)==ref["sha256"]==bound["parts"][0]["sha256"] and bound["asset_key"]==args[ab+"_asset_key"]
            row[ab]={"use_id":ref["use_id"],"uri":args[ab],"sha256":ref["sha256"],"original_audio_match_s":ref.get("loop_conditioned_match",ref["match"])["zero_s"]}
    elif args["operation"]=="stop":
        row["original_90_to_10_s"]=stops[pc]["curves"][0]["central_span_s"]
    else:assert args["operation"]=="wait" and source["wait_flag"]==1 and action["wait"]=="complete"
    audio_rows.append(row)
diff=[v for v in result if v["comparison"]=="different_raster"]
groups={}
for row in diff:
    key=row["key"]
    group=groups.setdefault(key,{"r09_id":row["r09"]["id"],"use_ids":[],"source_sites":[],"r09_parts":row["r09"]["parts"],"r09_operation":row["r09"]["operation"]})
    assert group["r09_id"]==row["r09"]["id"]
    group["use_ids"].append(row["original_use_ids"][0]);group["source_sites"].append(row["pc"])
cross=[{"scene":s["scene"],"site":a["origin"]["site"]["offset"],"field":k,"alias":a["args"][k]} for s in read(data/"presentation-visual-chapter01-v2.json")["scenes"] if s["scene"]!=name for _,a in actions(s) for k in ("asset_key","rule") if a["args"].get(k) in groups]
missing={v["sha256"]:v["r09_path"] for g in groups.values() for v in g["r09_parts"].values() if not v["present_by_digest_in_install_media"]}
report={"scene":name,"scope":"Installed file declarations and decoded image data; no Godot process executed; only explicit asset_key/rule visual fields.","package_sha256":sha(package),"scene_sha256":sha(installed_scene),"source_scene_sha256":scene["source_sha256"],"packed_module_evidence":packed,"media_alias_file_present":False,"installed_input_sha256":{s:sha(data/s) for s in ["presentation-visual-chapter01-media-v2.json","presentation-visual-chapter01-v2.json","presentation-audio-chapter01.json","执行稿/r07/manifest.json"]},"r09_manifest_sha256":sha(catalog/"manifest.json"),"visual_uses":result,"music_calls":audio_rows,"future_r09_aliases_for_this_scene":groups,"other_explicit_v2_scene_refs_of_these_aliases":cross,"missing_hashed_parts":missing,"missing_bytes":sum((catalog/v).stat().st_size for v in missing.values())}
target=Path(__file__).resolve().parent/"原位安装对照.json"
if "--write" in sys.argv:
    with target.open("x",encoding="utf-8") as f:
        json.dump(report,f,ensure_ascii=False,indent=2);f.write("\n")
else:
    assert read(target)==report
print(len(result),len(diff),len(groups),len(missing),report["missing_bytes"],len(audio_rows),sha(target))
