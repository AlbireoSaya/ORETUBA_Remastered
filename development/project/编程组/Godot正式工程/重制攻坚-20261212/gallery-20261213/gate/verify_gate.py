"""Read HF2 and the local original SOB sources. No save files are opened."""
from pathlib import Path
import hashlib, json, re, struct

root = Path(__file__).resolve().parents[7]
assert (root/"AGENTS.md").is_file()
d = Path("E:/Wingless-20261213-HF2/formal_data")
b = root/"临时/翼重制攻坚-20261212/D4/pack/r05/project"
f = b/"formal"
od = root/"工程/我们没有翅膀/解包/SCRIPT"

def read(p):
    return p.read_text(encoding="utf-8-sig")

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def j(p):
    return json.loads(read(p))

def code(p):
    raw = p.read_bytes()
    assert raw[:4] == b"SOB0"
    return raw[struct.unpack_from("<I", raw, 4)[0] + 16:]

def words(data, offset):
    return struct.unpack_from("<III", data, offset)

def check_fields(data, flags, name):
    # Semantic global operands, not timestamps, texture sizes, raw ids or line numbers.
    refs = re.findall(r'"(?:global|index|flag|G_nonzero|G_is_zero|completion|old_global|G_flag|read_index)"\s*:\s*(\d+)\b|"ref":\s*\[0,\s*(\d+)\]', data)
    assert not {int(a or b) for a, b in refs} & flags, name

def main():
    assert sha(f/"session.gd") == "6b8c1fd90a36fb468eefaf1f0614ad1ea95e8a9632b2c3b7b4d70a667d8ce43a"
    gallery = code(od/"gallery.sob")
    assert sha(od/"gallery.sob") == "94e616ddf24c293a4cb9aa0bbb4ce2b5d4e693e258af4d11cf9d88ea20e169b8"
    raw = read(f/"ot_gallery_replay_table.gd").splitlines()[2]
    table = json.loads(raw[raw.index("[{"):])
    assert len(table) == 14 and table[-1]["G_flag"] == 681
    flags = {row["G_flag"] for row in table[:-1]}
    scenes = {row["scene"] for row in table}
    chapter = {}
    for p in (d/"执行稿/r07/scenes").glob("OT-*.json"):
        s = read(p)
        check_fields(s, flags, p.name)
        sc = json.loads(s)["scene"]
        if sc in scenes:
            chapter[sc] = p
    for p in (d/"流程图").glob("*.jsonl"):
        check_fields(read(p), flags, p.name)
    cg = j(d/"presentation-ot-cg-writes-v1.json")
    assert {x["flag"] for x in cg["declarations"]} == set(range(13,368))
    assert {x["args"]["flag"] for x in cg["writes"]} <= set(range(13,368))
    for name in ["presentation-ot-source-state-v1", "presentation-ot-cg-state-only-v1",
                 "presentation-ot-stage-spans-v1","presentation-ot-stage-cg-spans-v1",
                 "presentation-ot-stage-v1","presentation-ot-stage-entry-v1","route-controls.candidate"]:
        check_fields(read(d/(name+".json")),flags,name)
    age = j(d/"age-rating-r01.json")
    cards = j(d/"gallery-catalog/index.json")
    old = {x["scene"]:x for x in cards["recalls"] if x["source"]=="OT"}
    assert len(old)==13 and len(cards["recalls"])==26
    assert not age["all_ages_recall_entries"] and len(age["recall_entries"])==26
    assert not any(g[0]=="ot_flags" and g[1] in flags for x in cards["pictures"] for g in x["gates"])
    prefix = {x["scene"]:x["gallery_slot"]["unlock_flag"] for x in j(d/"replay-prefix-plan.candidate.json")["rows"]}
    print("scene\tflag\tgallery_read_pc\tpointer\tstore_pc\tprotected_tail\tlast_line\tterminal\toriginal_readers")
    originals = {p.stem:code(p) for p in od.glob("s0*.sob")}
    for row in table:
        scene, flag, ret = row["scene"], row["G_flag"], row["return"]
        assert sha(od/scene) == row["child_source_sha256"] and sha(chapter[scene]) == row["scene_sha256"]
        c = code(od/scene)
        op, ptr, _ = words(gallery,row["G_flag_read_pc"])
        assert op==32 and struct.unpack_from("<I",c,ret["ret_pc"])[0]==1
        assert words(c, ret["ret_pc"]+4)==(31,1,ptr)
        assert c.count(struct.pack("<III",31,1,ptr))==1
        readers = [n for n,q in originals.items() if struct.pack("<II",32,ptr) in q]
        script = j(chapter[scene])
        assert script["entry"] == row["entry"]["baseline_entry"]
        lines = [x["id"] for x in script["steps"] if x["kind"]=="line"]
        last = script["steps"][-1]
        assert lines[-1] == ret["last_line"] and last["id"]==ret["terminal_step"]
        if row["entry"]["mode"] == "source_replay_prefix_candidate":
            assert prefix[scene]==flag
        restricted = age["scenes"].get("OT:"+scene,{}).get("ranges",[])
        protected = [line for line in lines if any(line in item["steps"] for item in restricted)]
        if flag==681:
            assert not restricted and scene not in old and len(lines)==24
            assert [row["page"],row["index"],row["H699_action"]]==[1,1,20]
            assert last["args"]["variants"][0]["writes"]==[{"index":681,"slot":0,"offset":5728,"value":1}]
            assert last["args"]["variants"][1]["writes"]==[]
        else:
            assert old[scene]["gates"]==[["ot_flags",flag]] and protected
            assert not last.get("source_state",{}).get("staged_writes")
            if flag==457:
                assert last["resolver"]=="ot.original_guard_slice" and last["args"]["dispatch_start"]==26216
                assert all(x["pc"]!=26204 for x in last["args"]["program"])
            else:
                assert last["kind"]=="jump"
        print(scene,flag,row["G_flag_read_pc"],ptr,ret["ret_pc"]+4,protected[-1] if protected else "-",lines[-1],last["id"],",".join(sorted(readers)),sep="\t")
if __name__=="__main__":
    main()
