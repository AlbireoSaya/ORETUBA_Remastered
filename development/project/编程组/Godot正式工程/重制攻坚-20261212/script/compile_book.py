"""Compile authoring TSVs to a versioned, per-scene runtime sidecar. Python 3.10+."""
from book import *
from bindings import Bindings, BASE, GRAPH
from argparse import ArgumentParser
from scene_cache import PIN, SceneReuse, save_state
from supplement_cues import add_ot, check_prelude, EVIDENCE


class Menus:
    def __init__(self, book):
        self.b = book
        self.groups = {}
        self.expected_np = defaultdict(list)
        for pc, ident in table(BOOK/'附表/NP选项.tsv'):
            self.expected_np[pc].append(ident)

    def add(self, source, scene, step, choices, prompt=None, who=('', '')):
        group = source + ':' + scene + '@' + step
        ids = dict(choices)
        ensure(len(ids)==len(choices)>1 and group not in self.groups,'菜单重复或缺选项',group)
        labels = {k:self.b.text(v) for k,v in choices}
        ensure(all(labels.values()),'空选项',group)
        result = dict(options=labels, option_ids=ids)
        if prompt:
            result.update(prompt=self.b.text(prompt),prompt_id=prompt,prompt_speaker=who[0],prompt_voice_hint=who[1])
        self.groups[group]=result

    def np_group(self, scene, code, declared):
        ensure([x[1] for x in declared]==self.expected_np[code],'菜单与 NP CODE 不一致', code)
        self.add('NP',scene,'start_oretuba/CODE/'+code,declared)

    def complete(self):
        opts = {(bucket(k)[1],digits(r[1])):k for k,r in self.b.more.items()
                if r[2]=='选项' and k.startswith('ota/')}
        prompts = {bucket(k)[1]:k for k,r in self.b.lines.items() if r[2]=='choice_prompt'}
        names = {s:(cn,v) for s,jp,cn,v in table(BOOK/'附表/提示名框.tsv')}
        for record in jsonl(LEGACY/'流程图/原位菜单-r02.jsonl'):
            sc = record['scene']
            step = f"ota:{sc}:{record['wait_offset']}"
            choices = [(x['id'],opts.pop((sc,x['label_ref']['original_file_offset']))) for x in record['options']]
            self.add('OTA',sc,step,choices,prompts.pop(sc),names.get(sc,('','')))
        ensure(not opts and not prompts,'后日谈多余菜单或提示',opts,prompts)
        self.add('OTR','s03c_01d.tob','host-otr.ai_choice_01d',
                 [('row-0','otr/s03c_01d#+FILE:14556'),('row-1','otr/s03c_01d#+FILE:14565')],
                 'otr/s03c_01d#+FILE:14494')
        for name,m in load(LEGACY/'prelude-chapters/prelude-long-choice/prelude-long-choices-r01.json')['menus'].items():
            pc = m['source_menu']['pc']-4
            choices = [(r['id'],self.b.sites['otp', name.removesuffix('.sob'), f"PC:{pc}:{r['row']}"]) for r in m['rows']]
            self.add('Prelude',name,m['select_id'],choices)
        sources = Counter(k.split(':')[0] for k in self.groups)
        ensure(sources=={'OT':24,'OTA':20,'OTR':1,'NP':4,'Prelude':4},'菜单覆盖',sources)
        return {'schema':'wingless-choices/1','groups':self.groups}


class Master:
    def __init__(self):
        manuscript=BOOK
        self.revisions={}
        self.counters={}
        self.reused=0
        self.catalog = table(manuscript/'场次.tsv')
        self.lines = {}
        self.sites = {}
        self.by_scene = {}
        self.additions = defaultdict(list)
        self.more = {}
        self.np = {}
        self.original = load(manuscript/'导入依据.json')
        self.identity = validate_structure(manuscript)
        self.blank = Counter()
        self.graph = Bindings()
        self.seen = set()
        self.speech = {}
        self.side = {}
        self.unbound = Counter()
        self.menu = Menus(self)
        self.rejected = table(manuscript/'附表/亚衣拒绝支.tsv')
        self.changed = []
        self.out = {}
        self.tally = Counter()
        self.notices = []
        for a,sc,n,ts,summary,_ in self.catalog:
            path = manuscript/a/(sc+'.tsv')
            self.revisions[json_scene(a,sc)]=sha(path.read_bytes())
            grid = table(path,header=False)
            ensure(tuple(grid[0])==HEAD and len(grid)-1==int(n),'表头或行数',path)
            lines = grid[1:]
            rows = {}
            for r in lines:
                ensure(len(r)==len(HEAD),'列数',path,r[0])
                ident,site,kind,jpn,name,voice,jp,cn = r[:8]
                ensure(ident not in self.lines and bucket(ident)[:2]==(a,sc),'句位重复或异场',ident)
                ensure((a,sc,site) not in self.sites,'原位重复',ident,site)
                ensure(bool(jp.strip())==bool(cn.strip()) and (r[-1]=='空位')==(not cn),'空白',ident)
                ensure(not any(q in name+cn for q in ('\n','\r','\t','\0','\ufffd','\ufeff')), '请使用字面量换行',ident)
                if not cn:
                    self.blank[a]+=1
                self.sites[a,sc,site]=ident
                self.lines[ident]=rows[ident]=r
            ensure(a+'/'+sc+'.tsv' in self.identity,'未登记场次',sc)
            self.by_scene[a,sc]=rows
        ensure(len(self.by_scene)==733 and len(self.lines)==99666 and self.blank=={'otr':58,'ota':20,'otv':1},
               '结构分母',self.blank,len(self.lines))
        self.reverse = sha(dump_tsv([self.original['header'],*projections(self.lines.values())]))
        for r in table(manuscript/'附表/场外显示.tsv'):
            ident = r[0]
            ensure(ident not in self.lines and ident not in self.more and r[5].strip(),'附表',ident)
            self.more[ident]=r
            self.additions[bucket(ident)[:2]].append(r)
        for r in table(manuscript/'附表/NP逐次名框.tsv'):
            sid = bucket(r[0])[1]+'/CODE/'+r[1]
            ensure(sid not in self.np and r[0] in self.lines,'NP',sid)
            self.np[sid]=r
        for ident,voice,jp,cn,seconds,digest in table(manuscript/'附表/声轨另文.tsv'):
            ensure(self.lines[ident][5]==voice and cn and ident not in self.speech,'另文',ident)
            self.speech[ident]=dict(voice=voice,text=display(cn),seconds=float(seconds),sha256=digest)
        for ident,raw,cn in table(manuscript/'附表/旁读译文.tsv'):
            ensure(ident not in self.side and cn,'旁读',ident)
            self.side[ident]=display(cn)
        self.variant = table(manuscript/'附表/移植旁读.tsv')
        self.replay = table(manuscript/'附表/回访原位.tsv')
        self.check_text()
        doc, ot_audit = add_ot(self.graph,self.more)
        self.out['supplement.json'] = compact(doc)
        self.evidence = dump_tsv([EVIDENCE,*ot_audit,*check_prelude()])

    def check_text(self):
        ensure(len(self.more)==356 and len(self.np)==1877 and len(self.speech)==37
               and len(self.variant)==4633 and len(self.replay)==1253,'附表数量')
        ensure(sum(bool(self.text(x[6])) for x in self.variant)==4633,'移植旁读悬空')
        ensure(sum(len(x[3].split('|')) for x in self.replay)==1255,'简介原位')
        for no,src,sc,sites,ref,h in self.replay:
            ensure((bool(ref) and (ref in self.lines or ref in self.more)) or no=='1253','简介悬空',no,ref)
        title = [r for r in self.lines.values() if '《信长之野心》' in r[7]]
        ensure([x[1] for x in title]==['PC:3484:0','PC:8916:0','PC:25948:0'] and
               '上杉家' in title[0][7] and '汰架示' in title[2][7], '信长三处与跨章复述')
        ensure(sum('整个世界都笼罩在一片金色里啦——' in r[7] for r in self.lines.values())==2, '金色回扣')
        ensure(self.lines['otv/M09_02#1'][7]=='','PSV 原空简介')
        ensure(len(self.rejected)==22 and len({r[0] for r in self.rejected})==22,'拒绝支')
        ensure(all(self.lines[k][-1]=='正文' and bucket(k)[:2]==('otr','s03c_01d2') for k,*_ in self.rejected),'拒绝支身份')
        poem = self.text('ot/s01_03b#77')
        ensure('预支的纸糊幸福' in poem and self.text('ot/s01_08d0#56')=='“'+poem+'”'
               and self.text('variant/B0102')==poem and self.text('variant/B0172')=='“'+poem+'”','太阳诗四处')
        ensure(all('汪次嘶吼' in self.text(q) for q in ('ot_extra/s03c_02d#251','otr/s03c_02d#72','otv/M06_02#63'))
               and self.text('ot_extra/s03c_02d#251')!=self.text('otr/s03c_02d#72'),'口令和版本分歧')
        ensure(self.lines['otp/buru01#2'][4]==self.lines['otp/buru01#9'][4]=='助理导演','P02 名框')
        ensure(self.np['a03_a0/CODE/5196'][3:] == ['声音','HIY30001'],'NP 匿名初识')
        active=defaultdict(list)
        for ident,pc,raw,name,voice in self.np.values():
            active[ident].append((raw,name))
        for ident,uses in active.items():
            r=self.lines[ident]
            preferred=next((name for raw,name in uses if raw==r[3]),uses[0][1])
            ensure(r[4]==preferred,'NP 代表名框须与逐次名框同步',ident)
        for sc,jp,name,voice in table(BOOK/'附表/提示名框.tsv'):
            prompts=[r[4] for r in self.by_scene['ota',sc].values() if r[2]=='choice_prompt']
            ensure(prompts==[name],'OTA 提示名框未同步',sc)
        ensure('羽田鹰志' in self.text('ot/s04_03i#140') and 'Yōji' not in self.text('ot/s04_03i#140')
               and all('Yōji' in self.text(x) for x in ('ot/s04_03i#142','ot/s04_04a#119','ota/14_1a#1'))
               and all('Takashi' in self.text(x) for x in ('ot/s04_04a#119','otv/M07_01#50')), '同字异读时点')
        ensure(self.lines['otp/buru01#59'][4]=='布鲁奥拉','布鲁奥拉临时名框')
        ensure('外婆' in self.text('ot/s04_05c#5') and '舅舅' in self.text('ot/s04_09a#109')
               and '舅妈' in self.text('ot/s04_09a#109') and '姑姑' in self.text('ot/s04_26b#145'),'亲属称谓')
        ensure(all(self.lines[k][4]=='科达因' for k in self.lines if self.lines[k][3]=='コーダイン' and k.startswith(('ot/','otp/'))),'科达因')

    def text(self,ident):
        if not ident:
            return ''
        if ident in self.side:
            return self.side[ident]
        return display(self.lines[ident][7] if ident in self.lines else self.more[ident][5])

    def poem(self):
        contract = load(LEGACY/'ot-opening-zh-cn-r01.json')
        rows = {q['original_art']:q for q in contract['rows']}
        output = {}
        for ident,site,kind,art,jp,cn,note in self.more.values():
            if kind!='诗图':
                continue
            q = rows[art]
            ensure(int(site[4:])==q['source_pc'] and art not in output,'诗图 PC',site)
            output[art] = dict(text=self.text(ident),source_pc=q['source_pc'],native_rect=q['native_rect'],id=ident)
            if q['text']!=cn:
                self.notices.append(art)
        ensure(len(output)==len(rows)==40,'诗图数量')
        return dict(schema='wingless-poem/1',rows=output)

    def chapters(self):
        chapters = defaultdict(dict)
        for a,sc,n,titles,summary,_ in self.catalog:
            source,scene = runtime(a,sc)
            ids = titles.split('|') if titles else []
            entries = [dict(id=k,text=self.text(k)) for k in ids]
            title = entries[0]['text'] if entries else ''
            chapters[source][scene]=dict(id=ids[0] if ids else (summary or f'{a}/{sc}'), title=title,
                summary=self.text(summary),summary_id=summary,title_variants=entries if len(entries)>1 else [])
        chapters['OTR']['s03_24.tob'] = chapters['OT']['s03_24.sob']
        return dict(schema='wingless-chapters/1',scenes=chapters)

    def emit_side(self):
        # Optional readings. A transcribed recording never replaces printed text.
        variants = {z[6]:self.text(z[6]) for z in self.variant}
        for r in self.replay:
            if r[4]:
                variants[r[4]]=self.text(r[4])
        self.out['readings.json']=compact(dict(schema='wingless-readings/1',voices=self.speech,
            texts=variants,positions=[r[1:4]+[r[6]] for r in self.variant],replays=[r[:5] for r in self.replay]))
        self.out['chapters.json']=compact(self.chapters())
        self.out['poem.json']=compact(self.poem())
        self.out['choices.json']=compact(self.menu.complete())

    def synthesis(self,steps):
        old = read(BASE/'controls.gd')
        pauses = re.findall(r'"text": "([^"]*)", "speaker": "", "synthetic_source": "OTR"',old)
        ensure(len(pauses)==1,'R 终场旧档')
        for group,src,sc,site,kind,mode,ref,jp in self.variant:
            if (src,sc)==('otr','s03_23a') and mode=='另起停顿':
                sid = f'native-line:OTR:s03_23a.tob@TOB_FILE:{digits(site)}'
                steps[sid] = dict(id=key(src,sc,'+'+site),site=site,seq=0,text=self.text(ref),speaker='',
                                  voice_hint='',legacy_sha256=sha(pauses[0]),legacy_speaker_sha256=sha(''))
        ensure(sum(k.startswith('native-line:OTR:') for k in steps)==2,'R 终场停顿')

    def build(self,incremental=False):
        index = defaultdict(dict)
        previous=SceneReuse.open(self) if incremental else None
        for (src,sc),rows in self.by_scene.items():
            source,scene = runtime(src,sc)
            ensure(scene not in index[source],'运行身份冲突',source,scene)
            self.seen.add((source,scene))
            before=self.graph.stats.copy()
            filename=json_scene(src,sc)
            cached=previous.read(source,scene,filename) if previous else None
            if cached is None:
                steps,used=self.graph.bind(source,scene,src,sc,rows,self.additions[src,sc],self.np,self.rejected,self.menu)
            else:
                steps,used=cached
                # A cache must never decide the Chinese wording or speaker.
                for sid,value in steps.items():
                    ident=value['id']
                    if ident in rows:
                        r=rows[ident]
                        ensure(value['text']==display(r[7]) and value['speaker']==(
                               self.np[sid][3] if src=='np' and sid in self.np else r[4]),'复用正文有异',ident)
                    elif ident in self.more:
                        ensure(value['text']==self.text(ident) and not value['speaker'],'复用补显有异',ident)
                    else:
                        ensure(sid.startswith('native-line:OTR:s03_23a.tob@TOB_FILE:'),'复用未知额外项',sid)
            self.counters[filename]=self.graph.stats-before
            if src=='ot' and sc=='s03_23a':
                self.synthesis(steps)
            reserves={}
            for ident,r in rows.items():
                if ident not in used:
                    self.unbound[src,r[-1]]+=1
                    ensure(r[-1]!='正文' or src in ('otr','otv','np'),'正文漏配',ident)
                    if src=='np':
                        ensure(r[2] in ('label','unknown'),'NP缺显示',ident)
                    if src=='otv' and r[-1]=='正文':
                        ensure(sc.startswith('P03_01'),'美咲缺显示',ident)
                    if src=='otr' and r[-1]=='正文':
                        ensure(('ot_extra',sc) in self.by_scene or sc in ('s03c_01d1','s03c_04b1'),'R主线缺显示',ident)
                    reserves[ident] = dict(text=display(r[7]),speaker=r[4],seq=int(bucket(ident)[2]),
                                           site=r[1],voice_hint=r[5],role=r[-1])
            for z in steps.values():
                if z['id'] in self.speech:
                    z['voice_alt']=self.speech[z['id']]['text']
            self.tally[src+'/steps']+=len(steps)
            self.tally[src+'/slots_in_steps']+=sum(k in used for k in rows)
            self.tally[src+'/reserves']+=len(reserves)
            self.tally[src+'/steps_no_legacy']+=sum(not z['legacy_sha256'] for z in steps.values())
            self.tally[src+'/supplement_steps']+=sum(z['seq']==0 for z in steps.values())
            data = compact(dict(schema='wingless-scene/1',source=source,scene=scene,steps=steps,reserves=reserves))
            self.out[filename]=data
            index[source][scene] = dict(file=filename,sha256=sha(data))
        r24_binding = load(LEGACY/'otr-r24/r24-lines.json')
        r24_master = json.loads(self.out[json_scene('ot','s03_24')])
        native = {q['offset']:q for q in jsonl(BUNDLE/'01_日文原稿/OTR/s03_24.jsonl')}
        r24 = {}
        for q in r24_binding['rows']:
            item = r24_master['steps'][q['public_step']]
            original = native[q['r_literal_pc']]
            ensure(digits(item['site'])==q['public_pc'] and
                   self.lines[item['id']][6].strip()==original['jp'].strip(), 'R24 原位对读',q['public_step'])
            r24['r24:'+str(q['r_display_pc'])] = dict(item,site=original['id'],voice_hint=q['original_name'])
        ensure(len(r24)==24,'R24 对读')
        fn = json_scene('otr','s03_24')
        self.out[fn] = compact(dict(schema='wingless-scene/1',source='OTR',scene='s03_24.tob',steps=r24,reserves={}))
        index['OTR']['s03_24.tob'] = dict(file=fn,sha256=sha(self.out[fn]))
        self.tally['otr/R24引用OT'] = len(r24)
        for key_ in set(self.graph.entries)-self.seen:
            for version,fn,digest in self.graph.entries[key_]:
                raw=(GRAPH[version][0]/fn).read_bytes()
                ensure(sha(raw)==digest and not any(s['kind']=='line' for s in json.loads(raw)['steps']), '表外执行对白',key_)
        ensure(len(self.graph.anon_hits)==sum(len(x) for x in self.graph.anon.values()),'缺匿名认证')
        self.emit_side()
        docs = {fn:sha(blob) for fn,blob in self.out.items() if '/' not in fn}
        self.out['index.json']=compact(dict(schema='wingless-manuscript/1',scenes=index,documents=docs))
        pins = 'extends RefCounted\n# Generated by script/compile_book.py from the canonical manuscript.\n'
        for k in ('index','chapters','choices','poem','readings','supplement'):
            pins += f'const {k.upper()}_SHA := "{sha(self.out[k+".json"])}"\n'
        self.pin = pins.encode('utf-8')
        self.stats = dict(main_sha256=self.reverse,original_valid=self.reverse==self.original['main_sha256'],
            b2_review_match=self.reverse==B2_MAIN and sha((BOOK/'附表/旁读译文.tsv').read_bytes())==B2_VARIANTS,
            sources=self.graph.origins,graph_counts=self.graph.stats,tally=self.tally,
            empty=self.blank,anonymous=len(self.graph.anon_hits),poem_updated=self.notices,
            unbound={'/'.join(k):v for k,v in self.unbound.items()},groups=len(self.menu.groups),
            options=sum(len(g['options']) for g in self.menu.groups.values()),
            scenes=len(self.by_scene),slots=len(self.lines),supplements=len(self.more),voice_alt=len(self.speech),
            variants=len(self.variant),replay=len(self.replay),index_sha256=sha(self.out['index.json']),
            runtime_bytes=sum(map(len,self.out.values())))

    def write(self,check=False):
        artifacts=[(PRODUCT/k,v) for k,v in self.out.items()]
        artifacts.append((PIN,self.pin))
        for p,blob in artifacts:
            if check:
                ensure(p.is_file() and p.read_bytes()==blob,'编译结果不一致', p)
            elif put(p,blob):
                self.changed.append(p.name)
        ensure({p.relative_to(PRODUCT).as_posix() for p in PRODUCT.rglob('*') if p.is_file()}==set(self.out),'输出目录残留非本次文件')
        if not check:
            save_state(self)
            put(OUT/'补显原位核对.tsv',self.evidence)
            put(OUT/'对账.json',json.dumps(self.stats,ensure_ascii=False,indent=2)+'\n')
        print(json.dumps({'index':self.stats['index_sha256'],'bytes':self.stats['runtime_bytes'],
            'changed':len(self.changed),'reused':self.reused,'first':self.changed[:6],'original_review_match':self.stats['original_valid'],'b2_review_match':self.stats['b2_review_match']}))


def main():
    p = ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--incremental',action='store_true',help='仅重编变动场次。工具、附表、基线或上次固定摘要变化时自动全量复算。')
    mode.add_argument('--check',action='store_true',help='只读复算编译结果与 GD 固定摘要，逐字节比较。')
    args=p.parse_args()
    b=Master()
    b.build(args.incremental)
    b.write(args.check)


if __name__=='__main__':
    main()
