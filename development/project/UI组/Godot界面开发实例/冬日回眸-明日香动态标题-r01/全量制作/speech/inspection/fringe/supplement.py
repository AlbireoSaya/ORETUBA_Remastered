"""Dedicated measurements for the two eyes with no samples in the fixed mask of trial 09."""
import numpy as np
import window_check as w

TRIAL = 9
SIGNED_REPORT = "461ea1e4b9628c37e416a47441953d653acbccff43eb25cde2f1fb8b1ebc72c2"


def sample():
    report = w.FT/"windows-09"
    assert w.sha(report/"manifest.json")==SIGNED_REPORT
    state = w.read(report/"manifest.json")
    assert w.sha(report/"result.jsonl")==state["result"]
    assert w.sha(w.FI/"window_check.py")==state["reader"]
    empty = {(d["n"],d["actor"],d["eye"]) for d in w.records(report/"result.jsonl") if not d["zone"]}
    assert empty=={(67,0,1),(197,0,1)}
    root,probe,block,shots,manifest = w.signed(TRIAL)
    assert all(state[key]==value for key,value in manifest.items())
    assert w.guard_result(root)==state["guard"]
    cases = {s["n"]:s for s in shots if s["n"] in (67,197)}
    assert set(cases)=={67,197}
    changes = {z["n"]:z for z in w.layered(2) if w.key(z) in empty}
    print("n phase region samples old_changed new_changed old_to_new_changed")
    for n,q in sorted(cases.items()):
        row,card,base,run = w.report(n)
        assert w.guard_result(run)==state["originals"][run.name]["guard"]
        assert q["id"]==row["id"] and q["sha256"]==row["sha256"] and not q["failures"]
        assert q["frames"]["high"]["reuse"] and q["frames"]["high"]["rgb"]==base["frames"]["high"]["rgb"]
        high = w.pixels(n,"high")
        assert w.stamp(high.astype(np.uint8))==q["frames"]["high"]["rgb"]
        eye = w.Eye(card,0,1,"high")
        axis = eye.e
        left,top,right,bottom = row["windows"][0]["eyes"][1]
        sl = np.s_[top:bottom,left:right]
        yy,xx = np.mgrid[top:bottom,left:right]
        x,y = eye.local(np.c_[xx.ravel()+.5,yy.ravel()+.5]).T
        original = high[sl].reshape(-1,3)
        for tag in ("half","shut"):
            old = w.pixels(n,tag)
            assert w.stamp(old.astype(np.uint8))==base["frames"][tag]["rgb"]
            current = w.sampler(root,probe,row,q,high.astype(np.uint8),old,tag)(0,sl).reshape(-1,3)
            previous = old[sl].reshape(-1,3)

            def measure(mask):
                assert mask.any()
                def moved(a,b):
                    return int(np.sum(mask&(np.abs(a-b).max(1)>2)))
                return [int(mask.sum()),moved(original,previous),moved(original,current),moved(previous,current)]

            if n==197:
                u,v = np.array(changes[n]["right"]).T
                line = np.interp(y,u,v)
                strip = (y>=6)&(y<=50)&(x>line+1.5)&(x<line+9.5)
                result = measure(strip)
                print(n,tag,"hair",*result)
                assert result[2]==0
            else:
                knots = axis["knots"][10:15]
                floors = [a[2] for a in axis["line"][10:15]]
                revised = [changes[n]["lower"].get(str(i),v) for i,v in enumerate(floors,10)]
                before = np.interp(x,knots,floors)
                after = np.interp(x,knots,revised)
                between = (x>knots[0])&(x<knots[-1])
                fill = between&(y>before+1.5)&(y<after-1.5)
                chin = between&(y>after+1.5)&(y<before-1.5)
                result = measure(fill)
                print(n,tag,"gap",*result)
                print(n,tag,"cheek",*measure(chin))
                if tag=="shut":
                    assert result[2]>result[1]


if __name__=="__main__":
    sample()
