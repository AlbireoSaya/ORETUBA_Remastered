"""Two HIY07C window samples appended to an authorized cleared-catalogue regression.
No engine launch entry. Imports do not change the caller's WORK, environment or existing tests.
"""
from pathlib import Path
import hashlib
import json
import math
import struct
import os
import re
import sys

HERE=Path(__file__).resolve().parent
F=HERE.parents[1]
ROOT=next(p for p in F.parents if (p/'Galgame.md').is_file())
I=ROOT/'临时/Wingless-FullMotion-20261219/formal'
WORK=I/'voice/visible'
DATA=ROOT/'成品/我们没有翅膀 重制版/formal_data'
PART=HERE/'hiy_window02.gdpart'
CURVES=F/'voice/project/motion/voice/curves.bin'
NODE='Prelude:p03_01c.sob'
SCENE='p03_01c.sob'
TRACK='6ebe31f0a99000ccceb729b0ddec57770ca8a91873c3c82d9dfc8722937d4862'
ART='Prelude:CHR.LPK/hiy07c.elg'
SHA='48b600ed23d94abc25488bee1b1670031b44156fdb10fbfd970907ecb5ce3f65'
PORTRAIT='portrait:hiy07c'
HEAD='prelude:p03_01c.sob:text:'
FOCUS=HEAD+'9348:0'
FACE=(234,215,278,221)
MOUTH=(361,363,30,13)
MARKER='\tif data.errors.is_empty() and not data.checks.has("home"):check(false,"home-not-reached")'
STAMP='# HW02: '

def need(ok,why):
    if not ok:raise RuntimeError('HIY07C: '+str(why))

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf-8-sig'))

def attach(source:bytes,case='restores')->bytes:
    """Append after the original driver's successful home. Preserve original member cases and checks."""
    need(re.fullmatch(r'[a-z][a-z0-9_-]{1,42}',case) and case!='duet','cleared case only')
    text=source.decode('utf8')
    need(text.count(MARKER)==1 and STAMP not in text and '_hw_run(' not in text,'unexpected base or duplicate')
    need(f'"{case}":await ' in text and 'func _live_pre(' in text and 'func _to_chapter(' in text,'host interface')
    body=PART.read_text('utf8')
    need(':=' not in body and body.count('.get_image()')==1 and body.count('.save_png(')==1,'readback sites')
    for line in body.splitlines():
        need(' ' not in line[:len(line)-len(line.lstrip())],'mixed indentation')
        if line.lstrip().startswith(('const ','var ')):
            need(re.match(r'^\t*(const|var) \w+:\w+(?:=| =|$)',line),'untyped local')
    need(not re.search(r'_write_slot|_restore_slot|_read_slot|_change\(|_save_game|\.play\(|\.seek\(|\.load\(',body),
         'extra persistence, mode mutation or playback')
    hook=(MARKER+f'\n\tif scenario=="{case}" and data.errors.is_empty():\n'
          '\t\tif not check(await _hw_run(),"hiy-window"):\n\t\t\tfinish()\n\t\t\treturn')
    return (text.replace(MARKER,hook,1).rstrip()+'\n\n'+STAMP+case+'\n'+body).encode('utf8')

def inputs(raw:bytes)->dict:
    text=raw.decode('utf8')
    need(text.count(STAMP)==1 and text.endswith(PART.read_text('utf8')),'missing fragment')
    case=text.split(STAMP)[1].splitlines()[0]
    need(f'if scenario=="{case}" and data.errors.is_empty():' in text,'missing hook')
    gate=read(DATA/'age-rating-r01.json')
    need(NODE not in gate['chapter_ids'] and NODE not in gate['scenes'] and ART not in gate['gallery_assets'],'ordinary route')
    runner=DATA/'chapter-entry/chapter-entry-r01.bin'
    stage=DATA/'prelude-image-admission'
    ref=next(x for x in read(stage/'index.json')['scenes'] if x['scene']==SCENE)
    f=stage/ref['file']
    need(sha(f)==ref['sha256']=='4073e7248160d9d0fea1a2f0cef019fd7372d0b83b8b5a8f63cb0d408e1ab6a0','picture table')
    call=read(f)['calls']['9308']
    row=call['rows'][0]
    need(not call['held'] and call['method']=='actor_pose_cross' and row['request']['asset_key']==ART
         and row['parts']['main']['sha256']==SHA and row['parts']['main']['raster_size']==[730,1148],'call')
    profile=F/'identity/project/motion/identity/profile-hiy.json'
    item=read(profile)[PORTRAIT]
    need(item['character_id']=='hiy' and item['eligible'] and item['sha256']==SHA
         and tuple(item['facial']['mouth']['rect'])==MOUTH,'registered mouth')
    evidence=read(WORK/'evidence.json')
    need(sha(WORK/'best.json')==evidence['outputs']['best.json'] and
         sha(WORK/'evidence.json')=='e96d0e7f0e04114b885ba48a879a6db5db4156312292926c85cd3b2f1a9caf16','source evidence')
    anchor=read(WORK/'best.json')['hiy']
    need(anchor['step']==FOCUS and anchor['name']=='HIY0069' and anchor['voice_key']==TRACK and
         anchor['request']==ART and anchor['stage']['pc']==9308 and anchor['stage']['source_sha256']==ref['source_sha256']
         and NODE.encode() in runner.read_bytes(),'ordinary entrance and track')
    need(sha(CURVES)==read(I/'voice/r03/audit-final.json')['data'],'original curve bank')
    return dict(case=case,patch=sha(PART),verify=sha(Path(__file__)),probe=hashlib.sha256(raw).hexdigest(),
                stage=ref['sha256'],identity=sha(profile),voice=TRACK,curves=sha(CURVES),assets=SHA,
                chapter_bank=sha(runner),domain='cleared',ordinary_only=True,expected_crops=2)

def equation(parts):
    value=(1.,0.,0.,1.,0.,0.)
    for part in parts:
        a,b,c,d,x,y=value
        i,j,k,l,u,v=part
        value=(a*i+c*j,b*i+d*j,a*k+c*l,b*k+d*l,a*u+c*v+x,b*u+d*v+y)
    return value

def transformed(affine,region):
    a,b,c,d,x,y=affine
    u,v,w,h=region
    need(a>0 and d>0 and abs(b)+abs(c)<.0001,'unexpected projection')
    return (a*u+c*v+x,b*u+d*v+y,a*w,d*h)

def levels():
    with (I/'voice/r03/measurements.jsonl').open(encoding='utf8') as f:
        item=next(json.loads(line) for line in f if TRACK in line)
    need(item['key']==TRACK,'curve key')
    with CURVES.open('rb') as f:
        f.seek(item['offset'])
        return [v/15. for n in f.read(item['bytes']) for v in (n&15,n>>4)]

def check_curve(driver,pts):
    t=driver['position']
    need(math.isfinite(t) and 0<=t<5.1 and driver['active'] and driver['character_id']=='hiy','speaker')
    u=t*50
    i=math.floor(u)
    need(i+1<len(pts),'sample range')
    y=pts[i]+(pts[i+1]-pts[i])*(u-i)
    need(abs(driver['mouth']-y)<.0001 and abs(driver['level']-y)<.0001,'mouth timing')

def page_raster(layout):
    # Match Vector2's single-precision multiplication and the positive Godot round.
    single=lambda x: struct.unpack('<f',struct.pack('<f',x))[0]
    w,h=layout['stage']
    cw,ch=layout['content']
    sw,sh=layout['window']
    need(layout['canvas']==[800,600] and min(w,h,sw,sh)>0,'logical canvas')
    if min(cw,ch)>0:
        z=min(single(sw/cw),single(sh/ch))
        w,h=single(w*z),single(h*z)
    scale=min(2.4,max(1.,min(single(w/800),single(h/600))))
    return [math.floor(single(v*single(scale))+.5) for v in (800,600)]

def verify_raster(s):
    layout=s['layout']
    expected=page_raster(layout)
    need(layout['actual']==layout['expected']==s['vp']==expected,'physical page')
    a,b=expected
    need(compatible(layout['xf'],[a/800,0,0,b/600,0,0]),'canvas transform')
    need(compatible(s['matrices'][2],[s['display'][0]/a,0,0,s['display'][1]/b,0,0]),'raster to display')

def compatible(a,b):
    return len(a)==len(b) and all(math.isfinite(x) and abs(x-y)<.00002 for x,y in zip(a,b))

def assess(job,result)->dict:
    """Postprocess only the signed captures. Never open a player profile or touch the caller's old files."""
    from PIL import Image
    need(job.is_absolute() and job.is_relative_to(I) and job.resolve()==job and job.drive.upper()=='X:','job')
    folder=job.parent
    run=read(folder/'run.json')
    raw=(folder/'probe.gd').read_bytes()
    given=inputs(raw)
    need(run['checks']['hiy_window']==given and run['files']['story_regression.gd']==run['probe']==given['probe']
         and run['case']==given['case']==result['case'] and
         read(job/'launch.json')['pin']==sha(folder/'run.json'),'actual merged probe')
    need(read(job/'result.json')==result and result['checks']['hiy-window'] and result['checks']['home']
         and result['ok'] and not result['errors'] and result['all_ages'] and result['mode']=='live'
         and result['profile']=='cleared','ordinary title')
    h=result['hiy_window']
    need('failure' not in h,'failed live gate')
    need(h['pack']==run['pck']==result['pin']==run['files']['Wingless.pck'] and h['case']==result['case'],'pack')
    need(h['entry_title'] and h['exit_title'] and h['begin_domain']==h['end_domain']=='cleared'
         and h['final_policy']['scope']=='title' and h['final_policy']['active']['voice']==0
         and h['final_policy']['active']['actors']==0,'title and cleanup')
    need(h['entry']==['Prelude',SCENE,HEAD+'344:0'] and h['lead']==HEAD+'9152:0' and h['visited']>1
         and len(h['body'])==64,'progression')
    mode=h['policy']['mode']
    requested=h['policy']['requested']
    need((requested=='auto' and mode in ('standard','low')) or
         (requested==mode and mode in ('high','low')),'actual mode')
    shots=h['shots']
    need(set(shots)=={'rest','open'} and shots['open']['frame']>shots['rest']['frame']
         and shots['open']['time_us']>shots['rest']['time_us'] and 0<=h['first']['seconds']<1.11,
         'natural time order')
    need(all(shots['rest'][k]==shots['open'][k] for k in
             ['actor_node','page','surface','rect','mouth_rect','request','window','vp','display']),
         'front page changed')
    for state in [h['first'],shots['rest']['voice'],shots['open']['voice']]:
        need(state['stream']==h['first']['stream'] and state['player']==h['first']['player']
             and state['hash']==state['page']==TRACK and state['bus']=='FormalVoice' and
             state['playing'] and not state['paused'] and abs(state['duration']-5.1)<.04,'continuous track')
    pts=levels()
    faces={}
    checks={}
    for tag,s in shots.items():
        q=s['request']
        need(q['asset_key']==ART and q['scene']==SCENE and q['source']=='Prelude' and q['role']=='character_image'
             and q['site']['pc']==9308 and s['page'] in (0,1) and s['where']==['Prelude',SCENE,FOCUS]
             and s['stage']=='res://candidate_stage_p020304.gd' and s['body']==h['body'] and s['policy']==h['policy'],
             'page identity')
        person=s['actor']
        need(person['character_id']=='hiy' and person['target']==person['id']==PORTRAIT and
             person['count']==1 and person['slot']=='0' and person['kind']=='prelude' and
             person['mode']=='dynamic' and person['mix']>=.999,'visible target')
        t=s['voice']['seconds']
        check_curve(s['clock'],pts)
        need(abs(s['clock']['position']-t)<=.13 and abs(s['clock']['mouth']-person['mouth'])<.0001,'actor clock')
        if tag=='rest':need(1.30<=t<=1.94 and person['mouth']<=.0101,'rest')
        else:need(2.2<=t<=4.65 and person['mouth']>=.7399,'open')
        need(len(s['matrices'])==5 and s['layout']==shots['rest']['layout'],'page viewport')
        verify_raster(s)
        xf=equation(s['matrices'])
        need(all(math.isfinite(x+y) and abs(x-y)<.002 for x,y in zip(xf,s['product'])),'transform product')
        for field,rect in [('rect',FACE),('mouth_rect',MOUTH)]:
            ideal=transformed(xf,rect)
            need(all(-.002<=x-y<=1.002 for x,y in zip(ideal,s[field])),'final window crop')
        x,y,w,z=s['rect']
        u,v,m,n=s['mouth_rect']
        need(0<=x<=u and 0<=y<=v and u+m<=x+w<=s['window'][0] and
             v+n<=y+z<=s['window'][1] and m>=7 and n>=3,'capture bounds')
        name=f'hiy07c-{tag}.png'
        path=job/name
        need(s['file']==name and path.resolve()==path and path.is_file() and sha(path)==s['sha256'],'PNG identity')
        with Image.open(path) as face:
            need(face.format=='PNG' and face.size==(w,z),'face extent')
            faces[tag]=face.convert('RGB')
        checks[tag]=dict(file=name,sha256=s['sha256'],frame=s['frame'],audio_s=t,clock_s=s['clock']['position'],
                         mouth=person['mouth'],blink=person['blink'])
    # Count a real native-window pixel change, separately from judging the visible expression.
    changes=[]
    for col in range(u-x,u-x+m):
        for row in range(v-y,v-y+n):
            opened=faces['open'].getpixel((col,row))
            closed=faces['rest'].getpixel((col,row))
            changes.append(max(abs(a-b) for a,b in zip(opened,closed)))
    need(max(changes)>8 and shots['open']['sha256']!=shots['rest']['sha256'],'no visible mouth-area signal')
    return dict(version='hiy-window-r02',pack=h['pack'],probe=run['probe'],source=ART,entry=NODE,step=FOCUS,pc=9308,
                actor=PORTRAIT,layout=shots['rest']['layout'],recording='HIY0069',original=TRACK,requested=requested,actual=mode,
                domain=h['end_domain'],home=h['exit_title'],face=[x,y,w,z],mouth=[u,v,m,n],samples=checks,
                delta_pixels_gt8=sum(p>8 for p in changes),delta_pixels_gt32=sum(p>32 for p in changes),
                total_pixels=m*n,driver='Dummy',full_screen_saved=False,manual_review='pending inspection of both face windows')

def offline():
    """Build a syntax and composition receipt, never provision a host."""
    need(sys.dont_write_bytecode and os.name=='nt' and ROOT.drive.upper()=='X:' and __debug__,'X: python -B')
    temp=WORK/'temp'
    need(temp.is_dir() and temp.resolve()==temp,'temporary directory')
    for k in ('TEMP','TMP','TMPDIR','USERPROFILE','APPDATA','LOCALAPPDATA','XDG_CACHE_HOME','HOME'):
        os.environ[k]=str(temp)
    sys.path.insert(0,str(F/'regression'))
    import bundle,combined,isolate,regress,r04
    regress.WORK=isolate.WORK=WORK
    # A real template assembled for the current shared runner, without a candidate pack.
    base=bundle.source('restores')
    built=attach(base)
    combined.parse_gd(built)
    data=inputs(built)
    need(built.count(b'await _hw_run()')==1 and built.count(b'func _hw_run()')==1 and
         built.count(b'.save_png(')==base.count(b'.save_png(')+1,'one added capture site')
    other=attach(r04.source(),case='prelude')
    combined.parse_gd(other)
    need(inputs(other)['case']=='prelude','plain template')
    denied=0
    for bad,case in [(built,'restores'),(r04.source(),'duet'),(base,'missing')]:
        try:attach(bad,case)
        except RuntimeError:denied+=1
    need(denied==3,'case selection')
    # Historical data exercises the timing, never the missing HIY image or the next build.
    old=WORK/'hiy07/hiy/result.json'
    need(sha(old)=='3db66e6d1f09e59fcf6d1e1d2eca290a3755fee7ba9670ace169fde844169199','historical trace')
    pts=levels()
    counts={'rest':0,'open':0}
    for v in read(old)['trace']:
        if v['phase']!='natural' or not v['audio'].get('playing') or v['actor'].get('id')!=PORTRAIT:continue
        q=v['sample']
        if not q.get('active'):continue
        check_curve(q,pts)
        t=v['audio']['seconds']
        if abs(q['position']-t)>.13:continue
        if 1.3<=t<=1.94 and 1.2<=q['position']<=2.04 and q['mouth']<=.01:counts['rest']+=1
        if 2.2<=t<=4.65 and 2.16<=q['position']<=4.66 and q['mouth']>=.74:counts['open']+=1
    need(min(counts.values())>0,'historical capture windows')
    # Reuse the real BOK final-window calibration including its 239.7 px left margin.
    bok=WORK/'bokview07/bokview/result.json'
    need(sha(bok)=='296ca3568c4486649e851c97c146368e42fcc03dcaa6ff9675c9cc599828e846','historical projection')
    actual=read(bok)['shots']['open']
    item=next(a for a in actual['tree']['branch'] if 'face_canvas' in a)
    def values(text):return [float(v)for v in re.findall(r'-?(?:\d+(?:\.\d*)?|\.\d+)',text)]
    terminal=values(actual['final'])
    chain=[terminal,values(item['canvas'])]
    need(list(map(int,transformed(equation(chain),(178,118,267,264))))==[828,133,240,237],'centering')
    need(list(map(int,transformed(equation(chain),(267.75,317.5,86.25,10))))==[909,312,77,9],'lips')
    # Equivalent split into an 800x600 page and a 1280x960 display.
    two_stage=[terminal,[1,0,0,1,0,0],[1.6,0,0,1.6,0,0],[1,0,0,1,0,0],[.5,0,0,.5,238,15]]
    need(max(abs(a-b) for a,b in zip(equation(chain),equation(two_stage)))<.001,'page scaling')
    original=I/'regression/storyprod01/candidate/result.json'
    need(sha(original)=='f7e9f8e9e396c3c51cbbb48c1112e0bc7ab86fa1ad823cbb070122cbcce39ede','initial receipt')
    r=read(original)['hiy_window']
    need(r['first']['hash']==TRACK and r['policy']['mode']=='high' and not r['shots'],'original scope')
    prelude=I/'base/project/formal/prelude_opening.gd'
    need(sha(prelude)=='15455e1bc7a7ea832f6247322b030a7495c929c707d3dbc6599cee4108fde444','physical page rule')
    sizes=[]
    for geom,goal in [(([800,600],[800,600],[800,600]),[800,600]),(([1280,960],[1920,1080],[1280,960]),[1440,1080]),
                      (([1280,960],[1920,1082],[1280,960]),[1443,1082]),(([1280,960],[3840,2160],[1280,960]),[1920,1440])]:
        layout=dict(stage=geom[0],window=geom[1],content=geom[2],canvas=[800,600])
        raster=page_raster(layout)
        need(raster==goal,'fit stage repro')
        a,b=raster
        layout.update(actual=raster,expected=raster,xf=[a/800,0,0,b/600,0,0])
        a_to_display=[1280/a,0,0,960/b,0,0]
        sample=dict(vp=raster,layout=layout,display=[1280,960],matrices=[terminal,[1,0,0,1,0,0],a_to_display])
        verify_raster(sample)
        combined_page=equation(sample['matrices']+[[1,0,0,1,0,0],layout['xf'],[.5,0,0,.5,238,15]])
        need(max(abs(x-y) for x,y in zip(equation(chain),combined_page))<.001,'scale cancellation')
        sizes.append(raster)
    bad=0
    for edge in ['actual','xf']:
        wrong=dict(sample)
        wrong['layout']=dict(layout)
        wrong['layout'][edge]=[800,600] if edge=='actual' else [1,0,0,1,0,0]
        try:verify_raster(wrong)
        except RuntimeError:bad+=1
    need(bad==2,'incorrect raster must fail')
    audit=dict(version='hiy-window-r02',bundle=data,host=hashlib.sha256(base).hexdigest(),
               plain=hashlib.sha256(other).hexdigest(),rejected_assemblies=denied,
               raster_tests=sizes,rejected_rasters=bad,original=sha(original),fit_stage=sha(prelude),old_timing_windows=counts,old_projection_mouth=[909,312,77,9],
               scope='Assembly and offline syntax only. No new engine run, save, image, package, or visual pass.')
    proof=WORK/'hiy-window-audit-r02.json'
    raw=(json.dumps(audit,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    if proof.exists():need(proof.read_bytes()==raw,'keep earlier audit')
    else:
        with proof.open('xb')as f:f.write(raw)
    print(sha(proof),json.dumps(audit,ensure_ascii=False))

if __name__=='__main__':
    need(sys.argv[1:]==['--audit'],'only --audit is supported locally')
    offline()
