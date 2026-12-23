"""以实际屏幕像素、原图逐列墨高独立量上缘、下缘和时相跃变。只读数，不重绘。"""
import argparse
from collections import Counter
from pathlib import Path
import numpy as np
from line_capture import Real, Native, HERE, OUT, H, digest, encode, need, read
from line_sensor import track
from wide_sequence import pin, save
from eye_tips import face_side

FRAMES=list(range(46,76))
TOOLS=["motion_edges.py","line_capture.py","line_sensor.py","wide_sequence.py","sequence.py",
       "eye_tips.py","inspect_pixels.py","audit.py"]
def f(value):
 return round(float(value),4)
def median_column(a):
 return f(np.median(a)) if len(a) else None
def fraction(a,b):
 return f(int(a)/int(b)) if b else None
def connected(m):
 z=np.zeros_like(m);z[:,1:]=m[:,:-1];z[:,:-1]|=m[:,1:];z[:,:,1:-1]|=m[:,:,:-2]&m[:,:,2:];return m&z
def probe(c,A,k,i):
 need(list(c.frames)==FRAMES,"只收完整30帧")
 side=face_side(c,k,i)
 e=c.profiles[k]['facial']['eyes'][i];a,b,w,h=e['rect'];cx,cy=a+w*.5,b+h*.5
 states=[c.records[k][f][1]['eyes'] for f in c.frames];ng=np.array([z['scale'] for z in states]);sx,sy=ng[0];xy=np.array([z['anchors'][i] for z in states])
 x0=np.floor(xy[0,0]-sx*.45*w);y0=np.floor(xy[0,1]-sy*.68*h)
 x=cx+(np.arange(x0,xy[0,0]+sx*.45*w)+.5-xy[0,0])/sx
 y=cy+(np.arange(y0,xy[0,1]+sy*.70*h+12)+.5-xy[0,1])/sy
 X,Y=np.meshgrid(x,y);u=(x-a)/w;top=track(e,u,'upper',b);bot=track(e,u,'lower',b+h)
 xv=np.floor((x-cx)*ng[:,0,None]+xy[:,0,None]).astype(int);yv=np.floor((y-cy)*ng[:,1,None]+xy[:,1,None]).astype(int)
 rgb=[];valid=[]
 for j,st in enumerate(states):
  l,t,n,m=st['roi'];xx=xv[j]-l;yy=yv[j]-t
  rgb.append(c.array(st)[np.clip(yy,0,m-1)[:,None],np.clip(xx,0,n-1)[None,:]])
  valid.append(((yy>=0)&(yy<m))[:,None]&((xx>=0)&(xx<n))[None,:])
 rgb=np.stack(rgb).astype(np.float32);valid=np.stack(valid);source,v=A.sample(k,X,Y)
 need(v.any(), '源眼窗为空 '+k)
 def lum(q):return (.66667*q[...,1]+.33333*q[...,2])
 dep=(Y-top)*sy;dist=(Y-bot)*sy;band=(dep>=-2.)&(dist<=max(3,h*sy*.15))&v
 ink0=lum(source);deck=(dist>3)&(dist<12)&(source[...,0]>source[...,2]+5)&(source[...,0]+3>=source[...,1])&(source[...,1]>source[...,2]-20)&v
 skin=np.percentile(ink0[deck],65) if deck.sum()>=10 else np.percentile(ink0[band],83)
 black=np.percentile(ink0[band],9);threshold=np.clip(black+.64*(skin-black),30,174)
 def mask(q):return connected((lum(q)<threshold)&(q[...,0]<min(220,threshold+34))&band)
 true=mask(source[None])[0];visible=mask(rgb)&valid
 count=true.any(0);first=true.argmax(0);last=len(y)-1-true[::-1].argmax(0);height=last-first+1
 body=count&(height>=np.maximum(5,.38*(bot-top)*sy))&(top<bot)&(abs(u-.5)<.41)
 iris=e.get('iris') or [cx,cy,w*.22,h*.35];
 if len(iris)!=4 or iris[2]<=0 or iris[3]<=0:iris=[cx,cy,w*.22,h*.35]
 good=body&(np.abs(x-iris[0])<=.40*iris[2])
 mode="iris"
 if good.sum()<5:
  mode="center";good=body&(np.abs(u-.5)<=.21)
 if good.sum()<3:
  mode="sparse";good=body
 closed=visible[10:14].sum(axis=0)>=3
 # Estimate the actual closed line from dark coverage across nearby x.
 central=body&(np.abs(u-.5)<.305)
 closelum=np.median(lum(rgb[10:14]),axis=0)
 weight=closed*np.maximum(0,1-closelum/max(1,threshold))*np.clip(1-.38*np.abs((Y-b)/h-.69),.58,1)
 span=max(1,int(np.ceil(.06*h*sy)))
 rowmass=np.convolve(weight[:,central].sum(1),np.ones(2*span+1),mode='same')
 median=np.argmax(rowmass) if rowmass.max() else (b+.68*h-y[0])*sy
 z=np.arange(len(y))[:,None]
 near=(np.abs(z-median)<=max(4,.29*h*sy))
 kept=near&closed
 own=(kept*z).sum(0)/np.maximum(kept.sum(0),1)
 middle=np.where(kept.any(0),own,median)
 static=(visible.sum(0)>=25)&(abs(z-middle)>max(3,.143*h*sy))
 clean=connected(visible&~static)
 yscreen=(yv+.5-xy[:,1,None])/ng[:,1,None]*sy
 qq=np.arange(len(states))[:,None]
 def contour(obs):
  upper=obs.argmax(1);lower=len(y)-1-obs[:,::-1].argmax(1)
  return yscreen[qq,upper],yscreen[qq,lower],obs.any(1)
 U,L,ok=contour(clean)
 U0,L0,ok0=contour(visible)
 # Raw envelope and two nearby contrast limits are retained. All use
 # identical source columns, never extrapolate a missing eyelid.
 bright=lum(rgb)
 sgroup=[(U0,L0,ok0)]
 for delta in (-16,16):
  t2=np.clip(threshold+delta,21,189)
  sgroup.append(contour(connected((bright<t2)&(rgb[...,0]<min(220,t2+34))&band&valid&~static)))
 height=np.maximum(height,1)
 proxy=height[good]
 support=int(good.sum());min_count=max(3,int(np.ceil(support*.50)))
 iris_mask=((X-iris[0])/max(1.,iris[2]))**2+((Y-iris[1])/max(1.,iris[3]))**2<=1
 iris_pick=iris_mask&true&body&(dep>3)&(dist< -3)
 native_rim=true&body&(z>=last-1)&(z<=last)
 nearframe=yscreen[0]
 baselineU=nearframe[first];baselineL=nearframe[last]
 active_flag=bool(states[0]["blink_eyes"])
 close_ink=[]
 for j in range(10,14):
  ix=ok[j]&good
  if ix.sum()>=min_count:close_ink.append(np.median((L[j]-U[j]+1.)[ix]))
 normal_shut=median_column(close_ink)
 times=[]
 def overlap(q,obs,j):
  domain=q&valid[j]
  return fraction(np.count_nonzero(domain&obs[j]),domain.sum())
 # A colour-matched iris is a persistence clue, not a claim that this
 # pixel belongs to the iris in a fully closed frame.
 color_delta=np.max(np.abs(rgb-source[None].astype(np.float32)),axis=3)
 for j,t in enumerate(c.frames):
  ix=ok[j]&good
  hnow=L[j]-U[j]+1
  count=int(ix.sum())
  measured=count>=min_count
  hmed=median_column(hnow[ix]) if measured else None
  op=overlap(native_rim,visible,j)
  fg=overlap(iris_pick,color_delta<35,j)
  merged=normal_shut is not None and measured and hmed<=normal_shut+max(2,normal_shut*.17)
  times.append({"frame":t,"state":f(states[j]["blink"]),"count":count,"height_px":hmed,
   "upper_offset":median_column(((U[j]-baselineU)/height)[ix]) if measured else None,
   "lower_offset":median_column(((L[j]-baselineL)/height)[ix]) if measured else None,
   "ink_height_ratio":median_column((hnow/height)[ix]) if measured else None,
   "rim_at_source":op,"iris_colour_at_source":fg,"envelope":"insufficient" if not measured else
     ("fixed" if not active_flag else ("merged" if merged else "expanded"))})
 steps=[]
 for j in range(29):
  ix=good&ok[j]&ok[j+1]
  count=int(ix.sum())
  t=FRAMES[j]
  info={"from":t,"to":t+1,"columns":count,"blink_delta":f(times[j+1]["state"]-times[j]["state"])}
  for edge,channel in enumerate(("upper","lower")):
   if count<min_count:
    info[channel]=None
    continue
   pos=(U,L)[edge]
   dy=(pos[j+1]-pos[j])[ix]
   rel=dy/height[ix]
   val=median_column(rel)
   sign=1 if val>=0 else -1
   cand=np.flatnonzero(ix)
   index=int(cand[np.argmin(np.abs(rel-val)+.014*np.abs((x[ix]-iris[0])/max(iris[2],1.)))])
   examples=[]
   for zt in (j,j+1):
    ex=pos[zt,index]
    xs=int(xv[zt,index]);yy=int(round(float(xy[zt,1]+ex*ng[zt,1]/sy-.5)))
    examples.append([xs,yy])
   alt=[]
   for group in sgroup:
    cols=ix&group[2][j]&group[2][j+1]
    a0=group[edge]
    alt.append(median_column(((a0[j+1]-a0[j])/height)[cols]) if cols.sum()>=min_count else None)
   corroboration=sum(r is not None and sign*r>=.65*abs(val) for r in alt)
   portion=fraction(np.count_nonzero((sign*rel>=.15)&(sign*dy>=2)),count)
   info[channel]={"relative":val,"pixels":median_column(dy),"share":portion,"support":corroboration,
     "raw_strict_light":alt,"source_x":f(x[index]),"screen":examples,
     "strong":bool(abs(val)>=.22 and abs(np.median(dy))>=3.0 and portion>=.60 and corroboration>=2)}
  steps.append(info)
 out={"eye":i,"side":side,"source_rect":e["rect"],"mode":mode,"support":support,"min_count":min_count,
      "column_range":[f(x[good][0]),f(x[good][-1])] if support else None,
      "original_height":median_column(proxy),"ref_threshold":f(threshold),
      "ref_black":f(black),"ref_skin":f(skin),"ref_skin_count":int(deck.sum()),
      "closed_height":normal_shut,"available_steps":sum(z["lower"] is not None for z in steps),
      "original_rim_samples":int(native_rim.sum()),"original_iris_samples":int(iris_pick.sum()),
      "static_count":int(static.sum()),"frames":times,"steps":steps}
 out["peaks"]={}
 for edge in ("upper","lower"):
  candidates=[z for z in steps if z[edge] is not None]
  if candidates:
   chosen=max(candidates,key=lambda z:abs(z[edge]["relative"]))
   out["peaks"][edge]={"from":chosen["from"],"to":chosen["to"],**chosen[edge]}
  else:
   out["peaks"][edge]=None
 return out
def report(c):
 rows=[]
 with Native(c) as ar:
  for number,k in enumerate(c.targets,1):
   eyes=[probe(c,ar,k,i) for i in range(len(c.profiles[k]["facial"]["eyes"]))]
   rows.append({"id":k,"number":number,"label":c.label,"reference":c.ref[k],
        "actor":c.rows[k]["actor"],"eyes":eyes,"state_curve":[f(c.records[k][t][1]["eyes"]["blink"]) for t in FRAMES]})
  refs=ar.inputs
 need(pin(c.batch,c.identity)==c.identity,"计算期间实机数据有变")
 return rows,refs
def compact(rows):
 fields=["采集号","图号","画面侧","起帧","止帧","原墨高中位px","有效列","上沿位移px","上沿占比","下沿位移px","下沿占比",
         "上沿重点","下沿重点","上沿屏幕坐标","下沿屏幕坐标","说明"]
 yield "\t".join(fields)
 def show(v,k):return v[k] if v else ""
 for r in rows:
  for a in r["eyes"]:
   for step in a["steps"]:
    p,q=step["upper"],step["lower"]
    if step["from"] not in (50,51,52,53,62,63,64,65,66) and p and q and not (p["strong"] or q["strong"]):continue
    yield "\t".join(map(str,[r["number"],r["id"],"左" if a["side"]==0 else "右",step["from"],step["to"],a["original_height"] or "",
                 step["columns"],show(p,"pixels"),show(p,"relative"),show(q,"pixels"),show(q,"relative"),
                 "是" if p and p["strong"] else "","是" if q and q["strong"] else "",show(p,"screen"),show(q,"screen"),
                 "需核原画和邻帧" if p and q else "对应列数不足，人工检查"]))
def run(tag,create):
 c=Real(tag)
 rows,refs=report(c)
 dest=OUT/"lines"/tag
 file1=save(dest/"motion_edges.jsonl","".join(encode(r)+"\n" for r in rows),create)
 file2=save(dest/"上下沿时相.tsv","\ufeff"+"\n".join(compact(rows))+"\n",create)
 counts={};peaks={}
 for edge in ("upper","lower"):
  entries=[(r["id"],i["eye"],z["from"]) for r in rows for i in r["eyes"] for z in i["steps"] if z[edge] and z[edge]["strong"]]
  counts[edge]={"items":len({v[0] for v in entries}),"eyes":len({v[:2] for v in entries}),"steps":len(entries),
                "by_first_tick":dict(Counter(z[-1] for z in entries))}
  peaks[edge]=sorted({v[0] for v in entries})
 a={"tag":tag,"frames":FRAMES,"items":len(rows),"eyes":sum(len(v["eyes"]) for v in rows),
   "captured":c.n_screens,"checked_edges":sum(i["available_steps"] for v in rows for i in v["eyes"]),
   "weak":[[r["id"],i["eye"],i["available_steps"]] for r in rows for i in r["eyes"] if i["available_steps"]!=29],
   "counts":counts,"marked":peaks,"actual":c.identity,"inputs":refs,"scripts":pin(HERE,TOOLS),
   "outputs":{"motion_edges.jsonl":file1,"上下沿时相.tsv":file2},
   "scope":"单眼锚点投影到真实屏幕像素。每对帧共用有墨列，按各列原图墨高归一化后取中位数，向下为正。高亮只供查图。",
   "criterion":{"min_fraction":.22,"min_px":3,"min_column_share":.60,"min_alt_support":2}}
 print(tag,save(dest/"edges.receipt.json",encode(a,True)+"\n",create),counts["lower"]["items"],len(a["weak"]),flush=True)
if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("tags",nargs="+");p.add_argument("--create",action="store_true")
 a=p.parse_args()
 for tag in a.tags:run(tag,a.create)
