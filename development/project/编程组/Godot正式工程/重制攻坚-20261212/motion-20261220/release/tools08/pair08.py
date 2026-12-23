"""Constrain release 08 to the repaired restore and the registered cheek positions."""
import json,re
from context08 import (f,require,actors05,HOST,BRIDGE,PLAYER,BRFILES,DOC06,ROLL,read_parent,pair07)
from context07 import images

FACE="motion/faces/face.gd"
CHANGED=BRFILES|{FACE}
FIXED={k:v for k,v in pair07.FIXED.items() if k!="actors"}
UNCHANGED={k:v for k,v in DOC06["overlay"].items() if k not in CHANGED}
require(len(FIXED)==8 and FIXED["performance"]==ROLL and len(UNCHANGED)==148,"inherited seals or paths")


def roster(rows):
    require(rows.keys()==DOC06["overlay"].keys(),"unexpected overlay member")
    require(all(rows[k]==v for k,v in UNCHANGED.items()),"change outside 08 scope")
    for key in sorted(CHANGED):
        row,old=rows[key],DOC06["overlay"][key]
        owner="actors" if key==FACE else "bridge"
        require(row.keys()==old.keys() and row["owner"]==old["owner"]==owner and row["before"]==old["before"]
                and row["sha256"]!=old["sha256"] and row["bytes"]>0,"unreviewed or missing change "+key)


EDITED={
    PLAYER:({"_restore_bookmark"},set()),
    HOST:({"_active_sound_snapshot","_exit_tree","_set_sound_movie_pause","_start_sound","_stop_sound","restore","snapshot"},
          {"_disconnect_portrait_voice","_forget_portrait_voice","_pause_portrait_voice","_portrait_player_matches",
           "_portrait_receipt_valid","_queue_portrait_voice","_resume_portrait_voice"}),
    BRIDGE:({"_exit_tree","_request","_seek","retire","_quick_finished","_progress_changed","_sync_pause","enter_fast","recover_previous","recovery_installed"},
            {"_before_voice_restore","_loading_bookmark","_pause_reserved_voice","_preserving_voice_source","_portrait_mask","_portrait_post_draw",
             "_restored_voice_status","_rollback_voice_check","rebuilt_voice_check","recover_slot_voice",
             "restored_voice_check"})
}
DECL={PLAYER:[],HOST:["var _portrait_voice := {}"],
      BRIDGE:["var _portrait_drawn := 0","var _portrait_turn := 0","var _portrait_restore := {}"]}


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
    for key,line in [(HOST,b"if _portrait_receipt_valid():"),
                     (HOST,b"_resume_portrait_voice.call_deferred(_portrait_voice.player)"),
                     (HOST,b"if status == -2:"),
                     (BRIDGE,b"return -2 if _preserving_voice_source(epoch) else -1"),
                     (BRIDGE,b"p._pause_portrait_voice(value)"),
                     (BRIDGE,b"_pause_reserved_voice(value)"),
                     (HOST,b"if not _portrait_voice.is_empty() and not _portrait_receipt_valid():"),
                     (PLAYER,b"_motion_bridge.recover_slot_voice(previous)"),
                     (PLAYER,b"var prior_check := _motion_bridge.rebuilt_voice_check(previous, prior, previous_visual)"),
                     (BRIDGE,b"func recover_slot_voice(previous: Dictionary) -> void:")]:
        require([s.strip() for s in parts[key].splitlines()].count(line)==1,"missing receipt or rollback guard "+key)


ANCHOR=b'\t_paint.set_shader_parameter(&"motion_cheek",mark)\n'
HEADER=(b"\t# Register a single physical highlight between its measured centers.\n"
        b"\t# Pairs share unscaled coordinates. Preserve the ink above both.\n")
NUMBER=rb"[0-9]{1,4}(?:\.[0-9]+)?"
ROW=re.compile(rb'\telif key == "(portrait:[a-z0-9_]+)" and _closed == "(portrait:[a-z0-9_]+)":\n'
               rb'\t\tmark = Vector4\(('+NUMBER+rb'), *('+NUMBER+rb'), *('+NUMBER+rb'), *('+NUMBER+rb')\)\n')


def check_face(original,updated):
    require(original.count(ANCHOR)==updated.count(ANCHOR)==1,"wrong insertion point")
    prefix,suffix=original.split(ANCHOR)
    left,right=updated.split(ANCHOR)
    require(left.startswith(prefix) and suffix==right,"outside cheek insertion")
    added=left[len(prefix):]
    require(added.startswith(HEADER),"missing registered block")
    position=len(HEADER)
    rows={}
    while position<len(added):
        item=ROW.match(added,position)
        require(item,"unapproved cheek expression")
        target,donor,*coords=[part.decode("ascii") for part in item.groups()]
        require(target not in rows and target!=donor,"duplicate or self-referential target")
        rows[target]=(donor,*coords)
        position=item.end()
    require(rows and pair07.changed(original,updated)==(["_bind_joins"],[]),"registered cheek additions required")
    require(len(rows)==50 and len(set(rows)&{"portrait:kob03h","portrait:kob07h"})==2,
            "expected the original 48 and both approved KOB targets")
    require(set(list(rows)[-2:])=={"portrait:kob03h","portrait:kob07h"} and
            f.sha(added[:5752])=="0e8450b4723efd2fd891832622daf96ab4510470a35054c7ee8477aaa6142d00",
            "unapproved change to the original 48")
    return rows


def coverage(rows,parts):
    deps=json.loads(f.pinned(f.I/"identity/dependencies-r02.json",images.FULL))
    roots=set(deps["roots"])
    lids=json.loads(parts["motion/faces/lids.json"])
    ids=json.loads(parts["motion/identity/index.json"])
    refs=json.loads(parts["motion/resources/index.json"])
    active=roots.intersection(rows)
    held=set(rows)-active
    require(len(active)==38 and len(held)==12,"unexpected registered or unregistered cheek count")
    for target,(donor,*_) in rows.items():
        require(lids.get(target,[None])[0]==donor,"different registered donor "+target)
        if target in active:
            require(deps["links"][target].get("lids")==donor,"different formal donor "+target)
        else:
            require(all(target not in group for group in (ids["actors"],ids["aliases"],ids["aliases"].values(),
                    refs["refs"],refs["sizes"])),"inert target entered the formal roster")
    for target,donor,dx in (("portrait:kob03h","portrait:kob08c",0),("portrait:kob07h","portrait:kob03c",-2)):
        require(target in active and rows[target][0]==donor and lids[target][:4]==[donor,1.0,dx,0.0],
                "wrong left cheek permission or map")
    return {"roots":sorted(active),"out_of_scope":sorted(held)}


PEN={**{"portrait:"+k:"portrait:kin02m" for k in ("kin02","kin02g","kin02i","kin02n")},
     **{"portrait:"+k:"portrait:kin03m" for k in ("kin03","kin03f","kin03g","kin03i","kin03n")},
     "portrait:kob04d":"portrait:kob04e"}
PEN_START=b"const OPEN_PEN_DATA := {\n"
PEN_END=b"\n}\nvar _pen_live := false\n"


def pen_rows(raw):
    require(raw.count(PEN_START)==1 and raw.count(PEN_END)==1,"ambiguous open-pen table")
    before,rest=raw.split(PEN_START)
    mapping,after=rest.split(PEN_END)
    lines=mapping.split(b"\n")
    order={}
    for idx,line in enumerate(lines):
        require(line.endswith(b",")== (idx+1<len(lines)),"invalid pen separator")
        item=re.fullmatch(rb'\t"(portrait:[a-z0-9_]+)": (\["portrait:[a-z0-9_]+",[0-9,\[\]]+\]),?',line)
        require(item,"unexpected pen syntax")
        key=item.group(1).decode()
        require(key not in order,"duplicate pen key")
        order[key]=item.group(2)
    return before,order,after


def geometry(row,donor,size):
    require(type(row) is list and len(row)==6 and row[0]==donor and row[1:3]==size,"wrong pen donor or size")
    _,width,height,first,count,bands=row
    require(type(first) is int and type(count) is int and 0<=first and 2<count<=640 and first+count<=width,
            "pen canvas")
    require(type(bands) is list and len(bands)==2 and any(bands),"pen eye bands")
    for eye in bands:
        require(type(eye) is list and len(eye)%5==0 and all(type(v) is int for v in eye),"incomplete pen data")
        previous=first-1
        for col,roof,edge,weight,hold in zip(*(eye[i::5] for i in range(5))):
            require(previous<col<first+count and 0<=roof<edge<=10*height and 0<weight<=255 and 0<=hold<=height,
                    "pen coordinates")
            previous=col


def strip_pens(original,updated,parts):
    before,old,after=pen_rows(original)
    head,new,tail=pen_rows(updated)
    require(head==before and set(new)-set(old)==set(PEN),"unapproved pen targets or header")
    require(set(list(new)[:10])==set(PEN) and list(new.items())[10:]==list(old.items()),"old pen data changed")
    deps=json.loads(f.pinned(f.I/"identity/dependencies-r02.json",images.FULL))
    lids=json.loads(parts["motion/faces/lids.json"])
    sizes=json.loads(parts["motion/resources/index.json"])["sizes"]
    for target,donor in PEN.items():
        require(target in deps["roots"] and deps["links"][target].get("lids")==lids[target][0]==donor,
                "inactive pen target or wrong donor "+target)
        row=json.loads(new[target])
        geometry(row,donor,sizes[target])
        require([bool(eye) for eye in row[5]]==([True,False] if target=="portrait:kob04d" else [False,True]),
                "pen on wrong eye")
    return original[:len(original)-len(after)]+tail


def conditions(parts,base):
    prior=read_parent()[1]
    require({k for k in DOC06["overlay"] if parts[k]!=prior[k]}==CHANGED,"cross-trial mixture")
    delta=pair07.boundary(parts,base,prior)
    voice_sites(parts,prior,delta)
    cheek=strip_pens(prior[FACE],parts[FACE],parts)
    rows=check_face(prior[FACE],cheek)
    return {"bridge":delta,"actors":rows,"scope":coverage(rows,parts),"ink":PEN}
