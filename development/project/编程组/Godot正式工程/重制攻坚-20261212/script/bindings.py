"""Read the fixed display graphs and authenticate old saves without sourcing new dialogue from them."""
from book import *
from functools import lru_cache

BASE = BATCH / 'baseline/project/formal'
NP10 = BASE/'np_r10_data'
GRAPH = {
    'r07': (LEGACY/'执行稿/r07', LEGACY/'text'),
    'ota': (LEGACY/'ota-compiled-r01',LEGACY/'ota-compiled-text-r01'),
    'prelude': (LEGACY.parent/'prelude-source/integration/full-pack', None),
    'np10': (NP10, None)
}


def literal_map(path, name):
    # These generated GDScript dictionaries only contain JSON scalars, with trailing commas.
    data = read(path).split('const '+name+' := ',1)[1].split('\n}',1)[0]+'\n}'
    return json.loads(re.sub(r',\s*}', '}',data))


def old_hash(text):
    ensure(isinstance(text,str),'存档文本类型',type(text))
    return sha(text)


class Bindings:
    def __init__(self):
        self.stats = Counter()
        self.entries = defaultdict(list)
        self.anon = literal_map(BASE/'anonymous_dialogue.gd','PINS')
        self.patch = literal_map(BASE/'vendor/execution_store.gd','OT_TITLE_TEXT_WINDOWS')
        self.anon_hits = set()
        self.overlays = defaultdict(list)
        for sc in load(LEGACY/'presentation-ot-source-dialogue-v1.json')['scenes']:
            for before in sc['before']:
                for action in before['actions']:
                    if action['kind']=='line':
                        self.overlays[sc['scene']].append(action)
        self.origins = {}
        self.legacy_pins = {}
        for version, (root, _) in GRAPH.items():
            path = root/('index.json' if version=='np10' else 'manifest.json')
            self.origins[version] = sha(path.read_bytes())
            items = load(path)['scenes']
            if version == 'np10':
                items = [dict(source='NP',scene=name,**{k:item[k] for k in ('file','sha256')}) for name,item in items.items()]
            for entry in items:
                self.entries[entry['source'],entry['scene']].append((version,entry['file'],entry['sha256']))

    @lru_cache(maxsize=6)
    def file_bytes(self,path):
        data = path.read_bytes()
        self.legacy_pins[str(path.relative_to(LEGACY)).replace('\\','/')] = sha(data)
        return data

    @lru_cache(maxsize=3)
    def window(self,version,file,offset,length,digest):
        base = GRAPH[version][1]
        raw = self.file_bytes(base/file)[offset:offset+length]
        if digest in self.patch:
            start, size, patched = self.patch[digest]
            ensure([offset,length]==[start,size] and file.endswith('/scene_ot.jsonl'),'未核定旧档校正窗')
            digest = patched
        ensure(len(raw)==length and sha(raw)==digest,'旧稿身份变更',file,offset)
        return json.loads(raw)

    def read_old(self,version,ref):
        return self.window(version,ref['file'],int(ref['offset']),int(ref['length']),ref['sha256'])

    def legacy(self,version,doc,step,src,sc):
        ref = step['line_ref']
        if 'file' in ref:
            row = self.read_old(version,ref)
            value = row
            for part in ref['text_field'].split('.'):
                value = value[part]
            if ref.get('trim_trailing'):
                value = value.removesuffix(ref['trim_trailing'])
            name = step.get('speaker',row.get(ref.get('speaker_field'),''))
            seq = int(step['legacy']['seq'] if src=='ota' else ref['seq'])
            if src=='ota':
                ensure(row['scene']==sc and row['prompt']['legacy']['seq']==seq,'OTA 提示旧档',sc)
            return seq, value, name
        window = step.get('text_source',doc.get('text_source'))
        ensure(window['legacy_scene_id']==src+'_'+sc,'异场旧稿引用',version,src,sc,window)
        manuscript = self.read_old(version,window)
        seq = int(ref['seq'])
        row = manuscript['lines'][seq-1]
        ensure(manuscript['scene_id']==window['legacy_scene_id'] and
               all(ref[k]==row[k] for k in ('seq','index','lineno')), '行身份',src,sc,seq)
        return seq,row['cn'],row['speaker']

    def bind(self,source,scene,src,sc,rows,supp,np_meta,refused,menus):
        by_seq = {int(bucket(k)[2]):info for k,info in rows.items()}
        steps,used = {},set()
        by_site = {r[1]:r for r in rows.values()}
        additions = {z[3]:z for z in supp if z[2]=='补显'}
        anon = self.anon.get(source+':'+scene,{})
        def register(sid,r,old_text,old_name,*,name=None,voice=None):
            ident,site = r[:2]
            extra = r[2]=='补显'
            seq = 0 if extra else int(bucket(ident)[2])
            cn = r[5] if extra else r[7]
            ensure(cn,'原空位不得成为显示',ident,sid)
            if name is None:
                name = '' if extra else r[4]
            if voice is None:
                voice = '' if extra else r[5]
            v = dict(id=ident,seq=seq,site=site,text=display(cn),speaker=name,voice_hint=voice,
                     legacy_sha256=old_hash(old_text) if old_text is not None else '',
                     legacy_speaker_sha256=old_hash(old_name) if old_name is not None else '')
            if sid in anon:
                ensure(anon[sid]==v['legacy_sha256'],'匿名台词旧档摘要',source,scene,sid)
                v['anonymous'] = True
                self.anon_hits.add((source,scene,sid))
            if sid in steps:
                before = steps[sid]
                for k in ('legacy_sha256','legacy_speaker_sha256'):
                    if before[k]!=v[k]:
                        accepted = before[k] if isinstance(before[k],list) else [before[k]]
                        before[k] = v[k] = list(dict.fromkeys([*accepted,v[k]]))
                ensure(before == v, '多图同 step 不同稿',source,scene,sid,before,v)
            else:
                steps[sid] = v
            used.add(ident)
        for version,filename,digest in self.entries[source,scene]:
            raw = (GRAPH[version][0]/filename).read_bytes()
            ensure(sha(raw)==digest, '执行图校验',version,filename)
            doc = json.loads(raw)
            ensure((doc['source'],doc['scene'])==(source,scene),'场景身份',version,filename)
            for section in ('steps','native_lines','native_prompts'):
                for step in doc.get(section,[]):
                    sid = step['id']
                    if step.get('resolver') == 'ot.plan_choice':
                        pc = int(step['args']['menu_offset'])
                        refs = [by_site[f"PC:{pc-4}:{int(o['row'])}"] for o in step['args']['options']]
                        ensure(all(x[-1]=='选项' for x in refs),'本篇菜单',sid)
                        menus.add(source,scene,sid,[(o['id'],x[0]) for o,x in zip(step['args']['options'],refs)])
                    if version=='prelude' and (step.get('resolver')=='prelude.source_display_no_wait' or
                                                step.get('command')=='prelude.source_display_without_wait'):
                        args = step['args']
                        event = args['source_display']['prelude_source'] if 'source_display' in args else args['source_event']
                        tr = event['text']['translation']
                        r = by_site[f"PC:{int(tr['addr'])}:{int(tr['sel'])}"]
                        ensure(int(event['pc'])==digits(r[1])+4, '无独立等待的原位',sid)
                        register(sid,r,tr['cn'],tr['speaker'])
                        self.stats['prelude/Prelude/无独立等待'] += 1
                    if step['kind']!='line':
                        continue
                    self.stats[f'{version}/{source}/{section}'] += 1
                    if version == 'prelude':
                        payload = step['prelude_source']
                        if 'text' not in payload:
                            trans = step['text_source']
                            addr = int(trans['addr'])
                            ensure(int(payload['display']['pc'])==addr+4,'前奏诗第三章 PC',sid)
                            r = additions[sid] if sid in additions else by_site[f"PC:{addr}:{int(trans['idx'])}"]
                            ensure(digits(r[1])==addr,'前奏诗第三章原位',sid)
                        elif sid in additions:
                            r = additions[sid]
                            ensure(int(payload['pc'])==digits(r[1])+4,'补显 PC',sid)
                        else:
                            trans = payload['text']['translation']
                            site = f"PC:{int(trans['addr'])}:{int(trans['sel'])}"
                            r = by_site[site]
                            ensure(r[6]==flat(trans['jp']) or r[6]==flat(trans['jp']).removesuffix('$'),
                                   'Prelude 日文',sid,site,r[6],trans['jp'])
                        register(sid,r,step['text'],step['speaker'])
                    elif version == 'np10':
                        n = step['np_line']
                        seq = int(n['seq'])
                        r = by_seq[seq]
                        ident, code, original, cn, voice = np_meta[sid]
                        ensure(ident==r[0] and sid==sc+'/CODE/'+code and n['scene']=='np_'+sc
                               and n['cn_sha256']==sha(step['text']),'NP 原位',sid)
                        ensure(n['original_speaker']==original,'NP 原名框',sid,n['original_speaker'],original)
                        register(sid,r,step['text'],step['speaker'],name=cn,voice=voice)
                    else:
                        seq,text,speaker = self.legacy(version,doc,step,src,sc)
                        if section=='native_lines' and src=='ot':
                            r=additions[sid]
                        else:
                            r=by_seq[seq]
                        origin = step.get('origin',{}).get('site',{})
                        if 'source_address' in origin:
                            ensure(digits(r[1]) == origin['source_address'],'原始PC',sid,r[1],origin)
                        if section=='native_prompts':
                            ensure(r[1].endswith('TOB:'+str(origin['offset'])),'提示 PC',sid)
                        register(sid,r,text,speaker)
            if src=='np' and version=='r07':
                for m in doc.get('native_menus',[]):
                    declared = []
                    for option in m['options']:
                        seq,text,name = self.legacy(version,doc,option,src,sc)
                        r = by_seq[seq]
                        declared.append((option['id'],r[0]))
                    menus.np_group(scene,str(m['code']),declared)
        if src=='ot':
            for item in self.overlays[scene]:
                pc = item['origin']['site']['offset']
                r = additions[f'line-code-{pc}-index-0']
                ensure(item['id']==f'ot.source.line:{scene}:{pc+4}', 'OT 补显别名',scene,pc)
                register(item['id'],r,item['text'],item['speaker'])
                self.stats['OT/补显别名'] += 1
        if src=='otr' and sc=='s03c_01d2':
            for ident,op25,literal,op12,op16,resume in refused:
                r = rows[ident]
                sid = 'site-line-'+op16
                ensure(digits(r[1])==int(literal) and int(resume)==int(op16)+12,'亚衣拒绝支',sid)
                if sid in steps:
                    ensure(sid=='site-line-2140' and steps[sid]['id']==ident,'旧版第六句',sid)
                else:
                    register(sid,r,None,None)
            ensure(len(steps)==22,'亚衣拒绝支显示次数')
        for sid in additions:
            ensure(sid in steps,'原图缺补显',source,scene,sid)
        return steps,used
