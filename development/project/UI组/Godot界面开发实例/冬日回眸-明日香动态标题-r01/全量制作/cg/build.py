"""Build per-picture rig records from reviewed artwork keys. No image writes.
Run with Python 3.11+, Pillow and numpy. Sources and fresh outputs stay separate.
"""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
import math
import os
from collections import Counter
import numpy as np
from PIL import Image
from eyeline import supplements,attach
from reference_eyes import KEYS as PRIMARY_EYES
from reclassified_eyes import KEYS as ADDITIONAL_EYES
from reclassified import NOTES as ADDITIONAL_NOTES
from fringe import strands
import supplemental
KEYS=PRIMARY_EYES|ADDITIONAL_EYES
from anchors import CATALOG, ORIGINAL, OUT, P, HERE, ROOT, original, original_eyes

REVIEW = P / 'cg_review/decisions.jsonl'
EYE_NOTES = P / 'cg_eyes/coverage.jsonl'
TITLE_NOTES = {
    'asu21b':'原画笑闭，保持闭眼。',
    'cg_miy01':'只标画面右侧可见的眼睛，另一侧被刘海遮住。',
    'cg_miy05':'另一眼被刘海遮住。',
    'cg_miy05a':'窄缝微闭差分保留原眼。',
    'kob27a':'原画垂眼，保留眼睫的原有厚度。',
    'kob28a':'本幅合眼。睁眼版只在另一个图号上眨眼。',
    'nar13b':'笑闭差分保留原眼。','nar13c':'低头闭眼差分保留原眼。',
    'nar25a':'扎发闭眼差分保持原样。',
    'asu62':'后排睁眼人物单独眨眼，其余笑闭或以特殊表情入画。',
    'mis63':'两名清楚露眼的同伴错时眨眼，远处人物太小。',
    'mis63a':'画右更换夸张表情，只有左边的常规眼形眨眼。',
    'xx_01':'聚餐中两名可见双眼的同伴分别眨眼。笑闭、侧遮和背影保留原画。',
}
TITLE_NOTES.update({k:TITLE_NOTES['xx_01'] for k in ('xx_01a','e_xx_01a')})
TITLE_NOTES.update(ADDITIONAL_NOTES)
LABELS = {
    'miy01': ('山科京','烟店托腮，掌根贴脸，保留柜台斜边和右侧烟柜。'),
    'miy05': ('山科京','夕照窗边，领口的手慢于肩膀，左侧刘海遮眼。'),
    'hiy09': ('玉泉日和子','白衣同伴另起呼吸。手腕和相叠的衣领、前臂在接触处收住。'),
    'hiy10a': ('玉泉日和子','斜倚肩颈的手同动，围巾末端与发束各有余动。'),
    'mis74a': ('林田美咲','天台两人。面包、抓握的手和唇边一起转动，邻座扶膝，栏杆静止。'),
    'mis76': ('林田美咲','双手和彩册共用一块前臂区，门框固定。'),
    'nar13': ('凤鸣','领边的手和前臂慢于肩颈，保留原表情。'),
    'nar25': ('凤鸣','手指、发圈与侧脸共用受力区，扎发的衣袖延后。'),
    'ai_36a': ('香田亚衣','斜向回望，与毛领同伴的呼吸分开，砖墙设静止区。'),
    'ai_38': ('香田亚衣','搭肩处随承重者，两人呼吸错开，保留原泪光。'),
    'kob27': ('羽田小鸠','双手在衣领下后落，发侧蝴蝶结轻摆。'),
    'kob28a': ('羽田小鸠','泡袖先抬，手腕和提带在握持处收住。'),
    'asu20': ('渡来明日香','冬季回望，颈部围巾、发梢随动作回落，避开桥柱。'),
    'asu21': ('渡来明日香','夏季扶帽，手与帽沿同动，垂臂和缎带分别延迟。')
}
# Each explicitly reviewed sibling keeps its own image. Closed expressions
# are never opened by borrowing an unrelated face from the base.
SIBLINGS = {
    'cg_miy05a':'miy05','kob28':'kob28a','kob27a':'kob27','nar13b':'nar13',
    'nar13c':'nar13','nar25a':'nar25','asu21a':'asu21','asu21b':'asu21',
    'ai_36':'ai_36a','hiy10':'hiy10a','nar13a':'nar13'
}
HISTORICAL = {('cg_' if k.startswith('miy') else '')+k:k for k in LABELS}
HISTORICAL.update(SIBLINGS)
HISTORICAL.update({'e_asu20':'asu20','e_nar25':'nar25'})


def records(file):
    for line in file.read_text('utf-8-sig').splitlines():
        if line.strip():
            yield json.loads(line)


def flat(jsonable):
    return json.dumps(jsonable,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':'))


def save(path, text):
    payload = text.encode('utf8') if isinstance(text,str) else text
    if path.is_file() and path.read_bytes()==payload:
        return
    temp = path.with_name(path.name+'.partial')
    temp.write_bytes(payload)
    os.replace(temp,path)


def load_catalog():
    rows = {r['id']:r for r in records(CATALOG) if r.get('eligible') is True}
    review = {d['id']:d for d in records(REVIEW)} if REVIEW.is_file() else {}
    assert set(rows)==set(review), 'missing ordinary-scene review'
    from layouts import CARDS
    delta=[k for k,card in CARDS.items() if card['origin'].startswith('ota_delta:')]
    if delta:
        supplemental.append_reviewed(rows,review,delta)
    return rows, review


def verified(row):
    assert row['eligible'] is True and row['gallery_ids']
    path = (ROOT / row['file']).resolve()
    assert path.is_relative_to(ROOT) and path.suffix.lower()=='.png'
    with path.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest() == row['sha256'],row['id']
    with Image.open(path) as im:
        assert list(im.size)==row['size'],row['id']
        return np.asarray(im.convert('RGB'))


def rectangle(row):
    w,h = row['size']
    width = w*600/h
    if abs(width-800)<1:
        width = 800.
    return [round((800-width)*.5,5),0,round(width,5),600]


def zones(person):
    return sum(len(person[k]) for k in ('head','coat','arm','lock','pin','cuts'))


def finish_person(person,index):
    for region in ('head','coat','arm','lock','pin'):
        ds=[]
        for entry in person[region]:
            a = list(entry)
            assert 4<=len(a)<=7 and min(a[2:4])>=3,entry
            a += [0,1.,.56][len(a)-4:]
            assert 0<=a[5]<=1.0 and 0<=a[6]<1,entry
            ds.append(a)
        person[region]=ds
    phase = [.031,.577,.282,.806,.423,.913,.184,.683,.321,.07]
    periods = [4.63,5.37,4.27,4.91,5.17,4.43,5.03,4.74,4.36,5.56]
    if person.get('phase') is None:
        person['phase']=phase[index]
    person.setdefault('period',periods[index])
    assert 0<float(person['gain'])<=1.5
    assert person['head'] or person['coat'] or person['arm'] or person['lock']
    return person


def mapped(pt, rect, size):
    return (np.asarray(pt)-rect[:2])*np.asarray(size)/rect[2:]


def contour(knots):
    # Preserve a vertical corner at the original x instead of smearing it
    # across two evenly spaced samples. With a 17-column GPU budget a dense
    # profile loses only the least informative interior point at each step.
    result=knots.copy()
    assert np.all(np.diff(result[:,0])>0)
    while len(result)>17:
        y=(result[1:-1,0]-result[:-2,0])/(result[2:,0]-result[:-2,0])
        pred=result[:-2,1:]+y[:,None]*(result[2:,1:]-result[:-2,1:])
        distance=np.max(abs(pred-result[1:-1,1:]),axis=1)
        result=np.delete(result,int(distance.argmin()+1),axis=0)
    while len(result)<17:
        i=int(np.diff(result[:,0]).argmax())
        result=np.insert(result,i+1,.5*(result[i]+result[i+1]),axis=0)
    return result


def fit_eye(eye, asset, image, rect, reference):
    # Register in source-space, sampling ink pixels and their surroundings.
    # Calibration is independent on the two sides of an angled face.
    origin = np.array(eye['origin'],dtype=float)
    angle, factor = eye['angle'],eye['factor']
    axis = np.array([[math.cos(angle), math.sin(angle)],[-math.sin(angle), math.cos(angle)]])
    knots = np.asarray([z[:5] for z in eye['line']],dtype=float)
    lo,hi = knots[0,0],knots[-1,0]
    w,h = asset['size']
    align = np.zeros(2)
    if reference is not None:
        assert reference.shape[:2]==(1450,1934)
        xx,yy=np.meshgrid(np.linspace(lo-4,hi+4,55),np.linspace(knots[:,1].min()-4,knots[:,3].max()+4,39))
        pos = np.column_stack([xx.ravel(),yy.ravel()]) @ axis*factor + origin
        target = mapped(pos,rect,(w,h))
        old = np.rint(mapped(pos,[0.,0.,800.,600.],(1934,1450))).astype(int)
        grey = reference[old[:,1],old[:,0]].astype(float)
        def cost(dx,dy):
            xy=np.rint(target + [dx,dy]).astype(int)
            return np.abs(image[xy[:,1],xy[:,0],1].astype(float)-grey).mean()
        error,dx,dy=min((cost(i,j),i,j) for j in range(-6,7) for i in range(-6,7))
        eye['fit']=[int(dx),int(dy),round(float(error),2)]
        if error>32. or abs(dx)>=6 or abs(dy)>=6:
            return False
        align=np.array([dx,dy])*rect[2:]/np.array([w,h])
    eye['origin']=np.round(origin+align,6).tolist()
    eye['lo'],eye['hi']=float(lo),float(hi)
    if 'metric' in eye:
        points=contour(knots)
        eye['knots']=np.round(points[:,0],4).tolist()
        eye['line']=np.round(points[:,1:],3).tolist()
    else:
        eye['line']=np.round(np.stack([np.interp(np.linspace(lo,hi,17),knots[:,0],knots[:,j]) for j in range(1,5)],axis=1),3).tolist()
    swatch,weight=eye.pop('swatch',(knots,eye['weight']))
    swatch=np.asarray(swatch,dtype=float)
    left_edge,right_edge=swatch[0,0],swatch[-1,0]
    inset=.17*(right_edge-left_edge)
    xs=np.linspace(left_edge+inset,right_edge-inset,24)
    floor=np.interp(xs,swatch[:,0],swatch[:,3])
    gap=max(3.,min(11.,weight*.64))
    sample=np.asarray([[x,y+gap*dy] for x,y in zip(xs,floor) for dy in (1.,1.35,1.8,2.35)])
    sample=mapped((sample@axis)*factor/eye.get('metric',[1.,1.])+origin+align,rect,(w,h))
    xx=np.clip(sample[:,0].astype(int),0,w-1)
    yy=np.clip(sample[:,1].astype(int),0,h-1)
    # Use neighbouring cheek tones in the original palette. A dark street
    # scene cannot use the same tint as the lit studio, even at full blink.
    colors=image[yy,xx].astype(float)/255.
    skin=np.median(colors,axis=0)
    left,right=np.median(colors[:48],axis=0),np.median(colors[48:],axis=0)
    if np.max(abs(left-right))>.18:
        skin=left if left[0]>right[0] else right
    elif np.max(abs(left-right))>.01:
        skin=(left+right)*.5
        eye['shade']=np.round((right-left)*.5,4).tolist()
    eye['skin']=np.round(skin,4).tolist()
    if 'metric' in eye and 'fringe' not in eye:
        eye['fringe']=strands(dict(eye,sheet_offset=rect[:2]),image,axis,skin)
    return True


def historical(row,originals):
    k=row['variant']
    scene=HISTORICAL[k]
    if k.startswith('e_'):
        assert row['sha256']==originals['__rows__']['cg:'+k[2:]]['sha256']
    people=copy.deepcopy(originals[scene])
    if k in SIBLINGS:
        for person in people:
            person['eyes']=[]
    if k=='kob28':
        people[0]['eyes']=copy.deepcopy(originals['__eyes__'])
    actor,reason=LABELS[scene]
    if k=='nar25a':
        reason='头部和抬起的手一同微转，保留手势差分。'
    return dict(people=people,actor=actor,reason=reason,origin='fifteen:'+scene,
                ref='kob28' if k=='kob28' else scene if k not in SIBLINGS else None)


def make_item(row,visual,extra=()):
    image=verified(row)
    rect=visual.get('rect',rectangle(row))
    ref=visual.get('ref')
    reference=None
    if ref and any(a.get('eyes') for a in visual['people']):
        with Image.open(ORIGINAL/'art/routes'/f'{ref}.png') as im:
            reference=np.asarray(im.convert('RGB'))[:,:,1]
    if extra:
        assert reference is None
        attach(visual['people'],row,rect,extra)
    people = []
    assert len(visual['people'])<=10
    for i,a in enumerate(visual['people']):
        person=finish_person(a,i)
        for e in person.get('eyes',[]):
            assert fit_eye(e,row,image,rect,reference), ('eye reference did not register',row['id'],i)
        people.append(person)
    assert sum(map(zones,people))<=80 and sum(len(p['eyes']) for p in people)<=8, row['id']
    return dict(sha256=row['sha256'],size=row['size'],group=row['group'],variant=row['variant'],
        actor=visual['actor'],reason=visual['reason'],origin=visual['origin'],rect=rect,
        mode='motion' if people else 'static', people=people)


def on_record(row,card,notes):
    code=row['id']
    name=row['variant']
    eyes=[len(a['eyes']) for a in card['people']]
    note=TITLE_NOTES.get(name,'')
    if code in notes:
        report=notes[code]
        assert row['sha256']==report['sha256'] and sum(eyes)==report['eyes'],code
        note=report['reason']
    if card['mode']=='static':
        note='静态原画。'+card['reason']
    if not sum(eyes) and not note:
        note='保留原眼，未提供可验证的完整眼睑轮廓。'
    eye_source='retained'
    if sum(eyes):
        if name in KEYS:
            eye_source='measured'
        elif name in HISTORICAL:
            eye_source='registered'
        else:
            eye_source='cg_eyes'
    return dict(id=code,sha256=row['sha256'],group=row['group'],mode=card['mode'],actor=card['actor'],
        people=len(card['people']),eyes=sum(eyes),eyes_by_actor=eyes,eye_source=eye_source,eye_note=note,
        regions=sum(map(zones,card['people'])),origin=card['origin'],reason=card['reason'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--phase01',action='store_true',help='Use the authorized isolated library snapshot.')
    args=parser.parse_args()
    rows,review=load_catalog()
    originals=original()
    originals['__rows__']=rows
    originals['__eyes__']=original_eyes()['kob28']
    items={}
    coverage=[]
    from layouts import layout_for, HOLD, CARDS
    assert not set(HOLD).intersection(set(CARDS)|set(HISTORICAL))
    assert not set(CARDS).intersection(HISTORICAL)
    assert set(CARDS)|set(HISTORICAL)=={r['variant'] for k,r in rows.items() if
        review[k]['decision']=='ordinary' and review[k]['evidence'] and r['variant'] not in HOLD}
    extra,delegated=supplements(rows,review,CARDS)
    notes=supplemental.table(EYE_NOTES,'id')
    assert set(notes)==delegated, 'eye review and landmark records differ'
    blocked={r['sha256'] for k,r in rows.items() if
        review[k]['decision']!='ordinary' or r['variant'] in HOLD}
    matched={}
    old=(HERE/'r3-retained.json').read_bytes()
    assert hashlib.sha256(old).hexdigest()=='8d42727f2e2819c94f1d5cf2f1616dc085f99be3fe9a943066de944b5cca4e4d'
    archived=json.loads(old)['items']
    vetted=supplemental.table(supplemental.VISUAL,'key')
    library=supplemental.signed_library(args.phase01)
    for key,row in rows.items():
        k=row['variant']
        decision=review.get(key,{})
        visual=None
        ordinary=decision.get('decision')=='ordinary' and decision.get('evidence')
        if k in HISTORICAL and ordinary:
            visual=historical(row,originals)
        elif ordinary:
            visual=layout_for(row)
        if visual:
            assert row['sha256'] not in blocked, key
            if key in archived:
                # Engineering evidence only. Never read the underlying art again.
                card=archived[key]
                assert card['size']==row['size'] and card['sha256']==row['sha256'],key
            else:
                assert supplemental.approved(row,vetted,library),('missing positive evidence',key)
                card=make_item(row,visual,KEYS.get(k,extra.get(row['sha256'],[])))
            if key=='cg:ota_yy_01':
                assert row['selected_source']=='OTV' and row['selected_asset_key']=='CG.cpk::YY_32.png'
                card.update(variant='yy_32',source='OTV',scene_source='OTA')
            signature=flat([card['size'],card['mode'],card['rect'],card['people']])
            assert matched.setdefault(row['sha256'],signature)==signature, ('different alias motion',key)
            items[key]=card
            coverage.append(on_record(row,card,notes))
        else:
            reason=(HOLD.get(k) if ordinary else None) or decision.get('reason') or '待核查'
            coverage.append(dict(id=key,group=row['group'],mode='excluded',reason=reason,
                gate='visual' if ordinary else 'context'))
    assert set(archived)<=items.keys()
    payload=flat(dict(schema='wings-cg-v1',items=items))+'\n'
    outputs={OUT/'index.json':payload.encode(),
             HERE/'approved_visual.json':(flat(sorted(items))+'\n').encode(),
             HERE/'coverage.jsonl':(''.join(flat(r)+'\n' for r in coverage)).encode()}
    for path,data in outputs.items():
        if args.check:
            assert path.read_bytes()==data,path
        else:
            save(path,data)
    print(len(rows),'candidate rows',Counter(c['mode'] for c in coverage))
    print(len({c['group'] for c in items.values()}),'groups',len({c['sha256'] for c in items.values()}),'art files')
    print('people/dynamic',Counter(len(c['people']) for c in items.values()),
          'eyes',sum(len(p['eyes']) for c in items.values() for p in c['people']))


if __name__=='__main__':
    assert __debug__
    main()

