"""One measured translation for the signed OTA gallery plate. No image output."""
import numpy as np
from PIL import Image
from measure import boxes, raster, require, D, mean_diff
from context import SD, HD, RID, ORIGINAL
from build import decision

RECT = [-4, -0.5, 800, 600]


def sample(image, region, target):
    # Region in the 800x600 calibration coordinate system.
    x, y, w, h = region
    require(x >= 0 and y >= 0 and x+w <= 800 and y+h <= 600, ('out of bounds', region))
    box = x*image.width/800, y*image.height/600, (x+w)*image.width/800, (y+h)*image.height/600
    return image.resize(target, Image.Resampling.BILINEAR, box=box)


def feature(master, plate, uv):
    u, v, rx, ry = uv
    x, y, w, h = (u-rx)*800, (v-ry)*600, rx*1600, ry*1200
    left = np.asarray(sample(master, (x,y,w,h), (48,32)), np.float32)
    right = np.asarray(sample(plate, (x+4,y+.5,w,h), (48,32)), np.float32)
    scores = [(float(np.mean(np.abs(left[2:-2,2:-2]-right[2+j:30+j,2+i:46+i]))), i,j)
              for j in range(-2,3) for i in range(-2,3)]
    best = min(scores, key=lambda t:(round(t[0],3),t[1]**2+t[2]**2))
    diff = np.abs(left-right)
    return {'uv':[round(v,7) for v in uv], 'inside':True, 'shift':list(best[1:]),
            'mae':round(float(diff.mean()),4), 'p95':round(float(np.percentile(diff,95)),2)}


def accepts(pic, card, rect):
    return (pic.get('id') == ORIGINAL and pic.get('kind') == 'background'
            and pic.get('sources') == ['OTA'] and pic.get('visits') == ['OTA:24_1a','OTA:54_1']
            and pic.get('gates') == [] and pic.get('image') == {
                'file':f'image-library/objects/5e/{SD}.png','sha256':SD,'size':[800,600]}
            and card.get('sha256') == HD and card.get('size') == [1934,1450]
            and card.get('rect') == [0,0,800,600] and rect == RECT)


def register(pic, card, previous):
    require(accepts(pic,card,RECT) and previous['id']==RID and previous['formal']==ORIGINAL, 'OTA plate')
    prior = previous['proof'][SD]
    require(decision(prior['prior'],prior['projected']) == 'static','unshifted projection')
    master, alpha = raster(D/'media/08'/(HD+'.png'),HD,card['size'])
    plate, beta = raster(D/pic['image']['file'], SD, pic['image']['size'])
    require(alpha and beta and len(card['people'])==5, 'opaque five-person plate')

    # Estimate the rigid displacement from coarse samples disjoint from the border.
    # Evaluate every hypothesis on the same rectangle. Do not refit any actor.
    a = np.asarray(sample(master,(8,4,784,592),(392,296)),np.float32)
    fits = []
    for dx in range(-6,7):
        for half in range(-4,5):
            dy = half/2
            z = np.asarray(sample(plate,(8+dx,4+dy,784,592),(392,296)),np.float32)
            diff = np.abs(a-z)
            blocks = diff.reshape(4,74,4,98,3).mean(axis=(1,3,4)).flatten()
            fits.append((round(float(diff.mean()),5),dx,dy,[round(float(k),4) for k in blocks]))
    fits.sort()
    best = fits[0]
    require(best[1:3]==(4,.5) and best[0]<fits[1][0] and best[0]*3<next(f[0] for f in fits if f[1:3]==(0,0)),
            'ambiguous translation')
    cells = [min(fits,key=lambda f:f[3][i]) for i in range(16)]
    # Cross-check the half-resolution estimate at 3/4 resolution. A flat tile
    # can be ambiguous at the coarser scale, so retain both results.
    fine = np.asarray(sample(master,(8,4,784,592),(588,444)),np.float32)
    refits = []
    for _,dx,dy,_ in fits:
        z = np.asarray(sample(plate,(8+dx,4+dy,784,592),(588,444)),np.float32)
        blocks = np.abs(fine-z).reshape(4,111,4,147,3).mean(axis=(1,3,4)).flatten()
        refits.append((dx,dy,[round(float(k),4) for k in blocks]))
    fine_cells = [min(refits,key=lambda f:f[2][i]) for i in range(16)]
    require(all(x[:2]==(4,.5) for x in fine_cells) and max(best[3])<5, 'fine tile mismatch')
    require(max(best[3][i]-item[3][i] for i,item in enumerate(cells))<.03, 'coarse tile disagreement')
    # Entire overlap, including the outermost common edges. The remaining 4 px
    # left and 0.5 px top have no counterpart. UV is never shifted in the shader.
    one = sample(master,(0,0,796,599.5),(360,270))
    two = sample(plate,(4,.5,796,599.5),(360,270))
    sheet = mean_diff(one,two)
    edges = []
    for x,y,w,h in [(0,0,8,599.5),(788,0,8,599.5),(0,0,796,8),(0,591.5,796,8)]:
        scale = (max(4,int(w/2)),max(4,int(h/2)))
        edges.append(mean_diff(sample(master,(x,y,w,h),scale),sample(plate,(x+4,y+.5,w,h),scale)))
    require(max(edges)<5, ('edges',edges))
    zones = []
    for actor in card['people']:
        x,y = actor['neck']
        zones.append(feature(master,plate,(x/800,y/600,.1,.13)))
        for head in actor['head']:
            x,y,rx,ry=head[:4]
            zones.append(feature(master,plate,(x/800,y/600,rx/800,ry/600)))
    eyes = [feature(master,plate,uv) for uv in boxes(card)]
    corrected = {'id':RID, 'rect':RECT, 'sheet':sheet, 'poses':zones, 'eyes':eyes,'project':'ota_sd_translation'}
    require(len(zones)==10 and len(eyes)==2 and decision(prior['prior'],corrected)=='breath', 'OTA original expression')
    require(all(v['shift']==[0,0] for v in zones+eyes) and max(v['mae'] for v in zones)<1.3, 'head alignment')
    require(any(v['mae']>8 or v['p95']>28 for v in eyes), 'no inferred blink')

    negatives = [(dict(pic,id='other'),card,RECT),(dict(pic,image=dict(pic['image'],sha256=HD)),card,RECT),
                 (dict(pic,image=dict(pic['image'],size=[1934,1450])),card,RECT),
                 (dict(pic,sources=['OT']),card,RECT),(pic,dict(card,sha256=SD),RECT)]
    negatives += [(pic,card,r) for r in [[0,0,800,600],[-4,0,800,600],[4,.5,800,600],[-3,-.5,800,600],
                                          [-4,-.5,799,600],[-4,-.5,800,601]]]
    require(not any(accepts(*case) for case in negatives),'bad version accepted')
    for region in [(-.5,0,1,1),(0,-.5,1,1),(4,.5,797,599.5),(4,.5,796,600)]:
        try:
            sample(plate,region,(4,4))
        except ValueError:
            continue
        raise AssertionError(region)
    return {'fit_count':len(fits),'best':best,'next':fits[1][:3],'coarse': [x[1:3]+(x[3][i],) for i,x in enumerate(cells)],'fine':refits[0],'fine_best':[x[:2] for x in fine_cells],
            'coverage':796*599.5/(800*600),'edge_errors':edges,'old':prior['projected'],'new':corrected,
            'rejected':len(negatives)+4,'held_expression':True}
