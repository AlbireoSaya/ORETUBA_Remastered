"""Isolated, loss-tested event shader experiments. Only an already authorized host texture is sampled."""
import collections
import json
from pathlib import Path
import re
from profile_event import base, exact, need, sha, event, read

R50 = base.I.parent / "speech/inspection/eventcritical/revisions/50"
FORMAL = base.I / "events/candidate03/project/motion/events"
SHADER = R50 / "paper.gdshader"
SURFACE = R50 / "surface.gd"
SKIN = (base.F.parents[3] / "UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01/project/routes/eyes/skin.gdshaderinc")
PINS = {
    SHADER: "f9447264a003005938f1811fece5306d0174091df8b2adf7c8702e071ae9460d",
    SURFACE: "df88d35158f5fdc945235ae6722a7d5e019cae2fbad291983bf72162af33b707",
    FORMAL/"surface.gd": "fcb1321f2cf3657c2c5e82f669340de99e99271a0fdfcb56ae2ac710f05a6de7",
    FORMAL/"index.json": "93bf0f395611d28b027cae70c137246749937793d2429cb87b2b20d604042d3d",
    SKIN: "abe7000851277832ce1e5d8577ee27c527db216c44d1d93bf3f615ffd4458216"
}
DECLARATIONS = r"^uniform vec4 (cg_[a-z_]+)\[(\d+)\];$"


def provenance():
    for path, pin in PINS.items():
        need(sha(exact(path)) == pin, path)
    return {path.relative_to(base.ROOT).as_posix():pin for path,pin in PINS.items()}


def catalog():
    settings = SURFACE.read_text("utf8").split("const FINISH := ",1)[1]
    controls = json.JSONDecoder().raw_decode(settings)[0]
    rows = read(FORMAL/"index.json")["items"]
    kinds = {}
    for key, item in rows.items():
        eyes = [e for a in item["people"] for e in a["eyes"]]
        table = controls.get(item["sha256"], {})
        pairs = {(eye["style"], table.get(str(n),{}).get("code",0)) for n,eye in enumerate(eyes)}
        kinds[key] = "plain" if not pairs else ("basic" if pairs == {(0,1)} else "custom")
    need(kinds["cg:ai_07"] == "basic" and rows["cg:ai_07"]["sha256"] == event.IMAGE, "unsafe trial identity")
    return controls[event.IMAGE], dict(collections.Counter(kinds.values()))


def point_tables(shader):
    # Keep per-frame controls in their original uniforms.
    return {name:int(n) for name,n in re.findall(DECLARATIONS,shader,re.M)
            if name not in {"cg_pulse","cg_gesture"}}


def data_texture(shader):
    names = point_tables(shader)
    for y,name in enumerate(names):
        shader = shader.replace(f"uniform vec4 {name}[{names[name]}];","")
        shader = re.sub(r"\b"+name+r"\[([^\[\]]+)\]",lambda m:f"texelFetch(cg_lookup,ivec2({m[1]},{y}),0)",shader)
        need(not re.search(r"\b"+name+r"\b",shader), name)
    return shader.replace("uniform vec4 cg_sheet;",
                          "uniform vec4 cg_sheet;\nuniform sampler2D cg_lookup : filter_nearest, repeat_disable;")


def standard(shader):
    # Formal mode has no wireframe and never requests an alternate eyelid texture.
    shader = shader.replace("uniform bool cg_has_lid;", "const bool cg_has_lid = false;")
    return shader[:shader.index("\tif(cg_wire) {")] + "\tCOLOR = texel;\n}\n"


def basic(shader):
    # Exact style and correction codes for this particular cohort. Leave every
    # other component of the vectors, face geometry and region weights intact.
    shader = standard(shader)
    shader = shader[:shader.index("vec3 blend_fringe(")] + shader[shader.index("void fragment()"):]
    shader = shader.replace('if(cg_finish[i].x>.5) { texel.rgb = finish_eye(TEXTURE,texel.rgb,p,i,shut); }',
                            'texel.rgb = finish_eye(TEXTURE,texel.rgb,p,i,shut);')
    shader = shader.replace('else { texel.rgb = eye_at(TEXTURE,texel.rgb,p,i,shut); }','')
    shader = shader.replace("int(cg_finish[i].x)", "1").replace("int(cg_complexion[i].w)", "0")
    need("eye_at(" not in shader and "cg_finish[i].x" not in shader and "cg_complexion[i].w" not in shader,
         "basic specialization")
    return shader


def vertex(shader):
    return shader[:shader.index("// The contour table lives")] + "void fragment() { COLOR = texture(TEXTURE,UV); }\n"


def dynamic_loop(shader):
    return shader.replace("uniform int cg_eye_count;","uniform int cg_eye_count;\nuniform int cg_steps = 5;").replace(
        "for(int j=0; j<5; j++)","for(int j=0; j<cg_steps; j++)")


def variants():
    original = SHADER.read_text("utf8")
    need(original.count('#include "res://routes/eyes/skin.gdshaderinc"') == 1, "skin declaration")
    source = original.replace('#include "res://routes/eyes/skin.gdshaderinc"', SKIN.read_text("utf8"))
    return {
        'full':source,
        'plain':vertex(source),
        'basic':basic(source),
        'basic_loop':dynamic_loop(basic(source)),
        'basic_lut':data_texture(basic(source)),
        'all_lut':data_texture(standard(source)),
        'all':standard(source),
        'all_loop':dynamic_loop(standard(source))
    }


def host_class():
    # The only generated GDScript is a local, statically parsed nested class.
    # It reuses the approved geometry/binder and cannot resolve auxiliary artwork.
    control, _ = catalog()
    content = SURFACE.read_text("utf8")
    formal = (FORMAL/"surface.gd").read_text("utf8")
    content = content[content.index("const COLS :="):]
    content = content[:content.index("const ApprovedMedia")] + formal[formal.index("func _lash_reference"):formal.index("func bind_art")] + content[content.index("func bind_art"):]
    header = "var Motion:Shader\nvar upload:Dictionary={}\nconst FINISH:="+json.dumps({event.IMAGE:control}, separators=(",",":"))+"\n"
    for name in point_tables(SHADER.read_text("utf8")):
        pat = re.compile(r'\t_mat\.set_shader_parameter\(&"'+name+r'",(\w+)\)')
        need(len(pat.findall(content))==1, name)
        content = pat.sub(lambda m: m[0]+"\n\tupload[\""+name+"\"]="+m[1], content)
    for forbidden in ("ApprovedMedia", "LASH_PAIR", "load(", "FileAccess", "preload("):
        need(forbidden not in content, forbidden)
    return "class LatencyPaper extends Node2D:\n"+"\n".join("\t"+line if line else "" for line in (header+content).splitlines())+"\n"


if __name__ == "__main__":
    print(provenance())
    print(catalog())
    print({k:len(v) for k,v in variants().items()})
    print(len(host_class()))
