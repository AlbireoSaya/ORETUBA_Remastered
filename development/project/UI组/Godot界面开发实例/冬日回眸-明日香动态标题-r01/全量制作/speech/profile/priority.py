"""Probe configuration agreed with the renderer owner before the full sweep."""
from sources import *
def main():
    data=load(TEMP/"trial19.json")
    for k,t in data.items():
        if k in ("portrait:bok01","portrait:bok01b"):
            t.update(depth=[274.5,322.5],donor_band=[.052,.868,.145,.86])
        if t.get("donor")=="portrait:ban01c":
            t.update(depth=[433.5,339.5])
    dest=TEMP/"trial19b.json"
    put(dest,compact(data)+"\n")
    print(len(data),digest(dest))
if __name__=="__main__":main()
