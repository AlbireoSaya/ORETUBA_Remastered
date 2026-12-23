"""Bind original OTR s03c_01d2 waits and assets without changing the r07 tree."""
from pathlib import Path
import csv, hashlib, json, struct
HERE = Path(__file__).resolve().parent
WORK = HERE.parents[3]
ROOT = WORK.parents[1]
BASE = ROOT / "成品/我们没有翅膀_Godot试玩/formal_data"
OUT = ROOT / "临时/翼重制攻坚-20261212/runtime/sidecars/formal_data"
SRC = ROOT / "工程/我们没有翅膀R/亜衣线资源"
PROOF = ROOT / "临时/全剧情重译资料-20261211-r01/04_原脚本与旧译索引/OTR/亚衣线独立对照/s03c_01d2_原版指令记录.json"
TABLE = WORK / "资源组/修正/全剧情重译-20261212/说明/R01/拒绝支22次显示.tsv"
SCENE = "s03c_01d2.tob"
DONOR = "otr-donors/" + SCENE
SOURCE_SHA = "4288593096d2fae9e3913436c4f50a8a79a691b71f120cc8af8546653aa2abd3"

def sha(buf):
    return hashlib.sha256(buf).hexdigest()

def load(path):
    return json.loads(path.read_bytes())

def dump(path, value):
    path.parent.mkdir(exist_ok=True, parents=True)
    raw = (json.dumps(value,ensure_ascii=False,separators=(",",":"))+"\n").encode()
    path.write_bytes(raw)
    return sha(raw)

def logical_bytes(raw):
    i=0
    while raw[i:i+4] == b"OggS":
        assert raw[i+4] == 0
        segments=raw[i+26]
        size=sum(raw[i+27:i+27+segments])
        eos=raw[i+5] & 4
        i+=27+segments+size
        if eos:
            assert len(raw)-i in (0,14)
            return raw[:i]
    raise ValueError("unterminated original voice or music")

def compile_plan():
    raw=(BASE/DONOR).read_bytes()
    proof=load(PROOF)
    assert sha(raw)==SOURCE_SHA==proof["source_sha256"]
    assert proof["structural_complete"] and len(proof["records"])==103
    records={r["start"]:r for r in proof["records"]}
    for item in records.values():
        assert sha(raw[item['start']:item['end']]) == item["raw_sha256"]
    plan, rows, files, text = [],[],{},{}
    def asset(item, key, path, kind, pc):
        buf = (SRC/path).read_bytes()
        geometry = {}
        if kind == "audio":
            buf = logical_bytes(buf)
        else:
            assert buf.startswith(b"\x89PNG\r\n\x1a\n")
            width,height = struct.unpack(">II",buf[16:24])
            geometry = {"native_size":[width,height],"raster_size":[width,height]}
        digest=sha(buf)
        relative=f"media/{digest[:2]}/{digest}"+(".ogg" if kind=="audio" else ".png")
        if (BASE/relative).exists():
            assert sha((BASE/relative).read_bytes()) == digest
        else:
            (OUT/relative).parent.mkdir(exist_ok=True, parents=True)
            (OUT/relative).write_bytes(buf)
        files[relative]=digest
        ref={"source":"OTR","scene":SCENE,"asset_key":"OTR:"+key.lower(),"site":SCENE+"@"+str(pc)}
        rows.append({"status":"staged","reason":"exact_original","reference":dict(ref,step_id=item["id"]),
                     "scope_status":"selected","geometry":geometry,"kind":kind,"operation":"file",
                     "runtime_binding":None,"files":{"main":"res://"+relative}})
        item["voice" if item["kind"]=="line" else "media"]=ref
        return geometry
    def op(pc, code, command, args=None, wait="none"):
        origin=records[pc]
        assert origin["opcode"]==code
        item={"id":"d2:"+str(pc),"kind":"action","origin":{"system":"OTR","locator":SCENE,
              "site":{"coordinate":"TOB_FILE","offset":pc,"sha256":origin["raw_sha256"]}},
              "command":command,"args":args or {},"wait":wait}
        plan.append(item)
        return item
    def flag(pc, word):
        raw=bytes.fromhex(records[pc]["items"][0]["data_hex"])
        assert raw[:10]==bytes.fromhex("14001f00000001000000") and raw[14:30]==bytes.fromhex("0100000000000000000f000108000000")
        assert struct.unpack_from("<II",raw,30)==(word,0)
        op(pc,4,"otr.refusal_write",{"word":str(word)})
    def picture(pc,code,transition,op_transition,ms):
        name=records[pc]["items"][0]["text"].split("\\")[-1].split(".")[0]
        item=op(pc,code,"background.prepare",{"canvas":[800,600]})
        asset(item,"pic.lpk:"+name+".elg","图像/PIC/"+name+".png","image",pc)
        op(transition,op_transition,"transition.cross",{"duration_ms":ms},"complete")
    def actor(pc,code):
        name=records[pc]["items"][1]["text"].split("\\")[-1].split(".")[0]
        item=op(pc,code,"stage.sprite_show",{"canvas":[800,600],"slot":"0"})
        w,h=asset(item,"chr.lpk:"+name+".elg","图像/CHR/"+name+".png","image",pc)["native_size"]
        item["args"]["rect"]=[(800-w)//2,600-h,w,h]
    with TABLE.open(encoding="utf-8-sig",newline="") as file:
        lines=list(csv.DictReader(file,delimiter="\t"))
    assert len(lines)==22
    for num,row in enumerate(lines,1):
        at,display,wait,after=[int(row[k]) for k in ("literal","op12","op16","resume")]
        assert int(row["index"])==num and int(row["seq"])==num+1
        assert records[display]["opcode"]==12 and records[display]["items"][0]["value"]==num
        assert records[display]["end"]==wait and records[wait]["opcode"]==16 and records[wait]["end"]==after
        assert raw[at:display].rstrip(b"\0").decode("cp932")==row["jp"]
        arm=None
        assert row["op25"] or not (row["voice"] or row["speaker_jp"])
        if row["op25"]:
            arm=int(row["op25"])
            assert records[arm]["opcode"]==25 and records[arm]["end"]==at
            assert [item["text"] for item in records[arm]["items"]]==[row["speaker_jp"],row["voice"]]
        sid="site-line-"+str(wait)
        pin={"seq":num+1,"site":f"FILE:{at}:{num}","pc":wait,"resume":after, "voice":row["voice"]}
        text[sid]=pin
        if wait==2140:
            plan.extend([{"sealed":"native-2077"},{"sealed":sid}])
        else:
            line={"kind":"line","id":sid,"origin":{"system":"OTR","locator":SCENE,
                  "site":{"start":wait,"end":after,"sha256":records[wait]["raw_sha256"]}},
                  "otr_refusal":pin}
            if row["voice"]:
                line["voice_request"]=row["voice"]
                asset(line,"voice.lpk:"+row["voice"]+".ogg","语音/"+row["voice"].lower()+".ogg","audio",arm)
            if arm==3690 and row["voice"]=="AI_1142":
                assert records[3669]["opcode"]==28
                line["otr_refusal_font"]=records[3669]["items"][0]["value"]
            plan.append(line)
        if after==1405:
            op(1405,115,"audio.voice_stop")
            flag(1423,180)
            picture(1475,35,1533,93,500)
        elif after==1914:
            op(1914,115,"audio.voice_stop")
            flag(1932,179)
            picture(1984,35,2042,93,500)
        elif after==2332:
            op(2332,115,"audio.voice_stop")
            picture(2350,35,2407,94,500)
        elif after==2809:
            actor(2809,103)
        elif after==3545:
            op(3545,116,"audio.bgm_stop")
            actor(3587,73)
            op(3636,81,"stage.wait",{"duration_ms":100},"complete")
        elif after==3765:
            op(3765,85,"stage.sprite_remove",{"slot":"0"},"complete")
        elif after==3834:
            op(3834,115,"audio.voice_stop")
            picture(3852,102,3903,91,300)
            asset(op(3920,119,"audio.se_play",{"channel":0}),"se.lpk:SE809.ogg","音效/SE809.ogg","audio",3920)
            op(3952,116,"audio.bgm_stop")
            op(3982,98,"stage.fade",{"direction":"out","duration_ms":1200},"complete")
            op(4017,117,"audio.bgm_stop")
            flag(4069,577)
    assert len(text)==22 and sum(m.get("kind")=="line" for m in plan)==21
    assert plan[0]["id"]=="site-line-1393"
    assert records[4069]["opcode"]==4 and records[4121]["items"][1]["text"]=="S03C_01E"
    for index in ("presentation-media-index.json","presentation-media-index-visual-v2.json"):
        meta=next(row for row in load(BASE/index)["scenes"] if row["source"]=="OTR" and row["scene"]==SCENE)
        stored=load(BASE/meta["file"])
        assert len(stored)==2 and [z["reference"]["step_id"] for z in stored]==["native-2077","site-line-2140"]
        files[meta["file"]]=dump(OUT/meta["file"],stored+rows)
    pinned=dump(OUT/"otr-refusal-r01.json",{"schema":"wingless-otr-refusal/1","scene":SCENE,
        "source":SOURCE_SHA,"donor":DONOR,"files":files,"plan":plan,"waits":text})
    (HERE/"project/formal/otr_refusal_pin.gd").write_text('extends RefCounted\nconst SHA := "'+pinned+'"\n',encoding="utf-8",newline="\n")
    print(pinned, "waits",len(text),"media",len(rows),"files",len(files))
if __name__ == "__main__":
    compile_plan()
