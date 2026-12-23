"""No package writing. All variants live only in memory and are not authorization documents."""
from pathlib import Path
import sys,io,zipfile,copy,re
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import motion05 as gate
import actors05 as act
import events05 as ev
from context05 import f,require,policy,legacy,route04,STAGE,BRIDGE,ADAPTER,HOST,AYA,CUSTOM,SURFACE,PAPER,CONTRACT,RULE,SCOPE,SHA04

SAMPLE="5543447ff680ff933cf5a1bd9ff963b4f37819c3ca702c4705b87ef727cb2bfe"
def run():
    negative={}
    positive=[]
    def deny(name,action,message):
        require(name not in negative,"duplicate case")
        try:
            action()
        except ValueError as err:
            require(str(err).startswith(message),name+" unexpected "+str(err))
            negative[name]=str(err)
            return
        raise ValueError("accepted "+name)
    with zipfile.ZipFile(io.BytesIO(f.pinned(f.RUNS/"tools05/source05.zip",SAMPLE))) as z:
        parts={k:z.read(k) for k in z.namelist()}
    original={"formal/presentation.gd":parts.pop("base/"+HOST)}
    previous=parts.pop("contract03.gd")
    require(all(f.sha(v)==RULE["fixed"][k] for k,v in parts.items()),"fixture mismatch")
    act.sites(parts,original)
    ids=act.descriptor_scope(parts)
    act.direct_calls(parts,RULE["functions"])
    positive.extend(["strict OT","five records only","ten direct-call bodies"])
    stage=parts[STAGE]
    swaps=set()
    for i,uri in enumerate(ids):
        x=b'"res://'+uri.encode()+b'"'
        y=b'"res://'+ids[(i+1)%len(ids)].encode()+b'"'
        swap=stage.replace(x,b"@swap@").replace(y,x).replace(b"@swap@",y)
        swaps.add(f.sha(swap))
        replace=x[:-6]+(b"1" if x[-6:-5]==b"0" else b"0")+x[-5:]
        for which,mut,diagnosis in (
            ("swap",swap,"descriptor table drift"),
            ("repeat",stage+b"\nconst AGAIN := "+x,"wrong descriptor count or offset"),
            ("replace",stage.replace(x,replace),"wrong descriptor identity"),
            ("load",stage.replace(x,b"load("+x+b")"),"wrong descriptor count or offset")):
            require(mut!=stage,"empty stage mutation")
            deny(str(i)+"/"+which,lambda:act.legacy_block(mut),diagnosis)
        other=parts|{BRIDGE:parts[BRIDGE]+b"\nfunc other():\n\treturn load("+x+b")\n"}
        deny(str(i)+"/external",lambda:act.descriptor_scope(other),"legacy URI in executable")
    require(len(swaps)==len(ids)==5,"same swap repeated")
    deny("changed use",lambda:act.legacy_block(stage.replace(b"known[7]",b"known[6]")),"descriptor use drift")
    deny("elsewhere",lambda:act.legacy_block(stage+b"\n"),"different restore implementation")
    for key,entry in RULE["functions"].items():
        for n,signature in entry.items():
            q=copy.deepcopy(RULE["functions"])
            q[key][n]="0"*64
            deny("fake hash "+n,lambda:act.direct_calls(parts,q),"direct function digest")
            q[key].pop(n)
            deny("drop "+n,lambda:act.direct_calls(parts,q),"incomplete function names")
            block=b"func "+n.encode()+b"("
            require(parts[key].count(block)==1,"function anchor")
            start=parts[key].index(b"\n",parts[key].index(block))+1
            changed=parts|{key:parts[key][:start]+b"\tvar changed := 1\n"+parts[key][start:]}
            deny("body "+n,lambda:act.direct_calls(changed,RULE["functions"]),"direct function digest")
    deny("duplicate function",lambda:act.functions(parts[BRIDGE]+b"\nfunc stock_context():\n\tpass\n"),"duplicate declaration")
    deny("extra dependency",lambda:act.direct_calls(parts|{ADAPTER:parts[ADAPTER]+b"\nstage.unknown()\n"},RULE["functions"]),"changed call targets")
    ghost=b'\n# stage.unknown()\nconst TEXT := """\nfunc fake():\n\tstage.bad()\n"""\n'
    act.direct_calls(parts|{ADAPTER:parts[ADAPTER]+ghost},RULE["functions"])
    positive.append("string and comment are not calls")
    for pos in (1207,1222):
        rows=parts[HOST].splitlines(keepends=True)
        rows[pos-1]=original[HOST].splitlines(keepends=True)[pos-1]
        deny("revert "+str(pos),lambda:act.sites(parts|{HOST:b"".join(rows)},original),"OT call drift")
    deny("Aya06 forwarding",lambda:act.sites(parts|{AYA:b""},original),"Aya06 consumer")
    deny("hidden caller",lambda:act.sites(parts|{STAGE:stage+b"\nX.aya06_context()\n"},original),"Aya06 consumer")
    # No seal or plan is written. These strings exercise structural rejection only.
    specs=sorted(list(RULE["modules"].values())+["events:r04:"+"1"*64])
    gate.modules(specs)
    for bad in ["events-sync:r01","events:r03","events:candidate","events:sync","events:latency"]:
        changed=sorted(list(RULE["modules"].values())+[bad+":"+"4"*64])
        deny(bad,lambda:gate.modules(changed),"full events seal" if bad.startswith("events:") else "events-sync:")
    for mod,tag in [("bridge","r08"),("performance","experimental05c"),("resources","r01"),("identity","r02"),("actors","r05")]:
        trial=sorted([mod+":"+tag+":"+"0"*64 if v.startswith(mod+":") else v for v in specs])
        deny("unauthorized "+mod,lambda:gate.modules(trial),"unreviewed module")
    deny("surplus",lambda:gate.modules(specs+["events-sync:r01:"+"0"*64]),"ten sorted")
    deny("no plan",lambda:gate.authorize({},"0"*64),"wrong approval or plan")
    rows={k:{"owner":name,"sha256":RULE["fixed"].get(k,"1"*64)} for k,name in RULE["owners"].items()}
    gate.roster(rows)
    gate.roster(rows|{CUSTOM:{"owner":"events"}})
    positive.extend(["11-member shape","12-member shape"])
    for key in ["formal/presentation_catalog.gd","formal/unified_picture_store.gd","system/hub.gd",
                "formal/main_opening_preparation.gd","__diagnostic__/not_for_release.json",
                "motion/events/autotest.gd","motion/events/legacy.gdshader","motion/events/styles.gdshader"]:
        deny("extra "+key,lambda:gate.roster(rows|{key:{"owner":"performance"}}),"foreign owner or name")
    for key in [STAGE,HOST,ADAPTER,"motion/identity/source-OTV.json","motion/resources/index.json",AYA]:
        deny("changed "+key,lambda:gate.roster(rows|{key:rows[key]|{"sha256":"a"*64}}),"unapproved static input")
    deny("QA marker",lambda:policy.guard_member("events",SURFACE,b"var _qa_count = 1"),"diagnostic injection")
    # Small shader stand-ins test checksum routing, never admission of the whole renderer.
    payload={k:k.encode() for k in ev.OPTIONAL}
    branches=[]
    for k in sorted(payload):
        token=Path(k).stem.upper().encode()
        branches.append(b'const '+token+b' := "'+f.sha(payload[k]).encode()+b'"\n'+
                        b'\t\tpath="res://'+k.encode()+b'"\n\t\texpected='+token+b'\n')
    loader=b'\tif not expected.is_empty() and FileAccess.get_sha256(path)!=expected:\n\t\treturn null\n\tvar program:=load(path) as Shader'
    code=b"".join(branches)+loader
    ev.surface_guards(code,payload)
    positive.append("three registered shader bindings")
    for k in payload:
        token=Path(k).stem.upper().encode()
        deny("digest "+k,lambda:ev.surface_guards(code,payload|{k:b"changed"}),"optional shader digest")
        deny("binding "+k,lambda:ev.surface_guards(code.replace(b"expected="+token,b"expected=OTHER"),payload),"path/token mismatch")
    deny("extra load",lambda:ev.surface_guards(code+b"\nload(path)",payload),"unbound shader loader")
    deny("no checksum",lambda:ev.surface_guards(code.replace(b"sha256",b"none"),payload),"unbound shader loader")
    proof={PAPER:b"stand-in",SURFACE:code}
    contract=previous
    for key,token in [(PAPER,b"SHADER"),(SURFACE,b"SURFACE")]:
        contract=re.sub(rb'const '+token+rb' := "[a-f0-9]{64}"',b'const '+token+b' := "'+f.sha(proof[key]).encode()+b'"',contract)
    proof[CONTRACT]=contract
    ev.contract_only(proof)
    positive.append("only the two shader digests changed")
    deny("alien contract",lambda:ev.contract_only(proof|{CONTRACT:contract+b"\n# new\n"}),"unrelated event contract edit")
    deny("partial event",lambda:ev.event_checks(proof),"incomplete event files")
    with route04.extension():
        require(legacy.AUTHORITY[HOST]=="bridge" and legacy.AUTHORITY[STAGE]=="actors","old policy lost")
    require(f.OWNERS==policy.ORIGINAL,"owner scope leaked")
    positive.append("original owner scope restored")
    return {"scope":SCOPE,"tools04":SHA04,"fixture":SAMPLE,"different_swaps":sorted(swaps),
            "passed":positive,"rejected":negative,"production_package_built":False}


if __name__=="__main__":
    print(f.canonical(run()).decode("utf-8"),end="")
