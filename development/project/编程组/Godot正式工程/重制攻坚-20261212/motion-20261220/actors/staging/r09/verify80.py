"""Rebuild the unsigned pair, check selectors, sampler support and old-branch isolation."""
from collections import Counter
import math,json,re,sys
import project80 as x
from project80 import domain,g,p,content,preserve,digest,FACE,SHADER,GUIDES

SOURCE='8f5a858962695df1290d5d588fed5fd44362a2e5ac42546481f40f25adadd93a'
SCOPE_CODE='7f55684144cb8328da8d806aeb53b3d53f440e395493f5408f98bd234e89514f'
PRIOR_CODE='a91f026a1bef926bbb75775c1cc4e8a600fd90f6f8381ff557ee483087f0b3bc'
KIN={'portrait:kin0'+d+z for d in '23' for z in 'dhin'}
MISSING=('portrait:asu_a11x','portrait:asu_g08x','portrait:extra_kob_024','portrait:extra_kob_023_v787')
EMPTY=(0.,0.,0.,0.)


def entered(ops):
    # Match only the new elif lines in each chain. The old HIY floor is
    # guarded by an existing key; the approved change preserves its right side.
    gates={}
    for ix,item in [(1,'mark'),(2,'socket'),(3,'floor')]:
        lines=ops[ix]['insert'].removesuffix(ops[ix]['needle'])
        pat=r'\telif key == "([^"]+)" and _closed == "([^"]+)":\n\t\t(mark|cheek_floor|socket) = (\S+)\n'
        parsed=list(re.finditer(pat,lines))
        assert ''.join(m[0]for m in parsed)==lines
        for match in parsed:
            k,d,kind,v=match.groups()
            assert kind==('cheek_floor' if item=='floor'else item)
            state=gates.setdefault((k,d),{})
            assert item not in state
            state[item]=int(float(v))if item=='socket'else list(map(float,v.removeprefix('Vector4(').removesuffix(')').split(',')))
    gates[("portrait:extra_pre_hiy03","portrait:extra_pre_hiy03a")]={'floor':[167.75,143.25,246.99,122.67]}
    extra={int(n):list(map(float,v.split(',')))for n,v in re.findall(
        r'if \(motion_socket==(\d+)\.0 && row>0\.5\) { active_glint=vec4\(([.\d,]+)\); }',ops[4]['insert'])}
    assert set(extra)=={33,34,35} and len(gates)==74
    return gates,extra


def matrix(current,doc,spec,new):
    actors,base,roots,people,views,sites,active=current
    rows=doc['rows'];gates,extra=entered(spec['formal_operations'])
    lids=json.loads(actors['motion/faces/lids.json'])
    all_donors={lids[k][0]for k in roots if k in lids}|{''}
    assert len(all_donors)==129 and not set(MISSING)&rows.keys()
    assert set(gates)=={(k,row['donor'])for k,row in rows.items()}
    assert all(k in active and lids[k][0]==d for k,d in gates)
    hit=Counter()
    samples={'correct':0,'missing':0,'wrong_or_unselected':0,'shared_only':0}
    registered={d for _,d in gates}
    for k in sorted(roots):
        actual=lids[k][0]if k in lids else None
        for d in all_donors:
            state=gates.get((k,d))
            if not d:
                assert not state
                samples['missing']+=1
            elif d!=actual or k not in rows:
                assert not state
                samples['wrong_or_unselected']+=1
                if d==actual and d in registered and k in active:samples['shared_only']+=1
            else:
                assert state
                samples['correct']+=1
                hit[k]+=1
    assert set(hit)==set(rows) and max(hit.values())==1
    assert samples['correct']==74 and samples['missing']==1310
    assert samples['wrong_or_unselected']==1310*128-74
    # Pre-existing near-mouth/socket branches. Test the only >= comparison
    # (KAZ lock) and the unique guard on the pre-existing #4 socket.
    before=base.decode()
    assert 'elif key == "portrait:extra_pre_hiy03" and _closed == "portrait:extra_pre_hiy03a":\n\t\tcheek_floor = Vector4(0.00,0.00,246.99,122.67)'in before
    assert not re.search(r'\b(?:socket|motion_socket)\b\s*(?:!=|<=|==|>|<)\s*0(?:\.0)?\b',new[SHADER].decode())
    original_marks=[tuple(map(float,v.split(',')))for v in re.findall(r'(?m)^\s*mark = Vector4\(([^)]+)\)',before)]
    assert len(original_marks)==86 and not any(abs(m[0]-510.12)<.04 and abs(m[1]-381.81)<.04 for m in original_marks)
    assert all(not k.startswith(('portrait:kaz04','portrait:extra_kaz_'))for k in rows)
    assert 'if key.begins_with("portrait:kaz04"):' in before
    old_cache=before.split("const LID_MAP := ",1)[1].split("const SAMPLES",1)[0]
    low=before.split('const LOW_LID := ',1)[1].split('const BRANCH_TIPS',1)[0]
    tips=before.split('var tip := 0.0',1)[1].split('var mark := Vector4.ZERO',1)[0]
    assert not set(re.findall(r'"(portrait:[a-z0-9_]+)"',low+old_cache+tips))&rows.keys()
    assert all(not k.startswith(("portrait:hiy_c07","portrait:hiy_c22")) for k in rows)
    assert not domain.keys('ten01d sak01h sak02h aki01g aki02g aki03g aki04g har01g har02g')&rows.keys()
    assert 'var down := _point(correction[i],u)*0.001 if correction else 0.0' in before
    assert '_paint.set_shader_parameter("motion_eye%d"%_eyes,rect)' in before
    assert 'if reg.x > 0.0 and not _closed.is_empty():'in before
    assert 'if not _closed.is_empty() and (_fringe_status == "held" or _joins.is_empty()):\n\t\t\t_hold_eyes()' in before
    assert 'if _closed.is_empty():\n\t\treturn'in before
    # Existing marks and floor selectors are independent of the new sockets.
    for n in range(1,29):
        assert n not in extra and n not in {33,34,35,38}
        for prior in original_marks+[EMPTY,(492.,245.5,490.,260.95)]:
            assert not is_strip(n,prior)
    return samples,gates,extra


def is_strip(s,m):
    return (s in (33,34) and m[0]>350.)or s in (35,38)or (s==4 and abs(m[0]-510.12)<.04 and abs(m[1]-381.81)<.04)


def support(m,h,socket):
    a,b,c,d=m
    end=3.42 if socket==4 else .127*h
    edge=4.84 if socket==4 else .141*h+.7
    slope=(a-c)/(d-b)
    upper=b-.095*h
    bottom=d+end
    x0=c-(upper-d)*slope
    x1=c-(bottom-d)*slope
    return (min(x0,x1)-edge,upper,max(x0,x1)+edge,bottom)


def last_bound(tr,eye,l,r):
    # Upper bound at the endpoints and all intervening guide knots, including
    # bilinear interpolation and the exact 0.009h clearance of cheek_register.
    x,y,w,h=eye
    px=lambda i:x+(1.24*i/48-.12)*w
    g=tr[3]
    thick=tr[5] if len(tr)>5 else [105]*49
    assert min(thick)>=0 and len(g)==len(thick)==49
    def at(loc):
        z=min(48.,max(0.,((loc-x)/w+.12)*48/1.24))
        i=min(47,int(z))
        return y+h*((g[i]+thick[i])*(1-(z-i))+(g[i+1]+thick[i+1])*(z-i)+9)*.001
    return max(at(j)for j in [l,r]+[px(i) for i in range(49)if l<px(i)<r])


def numerical(anchors,h,number,at,last):
    # Here down = drop = arch = 0. For y > last the unchanged untouched
    # and path factors are zero, so slide and phase are zero in both calls.
    x,y=at
    a,b,c,d=anchors
    if y<=last or b<=last+.09*h or d<=0:return (0.,0.)
    smooth=lambda t:t*t*(3-2*t)
    sat=lambda t:min(1.,max(0.,t))
    core=3. if number==4 else .067*h+.7
    rim=1.84 if number==4 else .074*h
    end=1.68 if number==4 else .042*h
    tail=3.42 if number==4 else .127*h
    along=y-d
    dist=x-c+along*(a-c)/(d-b)
    reach=1.-smooth(sat((abs(dist)-core)/rim))
    clamp=sat((y-(b-.095*h))/(d-b+.057*h))
    weight=reach*clamp*(1.-smooth(sat((along-end)/(tail-end))))
    return (a-c)*weight,(b-d)*weight


def inspect(current,doc,spec,new,gates,extra):
    actors,previous,roots,people,views,sites,active=current
    joins=json.loads(actors[GUIDES])
    speech=json.loads(actors['motion/faces/speech.json'])
    shader=new[SHADER].decode()
    assert 'float slide=mix(-down*tuck,skip,untouched);' in shader
    assert 'float phase=mix(-drop*cap,safe,path);' in shader
    assert 'target=native_y+down*h;'in shader
    assert 'float stop=guide.w+down;'in shader
    assert 'float drop=(target-native_y)/h;'in shader
    assert 'vec2 glint_stop=row<0.5 ? motion_cheek_floor.xy : motion_cheek_floor.zw;' in shader
    assert '(motion_limit.x>=4.0 && motion_limit.x<=5.0 && motion_cover_map.x>0.0)' in shader
    right=0;dual={};one={};kin={};result={}
    for k,row in doc['rows'].items():
        donor=row['donor'];host=people[k];xs=host['facial']['eyes']
        assert 'turn' not in speech[k]
        tracks=joins[k]if isinstance(joins[k],list)else joins[k]['guides']
        assert len(xs)==len(tracks)
        assert all(e['visible'] and not e['closed'] and e['blink'] for e in xs)
        changes=gates[k,donor]
        n=changes.get('socket',row['old_socket'])
        primary=changes.get('mark',row['old_mark']or EMPTY)
        floor=changes.get('floor',row['old_floor']or EMPTY)
        if k in domain.HAD_LEFT:
            assert row['old_mark']==primary and n in (33,34) and not is_strip(n,primary)
            assert primary==([209.21,269.64,209.36,274.79]if n==33 else [211.21,269.64,211.36,274.79])
        if n in extra:
            assert x.PAIR[n]==k and primary[0]<220 and extra[n][0]>350.
            assert is_strip(n,extra[n])
            dual[k]={'left':primary,'right':extra[n],'socket':n,'old_left':k in domain.HAD_LEFT}
        if k==x.NARROW:assert n==4 and row['old_floor']==floor==[353.99,391.56,0.,0.]
        if k in domain.ONE_EYE:
            assert len(xs)==1 and row['registration'].keys()=={'1'} and n==38
            one[k]=[1,.25]
        key_rows={}
        for side,state in row['registration'].items():
            data=spec['pairs'][k][side]
            j=data['row']
            eye=xs[j]['rect'];h=eye[3]
            assert state['row']==.25+.5*j and state['eye']==eye
            assert j==int(side) or k in domain.ONE_EYE
            a,b,c,d=data['mark']
            if data['mode']=='original_below_ink':
                assert k in x.FLOOR and n==0 and floor[j*2:j*2+2]==[a,b]
                if j==0:assert floor[2:]==[246.99,122.67]
                radius=max(12.,.316*h)
                gap=a-radius-speech[k]['x'][1] if j else speech[k]['x'][0]-a-radius
                assert gap>0 and primary==EMPTY
                key_rows[side]={'row':state['row'],'mode':'floor','floor':floor,'mouth_x_gap':round(gap,5)}
                continue
            m=extra[n]if n in extra and j==1 else primary
            assert m==[a,b,c,d] and is_strip(n,m) and not any(floor[2*j:2*j+2])
            if j==1 and n in extra:right+=1
            l,top,r,bottom=support(m,h,n)
            last=last_bound(tracks[j],eye,l,r)
            # The transverse coordinate is invariant under translation along
            # (a-c,b-d). On the ramp the determinant is smallest at the core.
            jac=1-(d-b)/(d-b+.057*h)
            assert top>last and jac>.14 and abs(jac-data['metrics']['jacobian_min'])<.00006
            assert data['metrics']['sampled_dark_changes']==0
            paired=numerical(m,h,n,(c,d),last)
            assert max(abs(c+paired[0]-a),abs(d+paired[1]-b))<.00001
            for point in ((c,last),(c,top-.01),(c,bottom+.01),(l-.1,d),(r+.1,d)):
                assert numerical(m,h,n,point,last)==(0.,0.)
            assert numerical(m,h,n,(c,d),b)==(0.,0.)
            z,tx,ty=row['pair'][1:]
            window=row['window']
            # Bound the entire translated strip inside the actual subtexture,
            # not merely inside the larger packed authorisation rectangle.
            margin=min((l+min(0,a-c))*z+tx-window[0],window[2]-(r+max(0,a-c))*z-tx,
                       (top+b-d)*z+ty-window[1],window[3]-bottom*z-ty)
            mouth=l-speech[k]['x'][1] if side=='1' else speech[k]['x'][0]-r
            assert margin>.5 and mouth>0
            gap=None
            if len(xs)==2:
                ox,oy,ow,oh=xs[1-j]['rect']
                left,_,right_edge,_=support(m,oh,n)
                # Use the height of the *other* eye in the support of the
                # opposite invocation and the full 36.5% pre-cull allowance.
                gap=max(ox-.365*ow-right_edge,left-ox-1.365*ow)
                assert gap>0,(k,gap)
                gap=round(gap,5)
                if k in KIN:kin[k]=gap
            sc=views.get(k,{})
            error=max((g.coordinate(v,host,pt)for v in sc.values()for pt in ((a,b),(c,d))),default=None)
            key_rows[side]={'mode':'axis','row':state['row'],'socket':n,'mark':m,
                       'ink_gap':round(top-last,5),'mouth_x_gap':round(mouth,5),'opposite_x_gap':gap,
                       'min_jacobian':round(jac,6),'window_margin':round(margin,5),'projection_error':error}
        result[k]=key_rows
    assert kin.keys()==KIN and one.keys()==domain.ONE_EYE and dual.keys()==domain.BOTH and right==3
    all_rows=[cell for pairs in result.values()for cell in pairs.values()]
    by_mode=Counter(m['mode']for m in all_rows)
    assert by_mode=={'axis':72,'floor':3}
    mins={f:min(v[f]for v in all_rows if v.get(f)is not None)
          for f in ('ink_gap','mouth_x_gap','opposite_x_gap','min_jacobian','window_margin')}
    return {'mode':dict(by_mode),'kin8':kin,'single_visible_side_and_slot':one,'dual':dual,
            'minimum':mins,'checks':result}


def audit():
    current=g.base()
    new,spec,doc=x.projection(current)
    assert digest(content(g.OUT/'domain.json',x.SCOPE))==x.SCOPE
    for path,buffer in new.items():assert content(x.TARGET/path,x.RESULT[path])==buffer
    g.parse_all(new)
    inputs={}
    from pathlib import Path
    for name,required in [('inspect_sources.py',PRIOR_CODE),('domain.py',SCOPE_CODE),('project80.py',SOURCE)]:
        inputs[name]=digest(content(Path(__file__).resolve().with_name(name),required))
    samples,gates,extra=matrix(current,doc,spec,new)
    geo=inspect(current,doc,spec,new,gates,extra)
    retained={k:digest(b) for k,b in current[0].items() if k not in x.RESULT}
    assert len(retained)==40
    return {'status':'Isolated, unsigned projection. No Godot or GPU execution in this check.',
            'scope':doc['counts'],'combined':doc['combined'],'sources':inputs,'patch':x.PATCH,'preflight':x.NOTE,
            'domain':x.SCOPE,'pins':doc['pins'],'input':x.BASE,'result':x.RESULT,'bytes':{k:len(b)for k,b in new.items()},
            'retained':retained,'guard_matrix':samples,'excluded':sorted(domain.EXCLUDE),'geometry':geo}


def main():
    assert sys.argv[1:]in ([],['--write'])
    data=audit();raw=p.encode(data)
    path=g.OUT/'candidate.json'
    if sys.argv[1:]:preserve(path,raw)
    assert raw==path.read_bytes()
    print(path.name,len(raw),digest(raw))
    print(data['guard_matrix'],data['geometry']['minimum'])
    print(data['geometry']['kin8'])


if __name__=='__main__':
    main()
