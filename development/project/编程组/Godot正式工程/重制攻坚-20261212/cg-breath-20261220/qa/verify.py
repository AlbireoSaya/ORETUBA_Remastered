"""Read-only verification. The optional report is new evidence and is never overwritten."""
import sys,json,re,collections,argparse,hashlib
from pathlib import Path
Q=Path(__file__).resolve().parent
sys.path[:0]=[str(Q),str(Q.parent/'release')]
import run
from run import W, T, base, need, checked, sha, read
import breath_r02
from breath_r02 import m
from PIL import Image
import numpy as np
R01='0516b30a2d47dd5595b3c565b414c450ad18af47a4402d0ea4ad52880ad8b815'
R02='f483d94b663512c9415f2f26e34bdab879681396f5d1ac634d66f0d487f88221'
RECEIPTS={
 'base01':('breath',run.P0,'d3b42a6dd4c5945e1d979953a1207b630f4498eb1008bdef7568b9f09d20c171'),
 'first01':('breath',R01,'c0daea28875cbf6d25e69ae7c67b97e7c6d48e764a4b4a6119db4424062a73fd'),
 'story01':('story',R01,'37291299b5fa610c3da3e42a7c73bfcf13028f2bc765c566209f74ebfafce692'),
 'matrix01':('matrix',R02,'8249ea0fca3b4adda198623e27e399b7d77748517a092b6f16e49b523046f6ba'),
 'cold01':('delta',R02,'dbcf406846220978971abef03c17380de0bdba8207980b05f1245bb8c3003022')}
BOX={
 'AI_07':{'marked':[751,265,1092,552],'rail':[884,363,929,431],'ends':[956,391,1057,491],
          'eye1':[425,323,552,450],'eye2':[590,290,760,425]},
 'AI_02':{'marked':[680,498,977,790],'lips':[775,595,830,640],'chin':[742,659,840,708],'cheek':[845,524,908,592],
          'eye1':[555,488,709,625],'eye2':[740,372,923,510]}}
TIMES={'early':.05,'rise':.88,'shut':1.18,'open':1.18,'peak':1.65,'fall':2.7,'late':4.25}
def receipt(label):
    kind,pin,done=RECEIPTS[label]
    root=W/label
    job=root/kind
    final=read(checked(root/'complete.json',done))
    proof=read(checked(root/'run.json',final['run']))
    need(proof['case']==kind and proof['label']==label and proof['pack']==pin and final['exit']==0,'case')
    need(proof['side']==run.SIDE and proof['policy']==base.PINS[base.DATA/'age-rating-r01.json'] and proof['catalog']==run.CAT,'controls')
    need(proof['runner']==sha(Q/'run.py') and proof['guard']==sha(base.SEAT) and proof['ticket']==run.ticket(
        {k:v for k,v in proof.items() if k not in ('seed','files','ticket')}),'input binding')
    for key,digest in proof['files'].items():checked(root/'host'/m.f.relative(key),digest)
    for key,digest in final['receipt'].items():checked(job/m.f.relative(key),digest)
    need(proof['files'][run.PACK]==pin and proof['files'][run.ASSET]==run.SIDE and proof['files'][m.EXE]==m.BASELINE[m.EXE]['sha256'],'host')
    need(proof['files']['story_regression.gd']==proof['probe'] and checked(root/'probe.gd',proof['probe']).read_bytes().endswith((Q/(kind+'.gdpart')).read_bytes()),'probe')
    base.terminal_ok(read(job/'seat.json'))
    need(not re.search(r'SCRIPT ERROR|ERROR:|Parse Error|正式剧情停止在',(job/'game.log').read_text('utf8')),'log')
    r=read(job/'result.json')
    need(r['ok'] and r['all_ages'] and r['profile']=='cleared' and r['pin']==pin and r['case']==kind and
         all(r['checks'].values()) and not r['errors'] and r['groups']==688 and r['ages']==940,'case outcome')
    need((kind=='breath' and len(r['screens'])==16) or (kind!='breath' and not r['screens'] and not list(job.glob('*.png'))),'capture scope')
    return r,dict(pck=pin,kind=kind,complete=done,result=final['receipt']['result.json'],checks=len(r['checks']),probe=proof['probe'])
def compare():
    before=m.pk.parse(m.pinned(m.OUT/'preview01'/m.PACK,R01,shared=True))
    after=m.pk.parse(m.pinned(m.OUT/'breath01'/m.PACK,R02,shared=True))
    need(list(before)==list(after) and {k for k in after if after[k]!=before[k]}=={m.PATH+'surface.gd',m.PATH+'contract.gd'},'unexpected r02')
    old=m.pk.parse(m.pinned(m.BASE_PATH/m.PACK,run.P0,shared=True))
    need(list(old)==list(after) and len(old)==782 and {k for k in old if old[k]!=after[k]}==m.FILES,'unexpected scope')
    m.signatures(after);m.h.fast_check(after)
    name=m.PATH+'surface.gd'
    raw=before[name]; target=after[name]
    need(before[m.PATH+'contract.gd'].replace(m.sha(raw).encode(),m.sha(target).encode())==after[m.PATH+'contract.gd'],'contract scope')
    def rest(blob):
        return json.loads(blob.split(b'const REST := ')[1].splitlines()[0])
    a=rest(raw); b=rest(target)
    need(re.sub(rb'(?m)^const REST := .*$',b'',raw)==re.sub(rb'(?m)^const REST := .*$',b'',target),'runtime drift')
    d=read(checked(m.B/'motion/r02/r02.json',breath_r02.SEAL))
    key=d['sha']
    need(a.keys()==b.keys() and [k for k in b if a[k]!=b[k]]==[key] and b[key]==d['new'],'coordinate drift')
    links=json.loads(after[m.PATH+'links.json'])
    items=json.loads(after[m.PATH+'index.json'])['items']
    uses=[(group,k,v['id']) for group in ('story','gallery') for k,v in links[group].items() if items[v['id']]['sha256']==key]
    need(uses==[('story','67451','cg:e_ai_02')] and links['story']['67451']['request']==d['request'],'wrong correction')
    return links,dict(key=key,before=a[key],after=b[key],uses=uses,unchanged_from_gallery02=len(old)-len(m.FILES),unchanged_from_preview01=len(old)-2)
def metrics(delta):
    return dict(area=delta.size,changed=int(np.sum(delta>0)),at_least_8=int(np.sum(delta>=8)),max=int(delta.max()),mean=round(float(delta.mean()),5))
def get(delta,box):
    x,y,a,b=box
    return metrics(delta[y:b+1,x:a+1])
def observation(r,lab,name):
    rec=r['series']['standard-'+name]
    results={}
    for quality,hz in [('low',12),('standard',24),('high',30)]:
        q=r['series'][quality+'-'+name]
        need(q['quality']==quality and q['hz']==hz and q['eyes']==q['people']==2 and q['zoom']==1.25 and q['bounds']==rec['bounds'] and
             q['still']==rec['still'] and q['rect']==rec['rect'] and q['image']==rec['image'] and q['id']==rec['id'],'mode')
        natural=[x for x in q['natural'] if 'raw' in x]
        need(len(natural)==3 and [x['channels'][0]['closure']>.8 for x in natural]==[False,True,False] and
             natural[1]['raw'] not in (natural[0]['raw'],natural[2]['raw']),'natural blink')
        results[quality]={'seconds':[round(x['t'],4) for x in natural],'frames':len(q['natural'])}
        for key,time in TIMES.items():
            state=q['phase'][key]
            need(state['t']==time and state['channels'][0]['closure']==int(key=='shut') and
                 state['raw']==rec['phase'][key]['raw'],'phase or quality drift')
    pics={}
    for key in [*TIMES,'original']:
        tag=name+'-'+key
        screen=r['screens'][tag]
        need(screen['visible']==name and screen['raw']==(rec['still'] if key=='original' else rec['phase'][key]['raw']),'screen identity')
        with Image.open(checked(W/lab/'breath'/(tag+'.png'),screen['sha256'])) as im:
            need(im.size==(1920,1080),'size')
            pics[key]=np.asarray(im)[:,:,:3].astype('int16')
    span=np.ptp(np.stack([pics[tag] for tag in TIMES if tag!='shut']),axis=0).max(-1)
    blink=np.abs(pics['shut']-pics['open']).max(-1)
    eyes=np.zeros(span.shape,dtype=bool)
    roi={}
    for key,box in BOX[name].items():
        roi[key]={'box':box,'breathing':get(span,box),'blink':get(blink,box)}
        if key.startswith('eye'):
            x,y,a,b=box;eyes[y:b+1,x:a+1]=True
            need(roi[key]['blink']['at_least_8']>1000,'eye')
    yy,xx=np.where(span>0)
    need(len(xx)>0,'no breathing')
    if lab=='first01':
        need(not np.any(blink[~eyes]) and not np.any(span[eyes]) and roi['marked']['breathing']['changed']==0,'unwanted motion')
    return dict(id=rec['id'],sha256=rec['image'],bounds=rec['bounds'],natural=results,regions=roi,original=rec['still'],
        breathing=metrics(span),breathing_bounds=[int(xx.min()),int(yy.min()),int(xx.max()),int(yy.max())],blink=metrics(blink),outside_eye_blink=metrics(blink[~eyes]))
def pair(q):
    a,b,c=q['raw']
    return q['ok'] and a==c!=b and all(re.fullmatch('[0-9a-f]{64}',v) for v in (a,b,c))
def verify_matrix(r,links):
    old=links['gallery']
    need((r['dynamic_count'],r['dynamic_groups'],r['blink'],r['breath'])==(223,136,128,95) and not r['faults'],'counts')
    rows=r['entries']
    need(len(rows)==223 and len(set(r['stills'])|{v['id'] for v in rows})==229 and len(r['stills'])==6 and
        len({v['group'] for v in rows})==136 and set(old)==set(r['stills'])|{v['id'] for v in rows},'full admission')
    for k,v in r['stills'].items():
        need(v['id']==old[k]['id'] and v['sha256']==old[k]['image']['sha256'] and v['visible']==v['label'] and
             v['active']==0 and v['quiet'] and not v['tagged'] and v['state']=='still' and v['raw']==v['second'] and
             (v['disabled'] if v['has_toggle'] else True) and v['has_toggle']==(v['in_group']>0),'still')
    for v in rows:
        x=old[v['id']];q=v['pair']
        need(v['retired'] and v['match'] and x['image']['sha256']==v['image'] and x['id']==v['motion_id'] and
             x['rect']==v['rect'] and v['mode']==x['mode'] and pair(q),'row')
        need((q['closure']==0 and 0<q['peak']<=.100001) if x['mode']=='breath' else q['closure']==1,'motion class')
    return dict(shader=collections.Counter(v['shader'].split('/')[-1] for v in rows),elapsed_ms=r['elapsed_ms'],
        breath=sum(v['mode']=='breath' for v in rows),blink=sum(v['mode']=='motion' for v in rows),
        still=sorted(v['id'] for v in r['stills'].values()),groups=r['dynamic_groups'])
def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--record',action='store_true')
    args=cli.parse_args()
    links,delta=compare()
    rows={};runs={}
    for lab in RECEIPTS:rows[lab],runs[lab]=receipt(lab)
    need(runs['base01']['probe']==runs['first01']['probe'],'different test')
    pics={lab:{name:observation(rows[lab],lab,name) for name in BOX} for lab in ('base01','first01')}
    for name in BOX:
        a,b=[pics[lab][name] for lab in ('base01','first01')]
        need(all(a[k]==b[k] for k in ('id','sha256','original','bounds')),'art changed')
        print(name,a['regions']['marked']['breathing'],b['regions']['marked']['breathing'])
    table=verify_matrix(rows['matrix01'],links)
    cold=rows['cold01']['proof']
    need(cold['zoom']==4 and cold['shader'].endswith('/custom.gdshader') and pair(cold['breath']) and pair(cold['blink']),'cold case')
    story=rows['story01']['event']
    ref=links['story']['53467']
    need(story['request']==ref['request'] and story['sha']==ref['sha'] and story['id']==ref['id']=='cg:ai_07' and
         story['elapsed_ms']>=6500 and story['location']==['OT','s04_13b.sob','line-89'],'story')
    brief={k:v for k,v in story.items() if k!='frames'}
    brief['samples']=len(story['frames'])
    brief['blink']=[s for s in story['frames'] if 'upper_left' in s]
    need(len(brief['blink'])==3 and [s['channels'][0]['closure']>.75 for s in brief['blink']]==[False,True,False],'story blink')
    report=dict(format='cgbreath-windows/1',verifier=sha(Q/'verify.py'),runs=runs,delta=delta,measures=pics,matrix=table,custom=cold,story=brief)
    payload=m.canonical(report)
    if args.record:m.emit(W/'breath01-qa.json',payload)
    print(table,'report',m.sha(payload))
if __name__=='__main__':main()
