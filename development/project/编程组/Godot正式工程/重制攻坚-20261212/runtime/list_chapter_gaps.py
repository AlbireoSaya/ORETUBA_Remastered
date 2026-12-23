"""Reproduce missing-original media inventory from an isolated real Godot run."""
from pathlib import Path
import re,json,csv,sys
H=Path(__file__).resolve().parent
ROOT=H.parents[5]
BASE=ROOT/"成品/我们没有翅膀_Godot试玩/formal_data"
T=ROOT/"临时/翼重制攻坚-20261212/runtime"
def inventory(log):
    out=[]
    for raw in log.read_text("utf-8-sig").splitlines():
        if not raw.startswith("ISSUE "):continue
        _,node,entry=raw.split(" ",2)
        if not entry.startswith("{"):continue
        body=json.loads(entry)
        pic=body.get("picture",{})
        files=pic.get("files",{})
        known=files.keys()=={"main"}
        parts=[]
        for part,uri in files.items():
            tail=uri.removeprefix("res://media/")
            loc="media" if (BASE/"media"/tail).is_file() else "image-library/objects" if (BASE/"image-library/objects"/tail).is_file() else "物理缺件"
            if loc!="image-library/objects":known=False
            parts.append((part,uri,loc))
        for part,uri,loc in parts:
            out.append(["runtime" if known else "另派",node,pic.get("scene"),part,uri,loc,body.get("reason")])
    return out
if __name__=="__main__":
    log=T/"light/test-3upiqmfa/test.log"
    out=inventory(log)
    name=sys.argv[1] if len(sys.argv)>1 else "缺件首轮"
    with (T/(name+".tsv")).open("w",encoding="utf-8-sig",newline="") as f:
        dest=csv.writer(f,delimiter="\t")
        dest.writerow(["负责","章节","实场","部件","旧引用","物理位置","错误"])
        dest.writerows(out)
    print(len(out),len({r[1] for r in out}),len({r[1] for r in out if r[0]=="另派"}))
