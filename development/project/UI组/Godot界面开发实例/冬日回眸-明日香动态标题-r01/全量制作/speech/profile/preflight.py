"""Build a stage-only 562-ID test input from actual high-definition source measurements."""
from borrow import *
def main():
    subset=[k for k in ORDER if ROWS[k]["character_id"] in ("asu","hiy")]
    data={}
    for k in subset:
        data[k],_=trace(k)
    manual(data)
    q=connect(data)
    assert all(not v["white"] for v in q.values())
    table={"portrait:"+k:r for k,r in data.items()}
    table.update(first())
    specific=SP/"special/priority.v3.json"
    assert digest(specific)=="addd5e1a3101d2d50c282a04b5ab7e4f82a983e6ae83a6d67c1671c4de05278d"
    table.update(load(specific))
    for k,v in table.items():
        r=ROWS[k[9:]]
        x,y,w,h=r["facial"]["mouth"]["rect"]
        assert abs(np.mean(v["x"])-x-w*.5)<w*.5
        assert all(a<=b for a,b in zip(v["upper"],v["lower"]))
        if v.get("donor"):assert table[v["donor"]]["kind"]=="cavity"
    assert len(table)==562
    out=TEMP/"trial562.json"
    put(out,compact(table)+"\n")
    print(len(table),digest(out))
if __name__=="__main__":main()
