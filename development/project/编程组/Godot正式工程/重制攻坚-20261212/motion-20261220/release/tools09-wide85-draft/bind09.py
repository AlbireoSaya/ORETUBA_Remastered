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
TRIAL=f.I/"actors/r09dev80/project"
EXPECTED={FACE:"4f9b7f1b8b689ee71c51e99cfb9555e97bad1ac890e18aba1c34a50ca4f8486c",
          SHADER:"29dd6c1c82bed9c835dd864d44225fcdd207b6c5986988bb6a24471f1858606d"}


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


def binding(face,shader,prior,rows,evidence,groups):
    confirmed,ops=confirmed_grid(evidence,groups)
    validate(rows,evidence,groups,confirmed)
    check_operations(rows,ops)
    result={FACE:face,SHADER:shader}
    original=replay(result,ops,reverse=True)
    require(f.sha(original[FACE])==FACE78 and original[SHADER]==prior[SHADER] and
            f.sha(prior[SHADER])==PRIOR_SHADER and replay(original,ops)==result,"unapproved bytes outside 8 edits")
    require({k:f.sha(v) for k,v in result.items()}==EXPECTED,"wrong actor inputs")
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
            "sources":{"proof":d.PIN,"domain":d.ACTOR_PIN,"preflight":PREFLIGHT,"operations":PATCH},
            "files":changed,"rows":rows,"registration":evidence}
