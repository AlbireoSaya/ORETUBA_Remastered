"""Adapt the owner's headless common-11 assertions to the independent release test."""
from common import STAGE, W, PROFILE, ROOT, digest,require,save

def adapt(source,out):
    require(source==W/"runtime/probe_03a.gd" and out.resolve().is_relative_to(STAGE) and out.resolve()==out,"Scope")
    code=source.read_text(encoding="utf-8")
    raw=source.read_bytes()
    (out/"original.gd").write_bytes(raw)
    for pin in ("f7f3e2473761899ede918b25ee7466170dbe2ddc5a7b3442af4f12f459c7c112","05aaada5f020ea1a94c2190d631a3762ea47d88d40498cc1e1fb285fa0b955b9"):
        require(pin in code,"Unexpected authorization pins")
    start=code.index('\tif DisplayServer.get_name() != "headless"')
    end=code.index('\tvar path := ProjectSettings.globalize_path("user://")',start)
    code=code[:start]+'''\tvar expected := OS.get_environment("A1_OUT").replace("\\\\","/").simplify_path()
    var data_root := OS.get_environment("APPDATA").replace("\\\\","/").simplify_path()
    if DisplayServer.get_name() != "Windows" or not OS.has_feature("template_release") or expected != "__OUT__" or data_root != expected.path_join("roaming") or ProjectSettings.globalize_path("user://").replace("\\\\","/").simplify_path().trim_suffix("/") != data_root.path_join("__PROFILE__") or DirAccess.dir_exists_absolute("user://formal-saves"):
        quit(2)
        return
'''.replace("    ","\t").replace("__OUT__",out.as_posix()).replace("__PROFILE__",PROFILE)+code[end:]
    point='\tplayer.state_changed.connect(observe_state)'
    require(code.count(point)==1,"Unexpected start")
    code=code.replace(point,'''\troot.size = Vector2i(1280,960)
    await process_frame
'''.replace("    ","\t")+point)
    marker='\t\t\taccepted[pc] = receipt.get("status")'
    require(code.count(marker)==1,"Missing receipt")
    code=code.replace(marker,marker+'''
            if pc in [1000,33780]:
                _observe_frame(pc)'''.replace("    ","\t"))
    line_point='\t\t\t\tplayer._advance()\n\t\t\t"choice":'
    require(code.count(line_point)==1,"Missing line advance")
    code=code.replace(line_point,'''                if _line_targets.get(reference.get("step"),"") == reference.get("scene") and not _frames.has(reference.step):
                    await _observe_line(reference)
'''.replace("    ","\t")+line_point)
    final='\tquit(0 if ok else 9)'
    require(code.count(final)==1,"Unknown result")
    code=code.replace(final,'''\tawait RenderingServer.frame_post_draw
    var checks := {"anchor": next_anchor, "extra":extra_count==1, "exited":target_left,
        "lines":target_lines==275, "negative":negative_passed==7, "natural":verified.has("natural"),
        "no_missing":missing.is_empty(),"old_history":checked==lines and checked>0,
        "new_text":changed>0, "frame_1000":_frames.get(1000,false), "frame_33780":_frames.get(33780,false),
        "rating":player.all_ages_enabled(), "size":root.size==Vector2i(1280,960)}
    for pc in [960,1000,33740,33780]:
        checks["step_"+str(pc)] = accepted.get(pc)=="ot_stage_approx_complete"
    for target in _line_targets:
        checks[target] = _frames.get(target,false)
    ok = ok and not checks.values().has(false)
    var report := FileAccess.open(expected.path_join("result.json"), FileAccess.WRITE)
    report.store_line(JSON.stringify({"ok":ok,"checks":checks,"size":[root.size.x,root.size.y],"action":accepted,
        "lines":target_lines,"logs":checked,"updated":changed,"negative":negative_passed,"missing":missing}))
    report.close()
    quit(0 if ok else 9)

var _frames := {}
const _line_targets := {"line-30":FocusScene,"line-114":FocusScene,"line-129":FocusScene,"line-455":FocusScene,"line-741":FocusScene,"line-9":"s01_03b.sob","line-14":"s01_03b.sob"}
func _observe_line(reference:Dictionary) -> void:
    for i in 4:
        await process_frame
    await RenderingServer.frame_post_draw
    var key: String = reference.step
    var picture := root.get_texture().get_image()
    var stable: bool = player._reference(player.current_state()) == reference and player._dialogue.is_visible_in_tree()
    var prefix := "ot03a-" if reference.scene == FocusScene else "ot03b-"
    _frames[key] = stable and picture!=null and not picture.is_empty() and picture.save_png(OS.get_environment("A1_OUT").path_join(prefix+key+".png"))==OK
    log_event("observed_line",{"reference":reference,"stable":stable,"scope":scope()})

func _observe_frame(pc:int) -> void:
    await RenderingServer.frame_post_draw
    var picture := root.get_texture().get_image()
    _frames[pc] = picture!=null and not picture.is_empty() and picture.save_png(OS.get_environment("A1_OUT").path_join("ot03a-"+str(pc)+".png"))==OK
'''.replace("    ","\t"))
    require('FileAccess.get_sha256(seed) != EXPECTED_SEED[name]' in code and 'FileAccess.file_exists(to)' in code, "Seed protection missing")
    (out/"executed.gd").write_text(code,encoding="utf-8",newline="\n")
    save(out/"adaptation.json",{"owner_source":digest(out/"original.gd"),"executable_probe":digest(out/"executed.gd"),"profile":PROFILE,
        "changes":["private release profile guard","1280x960","still evidence @1000 and @33780","dialogue stills 03A 30/114/129/455/741 and 03B 9/14","assertion report"]})
