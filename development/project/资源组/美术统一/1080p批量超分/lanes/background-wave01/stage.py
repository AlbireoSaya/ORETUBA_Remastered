"""Register AI-painted scenery to the original 1080p stage; preserve sign and patch coordinates."""
from pathlib import Path
import sys, json, hashlib
sys.path.insert(0,r"X:\E盘暂存\codex借用\临时\five-source-used-assets-20261122\hd-registration-libs")
import cv2, numpy as np
from PIL import Image,ImageDraw
cv2.setNumThreads(2)
root=Path(__file__).resolve().parent
tasks=json.loads((root/'work.json').read_text(encoding='utf-8'))
prompt=(root/'prompt.txt').read_text(encoding='utf-8-sig').strip()
def estimate(src,dst):
    sift=cv2.SIFT_create(1500)
    a,f=sift.detectAndCompute(cv2.cvtColor(src,cv2.COLOR_RGB2GRAY),None)
    b,g=sift.detectAndCompute(cv2.cvtColor(dst,cv2.COLOR_RGB2GRAY),None)
    if f is None or g is None:return np.eye(2,3,dtype=np.float32),0
    good=[m for pair in cv2.BFMatcher().knnMatch(f,g,k=2) if len(pair)==2 for m,n in [pair] if m.distance<0.77*n.distance]
    if len(good)<6:return np.eye(2,3,dtype=np.float32),0
    mat,mask=cv2.estimateAffine2D(np.float32([a[m.queryIdx].pt for m in good]),np.float32([b[m.trainIdx].pt for m in good]),ransacReprojThreshold=3)
    if mat is None or not (0.65<mat[0,0]<1.40 and 0.65<mat[1,1]<1.40) or max(abs(mat[0,1]),abs(mat[1,0]))>.20:
        return np.eye(2,3,dtype=np.float32),0
    return mat,int(mask.sum())
def export(t):
    name=t['name']
    raw=root/'raw'/(name+'.png')
    src=np.array(Image.open(t['input']).convert('RGB').resize((1440,1080),Image.Resampling.LANCZOS))
    gen=np.array(Image.open(raw).convert('RGB').resize((1920,1080),Image.Resampling.LANCZOS))
    template=np.zeros_like(gen)
    template[:,240:1680]=src
    mat,hits=estimate(cv2.resize(template,(960,540)),cv2.resize(gen,(960,540)))
    mat[:,2]*=2
    y,x=np.indices((1080,1920),dtype=np.float32)
    q=np.minimum(1,np.minimum(x/240,(1919-x)/240))
    mx=x+q*((mat[0,0]-1)*x+mat[0,1]*y+mat[0,2])
    my=y+q*(mat[1,0]*x+(mat[1,1]-1)*y+mat[1,2])
    reg=cv2.remap(gen,mx.astype('float32'),my.astype('float32'),cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT_101)
    # Guide sampling near the join using optical flow at one fifth scale. Extend boundary offsets
    # smoothly into both wings so a column or road stripe crosses the join at the source position.
    prev=cv2.cvtColor(cv2.resize(src,(360,270)),cv2.COLOR_RGB2GRAY)
    nxt=cv2.cvtColor(cv2.resize(reg[:,240:1680],(360,270)),cv2.COLOR_RGB2GRAY)
    flow=cv2.calcOpticalFlowFarneback(prev,nxt,None,.5,4,21,5,7,1.5,0)
    flow=cv2.resize(flow,(1440,1080))*4
    flow=np.clip(flow,-52,52)
    full=np.pad(flow,((0,0),(240,240),(0,0)),mode='edge')
    reg=cv2.remap(reg,(x+full[:,:,0]*q).astype('float32'),(y+full[:,:,1]*q).astype('float32'),cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT_101)
    core=reg[:,240:1680].astype('float32')
    # Transfer detail only where native and generated linework agree; preserve original low frequencies.
    base=src.astype('float32')
    agree=np.maximum(0,1-cv2.GaussianBlur(np.abs(base-core).mean(2),(0,0),2)/34)
    detail=core-cv2.GaussianBlur(core,(0,0),1.55)
    center=np.clip(base+agree[:,:,None]*np.clip(detail,-15,15)*.7,0,255).astype('uint8')
    final=reg.copy()
    final[:,240:1680]=center
    for left in (True,False):
        side=240 if left else 1679
        # Correct colour along the generated edge rather than altering the central composition.
        delta=center[:,0 if left else -1].astype('float32')-reg[:,side].astype('float32')
        delta=cv2.GaussianBlur(delta[:,None,:],(1,11),2.5)[:,0,:]
        for k in range(1,145):
            xx=side+(-k if left else k)
            final[:,xx]=np.clip(reg[:,xx].astype('float32')+delta*(1-k/145)**2,0,255)
    dest=root/'stage'/(name+'.png')
    dest.parent.mkdir(exist_ok=True)
    Image.fromarray(final).save(dest)
    return {**{k:t[k] for k in ['job_id','source','source_rgba_sha256']},'output':str(dest),'output_sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'status':'review','prompt':prompt,'tool':'Codex image_gen.imagegen','model_confirmed':None,'attempt':1,'geometry':[1920,1080],'registration_inliers':hits,'source_content_box':[240,0,1680,1080],'detail_pixels':int(np.any(center!=src,axis=2).sum()),'raw_output':str(raw)}
def run():
    ledger=root/'receipts.jsonl'
    rows={r['job_id']:r for r in map(json.loads,ledger.read_text(encoding='utf-8').splitlines())} if ledger.exists() else {}
    for t in tasks:
        if t['job_id'] in rows or not (root/'raw'/(t['name']+'.png')).exists():continue
        r=export(t);rows[r['job_id']]=r
        with ledger.open('a',encoding='utf-8') as f:f.write(json.dumps(r,ensure_ascii=False)+'\n')
    pairs=[(t,rows[t['job_id']]) for t in tasks if t['job_id'] in rows]
    if not pairs:return
    sheet=Image.new('RGB',(320*4,204*((len(pairs)+3)//4)),'#eeece8'); draw=ImageDraw.Draw(sheet)
    for i,(t,r) in enumerate(pairs):
        im=Image.open(r['output']);im.thumbnail((320,180));x,y=320*(i%4),204*(i//4)
        sheet.paste(im,(x,y));draw.text((x+3,y+181),t['name']+' / '+str(r['registration_inliers']),fill='black')
    sheet.save(root/'batch-preview.jpg',quality=90)
    print(len(rows))
run()

