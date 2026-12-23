"""Preserve the shader's final arithmetic. Only preassign two adjacent intervals per fixed abscissa."""
from pathlib import Path
import hashlib
import json

import brackets
import lab5
import programs
import programs2
import survey
from profile_event import exact, sha, need, replace

HERE=Path(__file__).resolve().parent
lab5.LOCK.update({
    HERE/"brackets.py":"8939ffc383e85664fc7f9d334326fd9d507758337f5ad6ec20ce84ca3916ca58",
    HERE/"span.gdpart":"4dd029a11daa735ec4d10131d55ca888d8778804629c77ee6b6852a7e1aac538",
    HERE/"lab5.py":"4b7fa2e9129832382534021baa9a69831716f016b0cae893e0d694b1048d6802",
    Path(__file__).resolve():sha(exact(Path(__file__).resolve())),
})

POINTS="""
vec4 cg_fixed_contour(float x, int i, int pos) {
    vec4 b=cg_bounds[i];
    float pct=clamp((x-b.x)/(b.y-b.x),0.,1.)*16.;
    int ix=min(int(pct),15);
    float within=pct-float(ix);
    if (cg_metrics[i].w>.5) {
        vec4 span=cg_pre_span[i*6+pos];
        bool hi=x>=span.y;
        ix=int(span.w)+(hi ? 1 : 0);
        float lower=hi ? span.y : span.x;
        float upper=hi ? span.z : span.y;
        within=clamp((x-lower)/max(.001,upper-lower),0.,1.);
    }
    return mix(cg_line[17*i+ix],cg_line[17*i+ix+1],within);
}
"""


def generate(shader, pen, folded=True):
    if pen:
        shader=survey.pressure(shader)
    need(shader.count("contour_at(x,i).z+3.15")==1 and shader.count("contour_at(slit.x,i);")==1,"fixed tap sites changed")
    shader=shader.replace("contour_at(x,i).z+3.15","cg_fixed_contour(x,i,j).z+3.15").replace(
                         "contour_at(slit.x,i);","cg_fixed_contour(slit.x,i,5);")
    shader=shader.replace("vec4 contour_at(float x, int i) {",POINTS+"\nvec4 contour_at(float x, int i) {")
    need("vec4 cg_fixed_contour(" in shader,"original declaration changed")
    shader=shader.replace("uniform vec4 cg_lower_brush[16];","uniform vec4 cg_lower_brush[16];\nuniform vec4 cg_pre_span[48];")
    if folded:
        shader=shader.replace("uniform int cg_steps = 5;","const int cg_steps = 5;")
    need(list(programs.point_tables(shader))==list(programs.point_tables(survey.source()))+["cg_pre_span"],"lookup order")
    return programs.data_texture(programs2.native_levels(shader))


def cases():
    evidence=brackets.check_support()
    need(evidence["differences"]==0 and evidence["minimum_support_margin"]>.9,"wrong knot selection")
    full=survey.source()
    classic=survey.typical(full)
    wide=programs.dynamic_loop(survey.prune(full,"custom"))
    return {"full":full,
            "span_lut":generate(classic,False,False),
            "pen_span_lut":generate(classic,True,False),
            "fold_span_lut":generate(classic,False),
            "wide_pen_span_lut":generate(wide,True,False)}


make=lab5.source


def source(styles):
    body=make(styles)
    anchor=json.dumps(list(programs.point_tables(styles["full"]))).encode()
    patched=json.dumps(list(programs.point_tables(styles["full"]))+["cg_pre_span"]).encode()
    body=replace(body,anchor,patched)
    marker=b'\t\tif key.ends_with("_lut") and not _lab_lookup(paper):return false'
    call=b'\t\tif key.ends_with("_lut"):\n\t\t\tvar sparse:=_lab_window_table(paper)\n'
    call+=b'\t\t\tif sparse.size()!=48:return false\n\t\t\tpaper.upload.cg_pre_span=sparse\n'
    return replace(body,marker,call+marker)+b'\n'+(HERE/"span.gdpart").read_bytes()


if __name__=="__main__":
    lab5.cases=cases
    lab5.source=source
    lab5.run()
