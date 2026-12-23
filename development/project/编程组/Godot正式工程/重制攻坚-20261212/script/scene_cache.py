"""Reuse verified, unchanged scene bindings from the last compilation of this exact authoring project."""
from book import *
from bindings import BASE, GRAPH

PIN = HERE/'project/formal/manuscript_pin.gd'
STATE = OUT/'增量依据-r02.json'


def guard(graph):
    # The per-scene TSV digests are tracked separately for selective invalidation.
    inputs=[HERE/n for n in ('book.py','bindings.py','compile_book.py','supplement_cues.py','scene_cache.py')]
    inputs += list(BOOK.glob('*.*')) + list((BOOK/'附表').glob('*.*'))
    inputs += [BASE/'anonymous_dialogue.gd', BASE/'vendor/execution_store.gd', BASE/'controls.gd',
               LEGACY/'presentation-ot-source-dialogue-v1.json', EXTRA/'OT补充显示95处.tsv',
               EXTRA/'前奏诗补充显示32处.tsv']
    files={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in sorted(inputs) if p.is_file()}
    return sha(compact([files,graph.origins]))


def verified(p,digest):
    blob=p.read_bytes()
    ensure(sha(blob)==digest,'增量来源摘要',p)
    return blob


def save_state(b):
    # No dialogue, names or scripts are stored here. The previous release's legacy text
    # windows are checked solely as identity pins for restoring old saves.
    record = dict(schema='wingless-rebuild/1',guard=guard(b.graph),pin=sha(b.pin),
                  legacy=b.graph.legacy_pins,files=b.revisions,counters=b.counters)
    put(STATE,compact(record))


class SceneReuse:
    @classmethod
    def open(cls,b):
        try:
            return cls(b)
        except (OSError,KeyError,ValueError,TypeError,AttributeError) as error:
            print('增量依据不可用，改为全量复算。',str(error)[:150])
            return None

    def __init__(self,b):
        self.b=b
        state=load(STATE)
        ensure(state['schema']=='wingless-rebuild/1' and state['guard']==guard(b.graph),'工具、附表或图索引变更')
        pin=verified(PIN,state['pin']).decode('utf-8')
        entries=dict(re.findall(r'^const ([A-Z]+)_SHA := "([0-9a-f]{64})"$',pin,re.M))
        index=json.loads(verified(PRODUCT/'index.json',entries['INDEX']))
        ensure(index['schema']=='wingless-manuscript/1','旧编译格式')
        self.scenes=index['scenes']
        self.files=state['files']
        self.counts=state['counters']
        self.menus=defaultdict(list)
        groups=json.loads(verified(PRODUCT/'choices.json',entries['CHOICES']))['groups']
        for group,m in groups.items():
            if group.startswith(('OT:','NP:')):
                node,step=group.split('@',1)
                self.menus[node].append((step,list(m['option_ids'].items())))
        for path,old in state['legacy'].items():
            p=(LEGACY/path).resolve()
            ensure(p.is_relative_to(LEGACY.resolve()),'旧档身份超出指定目录')
            verified(p,old)
        b.graph.legacy_pins.update(state['legacy'])

    def read(self,source,scene,filename):
        if self.b.revisions[filename]!=self.files.get(filename):
            return None
        # Check every source execution graph even in incremental mode. A modified
        # scene with an untouched manifest must fail the same check as a clean build.
        g=self.b.graph
        for version,path,digest in g.entries[source,scene]:
            verified(GRAPH[version][0]/path,digest)
        try:
            spec=self.scenes[source][scene]
            ensure(spec['file']==filename,'场景路径变更')
            data=json.loads(verified(PRODUCT/filename,spec['sha256']))
            ensure((data['schema'],data['source'],data['scene'])==('wingless-scene/1',source,scene),'场景身份')
            steps=data['steps']
            counts=self.counts[filename]
        except (OSError,KeyError,ValueError,TypeError):
            return None
        node=source+':'+scene
        g.stats.update(counts)
        for sid,digest in g.anon.get(node,{}).items():
            ensure(steps[sid]['legacy_sha256']==digest and steps[sid].get('anonymous') is True,'匿名定位',sid)
            g.anon_hits.add((source,scene,sid))
        for sid,choices in self.menus[node]:
            if source=='NP':
                self.b.menu.np_group(scene,sid.rsplit('/',1)[1],choices)
            else:
                self.b.menu.add(source,scene,sid,choices)
        self.b.reused+=1
        return steps,{v['id'] for v in steps.values()}
