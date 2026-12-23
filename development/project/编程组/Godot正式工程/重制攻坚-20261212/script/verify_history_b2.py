"""Isolated, headless RC01 history projection and wrong-input tests."""
from book import *
import subprocess

probe = '''extends SceneTree
const M := preload("res://formal/manuscript.gd")
const F := preload("res://formal/script_text_format.gd")
func _initialize() -> void:
    var ref := {"source":"OT","scene":"s01_01a.sob","step":"line-17"}
    var row := M.lookup(ref)
    var prior: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://old.json"))
    var old := {"manuscript_id":prior.id,"text":prior.text,"speaker":prior.speaker}
    var expected := {"text":row.text,"speaker":row.speaker}
    var tests := {}
    tests["old_id"] = M.saved_matches(ref,old,row)
    tests["now"] = M.saved_matches(ref,expected,row)
    tests["history"] = F.history_line(ref,old)==expected and row.text.contains("僕(boku)")
    tests["metadata"] = F.slot_metadata({"source_reference":ref,"line":prior.text}).line == row.text
    for key: String in ["manuscript_id","speaker","text"]:
        var bad := old.duplicate()
        bad[key] += "x"
        tests["reject_"+key] = not M.saved_matches(ref,bad,row) and F.history_line(ref,bad).is_empty()
    for key: String in ["step","scene","source"]:
        var other := ref.duplicate()
        other[key] += "x"
        tests["reject_"+key] = not M.saved_matches(other,old,row)
    tests["reject_adjacent"] = F.history_line({"source":"OT","scene":"s01_01a.sob","step":"line-18"},old).is_empty()
    old.erase("manuscript_id")
    tests["history_without_id"] = F.history_line(ref,old)==expected
    tests["old_is_not_generic_legacy"] = not M.legacy_matches(row, old.text,old.speaker)
    M.apply_line(old,row)
    tests["projected_body"] = old.text==row.text and old.speaker==row.speaker and old.manuscript_id==row.id
    var slot := FileAccess.get_file_as_bytes("res://quick.a.save")
    var split := 12+slot.decode_u32(4)
    var metadata: Dictionary = bytes_to_var(slot.slice(12,split))
    var compressed := slot.slice(split)
    var hash := HashingContext.new()
    hash.start(HashingContext.HASH_SHA256)
    hash.update(compressed)
    tests["real_slot_wire"] = slot.decode_u32(0)==0x57534602 and hash.finish()==metadata.hash
    tests["real_slot_metadata"] = metadata.line==prior.text and F.slot_metadata(metadata).line==row.text
    var payload: Dictionary = bytes_to_var(compressed.decompress(metadata.decoded_bytes,FileAccess.COMPRESSION_ZSTD))
    var exact := find_previous(payload.bookmark,prior.text)
    tests["real_slot_event_id"] = exact.get("manuscript_id")==row.id and M.saved_matches(ref,exact,row)
    var wrong := exact.duplicate()
    wrong["text"] = prior.text+" "
    tests["real_slot_tamper"] = not M.saved_matches(ref,wrong,row)
    var hits := 0
    for block: Dictionary in payload.history.rows.blocks:
        var frames: Array = bytes_to_var(block.bytes.decompress(block.decoded_bytes,FileAccess.COMPRESSION_ZSTD))
        for frame: Dictionary in frames:
            if frame.get("step")=="line-17" and frame.get("text")==prior.text:
                hits += 1
                tests["real_slot_frame"] = F.history_line(ref,frame)==expected
    tests["real_slot_frame_once"] = hits==1
    print("TEST_RC01=",JSON.stringify(tests))
    quit(0 if not tests.values().has(false) else 1)

func find_previous(node: Variant, text: String) -> Dictionary:
    if node is Dictionary:
        if node.has("manuscript_id") and node.get("text")==text:
            return node
        return find_previous(node.values(),text)
    if node is Array:
        for item: Variant in node:
            var found := find_previous(item,text)
            if not found.is_empty():
                return found
    return {}
'''


def run():
    base=OUT/'history'
    project=base/'project'
    rt=HERE.parent/'runtime/project/formal'
    files=[rt/'manuscript.gd',rt/'script_text_format.gd',HERE/'project/formal/manuscript_pin.gd',
           BATCH/'baseline/project/formal/data_paths.gd']
    for p in files:
        put(project/'formal'/p.name,p.read_bytes())
    put(project/'project.godot','config_version=5\n[application]\nconfig/name="B2HistoryProbe"\n')
    put(project/'test.gd',probe)
    prior=load(BATCH/'script'/PRODUCT.relative_to(OUT)/'scenes/ot/s01_01a.json')['steps']['line-17']
    put(project/'old.json',compact(prior))
    # release2's isolated candidate save. Never look up the user's own profile.
    slot=OUT.parent/'release/tests/seed-a/release-1280x960/roaming/Wingless/Candidate-20261212/formal-saves/quick.a.save'
    put(project/'quick.a.save',slot.read_bytes())
    home=base/'userdata'
    home.mkdir(parents=True,exist_ok=True)
    engine=WORK/'编程组/Godot正式工程/六源统合/Godot/Godot_v4.7.2-stable_win64.exe'
    proc=subprocess.run([str(engine),'--headless','--audio-driver','Dummy','--path',str(project),
                         '--user-data-dir',str(home),'--log-file',str(base/'engine.log'),'--script','res://test.gd',
                         '--','--formal-data-root='+PRODUCT.parent.as_posix()],
                        cwd=base,env=dict(os.environ,APPDATA=str(home),LOCALAPPDATA=str(home)),
                        creationflags=subprocess.CREATE_NO_WINDOW,timeout=35)
    log=read(base/'engine.log')
    print(log[-1800:])
    ensure(proc.returncode==0 and 'ERROR' not in log and 'TEST_RC01=' in log,'probe',proc.returncode)
    tests=json.loads(log.split('TEST_RC01=')[1].splitlines()[0])
    ensure(len(tests)==20 and all(tests.values()),tests)
    put(OUT/'RC01历史投影.json',compact(dict(tests=tests,source={p.name:sha(p.read_bytes()) for p in files},
                                          prior=sha(prior['text']),slot=sha(slot.read_bytes()))))


if __name__=='__main__':
    run()
