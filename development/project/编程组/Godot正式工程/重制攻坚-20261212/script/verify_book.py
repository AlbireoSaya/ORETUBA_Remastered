"""Audit the frozen A1 edition as read from disk, then simulate one edit without installing it."""
from book import *
from compile_book import Master
from read_book import READ_COPY,reading
from scene_cache import PIN


def audit_crosswalk(b,counts):
    rows=b.lines
    # Reviewer annotations can point to several places, and the OT appendix can retain the same ID.
    offsets={(a,s,site):ident for (a,s,site),ident in b.sites.items()}
    notes=set()
    for no,title,ident,site,reason,link in table(EXTRA/'新米批注与译稿对位.tsv'):
        src,sc,seq=bucket(ident)
        notes.add((no,ident))
        if src=='otr':
            alias=offsets['ot_extra',sc,site]
            ensure(rows[alias][10]==seq,'批注与附表',ident,alias)
            notes.add((no,alias))
        else:
            ensure(rows[ident][1]==site,'批注原位',ident)
    ensure(len(notes)==462 and notes=={(no,k) for k,r in rows.items() for no in r[8].split('、') if no},'批注号')
    counts.update(批注位置=449,批注附表复用=13)
    refs=set()
    positions=table(EXTRA/'交接逐项对位.tsv')
    ensure(len(positions)==163 and [[r[0],r[1]] for r in positions]==[[r[0],r[2]] for r in table(EXTRA/'交接163条索引.tsv')],'交接索引')
    for no,lineno,sites,supp,scene,why in positions:
        if sites:
            for group in sites.split(' / '):
                stem,spans=group.split('#')
                for span in spans.split(','):
                    digits_=span.split('–')
                    for seq in range(int(digits_[0]),int(digits_[-1])+1):
                        refs.add((no,stem+'#'+str(seq)))
        elif no in ('J006','J007','J008'):
            for sc,pc in re.findall(r'(s\w+)@(\d+)',supp):
                ensure(f'ot/{sc}#+PC:{pc}:0' in b.more,'补显交接',no,pc)
        elif no in ('J009','J010','J011','J012'):
            ensure(any(v[2]=='补显' and v[0].startswith('ot/'+supp.split(' ')[1][:-1]) for v in b.more.values()),'补显章节',no)
        elif no=='J099':
            choices=[r for r in table(NOTES/'F01/补充.tsv') if r[1]=='s04_03e' and '选择序' in r[-1]]
            ensure(len(choices)==3 and all(rows[offsets[a,s,site]][6:8]==[jp,cn] for a,s,site,jp,cn,_ in choices),'三个电台选项')
        elif no=='J162':
            ensure(sum(v[2]=='诗图' for v in b.more.values())==40,'诗图交接')
        else:
            raise ValueError(no)
    actual={(no,k) for k,r in rows.items() for no in r[9].split('、') if no}
    ensure(len(refs)==1020 and len(actual)==1041 and refs<=actual and
           all(k.startswith('ot_extra/') for no,k in actual-refs),'交接号')
    names=table(EXTRA/'翔的两个全名逐句对照.tsv')
    for a,s,n,site,jp,cn,voice in names:
        r=rows[key(a,s,n)]
        ensure(r[1]==site,'翔原位',r[0])
        tail=r[7]
        for word in cn.split('→'):
            ensure(word in tail,'翔姓名顺序',r[0],word)
            tail=tail.split(word,1)[1]
    ensure(len(names)==133,'翔逐句数')
    counts.update(交接项目=163,交接主表位置=len(refs),交接附表复用=len(actual-refs),翔姓名核验=len(names))


def audit_product(b,counts):
    pins=dict(re.findall(r'^const ([A-Z]+)_SHA := "([a-f0-9]{64})"$',read(PIN),re.M))
    ensure(set(pins)=={'INDEX','CHAPTERS','CHOICES','POEM','READINGS','SUPPLEMENT'},'GD摘要集')
    entries={}
    for name,digest in pins.items():
        path=PRODUCT/(name.lower()+'.json')
        ensure(sha(path.read_bytes())==digest,'固定摘要',name)
        entries[name]=load(path)
    idx=entries['INDEX']
    ensure(idx['documents']=={n.lower()+'.json':h for n,h in pins.items() if n!='INDEX'},'索引文档摘要')
    chapters=entries['CHAPTERS']['scenes']
    seen=set()
    aliases=Counter()
    anon=0
    missing=set()
    checked_np=set()
    for a,sc,n,titles,summary,route in b.catalog:
        source,scene=runtime(a,sc)
        spec=idx['scenes'][source][scene]
        path=PRODUCT/spec['file']
        ensure(spec['file']==json_scene(a,sc) and sha(path.read_bytes())==spec['sha256'],'场景摘要',sc)
        doc=load(path)
        ensure(doc['source']==source and doc['scene']==scene,'场景错配',sc)
        meta=chapters[source][scene]
        titles=titles.split('|') if titles else []
        ensure(meta['summary_id']==summary and meta['summary']==b.text(summary) and
               meta['title']==(b.text(titles[0]) if titles else '') and
               meta['title_variants']==([dict(id=k,text=b.text(k)) for k in titles] if len(titles)>1 else []),'章题简介',sc)
        refs=set()
        for sid,item in doc['steps'].items():
            k=item['id']
            if k in b.lines:
                r=b.lines[k]
                ensure(r[1]==item['site'] and int(bucket(k)[2])==item['seq'] and r[7],'原位',k)
                refs.add(k)
                if a=='np' and '/CODE/' in sid:
                    ident,code,jp,name,voice=b.np[sid]
                    ensure(ident==k and name==item['speaker'] and voice==item['voice_hint'],'NP CODE',sid)
                    checked_np.add(sid)
                else:
                    ensure(item['speaker']==r[4] and item['voice_hint']==r[5],'显示名与声号',k)
                ensure(item.get('voice_alt')==(b.speech.get(k) or {}).get('text'),'另读',k)
                ensure(item['text']==display(r[7]),'正文',k)
            elif k in b.more:
                ensure(item['text']==b.text(k) and item['site']==b.more[k][1] and item['seq']==0,'补显',k)
                aliases[k]+=1
            else:
                ensure((a,sc)==('ot','s03_23a') and sid in ('native-line:OTR:s03_23a.tob@TOB_FILE:2177',
                      'native-line:OTR:s03_23a.tob@TOB_FILE:4798'),'非稿件步骤',sid)
                counts['R终场别名']+=1
            if not item['legacy_sha256']:
                ensure(not item['legacy_speaker_sha256'] and (a,sc)==('otr','s03c_01d2'),'旧档摘要缺失',k)
                missing.add(k)
            else:
                for name in ('legacy_sha256','legacy_speaker_sha256'):
                    v=item[name]
                    ensure(all(re.fullmatch('[0-9a-f]{64}',h) for h in (v if isinstance(v,list) else [v])),'旧档标识',k)
            if item.get('anonymous'):
                anon+=1
                ensure(not item['speaker'].strip(),'匿名名框',sid)
        for k,item in doc['reserves'].items():
            r=b.lines[k]
            ensure(item['text']==display(r[7]) and item['speaker']==r[4] and item['site']==r[1] and k not in refs,'保留位',k)
        all_here=refs|set(doc['reserves'])
        ensure(all_here==set(b.by_scene[a,sc]) and seen.isdisjoint(all_here),'重复计位或丢句',sc)
        seen.update(all_here)
        counts['原场步骤键']+=len(doc['steps'])
        counts['步骤涉及句位']+=len(refs)
        counts['保留句位']+=len(doc['reserves'])
    ensure(len(seen)==99666 and checked_np==set(b.np) and anon==117,'计数',len(seen),anon)
    ensure(missing=={r[0] for r in b.rejected if r[4]!='2140'} and len(missing)==21,'R拒绝支旧档')
    ensure(aliases=={k:(2 if k.startswith('ot/') else 1) for k,r in b.more.items() if r[2]=='补显'},'补显别名')
    r24spec=idx['scenes']['OTR']['s03_24.tob']
    r24blob=(PRODUCT/r24spec['file']).read_bytes()
    r24=json.loads(r24blob)['steps']
    ensure(len(r24)==24 and sha(r24blob)==r24spec['sha256'] and
           all(x['text']==b.text(x['id']) and x['id'].startswith('ot/s03_24#') for x in r24.values()),'R24')
    ensure(sum(len(g) for g in idx['scenes'].values())==734,'运行场数')
    counts.update(主附表句位=len(seen),匿名核验=anon,拒绝支新增=len(missing),R终章引用=len(r24),NP逐次名框=len(checked_np))
    groups=entries['CHOICES']['groups']
    refs=set()
    for group,data in groups.items():
        ensure(data['options']=={k:b.text(ident) for k,ident in data['option_ids'].items()},'菜单文字',group)
        refs.update(data['option_ids'].values())
        if 'prompt' in data:
            ensure(data['prompt']==b.text(data['prompt_id']),'提示',group)
    ensure(refs=={k for k,r in b.lines.items() if r[-1]=='选项'}|{k for k,r in b.more.items() if r[2]=='选项'},'漏选项')
    readings=entries['READINGS']
    ensure(readings['voices']==b.speech and readings['replays']==[q[:5] for q in b.replay] and
           readings['positions']==[r[1:4]+[r[6]] for r in b.variant],'另读原位')
    ensure(all(b.text(k)==v for k,v in readings['texts'].items()),'异文译文')
    ensure(all(r[6] in readings['texts'] for r in b.variant) and all(not q[4] or q[4] in readings['texts'] for q in b.replay),'旁读悬空')
    poem=entries['POEM']['rows']
    ensure(len(poem)==40 and all(m['text']==b.text(m['id']) and b.more[m['id']][3]==art for art,m in poem.items()),'诗文')
    cues=entries['SUPPLEMENT']['scenes']
    actions=[x for d in cues.values() for e in d['before'] for x in e['actions']]
    ensure(len(actions)==72 and sum(x['source_dialogue']['exclude_otr_coda'] for x in actions)==2,'原位补接')
    ensure((OUT/'补显原位核对.tsv').read_bytes()==b.evidence,'补显核对')
    counts.update(原场=733,运行场=734,选项组=len(groups),不重复选项=len(refs),菜单按钮=sum(len(g['options']) for g in groups.values()),
                  开篇诗=len(poem),语音另文=len(readings['voices']),移植旁读=len(readings['positions']),回访索引=len(readings['replays']),
                  原补显句位=len(aliases),新增补接=len(actions))


def simulate_edit(b,counts):
    # No files are edited, including those behind hard links.
    k='ot/s01_01a#3'
    r=b.lines[k]
    fp='ot/s01_01a.tsv'
    original=(BOOK/fp).read_bytes()
    sample=table(BOOK/fp,header=False)
    first=sample[3]
    ensure(first==r,'单句样本')
    first[7]+='〔增量测试〕'
    ensure(shape(fp,dump_tsv(sample))==shape(fp,original),'允许正文修订')
    b.revisions[json_scene('ot','s01_01a')]=sha(dump_tsv(sample))
    r[7]=first[7]
    for col,value in [(0,'ot/s01_01a#4'),(4,''),(7,'<8>\\“测试”'),(7,'')]:
        old=first[col]
        first[col]=value
        ensure(shape(fp,dump_tsv(sample))!=shape(fp,original),'保护字段错误放行',col)
        first[col]=old
    b.build(incremental=True)
    touched=sorted(fn for fn,data in b.out.items() if (PRODUCT/fn).read_bytes()!=data)
    ensure(b.reused==732 and touched==['index.json','scenes/ot/s01_01a.json'] and b.pin!=PIN.read_bytes(),'增量范围',b.reused,touched[:6])
    counts.update(单句修订重编场次=733-b.reused,结构负例=4)


if __name__=='__main__':
    b=Master()
    result=Counter()
    ensure(b.reverse==B2_MAIN and sha((BOOK/'附表/旁读译文.tsv').read_bytes())==B2_VARIANTS,'所测版本已变化')
    audit_crosswalk(b,result)
    audit_product(b,result)
    ensure(READ_COPY.read_bytes()==reading(),'单文件回读')
    simulate_edit(b,result)
    proof=dict(schema='wingless-static-test/1',master_sha256=B2_MAIN,variants_sha256=B2_VARIANTS,index_sha256=sha((PRODUCT/'index.json').read_bytes()),
               reading_sha256=sha(READ_COPY.read_bytes()),counts=result)
    put(OUT/'逐项回读.json',json.dumps(proof,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(proof,ensure_ascii=False))
