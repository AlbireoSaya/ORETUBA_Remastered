"""从固定路线见证和 PSV 原脚本重建美咲线录制用表。在项目根目录运行。"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import re

root = Path.cwd()
corpus = root/"临时/ISSUE-20261011-02/four-source-preservation-20261025-01/OTV-original"
evidence = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/otv-20261121")
scope_file = evidence/"route-coverage-r01/data/route-scope.json"
choice_file = evidence/"source-control-choices-full-r01/choice-factory-r01.json"

def digest(data):
    return hashlib.sha256(data).hexdigest()

def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

scope = load(scope_file)
fresh = scope["public_prefix"]["fresh_control"]
witness = fresh["one_shortest_control_witness"]
choices = load(choice_file)
choice_sites = {(v["scene"],v["task"]):v for v in choices["source_choices"]}
controls = {(v["scene"],v["node"]):v for v in fresh["controls_on_paths_to_M"]}
buffers = {}

def block(scene, task):
    if scene not in buffers:
        buffers[scene] = (corpus/scene).read_bytes()
        assert digest(buffers[scene]) == scope["original_sources"][scene]["sha256"]
    data = buffers[scene]
    assert digest(data) == task["source_sha256"]
    body = data[task["byte_start"]:task["byte_end"]]
    text = body.decode("cp932")
    assert "["+task["task"]+"]" in text and '"'+task["kind"]+'"' in text
    return body, text

def checkpoint(scene, task, target):
    body,text = block(scene,task)
    if target is None:
        assert task["kind"] == "End"
    else:
        declared = re.findall(r'^\s*:NextScene\s+"([^"]+)"', text, re.MULTILINE)
        assert declared == [target], (scene,target,declared)
    return {"scene":scene,"task":task["task"],"byte_start":task["byte_start"],"byte_end":task["byte_end"],"block_sha256":digest(body),"target":target}

menu = []
checkpoints = []
score = next(v["value"] for v in scope["root_state"]["banks"] if v["domain"]=="save" and v["name"]=="asu_pts")
assert not any(v["kind"]=="FlagOperation" and v["field_data"]["FlagName"]["value"]=="asu_pts" for v in choices["flag_consumers"])
for visit in witness:
    scene, target = visit["from"],visit["to"]
    if checkpoints:
        assert checkpoints[-1]["target"]==scene
    for kind,node,ordinal,_ in visit["controls"]:
        if kind!="choice":
            continue
        task=controls[scene,node]
        original=choice_sites[scene,task["task"]]
        body,text=block(scene,task)
        assert original["start"]==task["byte_start"] and original["end"]==task["byte_end"]
        labels=[]
        for option in original["field_data"]["options"]:
            number=option["ordinal"]
            field=re.search(rf'^\s*:AnswerMessageNumber{number}\s+([^\r\n]*)',text,re.MULTILINE)
            label,caption=next(csv.reader([field.group(1)],skipinitialspace=True))
            assert label==option["destination_label"] and digest(caption.encode("cp932"))==option["answer_text_local_sha256"]
            labels.append({"position":number+1,"text":caption,"tag":label,"flag":option["flag"]})
        pick=labels[ordinal]
        if pick["flag"] and pick["flag"][0]=="asu_pts":
            assert pick["flag"][1:]==["+","1"]
            score+=1
        menu.append({"step":len(menu)+1,"scene":scene,"task":task["task"],"byte":task["byte_start"],"next_scene":target,"position":ordinal+1,"text":pick["text"],"asu_pts_after":score,"options":labels})
    op,node,_,_=visit["controls"][-1]
    assert op=="next_scene"
    checkpoints.append(checkpoint(scene,controls[scene,node],target))

assert checkpoints[0]["scene"]==scope["root_state"]["starts"]["0"]
assert checkpoints[-1]["target"]=="M01_01" and 0<=score<4
assert scope["root_state"]["starts"]["1"]=="P03_01A"
normal={row["scene"]:row["normal"] for row in scope["M"]["routes"]}
scene="M01_01"
visited=set()
while scene is not None:
    assert scene not in visited
    visited.add(scene)
    terminal,=normal[scene]["terminal"]
    target=terminal["target"]
    checkpoints.append(checkpoint(scene,terminal,target))
    scene=target
assert visited==set(scope["M"]["members"]) and checkpoints[-1]["task"]=="Task490"
pins={p.name:digest(p.read_bytes()) for p in [scope_file,choice_file]}
report={"evidence":"original-source control witness, natural capture still pending","initial_globals":fresh["initial_gate_globals"],"source_inputs":pins,"start":witness[0]["from"],"score_at_J2":score,"menus":menu,"scene_checkpoints":checkpoints,"source_file_sha256":{s:digest(buf) for s,buf in sorted(buffers.items())}}

# A voice number confined to one retail scene can identify audio retrospectively.
# The occurrence must still be heard on the actual visit before assigning a video time.
from collections import defaultdict
voice_field = re.compile(rb'(?m)^[ \t]*:Voice[ \t]+(\d+)\b')
task_header = re.compile(rb'(?m)^[ \t]*\[(Task\d+)\][ \t]*\r?$')
task_fields = re.compile(rb'(?m)^[ \t]*:Tasktype[ \t]+"Message"[ \t]*(?://[^\r\n]*)?\r?$')
say_field = re.compile(rb'(?m)^[ \t]*:Message[ \t]+"([^"\r\n]+)"')
in_scene = defaultdict(set)
text_scene=defaultdict(set)
for scene,pin in scope["original_sources"].items():
    buf=buffers[scene] if scene in buffers else (corpus/scene).read_bytes()
    assert digest(buf)==pin["sha256"]
    for number in set(voice_field.findall(buf)):
        in_scene[int(number)].add(scene)
    for words in set(say_field.findall(buf)):
        text_scene[words].add(scene)
for entry in checkpoints:
    scene=entry["scene"]
    buf=buffers[scene]
    headers=list(task_header.finditer(buf))
    assert headers,scene
    candidate=None
    text_candidate=None
    for i,header in enumerate(headers):
        end=headers[i+1].start() if i+1<len(headers) else len(buf)
        raw=buf[header.start():end]
        voice=voice_field.search(raw)
        words=say_field.search(raw)
        if not (words and task_fields.search(raw)) or raw.count(b':Tasktype')!=1:
            continue
        if text_candidate is None and len(words[1].decode('cp932').strip())>=8 and text_scene[words[1]]=={scene}:
            text_candidate={"message_task":header[1].decode("ascii"),"message_byte":header.start()+words.start(),"text":words[1].decode("cp932"),"observed_video_time":None}
        if not voice or in_scene[int(voice[1])]!={scene}:
            continue
        candidate={"message_task":header[1].decode("ascii"),"message_byte":header.start()+words.start(),"voice_id":int(voice[1]),"voice_field_byte":header.start()+voice.start(),"text":words[1].decode("cp932"),"observed_video_time":None}
        break
    entry["scene_specific_voice_candidate"]=candidate
    if candidate is None:
        entry["scene_specific_caption_candidate"]=text_candidate

report["opening_movies"]={"scene":"S01_01","normal":[["Task180","Poem.usm"],["Task200","OP01.usm"]],"observed_video_time":None}
report["gate"]={"scene":"S01_14I","task":"Task2280","asu_pts":score,"threshold":4,"chosen_scene":"S01_14J2"}
report["ending_actions"]=scope["M"]["ending_actions"]
# Bind opening marker and gate back to the retained originals and the route witness.
gate_visit=next(v for v in witness if v["from"]=="S01_14I")
gate_node,=[entry[1] for entry in gate_visit["controls"] if entry[0]=="save_switch"]
gate=controls["S01_14I",gate_node]
assert gate["task"]=="Task2280" and gate_visit["to"]=="S01_14J2"
original_gate,=[v for v in choices["flag_consumers"] if v["scene"]=="S01_14I" and v["task"]=="Task2280"]
assert original_gate["field_data"]["FlagName"]["value"]=="asu_pts" and original_gate["field_data"]["Operator"]["value"]=="<" and original_gate["field_data"]["Param"]["value"]=="4"
report["gate"]["block_sha256"]=digest(block("S01_14I",gate)[0])
assert len(menu)==18 and len(checkpoints)==216 and score==2
args=argparse.ArgumentParser()
args.add_argument("--write",action="store_true")
output=Path(__file__).resolve().parent/"原版录制路线.json"
if args.parse_args().write:
    with output.open("x",encoding="utf-8") as f:
        json.dump(report,f,ensure_ascii=False,indent=2)
        f.write("\n")
else:
    assert load(output)==report
print(len(menu),len(checkpoints),score,digest(output.read_bytes()))
