"""R54 compatibility proof and existing private-seat telemetry checks. Read-only except fixed receipts."""
from estimate import OUT, R, I, REL, pin, sha, np, f, vertex, static, pen_trial, polynomial, require, json
from pathlib import Path
import argparse,re

HERE=Path(__file__).resolve().parent
R54=R.parent/"54"
EXTRA={
    R54/"surface.gd":"1030e301dd192affcb737027e600864b82c655cdd9376fb26a27335e70d03909",
    R54/"paper.gdshader":"8ce6f44e1aa2ac716528f38146d9f74efebe5578cb675250ac611b6d613beabb",
    HERE/'pressure.gdpart':"acb68a27a619c8ce482d987db66541d27b7851fd5989e2b3f6f0ae55b333c18b",
    HERE/'pressure.gdshaderpart':"63353d9670d4fa9ad364a930fee6692729916ef67fa1f9a15edffec2485ed89b",
    OUT/'cost01.json':"b6ce8e890e7cc48efb921c1e613bd3a6e5fbf098dc6c34c020f1f5559af111f4"}
LABS={
    "lab01":"9f5e8d2169e3db7b9ad804ca5ef5041861bb3b2afadc6f310088ae0bfef6f58d",
    "lab02":"e231f3236d0fa203d016132dd361eb41d83cf7a91945a1d7ebe3b12ec0d6461b",
    "lab03":"f8d3454b9d706ef400e64ec083fc3f15080e191e131af04aeb98ce958dd2c467"}
def read(p):return json.loads(p.read_bytes())

def check_lab(tag,h):
    require(re.fullmatch('lab[0-9]{2}[a-z]?',tag),tag)
    case=I/"events/latency"/tag/"event"
    p=case/"verified.json"
    require(p.resolve(strict=True)==p and sha(p.read_bytes())==h,p)
    d=read(p)
    for name in ("result.json","seat.json","launch.json","game.log"):
        require(sha((case/name).read_bytes())==d["evidence"][name],name)
    seat=read(case/"seat.json")
    result=read(case/"result.json")
    e=seat["terminal"]
    require(e["desktop_mode"]=="private" and e["cleanup_ok"] and e["desktop_closed"] and not e["timed_out"] and
        e["returncode"]==0 and not seat["faults"] and not e["errors"] and not e["observer_errors"],"seat")
    require(d['run']==read(case/'launch.json')['pin'] and d['summary']['event']['asset_key'].lower()=='ot:pic.lpk/ai_07.elg'
            and result["ok"] and result["all_ages"],"event")
    compact={}
    for k,row in d["summary"]["lab"].items():
        short={name:row[name] for name in ("bind_ms","instantiate_ms","draw_ms","first_ms","equal","distinct")}
        require(raw_match(result["lab"][k],row),"lab drift "+k)
        short.update(mismatches=len(row['equal'])-sum(row['equal']))
        compact[k]=short
    return dict(receipt=h,scope=d['summary']['scope'],cases=compact)

def raw_match(raw,row):
    shots=raw["samples"]
    return (row["bind_ms"]==(raw["bound"]-raw["installed"])/1000 and
            row["instantiate_ms"]==(raw["installed"]-raw["source"])/1000 and
            row["first_ms"]==(shots[0]["post"]-raw["start"])/1000 and
            row["draw_ms"]==[round((s["post"]-s["pre"])/1000,3) for s in shots] and
            row["equal"]==[s["equal"] for s in shots] and
            row["distinct"]==len({s["sha"] for s in shots}))

def helper(src):
    # Mirror the explicit single-precision barriers in pressure.gdpart.
    out=np.zeros((9,4),f)
    w=src[3:].astype(np.float64)
    down=lambda n:float(f(n))
    for i in range(8):
        a,b,c,d=[w[min(8,max(0,i+j))] for j in (-1,0,1,2)]
        m=down(down(2*a)-down(5*b))
        m=down(m+down(4*c))
        t=down(3*down(b-c))
        t=down(t+d)
        out[i]=b,c-a,m-d,t-a
    out[8]=src[11],*src[:3]
    return out

def prove():
    rows,old,_=pin()
    for p,h in EXTRA.items():
        require(sha(p.read_bytes())==h,p)
    for name,a,z in [("paper.gdshader","float field_at(","vec4 contour_at("),
                     ("paper.gdshader","float cg_ink_width(","vec3 finish_eye("),
                     ("surface.gd","static func _lattice","static func _v4s"),
                     ("surface.gd","static func _lift","func details(")]:
        t=[(p/name).read_text('utf8').split(a,1)[1].split(z,1)[0] for p in (R,R54)]
        require(t[0]==t[1],a)
    controls=json.JSONDecoder().raw_decode((R54/'surface.gd').read_text('utf8').split('const FINISH := ',1)[1])[0]
    n=0
    for r in rows.values():
        for i,e in enumerate([e for p in r["people"] for e in p["eyes"]]):
            a,b=(db[r['sha256']][str(i)]['pen'] for db in (old,controls))
            require(a==b and len(a)==12,"pen revision mismatch")
            q=np.asarray(a,f)
            table=helper(q)
            require(table[:8].tobytes()==polynomial(q[3:]).tobytes() and table[-1,1:].tobytes()==q[:3].tobytes()
                    and table[-1,0]==q[11],"barriers")
            n+=1
    require(n==419,"count")
    stats=pen_trial(rows,controls)
    old_stats=read(OUT/"cost01.json")["profiles"]
    categories=[old_stats.pop('families'),stats.pop('families')]
    require(json.loads(json.dumps(stats))==old_stats,"R54 changes pressure statistics")
    card=rows["cg:hiy09"]
    corner=98*161+53
    witness=[]
    for fused in (False,True):
        p,_=vertex(card['rect'],fused)
        vals,active,*_=static(p,card['people'][0],fused)
        cut=[]
        for a,b,c,d in card["people"][0]["cuts"]:
            cut.append([a,b,c,d])
        witness.append(dict(fused=fused,x=float(p[0][corner]),y=float(p[1][corner]),active=bool(active[corner]),
                            free=float(vals[corner,3]),cuts=cut))
    require(witness[0]['active'] and not witness[1]['active'] and 0<witness[0]["free"]<1e-11,"numeric witness")
    return dict(version="R54",scope="no texture reads or graphics execution",helper_eyes=n,witness_hiy09_53_98=witness,
                broad_styles_R50_R54=categories,
                pinned={p.name:k for p,k in EXTRA.items()},script=sha(Path(__file__).read_bytes()))

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--lab",nargs=2,metavar=("LABEL","PIN"))
    args=cli.parse_args()
    result=prove()
    labs=LABS if not args.lab else {args.lab[0]:args.lab[1]}
    result["slots"]={k:check_lab(k,h) for k,h in labs.items()}
    out=OUT/("confirm-"+(args.lab[0] if args.lab else "r54")+".json")
    if not out.exists():
        with out.open("x",encoding="utf8",newline="\n") as fp:
            json.dump(result,fp,indent=1,sort_keys=True,ensure_ascii=False,allow_nan=False)
            fp.write("\n")
    require(result==read(out),"receipt drift")
    print(sha(out.read_bytes()),result["helper_eyes"])
    for case,t in result['slots'].items():
        print(case,[(k,row["draw_ms"][0],row["mismatches"]) for k,row in t["cases"].items()])
