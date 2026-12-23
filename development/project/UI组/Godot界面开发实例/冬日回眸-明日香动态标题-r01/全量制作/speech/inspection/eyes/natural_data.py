"""将自然眨眼批次独有的 details.naturaleyes 对接已冻结的通用测量器。只在当前分析进程作名称映射。"""
import argparse,re
from audit import H,read,need
import sequence,transitions

def data(label,check):
    need(re.fullmatch(r"blink[0-9]{2}[a-z]?",label),"批次名")
    src=H/"release"/label
    need(set(read(src/"actual.json")["case"].split(","))=={"landmarks","naturaleyes","target"},"非自然批")
    path=src/"probe.json"
    def read_natural(p):
        result=read(p)
        if p==path:
            need(set(result["details"])=={"naturaleyes"},"自然取景记录有歧义")
            return {**result,"details":{"landmarks":result["details"]["naturaleyes"]}}
        return result
    saved=sequence.read
    try:
        sequence.read=read_natural
        transitions.run(label,True,check)
    finally:
        sequence.read=saved

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("label")
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    data(a.label,a.check)
