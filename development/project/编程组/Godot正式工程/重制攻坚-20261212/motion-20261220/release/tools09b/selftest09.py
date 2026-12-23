"""Focused 09 delta tests. No plan, candidate, engine, installation or operations on user data."""
from pathlib import Path
import copy,json,sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from context09 import (f,a,require,DOC06,FACE,SHADER,BR13,BRFILES,HOST,read_parent,A07,policy)
import bind09 as b
import domain09 as d
import motion09 as release
import pair09 as pair


def negative(prior,inputs,target):
    rejected={}
    def no(tag,method,why):
        try:
            method()
        except ValueError as exc:
            require(why in str(exc) and tag not in rejected,"wrong refusal "+tag+": "+str(exc))
            rejected[tag]=str(exc)
            return
        raise ValueError("did not reject "+tag)
    evidence,groups=d.crosscheck(prior)
    rows,ops=b.confirmed_grid(evidence,groups)
    final_inputs=inputs
    final_ops=b.scope83(rows)
    inputs=b.replay(final_inputs,final_ops,reverse=True)
    no("83 old shader",lambda:b.binding(inputs[FACE],inputs[SHADER],prior,rows,evidence,groups),"patch site")
    no("83 extra tail",lambda:b.binding(inputs[FACE],final_inputs[SHADER]+b"\n",prior,rows,evidence,groups),"shader drift")
    trial=json.loads(f.pinned(b.WIDE.with_name("wide88")/"formal-patch.json",b.PATCH83))
    for name,bad in [("trial operations",trial["operations"]),("missing",[]),
                     ("twice",final_ops*2),("face",[final_ops[0]|{"source":FACE}])]:
        no("83 "+name,lambda:b.operation83(bad),"83 operation")
    for key in sorted(b.FORMAL83):
        bad=copy.deepcopy(rows)
        bad[key]["points"]["1"][1]=9999
        no("83 overflow "+key,lambda:b.scope83(bad),"right-eye handoff")
    for key in sorted(b.EXCLUDED83):
        no("83 excluded "+key,lambda:b.scope83(rows|{key:rows["portrait:hiy_c16s"]}),"83 predecessor")
    for needle,replacement in [("224.84","223.00"),("398.83","9999.00"),("401.68","396.00"),
                               ("max(pixel.y,on_cheek)","pixel.y"),("0.080","-0.080")]:
        bad=copy.deepcopy(final_ops)
        require(bad[0]["insert"].count(needle)==1,"different 83 mutation")
        bad[0]["insert"]=bad[0]["insert"].replace(needle,replacement)
        no("83 source "+needle,lambda:b.operation83(bad),"83 operation")
        bad_bytes=b.replay(inputs,bad)
        no("83 changed bytes "+needle,lambda:b.replay(bad_bytes,final_ops,reverse=True),"patch site")
    next_ops=b.scope82(rows)
    stage80=b.replay(inputs,next_ops,reverse=True)
    original=b.replay(stage80,ops,reverse=True)
    face,shader=inputs[FACE],inputs[SHADER]
    require(f.sha(stage80[SHADER])==b.SHADER80 and stage80[FACE]==face,"82 baseline changed")
    for i in range(8):
        missing=b.replay(stage80,next_ops[:i]+next_ops[i+1:])
        no("82 missing edit "+str(i),lambda:b.replay(missing,next_ops,reverse=True),"patch site")
    for name,needle,replacement in [
        ("trial sampler",b"surface_a=story_read(source,vec2(pixel.x,src_y)",b"surface_a=texture(source,vec2(pixel.x,src_y)"),
        ("HIY03I collision",b" && abs(motion_cheek.z-1313.73)<0.025",b""),
        ("wrong ERI side",b"bool prelude_left=row<0.5",b"bool prelude_left=row>0.5"),
        ("wrong HIY side",b"bool short_corner=row>0.5",b"bool short_corner=row<0.5"),
        ("unaligned highlight",b"active_glint=vec4(246.30,122.90",b"active_glint=vec4(9999.00,122.90")]:
        require(shader.count(needle)==1,"stale 82 probe "+name)
        wrong=shader.replace(needle,replacement,1)
        no("82 "+name,lambda:b.replay(inputs|{SHADER:wrong},next_ops,reverse=True),"patch site")
    no("82 old shader",lambda:b.binding82(face,stage80[SHADER],prior,rows,evidence,groups),"patch site")
    no("82 tail",lambda:b.binding82(face,shader+b"\n",prior,rows,evidence,groups),"shader drift")
    raw=json.loads(f.pinned(b.WIDE.with_name("wide87")/"formal-patch.json",b.PATCH82))
    no("82 trial patch",lambda:b.project82(raw["operations"]),"shader scope")
    no("82 double projection",lambda:b.project82(next_ops),"different source sampler")
    bad=copy.deepcopy(raw["formal_operations"])
    bad[0]["insert"]=bad[0]["insert"].replace("1313.73","1317.09")
    no("82 changed projection",lambda:b.project82(bad),"projected 82 operations")
    bad=copy.deepcopy(rows)
    bad["portrait:hiy03i"]["points"]["1"][2]=1313.73
    no("82 same donor wrong open face",lambda:b.scope82(bad),"wrong 82 source selection")
    for key in sorted(d.EXCLUDED):
        no(key,lambda:b.validate(rows|{key:rows["portrait:kob03b"]},evidence,groups,rows),"registration set")
    for key in sorted(d.SOCKETS):
        for side in ("0","1"):
            bad=copy.deepcopy(rows)
            del bad[key]["points"][side]
            no(key+"/missing/"+side,lambda:b.validate(bad,evidence,groups,rows),"missing side")
            for i in range(4):
                bad=copy.deepcopy(rows)
                bad[key]["points"][side][i]=9999
                no(key+"/overflow/"+side+"/"+str(i),lambda:b.validate(bad,evidence,groups,rows),
                   "outside target canvas")
        for field,wrong in (("donor",key),("socket",36)):
            bad=copy.deepcopy(rows)
            bad[key][field]=wrong
            no(key+"/"+field,lambda:b.validate(bad,evidence,groups,rows),"different registered")
    key="portrait:kob07h"
    foreign=face.replace(b"211.21,269.64,211.36,274.79",b"9999.00,269.64,211.36,274.79",1)
    require(foreign!=face,"wrong 07H test byte")
    no("07H actual left 9999",lambda:b.binding82(foreign,shader,prior,rows,evidence,groups),"outside 8 edits")
    bad=copy.deepcopy(rows)
    bad[key]["points"]["0"][0]=9999
    no("07H measured left + actual 9999",lambda:b.binding82(foreign,shader,prior,bad,evidence,groups),
       "outside target canvas")
    for x,why in [(0,"outside closed canvas"),(50,"donor window"),(209.21,"different registered"),(370,"wrong eye side")]:
        bad=copy.deepcopy(rows)
        bad[key]["points"]["0"][0]=x
        no("07H x "+str(x),lambda:b.validate(bad,evidence,groups,rows),why)
    for k in sorted(d.MONO):
        changed=copy.deepcopy(evidence)
        changed[k]["1"]["slot"]=1
        no(k+"/raw visible eye",lambda:d.verify_records(changed,evidence,groups),"render slot")
    for k in ("portrait:extra_hiy_024_v1204","portrait:kob07h"):
        changed=copy.deepcopy(evidence)
        changed[k]["1"]["map"]=[1,0,0]
        no(k+"/placement",lambda:d.verify_records(changed,evidence,groups),"placement")
    for i in range(8):
        bad=b.replay(original,ops[:i]+ops[i+1:])
        no("missing edit "+str(i),lambda:b.replay(bad,ops,reverse=True),"patch site")
    for name,needle,replacement in [
        ("literal mark",b"364.30,258.90,360.00,266.70",b"9999.00,258.90,360.00,266.70"),
        ("trial-only socket",b"motion_socket==35.0",b"motion_socket==37.0"),
        ("wrong side",b"motion_socket==34.0 && row>0.5",b"motion_socket==34.0 && row<0.5"),
        ("legacy narrow socket",b"motion_socket==4.0 && abs(mark.x-510.12)",b"true && abs(mark.x-510.12)"),
        ("broad axis gate",b"bool ink_strip=paired_pin",b"bool ink_strip=true")]:
        wrong=stage80[SHADER].replace(needle,replacement,1)
        require(wrong!=stage80[SHADER],"stale shader mutation")
        no("shader "+name,lambda:b.replay(stage80|{SHADER:wrong},ops,reverse=True),"patch site")
    no("outside actor scope",lambda:b.binding82(face+b"\n",shader,prior,rows,evidence,groups),"outside 8 edits")
    for k in (FACE,SHADER):
        changed=copy.deepcopy(target)
        changed["files"][k]["sha256"]="0"*64
        no("unsigned "+k,lambda:pair.check_actors(final_inputs,prior,changed),"actor input drift")
    changed=copy.deepcopy(target)
    changed["actors"]="actors:r09:"+"0"*64
    no("foreign aggregate",lambda:pair.check_actors(final_inputs,prior,changed),"actor input drift")
    return rejected


def evaluate():
    target=pair.approved()
    prior=read_parent()[1]
    inputs={key:f.pinned(b.TRIAL/key,pin) for key,pin in b.EXPECTED.items()}
    rejected=negative(prior,inputs,target)
    bridge=json.loads(f.pinned(f.F/"bridge/seals/r13.json",a.signature(BR13)[2]))
    actual={k:f.pinned(f.F/"bridge/project"/k,v["sha256"]) for k,v in bridge["files"].items()}
    overlay=DOC06["overlay"]|{k:v|{"owner":"bridge"} for k,v in bridge["files"].items()}|{k:v|{"owner":"actors"} for k,v in target["files"].items()}
    pair.roster(overlay)
    specs=sorted([*pair.FIXED.values(),BR13,target["actors"]])
    release.modules(specs)
    try:
        release.modules(sorted([*pair.FIXED.values(),BR13,"actors:r09:85c140f15ea854390c92dc6cfd4fdf3344c58dd093c343c51d3fd2dee856b8fa"]))
    except ValueError as exc:
        require("r09 actors seal" in str(exc),"unexpected 82 seal refusal")
        rejected["83 stale 82 seal"]=str(exc)
    else:
        raise ValueError("accepted 82 assembly")
    candidate={k:prior[k] for k in overlay}|actual|inputs
    pair.conditions(candidate,{HOST:(f.BASE/"project"/HOST).read_bytes()})
    for key in sorted(pair.CHANGED):
        bad=overlay|{key:overlay[key]|{"sha256":"0"*64}}
        try:
            pair.roster(bad)
        except ValueError as exc:
            why="r13 content changed" if key in BRFILES else "unsigned actor member"
            require(why in str(exc),key)
            rejected["bad "+key]=str(exc)
        else:
            raise ValueError("accepted changed member "+key)
    for name in ("bridge","actors","performance"):
        try:
            release.modules([spec[:-1]+("b" if spec.endswith("a") else "a") if spec.startswith(name+":") else spec for spec in specs])
        except ValueError as exc:
            require("seal required" in str(exc) or "unreviewed module" in str(exc),"seal routing")
            rejected["foreign "+name]=str(exc)
        else:
            raise ValueError("accepted foreign module "+name)
    return {"scope":"09b delta checks only","rejected":rejected,"candidate":None,
            "calibration":f.sha(f.canonical(target)),"projected_inputs":specs,"inherited":len(pair.UNCHANGED),
            "files":{k:f.sha(v) for k,v in (inputs|actual).items()}}


if __name__=="__main__":
    print(f.canonical(evaluate()).decode("utf-8"),end="")
