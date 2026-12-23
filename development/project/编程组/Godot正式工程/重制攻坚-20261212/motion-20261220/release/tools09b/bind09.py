"""Check the complete signed formal subset. No trial-only paths, assembly or issuance of module seals."""
import json
from decimal import Decimal,ROUND_HALF_EVEN
from context09 import a,f,require,pair08,FACE,SHADER,FACE78,PRIOR_SHADER,PARENT,A07,BR13,policy
import domain09 as d

WIDE=f.I.parent/"speech/renderer/eyes/wide85"
PATCH="232682b37c230fd248b7f2b51eba0eab05bc646d69144ac8fb6e22b0619319c0"
PREFLIGHT="3364f2bb6fe7227aab569ec001004a84a866af8473c104531691c167cf648292"
BUILDER="392be61c9f918dcc3f6f36951f0c10e77030edb9ede9ba80725bc39e3baafd38"
FORMAT="wingless-formal-registration/1"
FLOORS={"portrait:extra_pre_hiy03","portrait:extra_pre_eri02","portrait:extra_pre_eri03"}
MIN="portrait:min01e"
TRIAL=f.I/"actors/r09dev83/project"
PREVIOUS={FACE:"4f9b7f1b8b689ee71c51e99cfb9555e97bad1ac890e18aba1c34a50ca4f8486c",
          SHADER:"970c89d18c2f70c3692b9ad0abd6fe10c631a6398f029cfada8c0661750af085"}
SHADER80="29dd6c1c82bed9c835dd864d44225fcdd207b6c5986988bb6a24471f1858606d"
PATCH82="ef32da658a86402d21855eb1e5c6c3579e994e3992d3eae36e71d724257ae210"
PRE82="ab75abe5c7843d8a4c8a8dd64ceaeeae9d02b6b3e7f73d7cae693297c16c34e7"
PROJECTED82="9b1e3b005c407d7b0316391f224b18dc6244d4d41d44a8b8b435a3fd80211b35"
KEYS82={"portrait:"+k for k in ("extra_hiy_024_v1204","extra_pre_eri02g","extra_pre_eri03g",
                               "extra_pre_hiy03","hiy_c10l","hiy_c16s","hiy_c25l")}
EXCLUDE82={"portrait:"+k for k in ("asu_g08l","asu_g08x","hiy_c16l")}


def at_hundredth(x):
    return float(d.decimal(x).quantize(Decimal("0.01"),rounding=ROUND_HALF_EVEN))


def confirmed_grid(evidence,groups):
    patch=json.loads(f.pinned(WIDE/"formal-patch.json",PATCH))
    pre=json.loads(f.pinned(WIDE/"preflight.json",PREFLIGHT))
    require(pre["builder"]==BUILDER and patch["basis"]==pre["source_evidence"] and
            patch["basis"]["full-78-proof.jsonl"]==d.PIN and pre["maps"]==patch["pairs"],"mixed evidence")
    require(sorted(evidence)==patch["formal"]==pre["formal_intersections"]["formal_root"],"wrong audience")
    rows={}
    for key,eyes in evidence.items():
        socket=groups[key]["old_socket"] if key in FLOORS or key==MIN else d.SOCKETS.get(key,38)
        expect={s for s,e in eyes.items() if e["line"] is not None}
        actual=pre["maps"][key]
        require(set(actual)==expect,"unreviewed eye "+key)
        row={"socket":socket,"donor":groups[key]["donor"],"points":{}}
        for side,entry in eyes.items():
            values=[at_hundredth(x) for x in entry["mark"]]
            if side in expect:
                m=actual[side]
                require(m["mark"]==values and m["donor"]==entry["donor"] and m["side"]==entry["side"] and
                        m["row"]==entry["slot"] and m["map"]==entry["map"] and m["guard"]==entry["fit"] and
                        m["mode"]==("original_below_ink" if key in FLOORS else "axis"),
                        "disagreement with projected centers "+key)
            else:
                require(side=="0" and values==d.LEFT[key],"old opposite mark changed")
            row["points"][side]=values
        rows[key]=row
    sockets={k:r["socket"] for k,r in rows.items() if k not in FLOORS and k!=MIN}
    require(patch["formal_sockets"]==sockets and len(sockets)==70 and
            list(sockets.values()).count(38)==67,"forbidden trial socket")
    return rows,patch["formal_operations"]


def validate(rows,evidence,groups,confirmed):
    require(rows.keys()==evidence.keys(),"unapproved registration set")
    for key,row in rows.items():
        require(row.keys()==confirmed[key].keys() and row["points"].keys()==evidence[key].keys(),"missing side")
        for side,values in row["points"].items():
            d.check_target(values,evidence[key][side],groups[key])
        require(row==confirmed[key],"different registered coordinates, donor or socket "+key)


def vector(v):
    return "("+",".join("%.2f"%n for n in v)+")"


def check_operations(rows,ops):
    require(len(ops)==8 and [op["source"] for op in ops]==[FACE]*4+[SHADER]*4 and
            all(op.keys()=={"source","needle","insert","count"} and op["count"]==1 and
                op["insert"]!=op["needle"] and op["needle"] for op in ops),"different edits")
    marks,sockets,floors,dual="","","","\tvec4 active_glint=motion_cheek;\n"
    for key in sorted(rows):
        row=rows[key]
        start='\telif key == "'+key+'" and _closed == "'+row["donor"]+'":\n\t\t'
        socket=row["socket"]
        p=row["points"]
        if key in FLOORS:
            if key=="portrait:extra_pre_hiy03":
                prior=[0,0,246.99,122.67]
                update=p["0"][:2]+prior[2:]
                for field,v in (("needle",prior),("insert",update)):
                    require(ops[0][field]=="\t\tcheek_floor = Vector4"+vector(v)+"\n","opposite floor changed")
            else:
                floors+=start+"cheek_floor = Vector4"+vector([0,0]+p["1"][:2])+"\n"
            continue
        if key not in d.LEFT:
            marks+=start+"mark = Vector4"+vector(p["0"] if "0" in p else p["1"])+"\n"
        if key!=MIN:
            sockets+=start+"socket = "+str(socket)+".0\n"
        if key in d.SOCKETS:
            dual+="\tif (motion_socket==%d.0 && row>0.5) { active_glint=vec4%s; }\n"%(socket,vector(p["1"]))
    for i,expected in enumerate((marks,sockets,floors,dual),1):
        require(ops[i]["insert"]==expected+ops[i]["needle"],"different binding operation "+str(i))
    require(marks.count("mark = ")==69 and sockets.count("socket = ")==70,"unexpected assignment count")
    # The delta below is fixed independently of the list of points. No additional modes.
    require(f.sha(ops[5]["insert"].encode())=="ff89f099f454191852e37a3d7d25f0c5585c3a21167e993aab9d4eca6b8c3724",
            "changed displacement or old socket 4")
    for op in ops[6:]:
        require(op["insert"]==op["needle"].replace(",motion_cheek);",",active_glint);"),"wrong sampling site")


def replay(original,ops,*,reverse=False):
    result=original.copy()
    for op in (reversed(ops) if reverse else ops):
        k=op["source"]
        before,after=op["needle"].encode(),op["insert"].encode()
        if reverse:
            before,after=after,before
        require(result[k].count(before)==1,"missing or repeated patch site "+k)
        result[k]=result[k].replace(before,after,1)
    return result


def project82(ops):
    # The trial calls texture(); the equivalent formal site already uses story_read().
    # Preserve both sides of exactly that call. All other text is fixed.
    require(len(ops)==8 and all(o.keys()=={"source","count","needle","insert"} and
            o["source"]==SHADER and o["count"]==1 and o["insert"].count(o["needle"])==1
            for o in ops),"wrong 82 shader scope")
    result=[dict(o) for o in ops]
    address="surface_a=texture(source,vec2(pixel.x,src_y)/motion_size)"
    formal="surface_a=story_read(source,vec2(pixel.x,src_y)/motion_size)"
    for field in ("needle","insert"):
        raw=ops[1][field]
        require(raw.count(address)==1 and formal not in raw,"different source sampler")
        result[1][field]=raw.replace(address,formal,1)
    require(f.sha(f.canonical(result))==PROJECTED82,"different projected 82 operations")
    return result


def scope82(rows):
    root=WIDE.with_name("wide87")
    patch=json.loads(f.pinned(root/"formal-patch.json",PATCH82))
    pre=json.loads(f.pinned(root/"preflight.json",PRE82))
    old=json.loads(f.pinned(WIDE/"formal-patch.json",PATCH))
    require(patch["basis"]==pre["source_evidence"] and patch["pairs"]==pre["maps"] and
            patch["formal"]==pre["formal_intersections"]["formal_root"]==sorted(KEYS82) and
            set(patch["trial_only"])==EXCLUDE82 and set(patch["pairs"])==KEYS82|EXCLUDE82 and
            set(rows)&set(patch["pairs"])==KEYS82,"unexpected near-highlight domain")
    for key in KEYS82:
        require(patch["pairs"][key]==old["pairs"][key] and
                patch["formal_sockets"][key]==old["formal_sockets"].get(key),"82 donor or slot changed")
    # Independently check the three conditions against every formal 38 registration.
    # hiy03i has the same first two coordinates as hiy_c16s, so z is indispensable.
    choices={}
    for key,row in rows.items():
        if row["socket"]!=38:
            continue
        x,y,z,w=next(iter(row["points"].values()))
        near=lambda a,b:abs(a-b)<0.025
        if near(x,443.19) and near(y,221.02):
            choices[key]="small"
        if near(x,1316) and near(y,394.59) and near(z,1313.73):
            choices[key]="short"
        if near(x,1329.52) and near(y,396.44):
            choices[key]="long"
        if near(y,175.83) and near(w,179.83) and (near(x,165.17) or near(x,160.17)):
            choices[key]="prelude-left"
    require(choices=={"portrait:extra_hiy_024_v1204":"small","portrait:hiy_c16s":"short",
            "portrait:hiy_c10l":"long","portrait:hiy_c25l":"long",
            "portrait:extra_pre_eri02g":"prelude-left","portrait:extra_pre_eri03g":"prelude-left"} and
            rows["portrait:extra_pre_hiy03"]["points"]["0"][:2]==[167.75,143.25] and
            KEYS82==choices.keys()|{"portrait:extra_pre_hiy03"},"wrong 82 source selection")
    return project82(patch["formal_operations"])


def binding82(face,shader,prior,rows,evidence,groups):
    confirmed,ops=confirmed_grid(evidence,groups)
    validate(rows,evidence,groups,confirmed)
    check_operations(rows,ops)
    result={FACE:face,SHADER:shader}
    after=scope82(rows)
    stage80=replay(result,after,reverse=True)
    require(f.sha(stage80[SHADER])==SHADER80 and stage80[FACE]==face and
            replay(stage80,after)==result,"shader drift beyond 82 corrections")
    original=replay(stage80,ops,reverse=True)
    require(f.sha(original[FACE])==FACE78 and original[SHADER]==prior[SHADER] and
            f.sha(prior[SHADER])==PRIOR_SHADER and replay(original,ops)==stage80,"unapproved bytes outside 8 edits")
    require({k:f.sha(v) for k,v in result.items()}==PREVIOUS,"wrong actor inputs")
    cheek=pair08.strip_pens(prior[FACE],original[FACE],prior)
    marks=pair08.check_face(prior[FACE],cheek)
    pair08.coverage(marks,prior)
    changed={}
    for k,v in result.items():
        policy.guard_member("actors",k,v)
        changed[k]={"before":None,"bytes":len(v),"sha256":f.sha(v)}
    # Project the digest only. The author still supplies the ordinary signed full module.
    actor=json.loads(f.pinned(PARENT/"seals/actors.json",a.signature(A07)[2]))
    require(actor["version"]=="r07" and len(actor["files"])==42 and not actor["sidecars"],"actor shape")
    actor["version"]="r09"
    actor["files"].update(changed)
    return {"format":FORMAT,"bridge":BR13,"actors":"actors:r09:"+f.sha(f.canonical(actor)),
            "sources":{"proof":d.PIN,"domain":d.ACTOR_PIN,"preflight":PREFLIGHT,"operations":PATCH,
                       "shader80":SHADER80,"preflight82":PRE82,"operations82":PATCH82,"projected82":PROJECTED82},
            "files":changed,"rows":rows,"registration":evidence}


# Only the source-y handoff changes. Preserve the entire previous proof as an exact parent.
EXPECTED=PREVIOUS|{SHADER:"6f8f7522a264689ba6bc3676ea4e20b7d6bf0023ce0bd3241b0e96ee1e1dcaf5"}
PRE83="9ccf6d22e7ad77a9ffc9601bf4228fd1a324834441553a4ecd6128a4bd22435c"
PATCH83="3491cdfae78e3c87d8094bf0d7b345539dab777a13ad6153ee4bc2cc8cf50151"
OPS83="ae1deb7efef637a36fa6cbe8264429b47f548449114ebd23dc9b85a6374a5a39"
CAL82="1098679668bf0ccbd1cdb3338b23da107086c1a91ac15cd2f3a2fc711097a407"
TOOLS82="6f9b79ff1b29c7ccf815ca9df31b3b523d04d47e5ec9924d311cb0a56c31d576"
FORMAL83={"portrait:extra_hiy_024_v1204":224.84,"portrait:hiy_c16s":398.83,
          "portrait:hiy_c10l":401.68,"portrait:hiy_c25l":401.68}
EXCLUDED83={"portrait:asu_g08l","portrait:hiy_c16l"}


def operation83(ops):
    require(len(ops)==1 and ops[0]["source"]==SHADER and ops[0]["count"]==1 and
            ops[0]["needle"]=="\t\t\t\tsrc_y=mix(src_y,pixel.y,centre_keep);\n" and
            f.sha(f.canonical(ops))==OPS83,"different 83 operation")
    return ops


def scope83(rows):
    w=WIDE.with_name("wide88")
    patch=json.loads(f.pinned(w/"formal-patch.json",PATCH83))
    pre=json.loads(f.pinned(w/"preflight.json",PRE83))
    old=json.loads(f.pinned(WIDE.with_name("wide87")/"formal-patch.json",PATCH82))
    require(patch["predecessor"]==PATCH82 and pre["predecessor"]==PRE82 and pre["operations"]==PATCH83 and
            patch["pairs"]==pre["maps"]=={k:old["pairs"][k] for k in FORMAL83.keys()|EXCLUDED83} and
            sorted(FORMAL83)==patch["formal"]==pre["formal_intersections"]["formal_root"] and
            sorted(EXCLUDED83)==patch["trial_only"] and set(pre["affected"])&rows.keys()==FORMAL83.keys(),
            "wrong 83 predecessor, audience or pair")
    for key,clear in FORMAL83.items():
        col=patch["source_hiy"][key]
        record=rows[key]
        mark=record["points"]["1"]
        first=mark[1]-0.55
        point=mark[3]-(2.82 if clear==224.84 else 4.40)
        require(record["socket"]==38 and record["points"].keys()=={"1"} and
                patch["pairs"][key]["1"]["mark"]==mark==col["mark"] and
                col["thresholds"]==[first,point] and col["first_source"]==clear and
                first<col["last_ink"]<clear<point and abs(col["dy"]-(point-clear)/(point-first))<1e-10,
                "wrong 83 right-eye handoff "+key)
    return operation83(patch["formal_operations"])


def binding(face,shader,prior,rows,evidence,groups):
    import io,zipfile
    operations=scope83(rows)
    result={FACE:face,SHADER:shader}
    previous=replay(result,operations,reverse=True)
    target=binding82(face,previous[SHADER],prior,rows,evidence,groups)
    with zipfile.ZipFile(io.BytesIO(f.pinned(f.RUNS/"tools09.zip",TOOLS82))) as parent:
        old=parent.read("calibration09.json")
    require(f.sha(old)==CAL82 and f.canonical(target)==old and replay(previous,operations)==result and
            {k:f.sha(v) for k,v in result.items()}==EXPECTED,"unapproved 83 input or prior calibration")
    policy.guard_member("actors",SHADER,shader)
    target["sources"].update(parent82=CAL82,preflight83=PRE83,operations83=PATCH83,projected83=OPS83)
    target["files"][SHADER].update(bytes=len(shader),sha256=f.sha(shader))
    actor=json.loads(f.pinned(PARENT/"seals/actors.json",a.signature(A07)[2]))
    actor["version"]="r09"
    actor["files"].update(target["files"])
    target["actors"]="actors:r09:"+f.sha(f.canonical(actor))
    return target
