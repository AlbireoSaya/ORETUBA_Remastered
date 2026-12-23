"""R50 shader diagnostics. No changes to the renderer, calibration or main scene."""
import re

import programs
from profile_event import need

def native_levels(shader):
    # The approved renderer forces linear, non-mipmapped sampling. Test level 0 explicitly.
    hits = []
    pos = 0
    while (start := shader.find("texture(",pos)) != -1:
        depth = 1
        pos = start+8
        while depth:
            depth += int(shader[pos]=="(")-int(shader[pos]==")")
            pos += 1
        hits.append((start,pos))
    need(len(hits)>1,"expected at least two samples")
    for left,right in reversed(hits):
        shader = shader[:left]+"textureLod("+shader[left+8:right-1]+",0.)"+shader[right:]
    return shader


def end_block(code, start):
    need(code[start]=="{","expected block")
    depth, pos = 1,start+1
    while depth:
        depth += int(code[pos]=="{")-int(code[pos]=="}")
        pos += 1
    return pos


def known_false(expression):
    expr = expression.replace(" ","").replace("\t","")
    if expr in ("cg_holds_paper","cg_has_lid") or expr.startswith("cg_has_lid&&"):
        return True
    def clause(s):
        op = re.fullmatch(r"(1|0|style|finish_code)(==|!=|>=|<=|<|>)([0-9]+)",s)
        if op is None:
            return None
        a,b = int(op[1] in ("finish_code","1")), int(op[3])
        return {"==":a==b,"!=":a!=b,">=":a>=b,"<=":a<=b,">":a>b,"<":a<b}[op[2]]
    return all(any(clause(s) is False for s in group.split("&&")) for group in expr.split("||"))


def strip_if(src, common):
    body = re.sub(r"//[^\n]*","",src)
    p = 0
    pattern = re.compile(r"\bif\s*\(([^\n{}]*)\)\s*\{")
    while (m:=pattern.search(body,p)) is not None:
        condition=m[1].strip()
        p=m.end()
        # Only use style 0 / finish 1 in the entry point which explicitly selected it.
        if not common and not condition.startswith(("cg_has_lid","cg_holds_paper")):
            continue
        if body[:m.start()].rstrip().endswith("else") or not known_false(condition):
            continue
        lo,hi=m.start(), end_block(body,m.end()-1)
        rest=body[hi:]
        alt=re.match(r"\s*else\s*",rest)
        if alt:
            rest=rest[alt.end():]
            if rest.startswith("{"):
                rest="if (true) "+rest
        body=body[:lo]+rest
        p=lo
    return body


def unused(shader):
    # Remove only functions with no callsites. Keep engine-called entry points intact.
    pattern=re.compile(r"^(?:float|int|bool|vec[234])\s+(\w+)\s*\([^{};]*\)\s*\{",re.M)
    while True:
        for decl in pattern.finditer(shader):
            if len(re.findall(r"\b"+decl[1]+r"\s*\(",shader))==1:
                shader=shader[:decl.start()]+shader[end_block(shader,decl.end()-1):]
                break
        else:
            return re.sub(r"\n\s*\n","\n",shader).strip()+"\n"


def basic(source):
    shader=programs.basic(source)
    # Exclude the helper which receives a private 'style' argument before specializing.
    first=shader.index("vec3 misaki_strand(")
    stop=shader.index("float cg_ink_width(")
    shader=shader[:first]+shader[stop:]
    # No skin_at reference survives this profile. There is no actor holding the paper roll.
    shader=shader[:shader.index("vec3 lock_tip(")]+shader[shader.index("float field_at("):]
    shader=unused(strip_if(shader,True))
    for marker in ("skin_at(","cg_title_lashes(","misaki_lids(","cg_original_lid,","style=="):
        need(marker not in shader,marker)
    return programs.dynamic_loop(shader)


def plain(source):
    shader=programs.vertex(source)
    return unused(strip_if(shader, False))


def reserved(source):
    # No alternate exposure. Retain all calibrated styles and both eye algorithms.
    return unused(strip_if(programs.standard(source),False))


def variants():
    full=programs.SHADER.read_text("utf8").replace('#include "res://routes/eyes/skin.gdshaderinc"', programs.SKIN.read_text("utf8"))
    core=basic(full)
    return {
        "full":full,
        "plain":plain(full),
        "tiny":core,
        "tiny_lod":native_levels(core),
        "tiny_lut":programs.data_texture(core),
        "tiny_lod_lut":programs.data_texture(native_levels(core)),
        "all_lod":native_levels(reserved(full)),
        "all_lod_loop":programs.dynamic_loop(native_levels(reserved(full))),
    }
