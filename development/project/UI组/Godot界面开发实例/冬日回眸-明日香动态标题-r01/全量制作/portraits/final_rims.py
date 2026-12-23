"""Manual lid contours on individual source canvases after the silhouette and fringe pass."""

import json
from pathlib import Path

# The previous control points are kept to verify the exact reversible change.
GLASSES_DELTA=json.loads(Path(__file__).with_name("eyelid_delta.json").read_bytes())

def glasses_rim(r,reverse=False):
    entry=GLASSES_DELTA["edits"].get(r["variant"])
    if entry is None:return
    assert r["character_id"]=="hiy" and r["facial"]["occlusion"]=="glasses"
    eyes=r["facial"]["eyes"]
    before,after=entry["before"],entry["after"]
    if reverse:before,after=after,before
    assert len(eyes)==len(before)==len(after)==2
    for eye,prior,fitted in zip(eyes,before,after):
        assert eye["blink"] and not eye["gaze"] and eye["condition"]=="open"
        assert set(prior)==set(fitted)=={"upper","lower"}
        assert eye["upper"]==prior["upper"] and eye["lower"]==prior["lower"]
        eye.update(fitted)

def rim(eye,l,r,high,low,iris,angle):
    assert len(high)==len(low) and all(a<b for a,b in zip(high,low))
    eye.update(rect=[l,min(high),r-l,max(low)-min(high)],upper=list(high),lower=list(low),
               iris=list(iris),blink=True,gaze=False,trace_quality="measured",trace_origin="manual_grid",tilt=angle)

# The same actor also has closed portraits without a spectacle frame.
# Exclude crops with no stable same-frame donor at this resolution.
HOLD_GLASSES={
    "extra_hiy_023_v154", "hiy_e05l", "hiy_e05x", "hiy_e07l",
    "hiy_e07x", "hiy_e08l", "hiy_e08x", "hiy_e10l",
    "hiy_e10x", "hiy_e13l", "hiy_e13x", "hiy_e24l",
    "hiy_e24s", "hiy_e24x", "hiy_e26l", "hiy_e26x",
}

def adjust(r):
    k=r["variant"]
    eyes=r["facial"]["eyes"]
    if k=="extra_kaz_013_v60":
        # The hair crossing the temple is well inside the white of the eye.
        rim(eyes[0],461,515,
            [224,208,198,192,193,196,201,208,218],
            [230,233,235,237,239,241,242,235,222],
            [483,216,12,14],.34)
        rim(eyes[1],547,591,
            [241,236,233,231,230,230,231,235,243],
            [256,264,266,268,270,271,268,258,247],
            [564,249,10,12],.22)
    elif k=="extra_kaz_017_v1313":
        rim(eyes[0],393,444,
            [220,205,198,199,202,205,209,214,221],
            [229,233,235,237,238,238,236,232,224],
            [423,216,13,14],.31)
        rim(eyes[1],481,524,
            [236,231,229,228,228,229,229,230,233],
            [246,253,256,258,259,259,256,249,236],
            [510,241,10,12],.02)
    elif k in {"men01","men01a","men01b","men02","men02a","men02b"}:
        # Oblique, narrow eye. Enclose the ink up to the skin boundary without
        # driving transparent pixels outside the nose silhouette.
        shift=-28 if k.startswith("men02") else 0
        rim(eyes[0],91,119,
            [y+shift for y in (219,219,220,221,222,223,225,228,232)],
            [y+shift for y in (222,225,231,235,236,236,236,235,234)],
            [111,229+shift,7,7],.19)
        eye=eyes[1]
        assert len(eye["lower"])==27
        # White sclera extends below the ink at the nose-side corner.
        bottom=round(eye["rect"][1]+eye["rect"][3],2)
        eye["lower"][:7]=[max(v,min(bottom,226.5+shift)) for v in eye["lower"][:7]]
        if k in ("men01a","men02a"):
            # Brow and lash touch in these expressions. Keep the brow's lower
            # ink and allow for the shader's transition above the lid.
            eye["upper"][:11]=[v+shift for v in (223.8,223.4,222.5,221.5,220.2,219.1,218,216.5,215.1,214,213.3)]
    if k in ("kyo01","kyo01a"):
        for eye in eyes:eye.update(blink=False,gaze=False)
        r["facial"]["eye_guard"]="unmatched_dense_fringe"
    if k in HOLD_GLASSES:
        f=r["facial"]
        assert f["occlusion"]=="glasses" and r["character_id"]=="hiy"
        for eye in eyes:eye.update(blink=False,gaze=False)
        f["eye_guard"]="glasses_alignment"
    glasses_rim(r)
    if k=="bok01":
        r["facial"]["mouth"].update(preserve=True,jaw=.7)

