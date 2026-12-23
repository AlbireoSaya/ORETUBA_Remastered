"""Run the signed package's actual chapter, terminal route, and core regression probes in private APPDATA."""
import argparse,json,sys,re
from common import HERE,W,STAGE,PROFILE,digest,save,require
from prepare import TARGET
import windows
SOURCES={"trio":"chapters/window_probe.gd","np":"core/np_transfer_r04.gd","reflow":"core/reflow_r04.gd","ed":"finale/route_probe.gd"}

def replace(code,a,b):
    require(code.count(a)==1,f"Unexpected probe structure {a}")
    return code.replace(a,b)
def create(case,where):
    source=W/SOURCES[case]
    code=source.read_text("utf-8")
    out=where/(SOURCES[case].split("/")[0]+"-1280x960")
    guard='''\tif DisplayServer.get_name()!="Windows" or not OS.has_feature("template_release") or OS.get_environment("A1_OUT").replace("\\\\","/").simplify_path()!="%s" or OS.get_environment("APPDATA").replace("\\\\","/").simplify_path()!="%s/roaming" or OS.get_user_data_dir().replace("\\\\","/").simplify_path()!="%s/roaming/%s" or DirAccess.dir_exists_absolute("user://formal-saves"):
\t\tquit(2)
\t\treturn
\troot.size=Vector2i(1280,960)
'''%(out.as_posix(),out.as_posix(),out.as_posix(),PROFILE)
    if case=="trio":
        code=replace(code,"func _initialize() -> void:\n","func _initialize() -> void:\n"+guard)
        code=code.replace("s01_13d","s03_15d").replace("line-13","line-22").replace('browse_chapter("kyo"','browse_chapter("naru"')
        code=code.replace("This card belongs to Kyo's main page and requires row-0 of the 13b fork.","Naru main route, chapter 154.")
        code=replace(code,'checks["manuscript"] = facts.manuscript_id=="ot/s03_15d#3"','''checks["manuscript"] = facts.manuscript_id=="ot/s03_15d#3"
    if checks["manuscript"]:
        while player.get("_h12_chapter")!=null and player._h12_chapter.visible and Time.get_ticks_msec()<deadline:
            for pressed in [true,false]:
                var key:=InputEventKey.new()
                key.keycode=KEY_ENTER
                key.physical_keycode=KEY_ENTER
                key.pressed=pressed
                Input.parse_input_event(key)
                await process_frame
        await create_timer(0.65).timeout
        await RenderingServer.frame_post_draw
        var image:=root.get_texture().get_image()
        checks["trio_frame"]=image!=null and not image.is_empty() and image.save_png(out.path_join("s03-15d.png"))==OK
        facts["after"]=player.current_state().get("reference",{})
        checks["stable"]=facts.after==facts.reference
        facts["sprites"]=player._presentation._stage._sprite_data.keys()
'''.replace("    ","\t"))
    else:
        i=code.index('\tif DisplayServer.get_name()!="headless"')
        j=code.index('\n',code.index('\t\treturn',i))+1
        code=code[:i]+guard+code[j:]
        if case in ("reflow","np"):
            code=code.replace('not sandbox.contains("/core/light/")','sandbox!="'+out.as_posix().lower()+'/roaming"')
            code=replace(code,'OS.get_environment("APPDATA").path_join("'+("reflow" if case=="reflow" else "np_transfer")+'.json")','OS.get_environment("A1_OUT").path_join("result.json")')
            code=replace(code,'{"ok":ok,"checks":checks','{"size":[root.size.x,root.size.y],"ok":ok,"checks":checks')
        else:
            code=replace(code,'var selector:=OS.get_environment("A1_ROUTES")','var selector:="hiyoko"')
            code=replace(code,'var chain:=OS.get_environment("A1_CHAIN")','var chain:=""')
            code=replace(code,'\tquit(0 if out.values().all(func(r):return r.ok) else 1)','''    var checks:={"route":out.size()==1 and out.has("hiyoko") and row.ok,"terminal":row.get("stamp")=="hiyoko","post_film":row.get("lines_after_ed",0)>0,"one_film":row.ed.size()==1,"result":row.get("result_page",false)}
    var passed:=not checks.values().has(false)
    var report:=FileAccess.open(folder.path_join("result.json"),FileAccess.WRITE)
    report.store_string(JSON.stringify({"size":[root.size.x,root.size.y],"ok":passed,"checks":checks,"walk":row.walk,"lines":row.lines}))
    report.close()
    current_scene=null
    player.queue_free()
    player=null
    await create_timer(0.4).timeout
    quit(0 if passed else 1)'''.replace("    ","\t"))
    file=where/"adapter"/SOURCES[case]
    file.parent.mkdir(parents=True)
    file.write_text(code,encoding="utf-8",newline="\n")
    (where/"original.gd").write_bytes(source.read_bytes())
    save(where/"adaptation.json",{"source":SOURCES[case],"original":digest(source),"probe":digest(file),
        "case":case,"guard":str(out/"roaming"/PROFILE)})
    return out,file
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("prefix")
    p.add_argument("cases",nargs="+",choices=SOURCES.keys())
    args=p.parse_args()
    require(re.fullmatch("[a-z0-9-]+",args.prefix),"Invalid test prefix")
    require(digest(TARGET/"Wingless.pck")==json.loads((STAGE/"joint-rc01/verified.json").read_bytes())["sha256"],"Wrong host")
    ok=True
    for case in args.cases:
        where=STAGE/(args.prefix+"-"+case)
        where.mkdir()
        out,probe=create(case,where)
        windows.W=where/"adapter"
        ok=windows.run(TARGET,out,probe.parent.name,"1280x960",210 if case!="ed" else 370,probe_name=probe.name) and ok
    raise SystemExit(0 if ok else 1)
