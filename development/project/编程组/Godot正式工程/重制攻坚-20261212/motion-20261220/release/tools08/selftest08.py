"""Run real source comparisons and negative checks without composing a candidate."""
from pathlib import Path
import json,sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from context08 import (f,m,require,read_parent,STORE,BRFILES,DOC06,HOST,BRIDGE,PLAYER,
                       ADAPTER,policy,TRIAL11,pair07)
from context07 import SHADER,images,events05
import pair08 as pair
import cold13 as trial
import motion08 as release

R13="4a954e9fcf9441063cb094f82c46d4888a4406b9b387ae5c66058dd6439bb5f2"
ACTOR_PATH=f.I/"actors/r08dev78/project"/pair.FACE
REQUEST="220ed1b94a1ef47dc050ca12eac87b12fdd3eb2327d6f7078a7f6d4856f4e875"
OLD_TRIAL="bd65d38cc5acd6d74cc9b6c8be68f9a3952b29b8b55bc9c661dd715d683a8644"
FACE=pair.FACE


def evaluate():
    denied={}
    def reject(tag,method,reason):
        try:
            method()
        except ValueError as exc:
            require(reason in str(exc) and tag not in denied,"wrong rejection "+tag+": "+str(exc))
            denied[tag]=str(exc)
            return
        raise ValueError("accepted "+tag)

    prior=read_parent()[1]
    base={HOST:(f.BASE/"project"/HOST).read_bytes()}
    old=m.pk.parse(f.pinned(STORE/"coldbridge01"/f.PACK,OLD_TRIAL,shared=True))
    sample=STORE/"coldbridge03"
    meta=json.loads(f.pinned(sample/"delta.json","09b45f0cfaabb93cd16c6f25c8aab650a7afb943d7414c2c963769477248328a"))
    body=m.pk.parse(f.pinned(sample/f.PACK,"449101774accc43b28f2dc01dcd01fe058f146914dab55d3888be0bd3738ad8e",shared=True))
    seal=meta["owner_seal_utf8"].encode("utf-8")
    patch={k:body[k] for k in BRFILES}
    req=trial.request(patch,R13)
    require(body[m.MARKER]==f.canonical(req) and set(body)==set(prior)|{m.MARKER} and
            {k for k,v in prior.items() if body[k]!=v}==BRFILES,"cold test or marker diverged")
    require(f.sha(f.canonical(req))==REQUEST,"wrong cold bridge request")
    trial.verify_owner(req,patch,seal)
    actor=f.pinned(ACTOR_PATH,"2e815a9f0ff0626372b5284f876f19dab4fc999d8f3f618ce6a89fae7786a269")
    combined=patch|{FACE:actor}
    parts={k:prior[k] for k in DOC06["overlay"]}|combined
    actual=pair.conditions(parts,base)
    rows=DOC06["overlay"]|{k:{**DOC06["overlay"][k],"sha256":f.sha(b),"bytes":len(b)} for k,b in combined.items()}
    pair.roster(rows)
    require(events05.event_checks(parts)==12,"wrong event version")
    assets=images.verify(parts,DOC06["sidecars"],f.pinned(f.I/"identity/dependencies-r02.json",images.FULL),images.FULL)
    require(assets["graphics_archive"]["regions"]==242 and assets["donors"]==239 and
            assets["roots"]==1310 and assets["portrait_ids"]==1340,"face closure drift")
    # Tokens below are tag fixtures only. Never sign an owner's files or create a plan here.
    specs=sorted([*pair.FIXED.values(),"actors:r08:"+"0"*64,"bridge:r13:"+"1"*64])
    release.modules(specs)
    for name in pair.FIXED:
        transformed=sorted(s if not s.startswith(name+":") else name+":r01:"+"2"*64 for s in specs)
        reject("changed "+name,lambda:release.modules(transformed),"unreviewed module")
    reject("r07",lambda:release.modules([s.replace("actors:r08:","actors:r07:") for s in specs]),"r08 actors")
    for older in ("r10","r11","r12"):
        reject("bridge "+older,lambda:release.modules([s.replace("bridge:r13:","bridge:"+older+":") for s in specs]),"r13 bridge")
    reject("extra diagnostic",lambda:release.modules(specs+["events-sync:r01:"+"1"*64]),"ten sorted")
    reject("r12 overlay receipt",lambda:trial.request(patch,trial.TRIAL12),"owner signature")
    reject("r11 overlay receipt",lambda:trial.request(patch,TRIAL11),"owner signature")
    reject("old candidate",lambda:trial.request({k:prior[k] for k in BRFILES},R13),"formal/")
    reject("mixed cold tests",lambda:trial.request(combined,R13),"only the bridge")
    reject("marker",lambda:trial.request(patch|{m.MARKER:b""},R13),"only the bridge")
    for key in sorted(BRFILES):
        reject("partial "+key,lambda:trial.request({k:b for k,b in patch.items() if k!=key},R13),"only the bridge")
        wrong=patch|{key:old[key]}
        forged=trial.request(wrong,R13)
        reject("prior trial "+key,lambda:trial.verify_owner(forged,wrong,seal),"digest/size mismatch")
    for k in sorted(pair.CHANGED):
        reject("old "+k,lambda:pair.roster(rows|{k:DOC06["overlay"][k]}),"missing change")
    for k in [SHADER,ADAPTER,"motion/faces/joins.json","formal/unified_picture_store.gd",
              "formal/presentation_catalog.gd","motion/resources/index.json"]:
        reject("extra change "+k,lambda:pair.roster(rows|{k:rows[k]|{"sha256":"0"*64}}),"outside 08 scope")
    reject("wrong domain",lambda:pair.roster(rows|{"extra.gd":{}}),"overlay member")
    for n in (602,628,1207,1222,2269,2322):
        operand=prior[HOST].splitlines()[n-1]
        wrong=parts|{HOST:parts[HOST].replace(operand,b"pass",1)}
        reject("moved guard "+str(n),lambda:pair07.boundary(wrong,base,prior),"lost 05c or explicit OT")
    for name in sorted(pair07.STABLE):
        raw=parts[BRIDGE].replace(b"func "+name.encode()+b"(",b"func other_"+name.encode()+b"(",1)
        reject("stock change "+name,lambda:pair07.boundary(parts|{BRIDGE:raw},base,prior),"changed stock")
    for k,anchor in [(PLAYER,b"from_slot and not protected_save"),(PLAYER,b"_motion_bridge.recover_slot_voice(previous)"),
                      (HOST,b"if _portrait_receipt_valid():"),(HOST,b"if not _portrait_voice.is_empty() and not _portrait_receipt_valid():"),
                      (PLAYER,b"var prior_check := _motion_bridge.rebuilt_voice_check(previous, prior, previous_visual)")]:
        reject("lost "+anchor.decode(),lambda:pair.voice_sites(parts|{k:parts[k].replace(anchor,b"pass",1)},prior,actual["bridge"]),
               "non-replay" if anchor.startswith(b"from_slot") else "missing receipt")
    reject("extra state",lambda:pair.voice_sites(parts|{BRIDGE:parts[BRIDGE]+b"\nvar alternate := 1\n"},prior,actual["bridge"]),"unexpected declaration")
    reject("noise",lambda:policy.guard_member("bridge",PLAYER,parts[PLAYER]+b"\nvar _qa_count = 1"),"diagnostic injection")
    head,table,tail=pair.pen_rows(actor)
    previously_registered=prior[FACE].split(pair.PEN_START)[1].split(pair.PEN_END)[0]
    ordered=[line+b"\n" for line in actor.split(pair.PEN_START)[1].split(pair.PEN_END)[0].split(b"\n")[:10]]
    short=b"".join(ordered)
    require(len(table)==60 and actor.count(short)==1 and f.sha(short)=="820e4db28f455e20bdf71389c6e2025d4e2f0a200bd24a10d17f0fdf1eaf86e6","ten additions only")
    def change_pen(edit):
        value=json.loads(table["portrait:kin02"])
        edit(value)
        changed=json.dumps(value,separators=(",",":")).encode()
        return actor.replace(b'"portrait:kin02": '+table["portrait:kin02"],b'"portrait:kin02": '+changed,1)
    for invalid,mutation,why in [
        ("trial-only ASU A",actor.replace(b'"portrait:kin02": ',b'"portrait:asu_a11x": ',1),"pen targets"),
        ("trial-only ASU G",actor.replace(b'"portrait:kin02": ',b'"portrait:asu_g08x": ',1),"pen targets"),
        ("removed registered ten",actor.replace(short,b"",1),"pen targets"),
        ("duplicate entry",actor.replace(short,short+ordered[0],1),"duplicate pen"),
        ("new script",actor.replace(short,short+b"\tprint(1),\n",1),"unexpected pen syntax"),
        ("previous payload",actor.replace(previously_registered,previously_registered.replace(b"aki01m",b"aki02e",1)),"old pen data"),
        ("donor",change_pen(lambda b:b.__setitem__(0,"portrait:kin03m")),"wrong pen donor"),
        ("extent",change_pen(lambda b:b.__setitem__(4,641)),"pen canvas"),
        ("row width",change_pen(lambda b:b[5][1].pop()),"incomplete pen"),
        ("weight overflow",change_pen(lambda b:b[5][1].__setitem__(3,256)),"pen coordinates"),
        ("different eye",change_pen(lambda b:b[5].reverse()),"pen on wrong eye")]:
        reject("pen "+invalid,lambda:pair.strip_pens(prior[FACE],mutation,parts),why)
    cheek=pair.strip_pens(prior[FACE],actor,parts)
    prefix=prior[FACE].split(pair.ANCHOR)[0]
    insertion=cheek[len(prefix)+len(pair.HEADER):cheek.index(pair.ANCHOR)]
    require(f.sha(cheek[len(prefix)+5752:cheek.index(pair.ANCHOR)])=="bb0561cf08e1d70c7f5f2509f35d612c487d87f4fb90c9e46a8c8e7afac026f3","wrong left-pair block")
    for key,bad,reason in [
        ("edit before",b"\n"+cheek,"outside cheek"),
        ("edit after",cheek+b"\n","outside cheek"),
        ("extra call",cheek.replace(pair.ANCHOR,b"\treturn\n"+pair.ANCHOR),"unapproved cheek"),
        ("changed binding",cheek.replace(pair.ANCHOR,b""),"insertion point"),
        ("repeat",cheek.replace(pair.ANCHOR,insertion+pair.ANCHOR),"duplicate or self")]:
        reject(key,lambda:pair.check_face(prior[FACE],bad),reason)
    for old_id,blocked in [("kob07h","extra_kob_024"),("kob03h","extra_kob_023_v787")]:
        wrong=cheek.replace(('elif key == "portrait:'+old_id+'" and _closed').encode(),
                            ('elif key == "portrait:'+blocked+'" and _closed').encode(),1)
        reject("inert KOB "+blocked,lambda:pair.check_face(prior[FACE],wrong),"duplicate or self")
    for script,line in ((HOST,b"if status == -2:"),
                        (HOST,b"_resume_portrait_voice.call_deferred(_portrait_voice.player)"),
                        (BRIDGE,b"return -2 if _preserving_voice_source(epoch) else -1"),
                        (BRIDGE,b"p._pause_portrait_voice(value)")):
        bad=parts|{script:parts[script].replace(line,b"pass",1)}
        reject("voice pause "+line.decode(),lambda:pair.voice_sites(bad,prior,actual["bridge"]),"missing receipt")
    forbidden=actual["actors"].copy()
    target=actual["scope"]["roots"][0]
    forbidden[target]=("portrait:other",1,2,3,4)
    reject("wrong registered donor",lambda:pair.coverage(forbidden,parts),"different registered donor")
    reject("lost cheek",lambda:pair.coverage(dict(list(forbidden.items())[1:]),parts),"cheek count")
    for why,side in (("missing",{}),("legacy",dict(DOC06["sidecars"]))):
        if why=="legacy":
            key=images.SIDE
            side[key]=side[key]|{"sha256":"3a9cf73482dd035925eefa1fb6504c29e032d9e210d6709dc141e5a263b1f493"}
        stub={"modules":specs,"overlay":rows,"sidecars":side}
        reject("sidecar "+why,lambda:release.check_seals(stub,dict.fromkeys(f.MODULES,b"")),"unapproved sidecar")
    return {"tested":actual,"rejected":denied,"candidate_made":False,"reference_only":DOC06["pck"],
            "fixed_seals":pair.FIXED,"trial_request":REQUEST,"actor_input":f.sha(actor),
            "changed_paths":{key:f.sha(b) for key,b in combined.items()}}


if __name__=="__main__":
    print(f.canonical(evaluate()).decode("utf-8"),end="")
