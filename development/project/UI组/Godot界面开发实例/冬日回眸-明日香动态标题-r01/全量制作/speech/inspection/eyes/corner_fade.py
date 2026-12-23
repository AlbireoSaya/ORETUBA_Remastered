"""原画稳定暗墨、同次实测五个睁眼和四个闭眼。定量比较眼尾消隐及回睁，不生成图像。"""
import argparse
import hashlib
from line_capture import pin,OUT,HERE,need,digest,encode
from wide_sequence import save
import numpy as np
from line_capture import Real,Native
from line_sensor import track,luma
from eye_tips import face_side
T=list(range(46,76))
def study(c,ar,k,i,side):
 st=[c.records[k][t][1]["eyes"] for t in T]
 ctr=np.array([q["anchors"][i] for q in st]);scale=np.array([q["scale"]for q in st])
 a,b,w,h=c.profiles[k]["facial"]["eyes"][i]["rect"];cx,cy=a+w/2,b+h/2
 bounds=(.035,.365)if side==0 else (.635,.965)
 sx,sy=scale[0]
 xx=cx+(np.arange(np.floor(ctr[0,0]+(bounds[0]-.5)*sx*w),ctr[0,0]+(bounds[1]-.5)*sx*w)+.5-ctr[0,0])/sx
 yy=cy+(np.arange(np.floor(ctr[0,1]-.605*sy*h),ctr[0,1]+.525*sy*h)+.5-ctr[0,1])/sy
 X,Y=np.meshgrid(xx,yy)
 u=(xx-a)/w
 top=track(c.profiles[k]["facial"]["eyes"][i],u,'upper',b);bot=track(c.profiles[k]["facial"]["eyes"][i],u,'lower',b+h)
 good=(Y>top-.05*h)&(Y<np.minimum(bot,top+.60*h))
 origin,ok=ar.sample(k,X,Y);good&=ok
 red=[]
 px=np.floor((xx-cx)*scale[:,0,None]+ctr[:,0,None]).astype(int);py=np.floor((yy-cy)*scale[:,1,None]+ctr[:,1,None]).astype(int)
 for j,r in enumerate(st):
  l,t,W,H=r["roi"];ix=px[j]-l;iy=py[j]-t
  valid=((ix>=0)&(ix<W))&((iy>=0)&(iy<H))[:,None]
  good&=valid
  red.append(luma(c.array(r)[np.clip(iy,0,H-1)[:,None],np.clip(ix,0,W-1)]))
 vals=np.stack(red)
 op=np.maximum(vals[[0,1,2,28,29]].max(0),luma(origin));cl=vals[10:14].min(0)
 anchors=good&(op<118)&(cl-op>=82)
 cols=int(anchors.any(0).sum())
 rows=int(anchors.any(1).sum())
 ix,iy=X[anchors],Y[anchors]
 gid=hashlib.sha256(np.stack([ix,iy]).round(4).astype("<f8").tobytes()).hexdigest()
 rec={"id":k,"eye":i,"side":side,"supported":int(anchors.sum()),"columns":cols,"rows":rows,
      "sample_position":gid,"raw":None}
 if anchors.sum()<9 or cols<3 or rows<3:return rec
 v=vals[:,anchors]
 mean=v.mean(1)
 opening=float(np.median(mean[[0,1,2,28,29]]))
 closing=float(np.median(mean[10:14]))
 need(closing-opening>70,"参考端点的亮度差不足")
 # A single screen column can swap pixels when the sway crosses a half-pixel.
 # Use all retained pixels across the region and keep per-column replicates.
 pix=np.diff(v,axis=0)
 diffs=np.diff(mean)
 measures=[]
 for key,begin,end,sign in (("close",48,55,1),("open",63,73,-1)):
  pos=int(np.argmax(sign*diffs[begin-46:end-46]))+begin-46
  aa=sign*pix[pos]
  unit=sign*float(diffs[pos])/(closing-opening)
  mid=np.flatnonzero((mean[begin-46:end-45]-(opening+closing)/2)*sign>=0)
  middle=(int(mid[0])+begin) if len(mid) else None
  measures.append({"phase":key,"from":pos+46,"relative":round(unit,4),
    "delta":round(float(diffs[pos]),3),"share_60":round(float(np.mean(aa>=60)),4),"middle":middle})
 rec.update({"raw":np.round(mean,3).tolist(),"open":round(opening,3),"shut":round(closing,3),
             "origin_mean":round(float(luma(origin)[anchors].mean()),3),"peaks":measures,
             "native_box":[round(float(a),2)for a in (ix.min(),iy.min(),ix.max(),iy.max())],
             "sample_box":[int(a)for a in (px[0,anchors.any(0)].min(),py[0,anchors.any(1)].min(),
                                       px[0,anchors.any(0)].max(),py[0,anchors.any(1)].max())]})
 return rec
def run(tag,create):
 c=Real(tag)
 need(list(c.frames)==T,"只接受完整连续帧")
 results=[]
 with Native(c) as ar:
  for n,k in enumerate(c.targets,1):
   for i,e in enumerate(c.profiles[k]["facial"]["eyes"]):
    q=study(c,ar,k,i,face_side(c,k,i))
    q.update(number=n)
    results.append(q)
  native=ar.inputs.copy()
 need(pin(c.batch,c.identity)==c.identity,"实拍变动")
 measured=sum(z["raw"]is not None for z in results)
 folder=OUT/"lines"/tag
 report={"label":tag,"capture":c.identity,"eyes":len(results),"measured":measured,"sources":native,
         "frames":T,"script":digest(HERE/"corner_fade.py"),"scripts":pin(HERE,["line_capture.py","line_sensor.py","eye_tips.py","wide_sequence.py"]),
         "definition":"外眼角近上缘。只用原图和第46–48、74、75帧均暗于118，第56–59帧均比上述最亮端亮至少82的实际屏幕点。至少9点，跨3行和3列。raw为逐帧平均亮度，开合分段记录最大单向差、占参考亮度变化比、变化超过60的点数占比和首次过半帧。没有足够亮度变化的侧发、常闭、极细眼角与半开不补测。位置和色差都相同时仍须确认人物和时钟身份。"}
 report["out"]=save(folder/"fade.jsonl","".join(encode(r)+"\n"for r in results),create)
 print(tag,save(folder/"fade.receipt.json",encode(report,True)+"\n",create),measured,len(results))
if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("tags",nargs="+");p.add_argument("--create",action="store_true")
 a=p.parse_args()
 for s in a.tags:run(s,a.create)
