"""Thirty adjacent animation times, measured in the private native viewport.
Keep all 242 input guards. Write only a region per selected actor and time.
"""
from __future__ import annotations
from eyelashes import runtime_probe,PAIRS
from recapture import compile_probe
from recheck import U,H,pack,sha,dump,checked,read,records,signed,native,np
import argparse,json,hashlib

# Tears, four simultaneous subjects, slanted face, spectacles, the original
# closed brush, the side lock, the title brush, and the roll in hand.
ACTORS={8:[0],11:[0],47:[2],70:[0],90:[0],130:[0],157:[0],160:[0],180:[0],211:[0,1],214:[0]}

SERIES=r'''
const SUBJECTS := @SUBJECTS@

func examine(host:SceneTree,stage:Control,row:Dictionary,card:Dictionary,n:int,blank:String) -> Dictionary:
	var mid:String=row.id
	var actors:Array=card.people
	var clips:Array=REFERENCE[str(n)][2]
	var line:Dictionary={"n":n,"id":mid,"sha256":row.sha256,"size":card.size,"film":[],"failures":[]}
	var previous:int=failures.size()
	stage.select(row,true)
	var status:Dictionary=stage.snapshot()
	if not status.ready or status.id!=mid or not status.error.is_empty():
		failures.append(mid+" selection "+str(status.error))
	else:
		line.lid_reference=status.get("closed_brush","")
		expect(line.lid_reference==PARTNERS.get(str(n),""),mid+" closed drawing")
		stage.tick(0.,{"t":.9,"original":true})
		await host._frames(2)
		line.art=host.stamp()
		expect(line.art==REFERENCE[str(n)][1][0],mid+" original")
		for who in SUBJECTS.get(str(n),[]):
			var actor:int=int(who)
			var pose:Dictionary=actors[actor]
			var onset:float=1.02+1.16*actor+.37*float(pose.phase)
			var clip:Array=[]
			for candidate:Array in clips:
				if int(candidate[0])==actor: clip=candidate
			if clip.is_empty():
				failures.append(mid+" invalid actor window")
				continue
			var cycle:Dictionary={"person":actor,"onset":onset,"samples":[]}
			for frame_index in 30:
				# No forced breath or lid value. Only advance the authored clock.
				var t:float=onset+(frame_index-2)/60.
				stage.tick(0.,{"t":t})
				await host._frames(2)
				var pose_now:Dictionary=stage.snapshot()
				expect(pose_now.ready and not pose_now.original and pose_now.requested==mid and pose_now.id==mid and not pose_now.loading,mid+" frame")
				var v:float=float(pose_now.channels[actor].closure)
				var age:float=t-onset
				var expected:float=smoothstep(0.,.126,age)*(1.-smoothstep(.182,.420,age))
				expect(absf(v-expected)<.0001,mid+" natural progression")
				var image:Image=host.root.get_texture().get_image()
				expect(image.get_size()==WINDOW,mid+" viewport")
				var sample:String="ev-%03d-cycle%02d-p%d"%[n,frame_index,actor]
				var file:String=host.out+"/"+sample+".png"
				var full:String=rgb_stamp(image)
				var patch:Image=image.get_region(Rect2i(clip[1],clip[2],clip[3],clip[4]))
				var saved:=patch.save_png(file)
				expect(saved==OK,mid+" save")
				var evidence:Dictionary={"id":mid,"n":n,"person":actor,"tick":frame_index,"t":t,"closure":v,
					"rect":clip.slice(1),"full":full,"rgb":rgb_stamp(patch),"png":FileAccess.get_sha256(file),"file":sample+".png"}
				host.records[sample]=evidence
				cycle.samples.append(evidence)
				shots+=1
			line.film.append(cycle)
	stage.clear()
	await host._frames(2)
	line.exit_rgb=host.stamp()
	expect(line.exit_rgb==blank and not stage.snapshot().ready,mid+" exit")
	line.failures=failures.slice(previous)
	return line

func switch_samples(_host:SceneTree,_stage:Control,_listing:Array,_empty:String) -> Dictionary:
	return {}
'''

def emit(no,version,write=False,slide=False):
    source=U/f'revisions/{version:02d}'
    inputs=read(source/'corrections.json')
    rows,cards,_=pack()
    linked={a:b for a,b in PAIRS.items() if a in ACTORS}
    numbers=sorted(set(ACTORS)|set(linked.values()))
    for n,who in ACTORS.items():
        assert all(any(i==z['person'] for z in rows[n-1]['windows']) for i in who)
    script=runtime_probe(compile_probe(numbers),linked,rows).decode()
    begin=script.split('func frame(',1)[0]
    end='func run(host:SceneTree)'+script.split('func run(host:SceneTree)',1)[1]
    snippet=SERIES.replace('@SUBJECTS@',json.dumps(ACTORS,sort_keys=True))
    files={'selection.json':dump([numbers]),'candidate.gd':(begin+snippet+'\n'+end).encode(),
           'corrections.json':dump([{**inputs,'sequence':ACTORS,'runtime':version,**({'lower':True} if slide else {})}])}
    for name in ('surface.gd','paper.gdshader'):
        if slide:
            from lower import with_motion
            files[name]=with_motion(source,name)
        else: files[name]=(source/name).read_bytes()
    dest=U/f'revisions/{no:02d}'
    if write: dest.mkdir(exist_ok=True)
    for name,data in files.items():
        print(name,checked(dest/name,data) if write else hashlib.sha256(data).hexdigest())
    print('references',len(linked),'scenes',len(ACTORS),'eyes',sum(map(len,ACTORS.values())),'images',30*sum(map(len,ACTORS.values())))

def smooth(x):
    x=max(0,min(1,x))
    return x*x*(3-2*x)

def verify(no,write=False):
    rows,cards,_=pack()
    src,probe,doc,shots,state=signed(no)
    revision=U/f'revisions/{no:02d}'
    settings=read(revision/'corrections.json')
    version=settings['runtime']
    for name in ('surface.gd','paper.gdshader'):
        if settings.get('lower'):
            from lower import with_motion
            assert (revision/name).read_bytes()==with_motion(U/f'revisions/{version:02d}',name)
        else: assert sha(revision/name)==sha(U/f'revisions/{version:02d}'/name)
    ref={x['n']:x for x in signed(9)[3]}
    films=[]
    for r in shots:
        n=r['n']; q=rows[n-1]
        assert r['id']==q['id'] and r['sha256']==q['sha256'] and not r['failures']
        assert r['art']==ref[n]['frames']['art']['rgb'] and r['exit_rgb']==doc['blank']
        assert [x['person'] for x in r['film']]==ACTORS.get(n,[])
        for take in r['film']:
            person=take['person']
            box=next(z['box'] for z in q['windows'] if z['person']==person)
            x,y,end,bottom=box
            rect=[x,y,end-x,bottom-y]
            face=cards[q['id']]['people'][person]
            onset=1.02+1.16*person+.37*float(face['phase'])
            assert abs(take['onset']-onset)<1e-6
            assert len(take['samples'])==30
            checks=[]
            recent=None
            for j,v in enumerate(take['samples']):
                name=f'ev-{n:03d}-cycle{j:02d}-p{person}'
                assert v==probe['records'][name] and v['rect']==rect
                assert (v['tick'],v['n'],v['id'],v['person'])==(j,n,q['id'],person)
                delta=(j-2)/60
                assert abs(v['t']-onset-delta)<1e-6
                close=smooth(delta/.126)*(1-smooth((delta-.182)/(.420-.182)))
                assert abs(v['closure']-close)<.0001
                picture=native(src,probe,v,name,tuple(rect[2:]))
                changes=int((picture!=recent).any(axis=2).sum()) if recent is not None else 0
                checks.append(dict(**v,changed_from_previous=changes))
                recent=picture
            assert min(z['closure'] for z in checks)==0 and max(z['closure'] for z in checks)>.999
            assert all(z['changed_from_previous']>0 for z in checks[4:10]+checks[14:24])
            films.append(dict(n=n,id=q['id'],sha256=q['sha256'],person=person,window=rect,onset=onset,samples=checks))
    assert len(films)==sum(map(len,ACTORS.values())) and state['shots']==30*len(films)
    print('films',len(films),'ordinary scenes',len(ACTORS),'windows',state['shots'])
    print('closure',[round(v['closure'],3) for v in films[0]['samples']])
    if write:
        state['films']=len(films)
        state['runtime']=version
        state['result']=sha(src/'result.json')
        state['index']=checked(H/f'series-r{no:02d}.jsonl',dump(films))
        print(state['index'],checked(H/f'series-r{no:02d}.json',dump([state])))

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('version',type=int)
    ap.add_argument('--source',type=int)
    ap.add_argument('--slide',action='store_true')
    ap.add_argument('--write',action='store_true')
    args=ap.parse_args()
    if args.source: emit(args.version,args.source,args.write,args.slide)
    else: verify(args.version,args.write)

