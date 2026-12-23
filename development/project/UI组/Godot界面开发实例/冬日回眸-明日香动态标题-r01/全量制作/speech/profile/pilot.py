"""Rebuild the 19-item integration fixture in scratch only."""
from hiy import first
from sources import *

def main():
    data=first()
    path=SP/"special/priority.v2.json"
    assert digest(path)=="eb1c34376e218c0e03ab8429119cb14b74ab93734d7c5fa2685b4946fbd5c563"
    extra=load(path)
    assert len(extra)==13 and not set(data)&set(extra)
    data.update(extra)
    for ident,t in data.items():
        k=ident.split(":")[-1]
        assert ROWS[k]["eligible"]
        if t.get("donor"):assert ROWS[k]["character_id"]==ROWS[t["donor"].split(":")[-1]]["character_id"]
    target=TEMP/"trial19.json"
    put(target,compact(data)+"\n")
    print(len(data),digest(target))
if __name__=="__main__":main()
