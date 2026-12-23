"""Normalize the standalone probe indentation without altering either test adapter."""
from pathlib import Path
import argparse
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import diagnose as d
from diagnose import r,offline,p,ADAPTER

OLD=d.DIAG
NEW=OLD.replace('\t','    ').replace('var animated := node.get_node_or_null(^"MotionPortrait")','var animated: CanvasItem = node.get_node_or_null(^"MotionPortrait") as CanvasItem').replace("var visible_body :=","var visible_body: bool =")
def payload(direct):
    pins=r.read(offline.L/"seals/actors.json")["files"]
    offline.STAGE=r.I/"actors/r02dev/project"
    assert len(pins)==39 and all(r.sha(offline.STAGE/k)==v["sha256"] for k,v in pins.items())
    items=d.generate(direct)
    earlier=r.read(r.TMP/("r07" if direct else "r06")/"diagnostic/delta.json")
    assert earlier["overlay"]=={k:p.sha(v)for k,v in items.items()}
    assert items[p.HELPER]==OLD.encode() and "\t" not in NEW
    assert p.parser.parse(NEW).data=="start"
    items[p.HELPER]=NEW.encode()
    return items

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--seal",action="store_true")
    store=ap.parse_args().seal
    sys.path.insert(0,str(p.F/"release"))
    from motion_pack import diagnostic
    for direct,label in [(False,"r08"),(True,"r09")]:
        overlay=payload(direct)
        path=r.TMP/label/"diagnostic/Wingless.pck"
        if store:
            assert diagnostic("streaming",label,overlay,parent=offline.L/"Wingless.pck",parent_sha256=offline.BASE)==path
        result=r.read(path.with_name("delta.json"))
        assert result["pck"]==r.sha(path) and result["base"]==offline.BASE and result["diagnostic"] and not result["publishable"]
        assert result["overlay"]=={k:p.sha(v)for k,v in overlay.items()}
        print(label,result["pck"],result["bytes"])
