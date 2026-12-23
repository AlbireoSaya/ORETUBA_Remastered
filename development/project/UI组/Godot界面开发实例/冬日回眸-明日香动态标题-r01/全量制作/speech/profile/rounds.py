"""Adjust only verified rounded apertures or original exposed teeth."""
from trace import *
def eased(z):
    t=np.clip(z,0,1)
    return t*t*(3-2*t)
def cit(p,lift):
    r=dict(p)
    x=np.linspace(*p["x"],len(p["upper"]))
    gate=eased((x-478)/13)*eased((587-x)/12)
    r.update(lift=lift,rest=.62 if lift==1 else .74,carry=1.,
             top=pack(np.array(p["upper"])-13.2),
             bottom=pack(np.array(p["lower"])+4),
             gate=pack(gate),gate_width=.04)
    return r
if __name__=="__main__":
    data=load(TEMP/"bbffde852e2afc36a91c5c882402f5d243a06463915ebde99e55497f77cb919a.json")
    for lift,name in [(1.,"cit-lock"),(.70,"cit-seven")]:
        target=TEMP/(name+".json")
        put(target,compact({"portrait:cit01h":cit(data["portrait:cit01h"],lift)})+"\n")
        print(name,digest(target))
