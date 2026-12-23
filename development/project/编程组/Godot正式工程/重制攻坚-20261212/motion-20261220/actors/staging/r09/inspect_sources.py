"""Shader/guard checks for the isolated story surface. Never activates a package."""
from pathlib import Path
import json, re, sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"r08"))
import prepare as p
import project78 as r8
import short as s
import left
from prepare68 import coordinate
from verify_views05 import eye_rect
from build import A, D, I, H, FACE, SHADER, content, digest, preserve
from assemble import parse_all

OUT = D/"r09dev80"
EXCLUDED = {"portrait:asu_a11x","portrait:asu_g08x","portrait:extra_kob_024","portrait:extra_kob_023_v787"}
SOCKET = b'\t_paint.set_shader_parameter(&"motion_socket",socket)\n'
APERTURE = b'\tfloat b=motion_blink+0.062*(row-0.5)*motion_blink*(1.0-motion_blink);\n'
COUNT = {33:("portrait:kob03h","portrait:kob08c"),34:("portrait:kob07h","portrait:kob03c")}
SELECT = {33:(362.30,258.90,357.50,267.00),34:(364.30,258.90,359.50,267.00)}
# The portrait id in a general request can have no registered donor (empty),
# or the material can be rebuilt for another valid donor. Check either order.
def base():
    actors,identity,res,trial,scope,origin,prev = p.baseline()
    r08 = content(s.OUTPUT/"project"/FACE,r8.FINAL)
    receipt = json.loads(content(s.OUTPUT/"candidate.json","474ca7720e86d42bd40ae70c5fa7cbb4a75b43d56c674b820e93f1051f28b805"))
    assert receipt["face"] == digest(r08)
    plate = content(p.EYES/"wide83/face.gd",r8.PLATE)
    assert s.opened(r08)==s.opened(plate)
    assert digest(actors[SHADER])==receipt["preserved"][SHADER]
    # No use of the trial renderer as the formal shader, even temporarily.
    reject=json.loads(content(p.EYES/"wide84/preflight.json","14d1810ef797902005255e3453597e0a97f4f0479992ee9957b63656ad6e5dd4"))
    assert set(reject["affected"])==EXCLUDED and not any(reject["formal_intersections"].values())
    assert reject["predecessor"]==r8.PREFLIGHT
    roots = set(json.loads(content(I/"identity/dependencies-r02.json",
                "4192f3e76d9f5e840555f089b71d704c2ae33f6e686ecb13be7e23d2799c911b"))["roots"])
    index=json.loads(identity["motion/identity/index.json"])
    active=set(scope["formal"]["applicable"])
    rows={}
    views={}
    sites={}
    for path,val in sorted(identity.items()):
        if "/profile-" in path:
            rows.update(json.loads(val))
        elif "/source-" in path:
            src = Path(path).stem[7:]
            data=json.loads(val)
            assert not {v[0]for v in data["views"]} & EXCLUDED
            for scene,items in data["scenes"].items():
                for loc,use,role,ix in items:
                    v=data["views"][ix]
                    if v[11]: continue
                    key=v[0]
                    views.setdefault(key,{})[(src,ix)]=v
                    sites.setdefault(key,[]).append([src,scene,loc,use,role,ix])
    assert len(roots)==1310 and len(active)==748 and len(rows)==1340
    assert not EXCLUDED & (roots|rows.keys()|sites.keys()|index["actors"].keys()|
        index["aliases"].keys()|set(index["aliases"].values())|set(index["art"].values()))
    return actors,r08,roots,rows,views,sites,active


def existing(actors,r08,roots,rows,views,sites,active):
    text=r08.decode()
    shader=actors[SHADER].decode()
    assert r08.count(SOCKET)==actors[SHADER].count(APERTURE)==1
    assert shader.count(",motion_cheek);")==2
    assert shader.count("cheek_register(")==4 # declaration, glasses, and two ink lookups
    assert "active_glint" not in shader
    assert "gallery_fan" not in shader and "gallery_fan" not in text
    # In this revision every socket comparison is an equality to one of the
    # legacy constants apart from one hair-lock branch. Verify that exception.
    all_tests=re.findall(r'motion_socket(==|>=)(\d+\.0)',shader)
    assert len(all_tests)+1==shader.count("motion_socket")
    assert [(op,value)for op,value in all_tests if op!="=="]==[(">=","8.0")]
    assert {int(float(v))for op,v in all_tests}<=set(range(1,29))
    assert 'if (lock) {\n\t\tfloat dx=pixel.x-(motion_lock.x-1.0)-414.0;\n\t\tfloat bias=motion_socket==11.0 ? 8.0 : (motion_socket==10.0 ? 3.0 : (motion_socket>=8.0 ? 5.0 : 0.0));' in shader
    assert 'bool lock=motion_lock.x>0.0 && row<0.5 && motion_lock.y>=0.0;' in shader
    assert 'uniform vec2 motion_lock;' in shader
    region=text.split('if rows.size() != _eyes:',1)[1].split('_paint.set_shader_parameter(&"motion_arch"',1)[0]
    assert region.count('_paint.set_shader_parameter(&"motion_lock"')==text.count('set_shader_parameter(&"motion_lock"')==4
    assert set(re.findall(r'"(portrait:[^"]+)"',region))=={'portrait:kaz04','portrait:extra_kaz_016','portrait:extra_kaz_017_','portrait:extra_kaz_013_v60'}
    assert 'func bind(node: CanvasItem, facial: Dictionary, texture_size: Vector2) -> bool:\n\tclear()' in text
    assert '_paint = ShaderMaterial.new()\n\t_paint.shader = Portrait\n\t_bind_eyes(facial,texture_size)\n\t_bind_story_eyes(facial,texture_size)' in text
    assert '_paint = null' in text.split('func clear()',1)[1].split('func ',1)[0]
    assert 'if _closed.is_empty() and Companion.requires_lid(story_id):\n\t\t\t_hold_eyes()\n\t\t\treturn' in text
    assert 'if _closed.is_empty():\n\t\treturn' in text
    assert shader.count("drawn_blink(")==3
    assert "drawn_blink(TEXTURE,UV*motion_size,base.rgb,motion_eye0,0.25)" in shader
    assert "drawn_blink(TEXTURE,UV*motion_size,base.rgb,motion_eye1,0.75)" in shader
    assert "if (box.z <= 0.0 || motion_blink <= 0.0 || motion_keep_open) { return opened; }" in shader
    assert 'float reach=1.0-smoothstep(0.148*height,0.417*height,abs(at.x-0.5*(mark.x+mark.z)));' in shader
    chain=text.split("var socket := 0.0\n",1)[1].split(SOCKET.decode())[0]
    assert {int(v)for v in re.findall(r'socket = (\d+)\.0',chain)}==set(range(1,29))
    assert not EXCLUDED.intersection(re.findall(r'"(portrait:[a-z0-9_]+)"',chain))
    assert all("key.begins_with" not in l or '"portrait:kaz04"' in l for l in chain.splitlines())
    lids=json.loads(actors["motion/faces/lids.json"])
    joins=json.loads(actors[p.GUIDES])
    base_left=json.loads(content(s.OUTPUT/"left-domain.json","9b7dd791edc7f7ecfddff2154974f972079aa6200e295c391c627794e7b0e09a"))
    out={}
    controls=set()
    for sock,(key,donor) in COUNT.items():
        assert key in active and key in roots and key in rows and key not in chain and not key.startswith("portrait:kaz")
        assert lids[key][0]==donor and len(joins[key])==2
        assert key not in s.opened(r08)
        old = base_left["registered"][key]
        assert old["sites"]==sites[key] and old["donor"]==donor
        assert old["target_to_donor"]==lids[key][1:4] and old["target_to_donor"][0]==1
        dx,dy=old["target_to_donor"][1:]
        row=rows[key]
        eyes=row["facial"]["eyes"]
        assert len(eyes)==2 and all(e["blink"] and e["visible"] for e in eyes)
        first,second=eyes[0]["rect"],eyes[1]["rect"]
        assert first[0]+first[2]<second[0]
        matched={n for n in active if n!=key and n in lids and lids[n][0]==donor}
        controls.update(matched)
        # The radius of the old and new horizontal falloff is bounded by
        # 0.417 * height. The opposite eye cannot borrow this mark.
        x,y,a,b=SELECT[sock]
        radius=second[3]*.417
        low=(x+a)/2-radius
        high=(x+a)/2+radius
        assert low>first[0]+first[2]*1.365 and high<second[0]+second[2]*1.365
        assert abs(x-a)*.5 < second[3]*.148
        box=eye_rect(row,lids[key],False,donor,rows)
        assert list(box)==old["registered_window"]
        assert box[0]+.5<low+dx and high+dx<box[2]-.5
        assert box[1]+.5<min(y,b)+dy<=max(y,b)+dy<box[3]-.5
        error=max(coordinate(view,row,at) for view in views[key].values()
                  for at in ((x,y),(a,b),(low,y),(high,b)))
        assert abs((x+dx)-362.30)<.0001 and abs(y+dy-258.90)<.0001
        out[key]={"donor":donor,"widths":[row["size"][0],rows[donor]["size"][0]],
                  "right_reference":SELECT[sock],"closed_in_donor":[x+dx,y+dy],
                  "same_donor_other_roots":len(matched),"registered_window":box,
                  "horizontal_support":[round(low,5),round(high,5)],
                  "max_projection_error":error,"sites":len(sites[key]),"socket":sock}
    assert not controls & {s[0]for s in COUNT.values()}
    return {"r07":p.A07,"base_face":digest(r08),"base_shader":digest(actors[SHADER]),
            "roots":len(roots),"active":len(active),"prior_comparisons":len(all_tests),
            "excluded":sorted(EXCLUDED),"same_donor_control_ids":sorted(controls),"pairs":out,
            "state":"Numerical domain and guards only. No branch added and no runtime testing."}


def main():
    assert sys.argv[1:] in ([],["--write"])
    report=existing(*base())
    raw=p.encode(report)
    dest=OUT/"baseline.json"
    if sys.argv[1:]: preserve(dest,raw)
    assert dest.read_bytes()==raw
    print(dest.name,digest(raw))


if __name__=="__main__":
    main()
