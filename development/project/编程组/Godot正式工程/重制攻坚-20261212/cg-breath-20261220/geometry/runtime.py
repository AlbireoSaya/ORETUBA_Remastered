"""Cross-check r02 QA IDs, program choice and reversible frame hashes. No game start."""
from verify import *
from PIL import Image
from io import BytesIO
MATRIX='f483d94b663512c9415f2f26e34bdab879681396f5d1ac634d66f0d487f88221'
def samples(gallery,charts,index,links,rest):
    age=json.loads(pinned(DATA/'age-rating-r01.json',AGE_SHA))
    cat={r['id']:r for r in json.loads(pinned(DATA/'gallery-catalog/index.json',CAT_SHA))['pictures']}
    out={}
    for label,version,measure in [('max_gradient','new','grad_frob_upper'),('fit_peak','new','upper_screen'),
                                ('max_vertices','new','n_active_verts'),('old_fit','old','clock_screen_px'),
                                ('max_actors','new','active_people'),('old_gradient','old','grad_frob_upper')]:
        def score(row):
            if measure=='active_people':return row[measure]
            value=charts[row['chart']][version][measure]
            return value[0 if version=='new' else 1] if isinstance(value,list) else value
        r=max(gallery.values(),key=score)
        row=cat[r['use']]
        assert row['id'] in age['all_ages_gallery_entries'] and row['id'] not in age['gallery_entries']
        assert not any(s.split('/')[-1].lower()==(row['label']+'.elg').lower() for s in age['gallery_assets'])
        assert row['image']==links['gallery'][row['id']]['image'] and row['image']['sha256']==r['image']
        digest=r['image']
        assert row['image']['file']==f'gallery-catalog/objects/{digest[:2]}/{digest}.png'
        b=pinned(DATA/row['image']['file'],digest)
        out[label]=dict(key=r['card'],digest=digest,value=score(r),rect=r['rect'],support=charts[r['chart']]['support'])
        if label=='max_actors':
            # Proxy for the blue-lit reveal between silhouettes, not a semantic segmentation.
            assert r['card']=='cg:ai_39' and r['size']==[800,600] and r['rect']==[0,0,800,600]
            pixels=np.asarray(Image.open(BytesIO(b)))[:,:,:3].astype(int)
            red,green,blue=pixels.transpose(2,0,1)
            mask=(green>85)&(blue>150)&(red<90)&(blue-red>90)
            y,x=np.where(mask)
            i=(y//5)*161+x//5;fx=x%5/5;fy=y%5/5
            sel=np.where(fx>fy,i+1,i+161)
            card=index[r['card']];zones=rest[card['sha256']]
            basis=evaluate(r['card'],card,r['rect'],zones)[2]
            def peak(zoom):
                m=project(basis,np.array([1.8,1.8])*zoom,card['people'])
                field=m[i]*(1-np.maximum(fx,fy)[:,None,None])+m[i+162]*np.minimum(fx,fy)[:,None,None]+m[sel]*abs(fx-fy)[:,None,None]
                span=length(abs(field)@np.ones(len(zones)))
                loc=span.argmax()
                return dict(zoom=zoom,max_px=float(span.max()),at=[int(x[loc]),int(y[loc])],above_01=int((span>.01).sum()))
            out[label]['blue_proxy']=[peak(1),peak(4)]
    return out
def run():
    index,links,rest,finish,custom,pins=inputs()
    q=TEMP/'qa/matrix01'
    run=json.loads(pinned(q/'run.json','3b0aa168fc1164f8ace7316bcfb2c559c76c830c6d9cfa7fa662993b0fc0c350'))
    assert run['pack']==MATRIX
    pinned(q/'probe.gd',run['probe'])
    finished=json.loads((q/'complete.json').read_bytes())
    assert finished['exit']==0 and finished['receipt']['result.json']=='5fa2e74e731f874bb9b7217707004b9642460c7aa18ce97fb5611f01a8118c94'
    result=json.loads(pinned(q/'matrix/result.json',finished['receipt']['result.json']))
    assert result['ok'] and result['all_ages'] and not result['faults'] and result['pin']==MATRIX
    pack=parse(pinned(q/'host/Wingless.pck',MATRIX))
    for k,h in pins['candidate'].items():assert sha(pack[k])==h
    for k,h in pins['base_members'].items():
        if k not in pins['candidate']:assert sha(pack[k])==h
    charts=json.loads((OUT/'charts.json').read_bytes())
    gallery={r['use']:r for r in map(json.loads,(OUT/'entries.jsonl').read_text('utf8').splitlines()) if r['scope']=='gallery'}
    assert len(gallery)==229
    seen=set();programs=Counter();phases=Counter()
    for item in result['entries']:
        key=item['id'];row=gallery[key];pair=item['pair']
        program=Path(item['shader']).stem
        assert item['match'] and item['retired'] and item['mode']==row['old_mode']
        assert row['mode']!='still' and item['motion_id']==row['card'] and item['image']==row['image']
        assert item['rect']==row['rect'] and program in row['programs']
        assert key not in seen and pair['ok'] and pair['raw'][0]==pair['raw'][2]!=pair['raw'][1]
        kind='blink' if row['eyes'] else 'breath'
        assert pair['closure']==float(kind=='blink')
        expected=max([min(.1,s['core'][2]*.003) if s and kind=='breath' else 0 for s in charts[row['chart']]['support']])
        assert abs(expected-pair['peak'])<1e-6
        seen.add(key);programs[program]+=1;phases[kind]+=1
    for key,item in result['stills'].items():
        row=gallery[key]
        assert key not in seen and row['mode']=='still' and row['image']==item['sha256'] and item['id']==row['card']
        assert item['quiet'] and item['state']=='still' and item['active']==0 and item['raw']==item['second']
        seen.add(key);phases['still']+=1
    assert seen==set(gallery)
    cold=TEMP/'qa/cold01'
    run2=json.loads(pinned(cold/'run.json','8cf04377ca4737cef2ad70226c0d64bb4ea57c54cf0d33435ceb328f2c69b32e'))
    assert run2['pack']==MATRIX
    pinned(cold/'probe.gd',run2['probe'])
    coldhash='7b48f4f065a7dffd20c4885ea76420b2f79ba2ca44ed83aeb105371075e09807'
    report=json.loads(pinned(cold/'delta/result.json',coldhash))
    assert report['ok'] and report['all_ages'] and report['pin']==MATRIX and all(report['checks'].values())
    proof=report['proof'];row=gallery[proof['id']]
    assert proof['motion']==row['card']=='cg:xx_67' and proof['zoom']==4
    assert proof['shader'].endswith('custom.gdshader') and row['programs']==['custom','paper']
    for why in ['blink','breath']:
        pair=proof[why]
        assert pair['ok'] and pair['raw'][0]==pair['raw'][2]!=pair['raw'][1] and pair['closure']==float(why=='blink')
    assert abs(proof['breath']['peak']-.072)<1e-6
    out=dict(pack=MATRIX,qa=finished['receipt']['result.json'],programs=programs,phases=phases,seen=len(seen),
             cold_qa=coldhash,cold=proof,
             samples=samples(gallery,charts,index,links,rest))
    write('runtime.json',out)
    print(compact({k:v for k,v in out.items() if k!='samples'}),out['samples']['max_actors']['blue_proxy'])
if __name__=='__main__':run()
