"""Same phase grid, preserve the original texel samples. Precompute geometry only."""
from pathlib import Path
import re

import programs
import programs2
from profile_event import need

def taps(shader):
    shader=shader.replace("uniform vec4 cg_sheet;","uniform vec4 cg_sheet;\nuniform vec4 cg_pre_taps[16];")
    need("contour_at(x,i).z+3.15" in shader,"cheek taps changed")
    shader=shader.replace("contour_at(x,i).z+3.15","cg_pre_taps[2*i+j/4][j%4]+3.15")
    return shader.replace("vec4 sample_band=contour_at(slit.x,i);","vec4 sample_band=vec4(cg_pre_taps[2*i+1].yz,0.,0.);")


def common(shader):
    pattern=re.compile(r"if\s*\(slit\.w(?:>5\.5\s*&&\s*slit\.w<9\.5|>\.5\s*&&\s*slit\.w<4\.|==5\.\s*&&\s*point\.x<\s*-33\.)\)\s*\{")
    while match:=pattern.search(shader):
        shader=shader[:match.start()]+shader[programs2.end_block(shader,match.end()-1):]
    need("slit.w" not in shader, "unexpected eye style")
    return shader.replace("cg_metrics[i].w>.5","true")


def variants():
    orig=programs2.variants()
    source=orig["full"]
    small=common(orig["tiny"])
    later=taps(small)
    return {
        "full":source, "common":small, "taps":later,
        "taps_lod":programs2.native_levels(later),
        "taps_lut":taps(programs.data_texture(small)),
        "taps_lod_lut":taps(programs.data_texture(programs2.native_levels(small))),
        "taps_wide":taps(programs2.reserved(source)),
    }
