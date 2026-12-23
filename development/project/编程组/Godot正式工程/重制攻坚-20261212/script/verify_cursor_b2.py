"""Headless RC01 to B2 repagination using the isolated real RC01 bookmark and old/new pagers."""
from book import *
import subprocess

PROBE = '''extends SceneTree
const A := preload("res://original.gd")
const B := preload("res://dialogue/h12_pages.gd")
const M := preload("res://formal/manuscript.gd")
func _initialize() -> void:
    var slot := FileAccess.get_file_as_bytes("res://quick.a.save")
    var split := 12 + slot.decode_u32(4)
    var metadata: Dictionary = bytes_to_var(slot.slice(12, split))
    var payload: Dictionary = bytes_to_var(slot.slice(split).decompress(metadata.decoded_bytes, FileAccess.COMPRESSION_ZSTD))
    var mark: Dictionary = payload.bookmark
    var snapshot := mark.duplicate(true)
    var old: Dictionary = mark.runtime.event
    var prior: String = old.text
    var current := old.duplicate(true)
    var data := M.lookup(mark.runtime.reference)
    M.apply_line(current, data)
    var delta: int = current.text.length() - prior.length()
    var label := RichTextLabel.new()
    root.add_child(label)
    await process_frame
    var total := 0
    var second := 0
    var reset := 0
    var merged := 0
    var faults := []
    var report := []
    for family in ["汇文正楷","宋体","黑体"]:
        for px in [24,28,32,36,40]:
            for spacing in [4,10,15,22]:
                var cfg := {"font_family":family,"text_size":px,"line_spacing":spacing}
                var a := A.new()
                a.attach(label,null)
                a.style(cfg,false)
                a.begin(prior)
                var b := B.new()
                b.attach(label,null)
                b.style(cfg,false)
                var first := mark.merged({"h12_cursor":0},true)
                b.begin(current.text,M.restore_cursor(first,current,0))
                if b.cursor()!=0:
                    faults.append(["first",cfg])
                total += 1
                if not a.turn_readable():
                    continue
                second += 1
                var offset: int = a.cursor()
                var old_page := mark.merged({"h12_cursor":offset},true)
                b.begin(current.text,offset)
                if b.page_count()>1 and b.cursor()==0:
                    reset += 1
                var mapped := M.restore_cursor(old_page,current,offset)
                b.begin(current.text,mapped)
                if b.page_count()==1:
                    merged += 1
                if mapped!=offset+delta or (b.page_count()>1 and b.cursor()==0) or b.cursor()>mapped or b.full()!=current.text:
                    faults.append(["second",cfg,offset,mapped,b.cursor()])
                var actual: int = b.cursor()
                var same := old_page.duplicate(true)
                same.runtime.event = current
                same.h12_cursor = actual
                var again := M.restore_cursor(same,current,actual)
                b.begin(current.text,again)
                if again!=actual or b.cursor()!=actual:
                    faults.append(["second_reopen",cfg])
                report.append([family,px,spacing,offset,mapped,b.cursor(),b.page_count()])
    var test := mark.merged({"h12_cursor":59},true)
    var unrelated := M.line("OT","s01_01a.sob","line-15")
    var other := current.duplicate(true)
    M.apply_line(other,unrelated)
    for field: String in ["text","speaker","manuscript_id","kind"]:
        var forged := test.duplicate(true)
        forged.runtime.event[field] += "!"
        if M.restore_cursor(forged,current,59)!=59:
            faults.append(["forged",field])
        var next := current.duplicate(true)
        next[field] += "!"
        if M.restore_cursor(test,next,59)!=59:
            faults.append(["next",field])
    for field: String in ["step","scene","source"]:
        var forged := test.duplicate(true)
        forged.runtime.reference[field] += "!"
        if M.restore_cursor(forged,current,59)!=59:
            faults.append(["reference",field])
    if M.restore_cursor(test,other,59)!=59 or M.restore_cursor(test,current,64)!=64 or M.restore_cursor(mark,current,59)!=59:
        faults.append("unrelated_or_double")
    var start := prior.find("ぼく")
    for n in [start-1,start,start+1,start+2,prior.length(),prior.length()+1]:
        var expected: int = n if n<=start or n>prior.length() else (start if n==start+1 else n+delta)
        if M.restore_cursor(mark.merged({"h12_cursor":n},true),current,n)!=expected:
            faults.append(["boundary",n])
    if mark!=snapshot or delta!=5 or total!=60 or second!=24:
        faults.append("bookmark_or_denominator")
    print("CURSOR=",JSON.stringify({"settings":total,"old_second":second,"reset_unmapped":reset,"pages":report,"merged_to_one":merged,"faults":faults}))
    quit(0 if faults.is_empty() else 1)
'''


def run():
    base=OUT/'r03'
    project=base/'project'
    fonts=OUT.parent/'type/r02'
    rt=HERE.parent/'runtime/project/formal'
    engine=WORK/'编程组/Godot正式工程/六源统合/Godot/Godot_v4.7.2-stable_win64.exe'
    copies={rt/'manuscript.gd':'formal/manuscript.gd',HERE/'project/formal/manuscript_pin.gd':'formal/manuscript_pin.gd',
            BATCH/'baseline/project/formal/data_paths.gd':'formal/data_paths.gd',
            HERE.parent/'core/project/dialogue/h12_pages.gd':'dialogue/h12_pages.gd',
            OUT.parent/'type/original.gd':'original.gd',OUT/'history/project/quick.a.save':'quick.a.save'}
    for p in (fonts/'formal/ui').glob('*'):
        copies[p]=p.relative_to(fonts).as_posix()
    for p,name in copies.items():
        put(project/name,p.read_bytes())
    for folder in ('assets','.godot/imported'):
        for p in (fonts/folder).glob('huiwen*'):
            target=project/p.relative_to(fonts)
            target.parent.mkdir(parents=True,exist_ok=True)
            if not target.exists():
                target.hardlink_to(p)
            ensure(target.samefile(p),'只读字体来源变化')
    put(project/'project.godot','config_version=5\n[application]\nconfig/name="CursorB2"\n')
    put(project/'test.gd',PROBE)
    home=base/'userdata'
    home.mkdir(parents=True,exist_ok=True)
    proc=subprocess.run([str(engine),'--headless','--audio-driver','Dummy','--path',str(project),
                         '--user-data-dir',str(home),'--log-file',str(base/'engine.log'),'--script','res://test.gd',
                         '--','--formal-data-root='+PRODUCT.parent.as_posix()],
                        cwd=base,env=dict(os.environ,APPDATA=str(home),LOCALAPPDATA=str(home)),
                        creationflags=subprocess.CREATE_NO_WINDOW,timeout=30)
    log=read(base/'engine.log')
    print(log[-2000:])
    ensure(proc.returncode==0 and 'ERROR' not in log and 'CURSOR=' in log,'probe',proc.returncode)
    report=json.loads(log.split('CURSOR=')[1].splitlines()[0])
    report['sha256']={name:sha(source.read_bytes()) for source,name in copies.items()}
    put(base/'分页映射.json',compact(report))


if __name__=='__main__':
    run()
