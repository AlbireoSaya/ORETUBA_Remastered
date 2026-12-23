"""Keep all production grants except the explicitly measured and fully sealed bridge revision."""
from context07 import (f,require,actors05,STAGE,HOST,BRIDGE,ADAPTER,PLAYER,BRFILES,
                       DOC06,A07,RULE06,EXACT,ROLL,read_parent,SHADER)
from context06 import stage_sites as predecessor_sites

STABLE={"cut_context","stock_context","_stock_context","_page_context","_aya06_page","aya06_context",
        "watch_stock","_watch_stock","stock_state","_stock_clock","_stock_signal","_stock_changed","_forget_stock"}
NOT_BRIDGE={k:r for k,r in DOC06["overlay"].items() if k not in BRFILES}
ACTORS=A07
FIXED={**RULE06["modules"],"actors":ACTORS}
del FIXED["bridge"]
require(FIXED["performance"]==ROLL and len(FIXED)==9 and len(NOT_BRIDGE)==149,"incorrect inheritance")


def roster(rows):
    require(set(rows)==set(DOC06["overlay"]),"member set drift")
    require(all(rows[k]==entry for k,entry in NOT_BRIDGE.items()),"unapproved change outside the bridge")
    for k in BRFILES:
        prior=DOC06["overlay"][k]
        require(rows[k]["sha256"]!=prior["sha256"] and rows[k]["owner"]==prior["owner"]=="bridge" and
                rows[k]["before"]==prior["before"],"expected exactly three bridge-owned changes")


def changed(old,new):
    left=actors05.functions(old)
    right=actors05.functions(new)
    return sorted(k for k in left if right.get(k)!=left[k]),sorted(right.keys()-left.keys())


def boundary(parts,base,prior):
    # Check the prior 06 OT gate exactly before comparing the new call operands to that gate.
    predecessor_sites(prior,base)
    source=prior[HOST].splitlines()
    now=parts[HOST].splitlines()
    for n in [602,628,1207,1222,2269,2322]:
        line=source[n-1]
        require(source.count(line)==now.count(line)==1,"lost 05c or explicit OT call "+str(n))
    for term in [b".preflight_inherited(",b"_stage.apply("]:
        require([s for s in source if term in s]==[s for s in now if term in s],"changed OT or preflight order")
    before=actors05.functions(prior[BRIDGE])
    after=actors05.functions(parts[BRIDGE])
    require(all(k in before and before[k]==after.get(k) for k in STABLE),"changed stock, cut or Aya06 API")
    require(parts[actors05.AYA].count(b"PortraitHooks.Motion.aya06_context(host._stage,self,site,render)")==1 and
            all(k==actors05.AYA or b".aya06_context(" not in v for k,v in parts.items() if k.endswith(".gd")),
            "unapproved Aya06 consumer")
    actors05.direct_calls(parts,RULE06["functions"])
    require(f.sha(parts[ADAPTER])==RULE06["fixed"][ADAPTER] and
            f.sha(parts[STAGE])==RULE06["fixed"][STAGE],"unmeasured stage or transition")
    return {k:changed(prior[k],parts[k]) for k in sorted(BRFILES)}


EDITED={
    PLAYER:({"_restore_bookmark"},set()),
    HOST:({"_active_sound_snapshot","_exit_tree","_set_sound_movie_pause","_start_sound","_stop_sound","restore"},
          {"_disconnect_portrait_voice","_forget_portrait_voice","_resume_portrait_voice"}),
    BRIDGE:({"_exit_tree","_request","_seek","retire"},
            {"_portrait_mask","_portrait_post_draw","_restored_voice_status","restored_voice_check"})
}
DECL={PLAYER:[],HOST:["var _portrait_voice := {}"],BRIDGE:["var _portrait_drawn := 0","var _portrait_turn := 0"]}


def voice_sites(parts,prior,delta):
    for key,(edited,added) in EDITED.items():
        require(delta[key]==(sorted(edited),sorted(added)) and
                set(actors05.functions(prior[key]))<=set(actors05.functions(parts[key])),
                "unexpected function scope: "+key)
        def top(data):
            return [s for s in data.decode("utf-8-sig").splitlines()
                    if s and not s.startswith((" ","\t","#","func ","static func "))]
        after=top(parts[key])
        for line in DECL[key]:
            require(after.count(line)==1,"wrong voice state "+key)
            after.remove(line)
        require(after==top(prior[key]),"unexpected declaration: "+key)
    require(parts[PLAYER].count(b"_motion_bridge.restored_voice_check(restored) if from_slot and not protected_save and not replay_voice else Callable()")==1,
            "requires explicit non-replay slot scope")
    require(parts[BRIDGE].count(b"func restored_voice_check(state: Dictionary) -> Callable:")==1,
            "missing restore callback")
    require(b"RenderingServer.frame_post_draw.connect(callback, CONNECT_ONE_SHOT)" in parts[HOST],
            "missing first-frame callback")


def conditions(parts,base):
    prior=read_parent()[1]
    differences=boundary(parts,base,prior)
    require({k for k in DOC06["overlay"] if parts[k]!=prior[k]}==BRFILES,"cross-trial mixture")
    voice_sites(parts,prior,differences)
    return differences
