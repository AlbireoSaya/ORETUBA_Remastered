"""Static checks of the original slot address expressions. No executable or game state is loaded."""
from collections import Counter, defaultdict
from bisect import bisect_left
from build import *

def mod(offset):
    return ('M',offset)

def verify_selectors(m,c):
    # A reconstruction must not assign a tab from literal names. Verify input and viewer routes.
    checks={
        0:(6,mod(267712)),268220:(8,mod(280687)),268244:(4,mod(8)),480:(31,mod(294171),mod(496)),
        524:(5,('H',524),0,mod(294295)),268268:(34,0,68),268292:(42,0,18,mod(268312)),
        270340:(34,19,68),270364:(42,0,30,mod(270384)),270428:(31,mod(293037),mod(270472)),
        270504:(31,mod(292989),mod(270548)),270636:(5,('H',679),0,mod(270664)),
        270816:(5,('H',715),0,mod(294295)),
        275220:(5,('H',699),0,mod(275240)),275236:(34,0,68),275260:(44,0,0,mod(275308)),
        275288:(42,0,8,mod(275312)),275396:(14,0,0,mod(275416)),275420:(8,0),275428:(4,mod(24192)),
        275564:(45,0,9,mod(275584)),275684:(45,0,10,mod(275704)),
        275740:(44,0,11,mod(275788)),275768:(42,0,18,mod(275792)),275864:(32,mod(293089),mod(275880)),
        275896:(14,0,11,mod(275916)),275920:(4,mod(24192)),275964:(44,0,19,mod(275984)),
        276004:(14,0,19,mod(276024)),276044:(45,0,7,mod(276064)),277004:(45,0,8,mod(277024)),
        277104:(4,mod(260388)),24192:(11,44),24620:(31,mod(293093),mod(24636)),24640:(8,0),
        24648:(8,12),24656:(5,('H',76),0,mod(294295)),24732:(31,mod(292953),mod(24776)),
        25108:(13,11,0,mod(25128)),25808:(35,56,mod(293089)),25820:(34,0,12),25832:(35,56,mod(25848)),
        260364:(35,52,mod(293085)),9608:(13,19,0,mod(9628)),10768:(13,19,0,mod(10788)),
        277224:(34,1,40),277236:(31,mod(293093),mod(277280)),277304:(30,0,mod(277544)),
        277348:(8,mod(280564)),277496:(5,('H',228),0,mod(277524)),277532:(34,0,40),
        277660:(31,mod(293141),mod(277704)),277728:(41,0,0,mod(277748)),277812:(31,mod(280723),mod(277856)),
        277824:(35,44,mod(277840)),277888:(31,mod(293189),mod(277976)),277912:(15,0,16,mod(277944)),
        277940:(13,0,0,mod(277960)),277956:(15,0,4,mod(277980)),278072:(5,('H',228),0,mod(278100))}
    for pc,want in checks.items():
        require(c[pc]==want,f'wrong dispatch at {pc}: {c[pc]}')
    require(native_string(m,280687)=='SYS/GL_BG.GMP','layout token')
    require(native_string(m,280564)=='PIC\\%s.ELG','background format')
    require([native_string(m,m['maps'][4][a]) for a in (280723,280727)]==['CHR\\%s.ELG','PIC\\%s.ELG'],'format table')
    require(m['data'][m['header']+293093:m['header']+293141]==bytes(48),'initial background pointers')
    require([pc for pc,x in c.items() if x[0]==7]==[12156,25844,25904,51896,70120,99128,129616,161772,227260,255824],'extra dispatch')
    return len(checks)

def analyze(m,c,slot,pcs):
    """Fold static slot-relative address expressions, keeping conditions symbolic.

    For each assignment, preserve the JZ predicates that bound it. Values derived from a
    prior counter represent source order with all preceding stores counted, never a save.
    """
    n=slot['slot']-1
    lo,hi=slot['slot_pc'],slot['end_pc_exclusive']
    seg=pcs[bisect_left(pcs,lo):bisect_left(pcs,hi)]
    if c[seg[-1]][0]==6:
        require(c[seg.pop()]==(6,mod(259676)),f'slot termination {lo}')
    last=seg[-1]+4*len(c[seg[-1]])
    tmp={}
    stack={12:n}
    pushes=[]
    mem={}
    branches=[]; stores=[]; background=None; call=None; increments=[]
    count_at=mod(293141+4*n)
    def assign(dest,val,pc):
        require(dest[0]=='M','not a module address')
        target=dest[1]
        if target<m['ss']:
            require(pc<target<hi,'cross-slot operand fixup')
            tmp[target]=val
        else:
            mem[dest]=val
    for pc in seg:
        raw=c[pc]
        op=raw[0]
        args=[tmp.get(pc+4*(j+1),v) for j,v in enumerate(raw[1:])]
        if op==35: # stack reference
            assign(args[1],stack[args[0]-4*len(pushes)],pc)
        elif op==34:
            require(args[1]==8 and not pushes,'unexpected frame write')
            stack[8]=args[0]
        elif op in (13,15,20):
            a,b,out=args
            if op==20:
                require(isinstance(a,frozenset) and isinstance(b,frozenset),'unsupported gate')
                val=a|b
            elif op==15:
                val=a*b
            else:
                val=(a[0],a[1]+b) if isinstance(a,tuple) else a+b
            assign(out,val,pc)
        elif op==32:
            a,out=args
            if a[0]=='G':
                val=frozenset([a[1]])
            else:
                require(a==count_at,'unexpected read')
                val=mem[a]
            assign(out,val,pc)
        elif op==30:
            a,b=args
            require(isinstance(a,frozenset) and b[0]=='M' and pc<b[1]<=last,'unexpected branch')
            branches.append((pc,b[1],a))
        elif op==31:
            val,out=args
            if out[1]>=m['ss'] and out!=count_at:
                token=native_string(m,val[1]).lower()
                at=[(a,gate) for a,b,gate in branches if a<pc<b]
                require((not at and slot['tab']==7) or (at and len(at[-1][1])==1),'flag ambiguity')
                item=dict(token=token,store_pc=pc,source_offset=val[1],gate_test_pc=at[-1][0] if at else None,
                          gate_index=next(iter(at[-1][1])) if at else None)
                if out==mod(293093+4*n):
                    require(not stores and background is None and slot['background_base_pc'] is not None,'multiple background assignments')
                    background=item
                else:
                    require(out==mod(293189+4*(16*n+len(stores))) and len(stores)<16,'incorrect column/ordinal formula')
                    stores.append(item)
            assign(out,val,pc)
        elif op==26:
            require(args==[count_at],'increment target')
            mem[count_at]+=1
            increments.append(pc)
        elif op==8:
            pushes.append(args[0])
        elif op==4:
            require(pc==slot['thumbnail_call'] and call is None and args[0] in [mod(9576),mod(10736)],'thumbnail call')
            require(pushes[0]==n,'different thumbnail slot')
            require('OT:SYS.LPK/'+native_string(m,pushes[1][1]).lower()+'.elg'==slot['thumbnail'],'different thumbnail token')
            call=args[0][1]
            require((call==9576 and len(pushes)==2) or (call==10736 and len(pushes)==4 and pushes[2]==pushes[3]==len(stores)),'thumbnail width')
        elif op==12:
            require(4*len(pushes)==args[0],'stack cleanup')
            pushes=[]
        elif op==3:
            require(args[0]==mod(294295),'return sink')
        else:
            raise ValueError(f'unhandled local op at {pc}: {op}')
    require(call and not pushes and len(stores)==mem[count_at] and len(stores)>0,'inconsistent output size')
    require(bool(background)==bool(slot['background_base_pc']),'background marker')
    if slot['tab']==7:
        require(not branches and not increments and not background,'background guard')
    else:
        require(branches[0][1]==last and branches[0][2]=={s['gate_index'] for s in stores},'entry gate')
        if background:
            require(len(branches)==1 and not increments and background['gate_index']==stores[0]['gate_index'],'composite guards')
        elif len(stores)>1:
            require(len(stores)==len(increments)==len(branches)-1,'variant guard count')
            for i,(x,t,_) in enumerate(branches[1:]):
                require(x<stores[i]['store_pc']<increments[i]<t,'conditional position')
                require(t==(branches[i+2][0]-12 if i+2<len(branches) else increments[i]+8),'bad conditional end')
        else:
            require(len(branches)==1 and not increments,'single guard')
    return stores,background,bool(increments)

def layers(m,c,scene,slots):
    us={}; pcs=sorted(c)
    for u in scene['asset_uses']:
        if u['role'] not in ('gallery_viewer_layer','gallery_composite_background'): continue
        for base,store in u['detail']['source_producers']:
            require((store,u['key']) not in us,'duplicate producer')
            us[(store,u['key'])]=(base,u)
    xcoords=struct.unpack_from('<12I',m['data'],m['header']+293037)
    ycoords=struct.unpack_from('<12I',m['data'],m['header']+292989)
    require(xcoords==(265,425,585)*4 and ycoords==tuple(i for i in (56,176,296,416) for _ in range(3)),'wrong grid')
    rows=[]; used=set(); by_key=defaultdict(list)
    for slot in slots:
        if slot['tab']>7: continue
        items,bg,compressed=analyze(m,c,slot,pcs)
        n=slot['slot']-1
        if bg:
            k='OT:PIC.LPK/'+bg.pop('token')+'.elg'
            a,u=us[(bg['store_pc'],k)]
            require(a==slot['background_base_pc'] and u['site']==277496,'background proof')
            bg.update(asset_key=k,base_pc=a,use_id=u['use_id'])
            used.add((bg['store_pc'],k))
        fmt=0 if bg else 1
        for i,item in enumerate(items):
            key=('OT:CHR.LPK/' if bg else 'OT:PIC.LPK/')+item.pop('token')+'.elg'
            proof=(item['store_pc'],key)
            a,u=us[proof]
            require(u['detail']['format_index']==fmt and u['site']==278072 and u['role']=='gallery_viewer_layer','indexed layer')
            used.add(proof)
            row=dict(asset_key=key,source='OT',tab=slot['tab'],page=slot['page'],slot=slot['slot'],
                     row=n//3+1,column=n%3+1,x=xcoords[n],y=ycoords[n],thumbnail=slot['thumbnail'],
                     base_pc=a,**item,source_ordinal=i+1,source_count=len(items),
                     ordering='count_of_earlier_passing_variants' if compressed else 'fixed',
                     format_index=fmt,use_id=u['use_id'],viewer_pc=278072,composite_base=bg)
            rows.append(row)
            by_key[key].append(row)
    require(len(rows)==len(by_key)==1432,'missing or duplicate keyed layers')
    by_pc=defaultdict(set)
    for b,k in used: by_pc[b].add(k)
    for (b,k),(_,u) in us.items():
        if (b,k) not in used:
            require(len(by_pc[b])==1 and k.replace('PIC.LPK/','').replace('CHR.LPK/','')==next(iter(by_pc[b])).replace('PIC.LPK/','').replace('CHR.LPK/',''),'unexplained unused candidate')
    require(len(us)-len(used)==152,'expected two-way alias count')
    return rows

if __name__=='__main__':
    m,c,scene=decode()
    print('dispatch',verify_selectors(m,c))
    rows=layers(m,c,scene,readl(OUT/'slots.jsonl'))
    print('layer count',len(rows),Counter((x['tab'],x['format_index'])for x in rows))
