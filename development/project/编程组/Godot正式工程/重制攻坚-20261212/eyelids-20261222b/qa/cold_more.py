"""Isolated release-template audit. No game process unless an operator passes the exact ticket."""
from pathlib import Path
import argparse, hashlib, importlib.util, json, os, re, sys
Q = Path(__file__).resolve().parent
G = Q.parent
sys.path.insert(0,str(Q))
from win_e import ROOT,T,W,R,P0,SIDE,checked,exact,base,provision,private_seat,digest
from regress import sha,read,emit,need,PACK,ASSET,I,APP,USER
LEGACY=G.parent/'eyelids-20261222/qa'
CAT='77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059'
def blob_sha(raw):
    return hashlib.sha256(raw).hexdigest()
def ticket(obj):
    return blob_sha(json.dumps(obj,sort_keys=True,separators=(',',':')).encode())
def collect(a):
    exact(W)
    for k in ('TEMP','TMP','TMPDIR'):
        os.environ[k]=str(exact(W/'temp',W))
    checked(base.SEAT,'38af6836a85d95f4fe63be8756d1265444a0aed0d1c646bbce2a08360a2829ae')
    checked(I/'base/root.json',base.PINS[I/'base/root.json'])
    raw=checked(base.PROBE,'f84c4a5a92c0bcbd64fca703a7b9cf749947ac6e30d79a9fbc56fa1ab52c3321').read_text('utf8')
    header=raw[:raw.index('func choose_action(')].replace('/Wingless-FullMotion-20261219/formal/regression/','/Wingless-Eyelids-20261222b/qa/').replace('folder.begins_with("X:/")','folder.begins_with("E:/")').replace('320000','770000')
    header=header.replace('It never invokes a motion service or writes pixel/audio data.', 'Only named, authorized gallery cards may be captured.')
    common=checked(G.parent/'gallery-20261220/qa/common.gdpart','0d424ee8261c1ba79fc594cf7588fa3ad8c611861e4393688f37e4b7c75cbe37').read_text('utf8')
    common=common[:common.index('func shot(')]+common[common.index('func selected('):]
    age=read(checked(base.DATA/'age-rating-r01.json',base.PINS[base.DATA/'age-rating-r01.json']))
    checked(base.DATA/'gallery-catalog/index.json',CAT)
    need(age['gallery_catalog_sha256']==CAT and len(age['all_ages_gallery_entries'])==940 and age['all_ages_recall_entries']==[],'age policy')
    spec=read(checked(W/'spec'/(base.leaf(a.label)+'.json'),a.witness))
    quality=a.kind=='quality'
    natural=a.kind=='natural'
    if quality:need(set(spec['tags'].values())=={'NAR01A'},'isolated quality control')
    story=a.kind=='story'
    need(spec['pck']==a.pack and spec['cg_count']==278 and not spec['full'] and set(spec['eyes'])==set(spec['tags']),'wrong registration')
    need(story==('story' in spec) and (set(spec['cards'])==({v['picture'] for v in spec['story'].values()} if story else set(spec['eyes']))),'wrong scope')
    for k,(name,sha256) in spec['cards'].items():
        need(re.fullmatch(r'[A-Za-z0-9_-]+',name) and re.fullmatch(r'[a-f0-9]{64}',sha256) and k in age['all_ages_gallery_entries'],'not allowed')
    for k in spec["eyes"]:
        need(0<len(spec['eyes'][k])<=8 and all(len(row)==4 and all(isinstance(f,(int,float)) and 0<=f<=3840 for f in row) and row[2]>0 and row[3]>0 for row in spec['eyes'][k]),'invalid boxes')
    need(all(re.fullmatch(r'[A-Za-z0-9_-]+',n) for n in spec['tags'].values()) and len(set(spec['tags'].values()))==len(spec['tags']),'bad tags')
    q0=G.parent/'eyelids-20261221/qa'
    if story:
        body=checked(q0/'story.gdpart','d71209887db01dd5cbbf126e22bcee5c2fb72c2d55a9d10e96437ecee5bd9192').read_text('utf8')
        baseline=read(checked(G/'integration/baseline.json','1330b323c281b912df67a461058b245b389390b2e0b8d406ababe3e7430acead'))
        allowed={str(r['use_id']) for r in baseline['story'] if set(r['programs'])=={'custom','paper'}}
        need(len(spec['story'])==1 and set(spec['story'])<=allowed,'single authorized first-mount only')
        # Attach the real story texture before the first full paper draw.
        # No shader substitution or forced flag. This measures material selection only.
        first='\tawait settle(4)\n\tif not guarded_view() or not gate(selected()) or selected().id!=id or viewer._motion_mode()!="playing":return false\n\tif viewer._bar.visible:await key(KEY_H)'
        second='\tawait settle(4)\n\tif not check(guarded_view(),"opened"):return'
        third='\tlayer.scale=panel.size/art.get_size()'
        need(all(body.count(k)==1 for k in (first,second,third)),'unexpected mount code')
        body=body.replace(first,'\tif not guarded_view() or not gate(selected()) or selected().id!=id or viewer._motion_mode()!="pending":return false')
        body=body.replace(second,'\tif not check(guarded_view(),"opened"):return')
        body=body.replace(third,third+'\n\tdata.cold_shader=layer._mat.shader.resource_path\n\tdata.cold_scope="first mount of story card before the gallery paper material draws; no story progression"\n\tif data.cold_shader!="res://motion/events/custom.gdshader":return false\n\tawait settle(4)\n\tif not guarded_view() or not gate(selected()) or selected().id!=id or viewer._motion_mode()!="playing":return false\n\tif viewer._bar.visible:await key(KEY_H)')
        body=body.replace('__SIZE__',json.dumps({u:v['entry']['size']for u,v in spec['story'].items()})).replace('__STORY__',json.dumps({u:v['picture']for u,v in spec['story'].items()}))
    else:
        body=checked(q0/'round.gdpart','9d3763b1dcb05c34b38a2f3ec3b7ff679b7b188c09ee8944de4afeefab9ef6b7').read_text('utf8')
        if natural or quality:
            probe=checked(LEGACY/'quality.gdpart','974df759a9a78125efa70987f7b3b921c9d7c961895d3253260defd2df2d19cc') if quality else checked(LEGACY/'natural_new.gdpart','b7cf5647ce9f2399cc50b79aeb9e70226b92123641a872c8b64c135984270e39')
            body=body[:body.index('func verify_frame(')]+probe.read_text('utf8')+'\n'+body[body.index('func run_case('):]
            need(not any(t in body for t in ['apply_frame(','set_process(','set_shader','time_scale=','time_scale =','record.time=','record.state.t=']),'timing override')
    # A group may start with an unmodified variant. Check its all-ages rating, but never capture that cover.
    body=body.replace('if not check(gate(lead.variants[0]),"named-cover"):return','if not check(album._allowed_card(lead.variants[0]) and album._resource_present(lead.variants[0]) and album._rating.allows_gallery_entry(lead.variants[0].id,"picture"),"permitted-cover"):return')
    body=body.replace('if row.kind=="cg":data.titles','if row.kind!="recall":data.titles')
    body=body.replace('__WITNESS__',json.dumps(spec['cards'])).replace('__TAGS__',json.dumps(spec['tags'])).replace('__COUNT__',str(spec['cg_count'])).replace('__EYES__',json.dumps(spec['eyes'])).replace('__FULL__',json.dumps(spec['full']))
    source=(header+common+'\n'+body).encode()
    need(b'game.all_ages_enabled()' in source and not any(t in source for t in (b'request_age_mode(',b'load_resource_pack(',b'get_desktop',b'save_jpg(',b'save_wav(')),'unexpected probe')
    if a.candidate:
        need(re.fullmatch('sweep[0-9]{2}',a.candidate),'candidate name')
        folder=exact(T/'release'/base.leaf(a.candidate),T/'release')
        delta=read(checked(folder/'delta.json',a.delta))
        need(delta['label']==a.candidate and delta['base']==P0 and delta['pck']==a.pack and a.pack!=P0,'candidate identity')
        pack=checked(folder/PACK,a.pack)
    else:
        need(a.pack==P0 and not a.delta,'base')
        pack=checked(APP/PACK,P0)
    checked(APP/PACK,P0)
    pack,side=provision(pack)
    checked(APP/ASSET,SIDE)
    out=W/base.leaf(a.label)
    need(not os.path.lexists(out),'occupied case')
    locks={'witness':a.witness,'probe':blob_sha(source),'runner':sha(Path(__file__).resolve()),'pack':a.pack,'delta':a.delta,
           'catalog':CAT,'side':SIDE,'kind':a.kind,'case':a.case,'label':a.label,'guard':sha(base.SEAT),'adapter':digest(Q/'win_e.py'),'policy':base.PINS[base.DATA/'age-rating-r01.json']}
    pin=ticket(locks)
    print('ticket',pin,flush=True)
    if not a.seat:return
    need(pin==a.seat,'invalid ticket')
    import psutil
    need(not any((p.info['name'] or '').lower() in ('wingless.exe','tvp.exe','krkrz.exe') for p in psutil.process_iter(['name'])),'active game')
    out.mkdir()
    base.WORK=W
    base.PROBE=out/'probe.gd'
    with base.PROBE.open('xb') as f:f.write(source)
    host=base.provision(out,pack,{ASSET:side})
    job=out/a.case
    job.mkdir()
    env=base.seed(job,a.case,'live',a.pack)
    pins={f.name:sha(exact(f,host)) for f in host.iterdir() if f.is_file()}
    need(pins['story_regression.gd']==locks['probe'] and pins[PACK]==a.pack and pins[ASSET]==SIDE,'host mismatch')
    emit(out/'run.json',dict(locks,ticket=pin,files=pins,seed=sha(job/'seed.json')))
    seat=private_seat()
    terminal=seat.run([host/'Wingless.exe','--audio-driver','Dummy','--log-file',job/'game.log'],host,env,job,timeout=795)
    need(all(sha(host/n)==v for n,v in pins.items()),'host changed')
    base.terminal_ok(read(job/'seat.json'))
    log=(job/'game.log').read_text('utf8',errors='replace')
    need(log and not re.search(r'SCRIPT ERROR|ERROR:|Parse Error|adaptation|正式剧情停止在',log),'see log')
    result=read(job/'result.json')
    need(result['ok'] and not result['errors'] and all(result['checks'].values()) and result['pin']==a.pack
         and result['all_ages']==True and result['profile']=='cleared' and result['case']==a.case,'guard failure')
    shots=sorted(i.name for i in job.glob('*.png'))
    samples=result["samples"]
    need(set(samples)==set(spec['tags'].values()),'unexpected material')
    if quality:
        expected=[]
    elif natural:
        expected=[t["name"] for sr in samples.values() for span in sr['blinks'] for eye in span['eyes'] for t in eye['tiles']]
    else:
        expected=[f'{spec["tags"][k]}-eye{eye+1:02d}.png' for k in spec['eyes'] for eye in range(len(spec['eyes'][k]))]
    need(sorted(expected)==shots,'unexpected captures')
    for name,details in samples.items():
        key=details.get('uid',details['id'])
        need(details['source']==(spec['story'][key]['entry']['sha'] if story else spec['cards'][key][1]) and spec['tags'][key]==name,'bad identity')
        if quality:
            need(details['restored'] and len(details['trials'])==7,'quality incomplete')
        elif natural:
            need(len(details['blinks'])==2*len(set(details['owners'])) and all(len(b['eyes'])==len(spec['eyes'][key]) for b in details['blinks']),'missing sequence')
        else:
            need(details["open"]==details["return"] and details['motion_changes'] and all(i['changed'] for i in details['eyes']),'bad motion or residual')
    print('registered',len(spec['eyes']),'sheets',len(expected),'mode',a.kind)
    files=['game.log','result.json','seat.json','seed.json']+shots
    receipt={n:sha(exact(job/n,job)) for n in files}
    emit(out/'complete.json',dict(run=sha(out/'run.json'),receipt=receipt,exit=terminal['returncode'],scope='collected; verify outcomes separately'))
    print('collected',a.label,sha(out/'complete.json'),receipt['result.json'])
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    cli.add_argument('label')
    cli.add_argument('kind',choices=['story'])
    cli.add_argument('case',choices=['lids'])
    cli.add_argument('--pack',default=P0)
    cli.add_argument('--witness',required=True)
    cli.add_argument('--candidate')
    cli.add_argument('--delta')
    cli.add_argument('--seat')
    collect(cli.parse_args())
