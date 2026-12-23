"""两张日和子发夹下的原画列、实采列精确回查。"""
from delta69 import *
def main(create):
    root=read(DEST/"summary.json")
    need(pin(DEST,root["hashes"])==root["hashes"],"同位差量表")
    c=Real("blinkwide69")
    need(c.identity==root["sources"]["capture"],"实采原图来源更换")
    keys=["portrait:hiy_c05l","portrait:hiy_c11l"];phases=(50,51,66,67)
    q={(r["id"],r["x"],r["frame"]):r for r in records(DEST/"columns.jsonl")if r["id"]in keys and r["region"]=="画右发夹下"}
    out=[["图号","原图x","原图暗段","时相","实际x","实采屏幕x","68暗段","69暗段","是否变化"]]
    fmt=lambda cells:"，".join(f"{v[0]}–{v[1]}" for v in cells)
    native=[]
    with Native(c)as arc:
        for key in keys:
            x,y=np.meshgrid(np.arange(1334,1359),np.arange(320,381))
            rgb,valid=arc.sample(key,x,y)
            need(valid.all(),"非不透明笔画")
            value=(rgb[:,:,1]*2+rgb[:,:,2])/3
            for col in range(1334,1359):
                track=runs(value[:,col-1334]<133,y[:,0],y[:,0])
                native.append({"id":key,"x":col,"ranges":[[int(v[0]),int(v[1])]for v in track]})
                for f in phases:
                    a=q[key,col,f]
                    out.append([key,col,fmt(track),f,a["source_x"],a["screen_x"],fmt(a["before"]["dark"]),fmt(a["after"]["dark"]),"有"if a["before"]["dark"]!=a["after"]["dark"]else"无"])
        proof=arc.inputs
    need(len(out)==201,"范围")
    r={"measure":digest(DEST/"summary.json"),"scripts":pin(HERE,["hair69.py","line_capture.py"]),"native":proof,"records":native,
       "note":"仅比较 x1334–1358、y320–380。原图为整列未变形的源像素；实际x按实采帧投影，允许多对一。低于133的连续深色墨迹含发、睫和边缘抗锯齿，重叠处不能单凭明度将其单独分离。触及380的值在指定窗内未见真正底端。",
       "tsv":save(DEST/"发夹下原笔分段.tsv",tsv(out),create)}
    print(save(DEST/"hair69.json",encode(r,True)+"\n",create),len(out)-1)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create",action="store_true")
    main(p.parse_args().create)
