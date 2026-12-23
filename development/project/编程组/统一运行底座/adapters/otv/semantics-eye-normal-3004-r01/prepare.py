"""Prepare the ordinary OTV task frontend with the reviewed mode-0 EyeCatch change."""
from pathlib import Path
import hashlib
import importlib.util

HERE = Path(__file__).resolve().parent
OTV = HERE.parent

def read_pinned(path, digest):
    blob = path.read_bytes()
    if hashlib.sha256(blob).hexdigest() != digest:
        raise ValueError(f"Changed OTV input: {path}")
    return blob.decode("utf8").replace("\r\n","\n")

def replace_once(source, anchor, result):
    if source.count(anchor) != 1:
        raise ValueError("Missing or ambiguous OTV frontend insertion point: "+anchor)
    return source.replace(anchor,result)

def build_frontend():
    source = read_pinned(OTV/"runtime/otv_task_scene_frontend.tjs","83a4db37b88df846bd27894a9ad92116891c15d3d0122a8b9a4cdf32051b1aa0")
    for name,args,branch in [
        ("otvDrawEyeTo","layer","if(OtvEye3004Active()) { OtvEye3004Draw(layer);return; }"),
        ("otvEyeTick","","if(OtvEye3004Active()) { OtvEye3004Tick();return; }"),
        ("otvEyeCatchEnd","t","if(OtvEye3004Active()) { OtvEye3004Close(t);return; }"),
        ("otvEyeCatch","t",'''if(OtvEye3004Supported(t))
    {
        var resolved=t.eyecatch_res;
        if(resolved=="") resolved="assets/otv/images/eyecatch/"+((""+t.eyecatch_index)=="32"?"EC34.png":"EC28.png");
        var img=otvImage(resolved);
        if(img===null) { otvFail("eyecatch_image");return; }
        OtvEye3004Start(t,img);return;
    }'''),
    ]:
        anchor=f"function {name}({args})\n{{"
        source=replace_once(source,anchor,anchor+"\n\t"+branch)
    guard='\tif(w.kind == "se_native")'
    source=replace_once(source,guard,'''\tif(w.kind=="eyecatch_open_3004" || w.kind=="eyecatch_close_3004")
    {
        if(OtvEye3004Active() && OTV_EYE.service==(w.kind=="eyecatch_open_3004"?1:8)) otvWake();
        return;
    }
'''+guard)
    ref=(OTV/"otv_visual_semantics_2915_r02.tjs").read_text("utf8")
    start=ref.index("function OtvVisual2915F32(")
    end=ref.index("\n}",start)+2
    helper=(HERE/"eye.tjs").read_text("utf8")
    return ref[start:end]+"\n"+helper+"\n"+source

def prepare(fresh_runtime_dir,request):
    if request.get("audioRegression121"):
        parent=OTV/"semantics-se-3009-task-r03/prepare-121.py"
    else:
        parent=OTV/"prepare.py"
    spec=importlib.util.spec_from_file_location("otv_eye_3004_base",parent)
    base=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    result=base.prepare(fresh_runtime_dir,request)
    path=Path(fresh_runtime_dir)/"otv_task_scene_frontend.tjs"
    with path.open("x",encoding="utf8",newline="\n") as stream:
        stream.write(build_frontend())
    return result
