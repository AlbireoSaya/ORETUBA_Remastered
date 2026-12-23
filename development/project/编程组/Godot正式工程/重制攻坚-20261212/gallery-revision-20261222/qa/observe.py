"""One batch, one reserved private Windows desktop and one isolated all-ages profile."""
from pathlib import Path
import argparse,sys,os,json,re,hashlib
Q=Path(__file__).resolve().parent
D=Q.parents[1]
sys.path.insert(0,str(Q))
from register import register,checked,digest,read,emit,exact,need,T,W,PACK,APP,base,CAT,POLICY,P0
from win_e import SIDE,SEAT,private_seat,provision,ASSET,I
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def source(a,s):
    checked(base.SEAT,SEAT)
    checked(I/'base/root.json',base.PINS[I/'base/root.json'])
    header=checked(base.PROBE,'f84c4a5a92c0bcbd64fca703a7b9cf749947ac6e30d79a9fbc56fa1ab52c3321').read_text('utf8')
    header=header[:header.index('func choose_action(')].replace('/Wingless-FullMotion-20261219/formal/regression/','/Wingless-Gallery-20261222/qa/').replace('folder.begins_with("X:/")','folder.begins_with("E:/")').replace('320000','770000')
    header=header.replace('It never invokes a motion service or writes pixel/audio data.','Capture only registered all-ages pictures on the private desktop.')
    common=checked(D/'gallery-20261220/qa/common.gdpart','0d424ee8261c1ba79fc594cf7588fa3ad8c611861e4393688f37e4b7c75cbe37').read_text('utf8')
    common=common[:common.index('func shot(')]+common[common.index('func selected('):]
    story='story' in s
    old=D/'eyelids-20261221/qa'
    if a.kind in ('tour','prelude','cold','warm'):
        common=''
        body=exact(Q/'prelude.gdpart').read_text('utf8').replace('__LIVE__','false' if a.kind=='tour' else 'true')
        if a.kind in ('cold','warm'):
            body=body[:body.index('\t\tif ix in [0,4,8,12,16,20,24,28,32,36,40,44]:')]+body[body.index('\t\tif ix==0 and not snap.program=="live":report()'):]
            body=body[:body.index('\tfor filename:String in frames:')]+body[body.index('\td.post_ok='):]
            need('get_image()' not in body and 'save_png(' not in body,'timing must have no image readback')
            if a.kind=='warm':
                warm=exact(Q/'warm.gdpart').read_text('utf8')
                body=body.replace('func drive()->void:',warm+'\nfunc drive()->void:').replace('\tif check(data.all_ages', '\tif not check(await warm_up(),"visible-gallery-dose"):\n\t\tfinish()\n\t\treturn\n\tif check(data.all_ages')
    elif a.kind=='trail':
        common=''
        body=exact(Q/'trail.gdpart').read_text('utf8')
        need(all(n not in body for n in ['_mount(', '_live[record', 'apply_frame(', 'set_process(', 'request_age_mode','time_scale','_cursor=', '_frame(']),'route override')
    elif a.kind in ('gallery','natural','story'):
        if story:
            body=checked(old/'story.gdpart','d71209887db01dd5cbbf126e22bcee5c2fb72c2d55a9d10e96437ecee5bd9192').read_text('utf8')
            body=body.replace('var record:={"entry":entry,','var record:={"entry":entry,"marker":{},')
        else:
            body=checked(old/'round.gdpart','9d3763b1dcb05c34b38a2f3ec3b7ff679b7b188c09ee8944de4afeefab9ef6b7').read_text('utf8')
            if a.kind=='natural':
                probe=checked(D/'eyelids-20261222/qa/natural_new.gdpart','b7cf5647ce9f2399cc50b79aeb9e70226b92123641a872c8b64c135984270e39')
                body=body[:body.index('func verify_frame(')]+probe.read_text('utf8')+'\n'+body[body.index('func run_case('):]
                need(not any(t in body for t in ['apply_frame(','set_process(','set_shader','time_scale=','time_scale =','record.time=','record.state.t=']),'timing override')
        body=body.replace('if not check(gate(lead.variants[0]),"named-cover"):return','if not check(album._allowed_card(lead.variants[0]) and album._resource_present(lead.variants[0]) and album._rating.allows_gallery_entry(lead.variants[0].id,"picture"),"permitted-cover"):return')
        body=body.replace('if row.kind=="cg":data.titles','if row.kind!="recall":data.titles')
        body=body.replace('if viewer._bar.visible:await key(KEY_H)','if viewer._zoom!=1.0 or viewer._percent.text!="100%":return false\n\tif viewer._bar.visible:await key(KEY_H)')
    else:
        name={'catalog':'catalog','browse':'browse'}.get(a.kind,'action')
        body=exact(Q/(name+'.gdpart')).read_text('utf8')
    tokens=dict(TRAIL=s.get('trail',{}),WITNESS=s['cards'],TAGS=s['tags'],COUNT=s['cg_count'],EYES=s['eyes'],FULL=s['full'],
                SIZE={u:v['entry']['size'] for u,v in s.get('story',{}).items()},STORY={u:v['picture'] for u,v in s.get('story',{}).items()},
                TITLES=s['titles'],TARGETS=s['targets'],IDS=s['ids'],PHASES=s.get('phases',{}),DYNAMIC=s.get('dynamic',[]),REMOVED=s.get('removed',[]))
    for key,value in tokens.items():body=body.replace('__'+key+'__',json.dumps(value,ensure_ascii=False,allow_nan=False))
    raw=(header+common+'\n'+body).encode()
    need(b'game.all_ages_enabled()' in raw and not re.search(rb'__[A-Z]+__',raw) and not any(t in raw for t in
         (b'request_age_mode(',b'load_resource_pack(',b'get_desktop',b'save_jpg(',b'save_wav(')),'unapproved probe')
    return raw
def verify(s,result,job):
    need(result['ok'] and not result['errors'] and all(result['checks'].values()) and result['pin']==s['pck']
         and result['all_ages']==True and result['profile']=='cleared' and result['case']=='lids','guard failure')
    if s['kind'] in ('tour','prelude','cold','warm'):
        need(result['path'][0][0]==308 and result['path'][-1][0]==6604 and result['entries']['color']['track']==52 and
             result['entries']['mono']['track']==0 and result['exited'] and result['released'],'chapter coverage')
        shots=list(result['screens'])
        if s['kind']=='prelude':
            need(len(shots)>=2 and result['checks']['live-beats'],'no live samples')
        else:need(not shots,'calibration must not capture frames')
        for file,sha256 in result['screens'].items():
            need(re.fullmatch(r'[a-zA-Z0-9_-]+\.png',file),'shot name')
            checked(job/file,sha256)
        need(sorted(shots)==sorted(i.name for i in job.glob('*.png')),'unexpected shots')
        return shots
    if s['kind']=='trail':
        need(result['presses']>0 and result['lines']>100 and set(result['views'])==set(s['tags']) and result['fade']>0 and
             set(result['exits'])==set(map(str,s['trail']['exits'])) and (not s['trail']['shake'] or result['quake']>0),'chapter did not finish')
        for key,view in result['views'].items():
            need(view['marker']==key and len(view['frames'])==12 and view['sha']==s['targets'][key]['sha'] and
                 view['pc']==int(next(k for k,v in s['trail']['sites'].items() if v==key)),'mismatched live picture')
        shots=list(result['screens'])
        for name,fp in result['screens'].items():
            need(re.fullmatch(r'[a-zA-Z0-9_-]+\.png',name),'file')
            checked(job/name,fp)
        need(len(shots)==2*len(s['tags']) and sorted(shots)==sorted(i.name for i in job.glob('*.png')),'shots')
        return shots
    samples=result['samples']
    need(set(samples)==set(s['tags'].values()),'samples')
    kind=s['kind']
    shots=[]
    for k,tag in s['tags'].items():
        pic=s['ids'][k]
        item=samples[tag]
        story='story' in s
        need(item['id']==pic and item['source']==(s['targets'][k]['sha'] if story else s['cards'][pic][1]),'identity '+tag)
        if kind in ('story','gallery','natural'):
            need(item['name']==s['targets'][k]['id'] and item['mode']=='motion','runtime card '+tag)
            if kind=='natural':
                need(len(item['blinks'])==2*len(set(item['owners'])) and all(len(b['eyes'])==len(s['eyes'][k]) for b in item['blinks']),'missing blink')
                shots.extend(t['name'] for span in item['blinks'] for eye in span['eyes'] for t in eye['tiles'])
            else:
                need(item['open']==item['return'] and item['motion_changes'] and all(i['changed'] for i in item['eyes']) and
                     len(item['eyes'])==len(s['eyes'][k]) and len(item['phases'])==13,'bad motion '+tag)
                shots.extend(f'{tag}-eye{i+1:02d}.png' for i in range(len(s['eyes'][k])))
        elif kind=='catalog':
            need(item['mode']=='still' and item['before']==item['after'] and item['quiet'] and item['zoom']=='100%','static '+tag)
        else:
            need(item['mode']==s['targets'][k]['mode'] and item['name']==s['targets'][k]['id'] and item['zoom']=='100%','motion profile '+tag)
    if kind=='catalog':
        need(len(samples)==52 and result['dynamic']==s['dynamic'] and result['index']['groups']==128 and result['index']['display']==226
             and result['index']['story']==383 and result['index']['removed']==128,'catalogue or removal')
    if kind in ('catalog','action','plot','hair','hairplot','browse','paired','cue'):
        shots.extend(result['screens'])
        for file,sha256 in result['screens'].items():
            need(re.fullmatch(r'[a-zA-Z0-9_-]+\.png',file),'shot name')
            checked(job/file,sha256)
    need(sorted(shots)==sorted(i.name for i in job.glob('*.png')),'unexpected shots')
    return shots
def main(a):
    checked(APP/PACK,P0)
    pack,s,witness=register(a)
    raw=source(a,s)
    out=W/base.leaf(a.label)
    need(not os.path.lexists(out),'occupied case')
    checked(APP/ASSET,SIDE)
    locks=dict(label=a.label,version=a.version,kind=a.kind,case='lids',pack=s['pck'],delta=a.delta,probe=sha(raw),witness=witness,
               guard=SEAT,policy=POLICY,catalog=CAT,side=SIDE,runner=digest(Q/'observe.py'),adapter=digest(Q/'win_e.py'),registration=digest(Q/'register.py'))
    pin=sha(json.dumps(locks,sort_keys=True,separators=(',',':')).encode())
    print('ticket',pin,'pictures',len(s['cards']),'renders',len(s['tags']),'eyes',sum(map(len,s['eyes'].values())),flush=True)
    if not a.seat:return
    need(pin==a.seat,'invalid ticket')
    import psutil
    def clear():
        busy=[(p.pid,p.info['name']) for p in psutil.process_iter(['name']) if (p.info['name'] or '').lower() in ('wingless.exe','tvp.exe','krkrz.exe')]
        need(not busy,('active game',busy))
    clear()
    pack,side=provision(pack)
    out.mkdir()
    base.WORK=W
    base.PROBE=out/'probe.gd'
    with base.PROBE.open('xb') as f:f.write(raw)
    host=base.provision(out,pack,{ASSET:side})
    job=out/'lids'
    job.mkdir()
    env=base.seed(job,'lids','live',s['pck'])
    pins={f.name:digest(exact(f,host)) for f in host.iterdir() if f.is_file()}
    need(pins['story_regression.gd']==locks['probe'] and pins[PACK]==s['pck'] and pins[ASSET]==SIDE,'host mismatch')
    emit(out/'run.json',dict(locks,ticket=pin,files=pins,seed=digest(job/'seed.json')))
    seat=private_seat()
    clear()
    terminal=seat.run([host/'Wingless.exe','--audio-driver','Dummy','--log-file',job/'game.log'],host,env,job,timeout=795)
    need(all(digest(host/n)==v for n,v in pins.items()),'host changed')
    base.terminal_ok(read(job/'seat.json'))
    log=(job/'game.log').read_text('utf8',errors='replace')
    need(log and not re.search(r'SCRIPT ERROR|ERROR:|Parse Error|adaptation|正式剧情停止在',log),'see log')
    result=read(job/'result.json')
    shots=verify(s,result,job)
    files=['game.log','result.json','seat.json','seed.json']+shots
    receipt={n:digest(exact(job/n,job)) for n in files}
    emit(out/'complete.json',dict(run=digest(out/'run.json'),receipt=receipt,exit=terminal['returncode'],scope='collected; see result and images for assessment'))
    print('collected',a.label,'shots',len(shots),digest(out/'complete.json'),receipt['result.json'])
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    for k in ('label','kind','version','delta'):cli.add_argument(k)
    for k in ('slots','uses','seat'):cli.add_argument('--'+k)
    main(cli.parse_args())
