"""按原任务拆开美咲路线影片，给每次可见开始、结束和停止操作分别留证据位置。"""
from pathlib import Path
import hashlib
import json
import re
import sys

here = Path(__file__).resolve().parent
root = next(p for p in here.parents if (p/"Galgame.md").is_file())
corpus = root/"临时/ISSUE-20261011-02/four-source-preservation-20261025-01/OTV-original"
path = here/"原版录制路线.json"
start_path = here.parent/"本篇开场原片定位-r01/原版开场与录像匹配.json"
contract_path = here.parents[2]/"影片演出/影片合同-r01.json"
def read(path):
    return json.loads(path.read_text(encoding="utf8"))
def digest(b):
    return hashlib.sha256(b).hexdigest()
route = read(path)
op = read(start_path)
end = read(contract_path)["entries"]["otv.misaki.ed"]["media"]
fields = re.compile(rb'(?m)^\s*:([A-Za-z]+)\s+(-?\d+)\b')
blocks = re.compile(rb'(?m)^\s*\[(Task\d+)\][ \t]*\r?\n\s*\{([^{}]+?)\}')
table = []
for seq,cp in enumerate(route["scene_checkpoints"],1):
    name = cp["scene"]
    data = (corpus/name).read_bytes()
    assert digest(data)==route["source_file_sha256"][name]
    for m in blocks.finditer(data):
        task = m[1].decode("ascii")
        body = m[2]
        action = re.search(rb'(?m)^\s*:Tasktype\s+"(MoviePlay|MovieStop)"',body)
        if not action:
            continue
        pars = {k.decode():int(v) for k,v in fields.findall(body)}
        key = pars.get("Movie")
        member = None
        if name=="S01_01":
            filename = op["story"]["movies"][str(key)]
            member = {"name":filename,"original_sha256":op["source_movies"][filename]["sha256"]}
        elif key is not None:
            assert key==end["original_use"]["cue"] and task==end["site"].split(":")[0]
            member = {"name":end["original_use"]["name"],"use_id":end["use_id"],"original_sha256":end["raw_sha256"]}
        # Bind from the opening bracket. Whitespace before a task can vary between decoders.
        start = data.index(b"["+m[1]+b"]",m.start(),m.end())
        table.append({"visit":seq,"scene":name,"task":task,"source_bracket_byte":start,
                      "original_block_sha256":digest(data[start:m.end()]),"operation":action[1].decode(),
                      "fields":pars,"media":member,"recording_id":None,
                      **({"observed_first_av_s":None,"observed_last_av_s":None} if member else
                         {"observed_stop_effect_s":None})})
assert [(r["task"],r["fields"].get("Movie")) for r in table]==[("Task180",10),("Task200",1),("Task6360",7),("Task6390",None)]
out = {"inputs":{p.relative_to(root).as_posix():digest(p.read_bytes()) for p in (path,start_path,contract_path)},
       "source_only":True,"route_gate":{"scene":route["gate"]["scene"],"task":route["gate"]["task"],
       "source_flag":"asu_pts","operator":"<","threshold":4,"witness_score":route["score_at_J2"],
       "target":route["gate"]["chosen_scene"]},"movie_operations":table}
# Cross-check the comparison as written against the retail task, not the translated route description.
src=(corpus/route["gate"]["scene"]).read_bytes()
gate=next(m[2] for m in blocks.finditer(src) if m[1].decode()==route["gate"]["task"])
assert re.search(rb':FlagName\s+"asu_pts"',gate) and re.search(rb':Operator\s+"<"',gate) and re.search(rb':Param\s+4\b',gate)
dest=here/"逐影片录制定位.json"
if "--write" in sys.argv:
    with dest.open("x",encoding="utf8") as f:
        json.dump(out,f,ensure_ascii=False,indent=2)
        f.write("\n")
else:
    assert read(dest)==out
print(len(table),digest(dest.read_bytes()))
