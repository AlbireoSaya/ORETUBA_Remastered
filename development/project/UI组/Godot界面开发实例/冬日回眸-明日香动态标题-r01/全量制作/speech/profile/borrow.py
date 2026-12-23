"""Select a measured, same-person painted mouth. No inter-actor fallbacks."""
from trace import *
from functools import lru_cache

# Manually reviewed open drawings with measurable internal penumbra. Multiple
# candidates retain the orientation of close-ups and alternate costumes.
CHOICE={
    "ai":"ai_01b ai_02b ai_03n ai_04n ai_05n ai_06n",
    "aki":"aki01b aki02b aki03b aki04b",
    "ari":"ari01k",
    "asu":"asu01b asu02b asu03f asu04f asu05b asu07b asu08b asu_a18x asu_b03x asu_c07x asu_d07x asu_g03x",
    "cit":"cit01a",
    "eri":"eri02k eri03k",
    "har":"har01j har02j",
    "hiy":"hiy01h hiy02c hiy03b hiy04b hiy05b hiy06b hiy07c hiy_c03x hiy_e24x",
    "kakeru":"kaa01a kaa02a kab01b kab02b",
    "kan":"kan01",
    "kaz":"kaz01b kaz02b kaz03b kaz04f kaz06b",
    "kin":"kin01b kin02h kin03h",
    "kob":"kob01m kob02m kob03m kob04m kob05m kob06m kob07h kob08m",
    "kur":"kur01g kur02g kur03g extra_pre_kur01g",
    "mas":"mas01a mas02a",
    "min":"min01k",
    "mis":"mis01n mis02n mis03b mis04b",
    "mit":"mit01b",
    "miy":"miy01b miy02b miy03b miy04f miy05f miy07b",
    "nar":"nar01c nar02c nar03h nar04h nar05c nar06c",
    "pon":"pon01e",
    "pur":"pur01c",
    "sak":"sak01a sak02a",
    "ten":"ten01c ten02b",
    "y0301":"y0301b",
    "yuu":"yuu01h yuu02h yuu03h",
}
def choose(k,target):
    actor=ROWS[k]["character_id"]
    if actor not in CHOICE:
        assert actor in ("men","kyo","saw")
        return ""
    options=CHOICE[actor].split()
    if target.get("donor"):
        ref=target["donor"].split(":")[-1]
        assert ref in options
        return ref
    pose=ROWS[k]["pose_id"]
    s=ROWS[k]["registration"]["transform"][0]
    def score(j):
        rid=ROWS[j]
        scale=rid["registration"]["transform"][0]
        # Exact angle and camera take precedence over an unrelated shot.
        return (7*(pose[:5]==rid["pose_id"][:5])+4*(pose==rid["pose_id"])
             +2*(ROWS[k]["camera"]==rid["camera"])+1.3*(ROWS[k]["source"]==rid["source"])
             -abs(np.log(s/scale)))
    return max(options,key=score)
def field(k,p):
    (x0,y0),a=get(k)
    def samples(band,n=101,m=49):
        x=np.linspace(*band[:2],n)
        f=np.linspace(*band[2:],m)[:,None]
        p0=np.linspace(0,1,len(p["upper"]))
        u=np.interp(x,p0,p["upper"])
        d=np.interp(x,p0,p["lower"])
        ys=u+(d-u)*f
        xs=x*(p["x"][1]-p["x"][0])+p["x"][0]
        rgb=sample(a,xs-x0,ys-y0)
        return xs,ys,rgb
    u0,u1=.155,.845
    v0,v1=(.39,.79) if k=="kyo01b" or int(TAG[k]["dental"]) else (.18,.775)
    for i in range(12):
        xs,ys,col=samples([u0,u1,v0,v1])
        r,g,b,alpha=np.moveaxis(col,2,0)
        bad=(g>194)|(alpha<254)|((r-g<15)&(b>165))
        if not bad.any():break
        bad_y,bad_x=np.where(bad)
        if np.max(bad_x)<24:u0+=.04
        elif np.min(bad_x)>76:u1-=.04
        elif np.mean(bad_y)<20:v0+=.04
        else:v1-=.04
        if u1-u0<.35 or v1-v0<.235:break
    # The darkest internal source sample is used for the side recess. Exclude
    # the black contour and any bright enamel before selecting a colour.
    xs0,ys0,rgb=samples([.065,.935,max(v0*.78,.13),.75])
    r,g,b,_=np.moveaxis(rgb,2,0)
    score=np.abs(r-110)*.58+np.abs(g-34)+np.abs(b-44)*.25+np.maximum(0,30-(r-g))*1.8
    i,j=np.unravel_index(np.argmin(score),score.shape)
    depth=pack([xs0[j],ys0[i,j]])
    return dict(donor="portrait:"+k,donor_band=pack([u0,u1,v0,v1]),depth=depth),dict(
            white=int(bad.sum()),bright=round(float(col[:,:,1].max()),2),
            depth_rgb=pack(rgb[i,j,:3]),shape=[round(u1-u0,3),round(v1-v0,3)])

def connect(data):
    sources={}
    meta={}
    for k,v in data.items():
        if v["kind"]=="cavity":continue
        ref=choose(k,v)
        if not ref:
            v["donor"]=""
            continue
        assert ref in data and data[ref]["kind"]=="cavity" and ROWS[ref]["character_id"]==ROWS[k]["character_id"]
        if ref not in sources:
            sources[ref],meta[ref]=field(ref,data[ref])
        v.update(sources[ref])
    return meta

if __name__=="__main__":
    data=load(TEMP/"pretrace.json")
    manual(data)
    quality=connect(data)
    put(TEMP/"donor-diagnostics.json",compact(quality))
    for k,v in quality.items():
        if v["white"] or v["bright"]>=184 or v["depth_rgb"][1]>75:print(k,v)
    print("painted sources",len(quality))
