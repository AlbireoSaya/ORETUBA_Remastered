"""Build an isolated drawing-ID lookup and derive the matching read-only rendering probe."""
from pathlib import Path
import difflib,itertools,json,sys
from collections import defaultdict
from measure import HERE,T,roster,sha,read
from sight_plan import key
from audit_families import silhouette

ROOT=T/'speech/inspection/body'
OLD=ROOT/'face02'
SPEC=HERE/'symbols.txt'
DISPLAY='421c0e78f678a0c3ab54ba33f6b7c2a8ebc0d20e590009afdd2ffc766f5f8a07'
ACTOR='d18a62087f7a3efc9f84565d84e237b9ccdb5bb04605fab163999fe0d7d10ea8'
CREF='3f9e7b75e845aba5a8277418c0546c1aa1426bb6e76252c9aaa06a0fbaf480f5'
NOMINATED='68d3006a0384ced8a2b502d2713d93a1805bb9adeab7af15133d22d0631d124a'


def table():
    assert sha(ROOT/'mark-audit.json')==CREF and sha(ROOT/'mark-regions.json')==NOMINATED
    verified=read(ROOT/'mark-audit.json')
    assert verified['observed']['zones']==verified['screened_regions']==479
    nominee=read(ROOT/'mark-regions.json')['groups']
    rows,profiles,saved=roster()
    cuts,_=silhouette(rows)
    groups=defaultdict(list)
    for k,r in rows.items(): groups[key(r)].append(k)
    guards={};cases={};selected=set()
    for n,line in enumerate(SPEC.read_text('utf8').strip().splitlines(),1):
        numbers,ids,bounds,case=[v.strip()for v in line.split('|')]
        invited=set()
        for j in numbers.split():
            item=nominee[int(j)-1]
            invited.update(item['ids'])
            selected.add(int(j))
        areas=[tuple(map(int,box.split()))for box in bounds.split(';')]
        for x,y,u,v in areas:
            assert 0<x<u<1440 and 0<y<v<1080
        for name in ids.split():
            k='portrait:'+name
            assert k in rows and k not in guards and name in invited,(name,n)
            guards[k]=areas
        label=f'{n:02d}'
        a,b=case.split()
        assert a in invited and b in invited and (a in ids.split() or b in ids.split()),(n,a,b)
        cases[label]=(a,b)
    assert len(guards)==len(set(guards))
    affected=[]
    for group,ids in groups.items():
        for a,b in itertools.combinations(ids,2):
            if tuple(sorted([a,b])) in cuts: continue
            areas=set(guards.get(a,[])+guards.get(b,[]))
            assert len(areas)<=4,(a,b)
            if areas:affected.append([a,b,len(areas)])
    return rows,guards,cases,affected,selected


def tests(rows,guards,cases,affected):
    # Additional controls and previously observed boundary positions.
    cases.update({'cx':('chi01d','chi01h'),'ao':('asu02j','asu02c'),'ho':('hiy07c','hiy07h'),
                  'mc':('mis01m','extra_mis_024'),'na':('extra_pre_nar01d','nar01c'),
                  'ex':('hiy03b','extra_hiy_024_v64'),'sh':('miy07i','extra_miy_001_v112'),
                  'ctrl1':('hiy05a','hiy_e08s'),'ctrl2':('ban01','ban01a'),
                  'ctrl3':('yuu02a','yuu02m'),'ctrl4':('yuu02','yuu02c')})
    data={}
    for label,(a,b) in cases.items():
        left='portrait:'+a;right='portrait:'+b
        assert key(rows[left])==key(rows[right]),(label,a,b)
        areas=list(dict.fromkeys(guards.get(left,[])+guards.get(right,[])))
        if not label.startswith('ctrl'):
            assert any({i,j}=={left,right}for i,j,k in affected)
        if not areas:areas=[(520,8,924,460)] if label in ('ctrl3','ctrl4') else [(541,184,899,455)]
        x=min(r[0] for r in areas);u=max(r[2]for r in areas)
        y=min(r[1] for r in areas);v=max(r[3]for r in areas)
        data[label]=[a,b,[x,y,u-x,v-y],areas]
    return data


def paint(old):
    pre=old.replace('uniform vec4 detail_box;',"""uniform vec4 detail_box;
uniform vec4 detail_box_b;
uniform vec4 detail_box_c;
uniform vec4 detail_box_d;""")
    start=pre.index('\t\tif (detail_box.z')
    end=pre.index('\t\tif (d <',start)
    return pre[:start]+'''		if (detail_box.z > 0.0) {
			vec2 mark_uv = abs((UV - detail_box.xy) / detail_box.zw);
			d = min(d, max(mark_uv.x,mark_uv.y));
		}
		if (detail_box_b.z > 0.0) {
			vec2 mark_uv = abs((UV - detail_box_b.xy) / detail_box_b.zw);
			d = min(d, max(mark_uv.x,mark_uv.y));
		}
		if (detail_box_c.z > 0.0) {
			vec2 mark_uv = abs((UV - detail_box_c.xy) / detail_box_c.zw);
			d = min(d, max(mark_uv.x,mark_uv.y));
		}
		if (detail_box_d.z > 0.0) {
			vec2 mark_uv = abs((UV - detail_box_d.xy) / detail_box_d.zw);
			d = min(d, max(mark_uv.x,mark_uv.y));
		}
'''+pre[end:]


def stage(old,guards):
    rect=lambda t:'Rect2(%d, %d, %d, %d)'%(t[0],t[1],t[2]-t[0],t[3]-t[1])
    start=old.index('const DETAIL_BOUNDS :=')
    stop=old.index('var _prior_at_half',start)
    bounds='const DETAIL_BOUNDS := {\n'
    for item,areas in sorted(guards.items()):
        bounds+='\t"'+item+'": ['+', '.join(map(rect,areas))+'],\n'
    bounds+='}\nconst DETAIL_KEYS := [&"detail_box", &"detail_box_b", &"detail_box_c", &"detail_box_d"]\n'
    s=old[:start]+bounds+old[stop:]
    start=s.index('\t# Both drawings use a common')
    stop=s.index('\t_paint.set_shader_parameter(&"prior_at_half"',start)
    return s[:start]+'''	# A symbol can sit outside the face box on both sides of the head. Keep
	# it on the expression clock whenever either of the two drawings uses it.
	var selected: Array[Rect2] = []
	for drawing: Drawing in [_shown, _prior]:
		for detail: Rect2 in DETAIL_BOUNDS.get(drawing.id, []):
			if not selected.has(detail):
				selected.append(detail)
	for i in DETAIL_KEYS.size():
		var zone := Vector4.ZERO
		if i < selected.size():
			var detail: Rect2 = selected[i]
			var middle := (_shown.pivot + (detail.get_center() - Vector2(720, 1081)) / _shown.zoom) / _shown.native
			var extent := detail.size * 0.5 / _shown.zoom / _shown.native
			zone = Vector4(middle.x, middle.y, extent.x, extent.y)
		_paint.set_shader_parameter(DETAIL_KEYS[i], zone)
'''+s[stop:]


def save(target,data):
    raw=data.encode('utf8')
    if not target.exists():target.open('xb').write(raw)
    assert target.read_bytes()==raw,target
    return sha(target)


def build(version):
    assert version in ('face03','face04')
    assert sha(OLD/'slot.gd')==ACTOR and sha(OLD/'display.gdshader')==DISPLAY
    out=ROOT/version
    out.mkdir(exist_ok=True)
    rows,guards,cases,affected,selected=table()
    sample=tests(rows,guards,cases,affected)
    lines=[]
    for label,(a,b,box,_)in sample.items():
        lines.append('\t["%s","%s","%s",Rect2(%d,%d,%d,%d)],'%(label,a,b,*box))
    probe=(HERE/'symbols.gd.in').read_text('utf8').replace('@CASES@','\n'.join(lines))
    bundle={'symbols.gd':save(HERE/'symbols.gd',probe)}
    for name,fn in [('slot.gd',lambda s:stage(s,guards)),('display.gdshader',paint)]:
        old=(OLD/name).read_text('utf8')
        new=fn(old)
        bundle[name]=save(out/name,new)
        patch=''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='face02/'+name,tofile=version+'/'+name))
        bundle[name+'.diff']=save(out/(name+'.diff'),patch)
    return dict(version=version,inputs={'actor':ACTOR,'display':DISPLAY,'spec':sha(SPEC),'mark_audit':CREF},
                outputs=bundle,ids=len(guards),groups=sorted(selected),affected_pairs=len(affected),max_boxes=max(k for a,b,k in affected),
                changed_ids={k:{'identity':rows[k].get('recipe_id') or rows[k]['sha256'],'rectangles':guards[k]}for k in sorted(guards)},tests=sample)


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(build(sys.argv[1]),ensure_ascii=False))
