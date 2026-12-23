"""Original gallery pages are navigation evidence. They never identify people on screen."""
from collections import Counter, defaultdict
from pathlib import Path

ORDER=('asuka','kyo','misaki','hiyoko','naru','ai','kobato')
THEMES={f'ev_{s}.png':t for s,t in zip('asu miy hiy nar ai kob mis sono'.split(),
                                           'asuka kyo hiyoko naru ai kobato misaki other'.split())}
R_PAGES=dict(enumerate('asuka kyo hiyoko naru ai kobato other background'.split()))
ROOT=next(p for p in Path(__file__).resolve().parents if (p/'Galgame.md').is_file())
HERE=Path(__file__).resolve().parent.relative_to(ROOT)
DB=Path('工具/五源素材索引/asset-index.sqlite3')
PANELS={'original_ot':{'OT'},'original_ota':{'OTA'},'original_extra':{'Prelude','NP'}}
HEROES={'asu':'asuka','miy':'kyo','hiy':'hiyoko','nar':'naru','ai':'ai','kob':'kobato','mis':'misaki'}
CHARACTERS={'asu':'渡来明日香','miy':'山科京','hiy':'玉泉日和子','nar':'凤鸣','ai':'香田亚衣','kob':'羽田小鸠','mis':'林田美咲'}
def check(ok,*why):
    if not ok:raise ValueError(why)

def direct_keys(row):
    return {row['selected_source_key']} if row.get('selected_source_key') else set(row['source_keys'])

def record_ref(p,n):
    return f'{p.as_posix()}#L{n}'

def native_rows(records, identity_refs):
    """Enumerate every physical OTR/OTV gallery member as a separate original slot."""
    tabs={r['bindings']['page']:(r['name'],i) for s,i,r in records
          if s=='OTV' and r['role']=='cg-gallery-page-theme'}
    slots=defaultdict(list)
    for source,i,d in records:
        if source=='OTV' and d['role']=='listed-gallery-cg':
            b=d['bindings']
            name,theme=tabs[b['page']]
            route=THEMES[name]
            info=dict(use_id=i,page=b['page'],list=b['list'],variant=b['variant'],
                      theme=name,theme_use_id=theme,site=d['site'])
        elif source=='OTR' and d['role']=='gallery-full-image':
            b=d['variant']
            route=R_PAGES[b['gallery_page']]
            info=dict(use_id=i,page=b['gallery_page'],row=b['gallery_row'],
                      subpage=b['gallery_subpage'],selector=d.get('selector'),entry=d.get('entry'),
                      layout_table=d.get('layout_table_offset'),site=d['site'])
        else:continue
        slots[source,d['key']].append((route,info))
    out=[]
    for (source,key),seq in sorted(slots.items()):
        groups=sorted({x[0] for x in seq})
        pages=sorted({x[1]['page'] for x in seq})
        names=[x for x in ORDER if x in groups]
        proof=[f'{DB.as_posix()}#asset_use/use_id='+','.join(str(info['use_id']) for _,info in seq)]
        if source=='OTV':
            proof.append(f'{DB.as_posix()}#asset_use/use_id='+','.join(str(n) for n in sorted({info['theme_use_id'] for _,info in seq})))
            via='cgmode_page_theme'
        else:
            proof.append(f'{HERE.as_posix()}/summary.json#original_page_crosswalk')
            via='gallery_full_image_page'
        for t in names:proof.append(identity_refs[t])
        routes=names or (['other'] if groups==['other'] else [])
        out.append(dict(asset_key=key,source=source,page=pages,groups=groups,routes=routes,via=via,
                        confidence='high' if len(groups)==1 else 'medium',review=len(groups)!=1,
                        evidence=proof,slots=[v for _,v in seq]))
    return out

def role_refs(plans,plan_path):
    refs={}
    for p in plans.values():
        code=p.get('character_id')
        if code not in CHARACTERS: continue
        check(CHARACTERS[code]==p['character'],'named family',code)
        refs.setdefault(HEROES[code],record_ref(plan_path,p['_line']))
    check(refs.keys()==set(ORDER),'role refs')
    return refs

class NativeAffiliations:
    def __init__(self,inputs,links,records,plans,plan_path,draft):
        self.members={}
        self.origin={}
        self.by_rgba=defaultdict(set)
        self.covered_sources=set()
        for row in links.values():
            for o in row['origins']:
                k=o['asset_key']
                identity=(o['source'],o['native_identity'])
                check(k not in self.origin or self.origin[k]==identity,'ambiguous origin',k)
                self.origin[k]=identity
                self.by_rgba[identity[1]].add(k)
        self.local=native_rows(records,role_refs(plans,plan_path))
        for n,item in enumerate(self.local,1):self.add(item,HERE/'pages.jsonl',n)
        for d,sources in PANELS.items():
            path=HERE.parent/d/'pages.jsonl'
            if draft and not path.is_file(): continue
            for n,item in inputs.lines(path):
                check(item['source'] in sources,'page source',path,n)
                self.add(item,path,n)
        self.counts=Counter(row['source'] for row in self.members.values())

    def add(self,row,path,n):
        k=row['asset_key']
        check(k not in self.members,'duplicate native key',k)
        check(type(row['routes']) is list and set(row['routes'])<=set(ORDER)|{'other'},'page vocabulary',k)
        check(row['confidence'] in ('high','medium','low') and type(row['review']) is bool,'original confidence',k)
        check(row['evidence'] and row['via'],'undocumented page',k)
        if k in self.origin:check(self.origin[k][0]==row['source'],'source mismatch',k)
        self.members[k]=dict(row,reference=record_ref(path,n))
        self.covered_sources.add(row['source'])

    def label(self,row,source_keys,kind):
        # Never infer gallery navigation by matching the current label or the storyline.
        selected=direct_keys(row)
        equivalent=set()
        for k in selected:
            if k in self.origin:equivalent.update(self.by_rgba[self.origin[k][1]])
        pool=set(source_keys)|equivalent
        result=[]
        for k in sorted(pool):
            item=self.members.get(k)
            if not item:continue
            actual=k in selected
            depth='selected' if actual else ('same_native_picture' if k in equivalent else 'other_port')
            confirmed=(item['confidence']=='high' and not item['review'] and depth!='other_port')
            for route in item['routes'] or [None]:
                detail=dict(source=item['source'],asset_key=k,route=route,page=item['page'],scope=depth,
                            via=item['via'],reference=item['reference'],confidence=item['confidence'],
                            review=item['review'],
                            confirmed=bool(confirmed and route in ORDER))
                for prop in ('tab','subpage','slot','variant_ordinal'):
                    if prop in item:detail[prop]=item[prop]
                if depth=='same_native_picture':detail['native_identity']=self.origin[k][1]
                result.append(detail)
        direct={d['route'] for d in result if d['scope']=='selected' and d['confirmed']}
        entries={d['route'] for d in result if d['confirmed']}
        # Other ports sharing the very same native pixels can expose another
        # navigation entry. Keep the page's own version attached on every match.
        primary=direct or entries
        if direct:
            for obs in result:
                if obs['route'] not in direct:obs['confirmed']=False
        if kind!='cg' and not primary:return [],[],[]
        weaker={d['route'] for d in result if d['route'] in ORDER}-primary
        return ([v for v in ORDER if v in primary],[v for v in ORDER if v in weaker],result)
