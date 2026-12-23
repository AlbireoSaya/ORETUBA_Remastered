"""第66批日和子眼角实测端点。每一行指向最近的原生实采列与原图标定位置。"""
from edge_delta66 import *
from ghost_cohorts import stream
from cheek_pairs import matrix
# name, visible side, desired x, low y, high y, comparison ticks
SITES=[
    ("画右发夹下",1,[1336,1338,1340,1342,1344,1345,1346,1348,1350,1353,1356,1358],321,376),
    ("画右内眦",1,[1214,1217,1220,1223,1225,1227,1230,1232,1236,1240],331,420),
    ("画左外眦",0,[1018,1024,1027,1029,1032,1035,1037,1040,1041,1044,1046,1049,1052,1056,1058],374,459),
    ("大幅画左外眦",0,[992,995,998,1000,1002,1005,1008,1011,1013,1015,1018,1020,1023],394,469)]
TARGETS={"hiy_c05l":([0,1,2],[46,50,51,67,68]),"hiy_c11l":([0,1,2],[46,51,52,65]),
         "hiy_c05x":([3],[46,52,65]),"hiy_c08x":([3],[46,52,65])}
def runs(mask,y,screen):
    p=np.diff(np.r_[0,mask.astype(int),0])
    return [[round(float(y[i]),2),round(float(y[j-1]),2),int(screen[i]),int(screen[j-1])]for i,j in zip(np.where(p==1)[0],np.where(p==-1)[0])]
def fmt(values):return "，".join(f"{v[0]}–{v[1]}"for v in values)
def run(create):
    c,_,sig=signed('blinkwide66')
    need(sig=="39faceed3768d0bf8f36470df90652184cc3dcab10f19e3fa448e08ba2e8f421","矩阵")
    h=R.parent;proof=h/"eye_natural_sight/fix/trial66.json"
    sight=read(proof)
    need(sight['confirmed']and sight['pin']==digest(h/'eyes_audit/scope-trial66r/manifest.json'),"原目击版本")
    expected={q["id"]:set()for p in sight['pages']for q in p['findings']}
    for page in sight['pages']:
        for finding in page['findings']:expected[finding["id"]].update(finding["frames"])
    text=[["图号","位置","帧","投影原x","实际源x","实际屏x","源y暗笔133","源y近白","源y暗笔120","屏幕y范围"]]
    records_out=[]
    for name,(sites,frames)in TARGETS.items():
        k="portrait:"+name
        need(set(frames)-{46}<=expected[k],"无目击时间")
        for n in sites:
            region,side,xx,y1,y2=SITES[n]
            i=next(j for j in range(2)if face_side(c,k,j)==side)
            geom=c.profiles[k]["facial"]["eyes"][i]
            layers=matrix(c,k,i,geom)
            for frame in frames:
                m=layers[frame-46]
                x,y,g,l,t,sx,sy=m
                iv=np.flatnonzero((y>=y1)&(y<=y2))
                need(iv.size>0,"区域不在实采内")
                for nominal in xx:
                    j=int(np.argmin(abs(x-nominal)))
                    need(abs(x[j]-nominal)<=.51/sx,"横向区域在窗外")
                    crop=g[iv,j]
                    luminance=(crop[:,1].astype(float)*2+crop[:,2])/3
                    sections={str(p):runs(luminance<p,y[iv],iv+t) for p in (98,120,133)}
                    white=runs(crop.min(1)>228,y[iv],iv+t)
                    row={"id":k,"phase":frame,"site":region,"side":side,"nominal":nominal,
                         "source_x":round(float(x[j]),2),"screen_x":int(l+j),"screen_y":[int(iv.min()+t),int(iv.max()+t)],
                         "guide":geom["rect"],"shade":sections,"white":white,
                         "line":c.records[k][frame][0],"anchor":c.records[k][frame][1]["eyes"]["anchors"][i]}
                    records_out.append(row)
                    text.append([k,region,frame,nominal,row["source_x"],row["screen_x"],fmt(sections["133"]),fmt(white),fmt(sections["120"]),f"{row['screen_y'][0]}–{row['screen_y'][1]}"])
    tsv="\ufeff"+"\r\n".join("\t".join(map(str,row))for row in text)+"\r\n"
    result={"observer":digest(proof),"pin":sight["pin"],"matrix":sig,"script":digest(HERE/"corner_delta66.py"),"n":len(records_out),
            "definition":"投影原x按标定源画幅给定，实际屏幕每帧选最近实采列，源y从该帧屏幕行中心反投。横向不插值。暗笔为(2G+B)/3分别小于98、120、133，近白要求三个通道均高于228。数值定位不自动识别睫毛或发束。每段前两值为源y，后两值为屏幕y，均含首尾。46是本轮实采原睁参照。",
            "outputs":{"日和子眼角.tsv":save(DEST/"日和子眼角.tsv",tsv,create),"corners.jsonl":save(DEST/"corners.jsonl",stream(records_out),create)}}
    print(save(DEST/"corners.receipt.json",encode(result,True)+"\n",create),len(records_out))
if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--create",action="store_true")
    run(a.parse_args().create)
