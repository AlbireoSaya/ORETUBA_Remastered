"""Per-portrait face extraction, from calibrated seeds to original HD ink."""
from inspect_faces import *
from lip_marks import MARKS,LOCKED,SMILING,manual

IDS=json.loads((HERE/"face_references.json").read_text("utf8"))

# Reference numbers below were checked in the aligned head views, in image left/right order.
# A matching face never authorizes a matching mouth, which is measured separately below.
CLOSED={
 1,9,11,12,22,24,28,33,35,38,42,48,56,62,65,67,71,79,
 81,86,89,96,100,103,111,114,125,128,134,137,146,149,155,159,
 161,167,171,174,180,187,200+1,216,226,228,230,240,242,244,253,258,267,
 272,290,293,314,318,325,336,343,353,362,370,371,381,384,392,395,398,399,
 411,422,425,440,446,448,450,454,456,457,461,471,479,
 491,492,499,500,504,513,514,518,519,527,528,532,535,550,565,569,579,583,591,595,
 603,612,613,614,617,623,624,625,633,634,635,639,640,647,652,653,657,659,
 670,675,679,683,686,694,702,705,
}
SYMBOL={
 34,36,49,50,147,151,152,166,169,176,182,196,198,210,212,214,256,270,283,303,321,380,
 394,408,419,431,444,474,485,486,487,488,502,516,530,542,546,557,562,572,575,585,587,
 589,597,599,601,615,626,636,637,641,648,649,663,664,667,673,674,682,703,
}
NARROW={
 3,6,7,14,20,53,55,74,77,92,98,106,109,118,121,126,130,132,133,143,154,
 163,177,178,197,199,211,213,246,248,255,262,269,276,282,291,297,302,310,316,
 317,319,326,339,346,352,355,364,387,401,406,412,416,434,435,436,437,441,
 463,464,465,466,469,472,483,490,507,522,539,547,548,554,561,563,576,588,600,
 654,660,697,704,706,
}
WINK={175:0,379:0,393:1,449:1,453:1}
FINE={"ban","bok","chi","chi2","dai","kaa","kab","lr","lr2","mar","kur","kyo","men","men2","mit","sak","sak2","ten","ten2","y03"}
# Closed lashes, stylized white eyes and glasses have different eligibility.
# A narrow-looking line cannot be used as a closed donor if the white is exposed.
SYMBOL.update({155,167,448,454,688,692})
CLOSED.difference_update(SYMBOL)
CLOSED.update({687})
NARROW.update({150,451,452,669,676,681,684})
# Tested against the visible rim or the same actor's closed-pose painting.
FINE_ENABLED={
    148,153,156,157,158,160,162,164,165,168,
    313,315,320,322,323,327,328,329,330,443,
    445,447,455,458,459,475,476,477,531,533,656,658,661,662,
    668,672,677,678,680,
}
# These eyes have a different aperture from the family's standard eye window.
SPECIAL_SPANS={
    148:((55,58,82,82),(108,29,159,54)),
    156:((55,55,86,82),(108,25,157,54)),
    157:((63,42,104,57),(135,40,198,56)),
    158:((62,42,105,57),(138,40,200,56)),
    168:((76,57,123,82),(159,60,209,95)),
    443:(None,(123,46,178,74)),
    445:((58,48,110,62),(145,37,197,57)),
    447:((58,48,111,62),(145,37,197,57)),
    531:((45,53,91,72),(128,46,186,70)),
    533:((45,51,91,72),(128,45,186,70)),
    656:((56,62,107,90),(148,46,199,66)),
    658:((56,62,107,90),(148,46,199,66)),
    668:((56,43,106,59),(144,47,198,64)),
    672:((56,41,106,60),(144,47,198,64)),
    677:((67,27,118,47),(151,21,176,41)),
    678:((67,27,118,47),(151,21,176,41)),
    680:((67,24,118,48),(151,21,176,44)),
}
# External health/status effects and masked lips remain the original graphics.
STATIC_MOUTH={"oni","mask","bag","foam","dab","chi","chi2","dai","mar","lr","lr2","sak2"}
TILT={"hiy2":-.14,"hiy3":-.21,"hiy5":-.21,"ai":-.095,"ai2":-.10,"asu1":-.09,
      "asu2":-.08,"asu3":-.08,"asu5":-.10,"ban":-.3,"eri":-.085,"cit":-.06,
      "kaa":-.10,"kab":-.035,"kaz4":.34,"kin2":.18,"mis3":-.16,"miy3":.22,
      "pon":.17,"pur":-.22,"sak":-.20,"yuu":.065,"mar":.19,"chi":.10,"dai":-.19}

def source_point(r,c):
    (x,y),tag,*_=head_info(r)
    s,tx,ty=r["tr"]
    dx,dy=c["offset"]
    # The right-hand crop of CIT's Prelude poses trims an extra 50 source px.
    if tag=="cit" and frame(r)!=92:
        dx=-42 if frame(r)==96 else -40
    return (x+1.25*dx)*s+tx,(y+1.25*dy)*s+ty,s*1.25

def fmt(v):
    return [round(float(x),2) for x in v]

def color_patch(im,p,width,height):
    x,y,unit=p
    u=round(x-width*unit);v=round(y-height*unit)
    rgb=np.asarray(im.crop((u,v,round(x+width*unit),round(y+height*unit))).convert("RGB"),dtype=np.int16)
    return rgb,u,v

def mouth_region(im,p,tag,fid):
    """Isolate the primary coloured stroke and aperture, excluding the chin ornament."""
    if tag in STATIC_MOUTH or fid in LOCKED:return {},"occluded_or_prop"
    if fid in MARKS:
        value=manual(p,MARKS[fid])
        if fid in SMILING:value["shape"]="smile"
        return value,"manual_grid"
    x,y,unit=p
    wide=tag in {"ban","bok","kaz","kaz6","kaz4","sak","ten","ten2","mit","y03","men","men2"}
    span=54 if wide else 30
    dy=22 if wide else 23
    if tag in ("pon","pur","kab","kaa","kur"):span=37
    if tag in ("kin2","ari","ai2","eri","cit","ai","kur","kaa","kab","kyo","mit"):dy=18
    a,u,v=color_patch(im,p,span,dy)
    r,g,b=a[:,:,0],a[:,:,1],a[:,:,2]
    h,w=g.shape
    skin=float(np.percentile(g,83))
    thresh=min(209,skin-31)
    mask=(g<thresh)&((r-g>12)|(g<104))
    ay,ax=np.ogrid[:h,:w]
    mask &= ((ax-w*.5)/(.49*w))**2+((ay-h*.5)/(.52*h))**2 < 1
    ink=np.sum(mask,axis=1)
    # Horizontal runs with a single row between them belong to the same stroke.
    rows=np.flatnonzero(ink>0)
    if len(rows)==0: return {}, "no_stroke"
    bands=np.split(rows,np.flatnonzero(np.diff(rows)>max(1,round(unit*.9)))+1)
    choices=[]
    for band in bands:
        yy=int(band[0]);yy2=int(band[-1])+1
        part=mask[yy:yy2]
        xs=np.where(np.any(part,axis=0))[0]
        xbands=np.split(xs,np.flatnonzero(np.diff(xs)>max(3,round(unit*7)))+1)
        for xb in xbands:
            x0=int(xb[0]);x1=int(xb[-1])+1
            core=part[:,x0:x1]
            count=int(core.sum())
            if count<max(4,2.5*unit):continue
            yy0,yy1=np.flatnonzero(core.any(1))[[0,-1]]+yy
            xc=(x0+x1)/2;yc=(yy0+yy1+1)/2
            dist=math.hypot((xc-w*.5)*.80,(yc-h*.5)*1.85)/unit
            score=math.log1p(count/unit**2)*2+min(2,(x1-x0)/(14*unit))-dist*.22
            choices.append((score,count,x0,int(yy0),x1,int(yy1)+1,dist))
    if not choices:return {},"faint"
    score,count,x0,y0,x1,y1,dist=max(choices)
    # A line may be split into two downward strokes (notably Miyako and Hiyoko).
    # Accept the other end only when it brackets the predicted mouth at the same height.
    if x1-x0<22*unit:
        for _,n,l,t,rgt,bt,_ in choices:
            if l<x1 and rgt>x0:continue
            if abs((t+bt-y0-y1)*.5)>4*unit:continue
            if (l+rgt-w)*(x0+x1-w)>=0 or min(l,x0)<w*.09 or max(rgt,x1)>w*.91:continue
            if max(rgt,x1)-min(l,x0)>40*unit:continue
            x0,y0,x1,y1=min(l,x0),min(t,y0),max(rgt,x1),max(bt,y1)
            count+=n
        dist=math.hypot(((x0+x1)-w)*.4,(y0+y1-h)*.85)/unit
    sw,sh=x1-x0,y1-y0
    # Quantify what is present. A narrow frown or a white tooth glint is not a new smile.
    area=sw*sh
    coverage=count/area
    rowmask=mask[y0:y1,x0:x1]
    px=round(max(1.,unit*.85))
    yy,xx=np.where(rowmask)
    left=yy[xx<=sw*.18];right=yy[xx>=sw*.82];mid=yy[(xx>=sw*.32)&(xx<=sw*.68)]
    tilt=TILT.get(tag,0)
    if len(left) and len(right):tilt=float(np.clip(np.arctan2(np.median(right)-np.median(left),.84*sw),-.36,.36))
    raised=len(left)>0 and len(right)>0 and len(mid)>0 and np.median(mid)>(np.median(left)+np.median(right))/2+.7*unit
    opening=0.
    depth=np.count_nonzero(rowmask,axis=0)
    depth_mid=float(np.percentile(depth,70)) if len(depth) else 0
    if sh>4*unit and coverage>.25 and depth_mid>=max(2,3.8*unit):
        opening=round(min(1,(sh-2*unit)/max(7*unit,.65*sw)),3)
    elif sh>9*unit and sw>12*unit and float(depth.mean())>3.4*unit: opening=.58
    shape="surprised" if opening>.62 else "smile" if raised else "neutral"
    reason="measured"
    generous=wide or tag in ("pur","kab","kur","pon","cit","kaa","eri","aki","yuu")
    if sw<3.3*unit or count<3*unit or dist>(32 if generous else 29): reason="uncertain_stroke"
    elif sw>(101 if generous else 57)*unit or sh>(44 if generous else 40)*unit or x0<=1 or x1>=w-1 or y0<=1 or y1>=h-1:reason="outside_patch"
    elif skin<181:reason="low_contrast"
    elif sh>1.25*sw and sw<11*unit:reason="isolated_mark"
    elif coverage<.115 and sh>7*unit:reason="split"
    if reason!="measured":return {},reason
    return dict(rect=[x0+u-px,y0+v-px,sw+px*2,sh+px*2],shape=shape,tilt=round(tilt,3),opening=opening,visible=True,speak=True),reason

def iris(im,rect):
    """Estimate pupil by the dense dark columns of the open eye, excluding edge bangs."""
    x,y,w,h=rect
    patch=np.asarray(im.crop((round(x),round(y),round(x+w),round(y+h))).convert("L"),dtype=float)
    dark=np.clip((146-patch)/102,0,1)
    n,m=dark.shape
    z=(np.arange(m)+.5)/m
    weight=dark[round(.19*n):round(.95*n)].mean(0)**1.7
    weight*=np.minimum(1.,np.maximum(0.,.47-np.abs(z-.52))/.16)
    cx=float(np.sum(weight*z)/max(.001,weight.sum()))
    if cx<.15 or cx>.85:cx=.51
    return fmt((x+w*cx,y+h*.534,min(.31*w,.47*h),.42*h))

def eyes_for(im,r,c,fid):
    (x,y),tag,left,right,m,feature=head_info(r)
    ox,oy,step=source_point(r,c)
    eyes=[]
    for side,box in enumerate(c.get("eye_boxes",SPECIAL_SPANS.get(fid,(left,right)))):
        if not box:continue
        x0,y0,x1,y1=box
        closed=fid in CLOSED or WINK.get(fid)==side
        state=c.get("state","symbol" if fid in SYMBOL else "closed" if closed else "narrow" if fid in NARROW else "open")
        closed=state=="closed"
        if state=="narrow":
            y0+=(y1-y0)*.28
            y1-=(y1-y0)*.09
        rect=fmt((ox+x0*step,oy+y0*step,(x1-x0)*step,(y1-y0)*step))
        can=state=="open" and (tag not in FINE or fid in FINE_ENABLED) and feature not in ("glasses","paint")
        if tag=="hiy5" and state=="open":can=True
        if fid in WINK:can=False
        if not (0<=rect[0]<rect[0]+rect[2]<=im.width and 0<=rect[1]<rect[1]+rect[3]<=im.height):
            continue
        brows=fmt((ox+x0*step,max(0,oy+(y0-25)*step),(x1-x0)*step,18*step))
        pupil=iris(im,rect) if state in ("open","narrow") else []
        eyes.append(dict(side=side,rect=rect,iris=pupil,brow=brows,tilt=TILT.get(tag,-.04),
            visible=state!="symbol",closed=closed,blink=can,gaze=can and tag not in FINE and feature not in ("glasses","fringe"),condition=state))
    return eyes

def facial(im,r,c):
    (x,y),tag,l,rt,m,mask=head_info(r)
    fid=c["manual_fid"] if "manual_fid" in c else IDS.index(c["face"])
    eyes=eyes_for(im,r,c,fid)
    ox,oy,step=source_point(r,c)
    point=(ox+m[0]*step,oy+m[1]*step,step) if m else None
    mouth,reason=mouth_region(im,point,tag,fid) if point else ({},"occluded_or_prop")
    eye_state="闭眼" if fid in CLOSED else "特殊眼形" if fid in SYMBOL else "半睁眼" if fid in NARROW else "单眼闭合" if fid in WINK else "睁眼"
    if "state" in c:eye_state={"symbol":"特殊眼形","closed":"闭眼","narrow":"半睁眼","open":"睁眼"}[c["state"]]
    if not eyes:eye_state="遮挡"
    if tag.startswith("miy"):eye_state="单眼可见" if eye_state=="睁眼" else eye_state
    if "lip" in c:
        mouth=manual(point,c["lip"]);reason="manual_grid"
    mark="原口形"
    if mouth:
        mark="张口" if mouth["opening"]>.53 else "微张" if mouth["opening"]>.14 else "微笑" if mouth["shape"]=="smile" else "合口"
    return dict(eyes=eyes,mouth=mouth,occlusion=mask,mouth_evidence=reason),eye_state+"·"+mark

