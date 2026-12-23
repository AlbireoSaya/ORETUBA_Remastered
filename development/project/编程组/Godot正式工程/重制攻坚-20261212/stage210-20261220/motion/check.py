"""S2 independent replay against the prior geometry witnesses. No image files."""
import os,sys,json,re,math,runpy
from pathlib import Path
from collections import Counter,defaultdict
here=Path(__file__).resolve().parent
assert '--emit' not in sys.argv
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
globals().update({k:v for k,v in runpy.run_path(str(here/'build.py')).items() if not k.startswith('__')})
assert sha(seal)=='f1bcaef614eb7b5b4ccf5cb0099f8a9791517e5b47d1a20ecbb48e58514a8441'
geom=Y/'cg-breath-20261220/geometry'
verified(geom/'mesh.py','e5acd0c0f4b4fa4e4cf9be27c09db22c392f6d29692e313e97309e5e2d71b551')
sys.path.insert(0,str(geom))
import mesh as M
import numpy as np
def save(n,v):
    data=(json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode('utf-8')
    dest=out/n
    if not dest.exists():
        with dest.open('xb') as f:f.write(data)
    assert dest.read_bytes()==data,n
    print(n,sha(data))
def compact(v):return json.dumps(v,ensure_ascii=False,separators=(',',':'))
def gd(s,k):return json.JSONDecoder().raw_decode(s.split('const '+k+' := ',1)[1])[0]
def verify_code():
    assert delta['motion/events.gd']==old['motion/events.gd']
    assert b'{"static": 0, "low": 12, "standard": 24, "high": 30}' in base['motion/bridge.gd']
    for x in ['motion/events.gd','surface.gd','contract.gd']:
        k=x if x.startswith('motion') else D+x
        assert b'BLINK_ONLY' not in delta[k] and b'const REST' not in delta[k]
        assert re.sub(rb'[a-f0-9]{64}',b'HASH',delta[k])==re.sub(rb'[a-f0-9]{64}',b'HASH',old[k])
    surf=delta[D+'surface.gd'];con=delta[D+'contract.gd']
    for n in ('motion/events/surface.gd','motion/events/index.json','motion/events/links.json','routes/eyes/skin.gdshaderinc'):
        assert sha(delta.get(n,old[n])).encode() in con
    for s in shaders:
        path=D+s+'.gdshader'
        a=delta[path]
        assert sha(a).encode() in (con if s=='paper' else surf)
        insertion=b'motion *= 0.15;'
        assert a.count(insertion)==1 and a.replace(b'\t'+insertion+b'\n',b'')==old[path]
        assert a.index(b'motion *= smoothstep')<a.index(insertion)<a.index(b'VERTEX += motion / cg_sheet.zw;')<a.index(b'void fragment()')
        assert a.count(b'VERTEX')==1 and a.split(b'void fragment()')[1]==base[path].split(b'void fragment()')[1]
    assert surf.split(b'static func _lid(')[1].split(b'func apply_frame(')[0]==base[D+'surface.gd'].split(b'static func _lid(')[1].split(b'func apply_frame(')[0]
    return surf.decode('utf8')
surface=verify_code()
finish=gd(surface,'FINISH');custom=gd(surface,'CUSTOM_PICTURES')
links=json.loads(base[D+'links.json']);index=json.loads(base[D+'index.json'])['items']
prior=json.loads(verified(geom/'evidence/charts.json','9b53b3434b4935f5e276b5df4a207a5530fd8fbbe184899bc5862c3e29975e49'))
entries=[json.loads(x) for x in verified(geom/'evidence/entries.jsonl','1f3e08128a79ebf267c95eef38939a6265ce92aa864f380678aaec03962e1038').splitlines()]
def programs(entry,card):
    eyes=[e for p in card['people']for e in p['eyes']]
    fixed=entry['mode']=='breath'
    simplified=True
    for i,e in enumerate(eyes):
        item=finish.get(card['sha256'],{}).get(str(i),{})
        a=item.get('aperture',[])
        if e['style']!=0 or item.get('code')!=1 or len(a)!=4 or a[3]!=0 or len(e.get('knots',[]))!=17:simplified=False
    if card['sha256']!=M.PAPER:
        if not eyes or fixed:return ['plain']
        if simplified:return ['basic']
    im=entry.get('image',entry);key=im.get('sha',im.get('sha256'))
    if not fixed and custom.get(key)==[card['sha256'],*im['size'],*entry['rect']]:return ['custom','paper']
    return ['paper']
def catalogue():
    data=root/'成品/我们没有翅膀 重制版/formal_data'
    age=json.loads(verified(data/'age-rating-r01.json','550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf'))
    cat=json.loads(verified(data/'gallery-catalog/index.json','77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059'))
    labels={};groups=set()
    for row in cat['pictures']:
        k=row['id']
        if k not in links['gallery']:continue
        assert k in age['all_ages_gallery_entries'] and k not in age['gallery_entries']
        assert row['image']==links['gallery'][k]['image'] and {n:row[n]for n in links['gallery_scope'][k]}==links['gallery_scope'][k]
        m=re.fullmatch(r'([A-Z]+_?[0-9]+)([A-Z]{1,2})?',row['label'].upper())
        groups.add(compact([row['kind'],m[1],row['sources'],row['image']['size'],row['routes']]) if m else k)
        labels[k]=row['label']
    assert len(groups)==138 and len(labels)==229
    return labels
labels=catalogue()
seen=set();queue=defaultdict(list);counts=defaultdict(Counter);dispatch=[];back=[]
for v in entries:
    scope=v['scope'];use=str(v['use']);rid=v['card']
    assert (scope,use) not in seen
    seen.add((scope,use));entry=links[scope][use];card=index[rid]
    im=entry.get('image',entry)
    assert im.get('sha',im.get('sha256'))==v['image'] and v['size']==im['size']
    assert entry['id']==rid and card['mode']=='motion' and entry['mode']==v['old_mode'] and entry['rect']==v['rect']
    if scope=='story':assert str(entry['request']['use_id'])==use
    paths_now=programs(entry,card)
    counts[scope][entry['mode']]+=1
    for program in paths_now:counts[scope][program]+=1
    if v['mode']=='still':
        assert entry['mode']=='breath'
        back.append([scope,use,rid])
    queue[v['chart']].append(v)
    dispatch.append({'scope':scope,'use':use,'card':rid,'chart':v['chart'],'from':v['mode'],'to':entry['mode'],'programs':paths_now})
assert len(seen)==669 and len(queue)==238 and {v['card']for v in entries}=={n for n,c in index.items() if c['mode']=='motion'}
assert len(back)==29 and counts['story']['motion']==282 and counts['story']['breath']==158 and counts['gallery']['motion']==128 and counts['gallery']['breath']==101
print('dispatch',dict(counts))
if __name__=='__main__':
    save('dispatch.json',dispatch)
    charts={}
    for k,rows in queue.items():
        row=rows[0];card=index[row['card']];rect=np.asarray(row['rect']);scale=M.screen(row['size'],rect)
        assert np.allclose(scale,row['px_scale']) and all(x['rect']==row['rect'] and x['card']==row['card'] for x in rows)
        q=rect[:2]+M.UV*rect[2:];paper=card['sha256']==M.PAPER
        b=M.old_basis(q,rect,card['people'],paper)
        weight,amp=M.pulses(card['people'],paper,M.SAMPLE)
        for dim in range(2):assert not np.any(b[(M.UV[:,dim]==0)|(M.UV[:,dim]==1),dim]!=0)
        oldrow=prior[k]['old'];orig_max=M.length(np.abs(b)@amp).max()
        assert abs(orig_max-oldrow['upper_sheet'])<1e-8
        disp=b*.15
        peak,rates=M.extremes(disp,weight,scale)
        expected=np.array([oldrow['clock_sheet_px'],oldrow['clock_screen_px']]).T*.15
        assert np.allclose(rates,expected,rtol=1e-10,atol=1e-11) and peak.max()>0
        grad=M.gradient(disp,rect,amp);screen=M.project(disp,scale)
        gscreen=M.gradient(screen,rect,amp,scale)
        assert abs(grad-oldrow['grad_frob_upper']*.15)<1e-10 and max(grad,gscreen)<1
        assert float(M.length(abs(screen)@amp).max())<=oldrow['upper_screen'][0]*.15+1e-9
        charts[k]={'12_24_30hz_sheet':rates[:,0].tolist(),'12_24_30hz_fit':rates[:,1].tolist(),'upper_sheet':float(orig_max*.15),'upper_fit':float(oldrow['upper_screen'][0]*.15),'gradient_upper':grad,'fit_gradient_upper':gscreen,'active_vertices':int((peak>1e-9).sum())}
    save('charts.json',charts)
    result={'seal':sha(seal),'rates':list(M.RATES),'ticks':len(M.SAMPLE),'charts':len(charts),'grids':len({(a['card'],tuple(a['rect'])) for a in entries}),'counts':counts,'reactivated':back}
    for key in ['upper_sheet','upper_fit','gradient_upper','fit_gradient_upper']:
        result[key]=max((d[key],k) for k,d in charts.items())
    result['sampled_screen']=max((max(d['12_24_30hz_fit']),k) for k,d in charts.items())
    save('summary.json',result)
    print('summary',compact({k:v for k,v in result.items()if k!='reactivated'}))
