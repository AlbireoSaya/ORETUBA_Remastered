"""从正在追加的 R 原录中，核对已落盘的原生 PTS 与同版脚本正文。"""
from pathlib import Path
import hashlib
import json
import runpy
import sys
from PIL import Image, ImageDraw

root=Path.cwd()
base=root/"临时/FIVE-SEM-20261128-godot-cues"
src=root/"工程/我们没有翅膀R/语料/R版SCRIPT"
bundles=root/"临时/r-full-scene-bundles-20261028-01/bundles"
out=Path(__file__).resolve().parent
def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))
def sha(data):
    return hashlib.sha256(data).hexdigest()

frame_tool=base/"otr-chapter2-pictures-r01/analyze_chapter2.py"
tools=runpy.run_path(str(frame_tool))
graph_path=base/"otr-route-scene-index-r03/candidate-route-graph-r03.json"
graph=read(graph_path)["nodes"]
corpus={p.stem:p.read_bytes() for p in src.glob("*.tob")}
assert len(corpus)==418
samples=[
    (24000,"s02_06h","いささか頼りなげに"),
    (24200,"s02_07a2","不思議な現象もあったものです"),
    (24600,"s02_07b","ご丁寧に参考サイトのリンクとかも"),
    (24960,"s02_08a","駆りたてろ"),
    (25200,"s02_09a","当番組の構成作家"),
    (25440,"s02_09a","微妙にケチくさい"),
    (25920,"s02_09b","それで伝票番号"),
    (26100,"s02_09b","んじゃあ始めるよ"),
]
def occurrences(phrase):
    result=[]
    for scene,raw in corpus.items():
        i=raw.find(phrase)
        while i>=0:
            result.append((scene,i))
            i=raw.find(phrase,i+1)
    return result

def original_records(scene):
    pin=read(bundles/scene/"records.json")
    assert pin["source_sha256"]==sha(corpus[scene])==graph[scene]["source_tob_sha256"]
    return pin["records"]

def match_body(scene,offset,needle):
    raw=corpus[scene]
    records=original_records(scene)
    for before,after in zip(records,records[1:]):
        lo,hi=before["end"],after["start"]
        if lo<=offset and offset+len(needle)<=hi:
            return {"offset":offset,"range":[lo,hi],"text":raw[lo:hi].decode("cp932"),
                    "preceding_record":[before["start"],before["opcode"]],"source_sha256":sha(raw)}
    raise ValueError("not in a dialogue span")

def exits(scene):
    raw=corpus[scene]
    edges=[]
    for cmd in original_records(scene):
        if cmd["opcode"]!=8:
            continue
        for value in cmd["items"]:
            name=value["text"].lower()
            if name not in graph:
                continue
            assert sha(raw[cmd["start"]:cmd["end"]])==cmd["raw_sha256"]
            edges.append({"byte":cmd["start"],"condition":cmd["condition"]["kind"],"destination":name})
    return edges

movie=tools["MOVIE"]
before_size=movie.stat().st_size
proof=[]
sheet=Image.new("RGB",(800,190*len(samples)),"black")
for index,(second,scene,snippet) in enumerate(samples):
    short=snippet.encode("cp932")
    hit,=occurrences(short)
    assert hit[0]==scene
    body=match_body(scene,hit[1],short)
    rgb,pts=tools["frame_at"](second*1000)
    assert pts==second*1000
    proof.append({"seek_seconds":second,"video_pts_ms":pts,"scene":scene,"visible_substring":snippet,
                  "original_body":body,"rgb24_800x600_sha256":sha(rgb.tobytes())})
    top=index*190
    sheet.paste(Image.fromarray(rgb).crop((0,416,800,586)),(0,top+20))
    ImageDraw.Draw(sheet).text((6,top+3),f"{pts/1000:.3f}s   {scene.upper()}  TOB byte {hit[1]}",fill="white")
assert movie.stat().st_size>=before_size
visited=list(dict.fromkeys(s for _,s,_ in samples))
edges={s:exits(s) for s in visited}
for first,second in zip(visited,visited[1:]):
    assert second in [e["destination"] for e in edges[first]]
assert [(e["destination"],e["condition"]) for e in edges["s02_06h"][-2:]]==[("s02_07a1","expression"),("s02_07a2","always")]
resume=read(base/"otr-route-scene-index-r04-b06/resume-state-r06.json")
previous_cursor=resume["last_interval_s"][1]
assert previous_cursor==24947 and any(s[0]<previous_cursor for s in samples if s[1]=="s02_07a2")
commands=original_records("s02_09c")
menu,=[v for v in commands if v["opcode"]==13 and v["start"]==15815]
options=[x["text"] for x in menu["items"] if x["text"]]
next_menu={"scene":"s02_09c","byte":menu["start"],"options":options,"planned_one_based":1}
for branch in ["s02_09d1","s02_09d2"]:
    cmd=next(v for v in original_records(branch) if v["opcode"]==25)
    body=match_body(branch,cmd["end"],corpus[branch][cmd["end"]:cmd["end"]+4])
    next_menu[branch]=body
data={"movie":movie.relative_to(root).as_posix(),"frame_extractor_sha256":sha(frame_tool.read_bytes()),
      "route_graph_sha256":sha(graph_path.read_bytes()),"previous_audio_cursor_s":previous_cursor,
      "dialogue_observations":proof,"source_scene_exits":edges,"upcoming_choice_source_only":next_menu}
target=out/"原录场次.json"
if "--write" in sys.argv:
    with target.open("x",encoding="utf-8") as f:
        json.dump(data,f,ensure_ascii=False,indent=2)
        f.write("\n")
    with (out/"八处原录字幕.jpg").open("xb") as f:
        sheet.save(f,format="JPEG",quality=86)
else:
    assert read(target)==data
print(len(proof),visited,sha(target.read_bytes()))
