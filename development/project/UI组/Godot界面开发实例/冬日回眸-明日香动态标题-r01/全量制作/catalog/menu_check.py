"""Metadata test of the current gateway's actor/group/variant tree. No game process."""
from inventory import *
from actor_labels import apply
import re
UI=P/'project/motion/gateway/catalogue.gd'
SCENES=P.parent/'project/overlay.gd'
REPORT=HERE/'menu-checks.json'
def constant(path,name):
    text=path.read_text('utf-8-sig')
    found=re.search(r'const '+name+r'\s*:=\s*\[([^\]]+)\]',text)
    return re.findall(r'"([^"]*)"',found[1])
def evaluate(release=False):
    first=HERE/'phase02'; active=HERE/'phase03'
    current=read(P/'project/motion/catalog/index.json'if release else active/'index.json')
    previous=read(first/'index.json')
    assert previous['portraits']==current['portraits']
    derived=read(first/'index.json')
    records=list(lines(first/'aliases.jsonl'))
    changes=apply(derived,records,live=release)
    if release:
        from search_patch import extend,DELTA
        assert extend(derived)==read(DELTA)
    assert derived==current and changes==read(HERE/'actor-delta.json')
    if not release:assert records==list(lines(active/'aliases.jsonl'))
    rows=current['cg']
    names=dict(zip(constant(UI,'TITLE_GROUPS'),constant(SCENES,'SCENES'),strict=True))
    pagesize=int(re.search(r'var page_size := (\d+)',UI.read_text('utf8'))[1])
    lookup={x['sha256']:names[x['group']]for x in rows if x['group']in names}
    def fields(x):
        variant=x['variant']
        if variant.upper()==x['id'][3:].upper():variant=variant.upper()
        return [x['actor'],names.get(x['group'],lookup.get(x['sha256'],x['group'])),variant]
    def keywords(x):
        return ' '.join([str(x.get(k,''))for k in ('actor','group','variant','id','asset_key','source','sources','actor_id','aliases','alias_ids')]+[fields(x)[1]]).lower()
    stages={x['id']:fields(x)for x in rows}
    words={x['id']:keywords(x)for x in rows}
    def matches(query):
        return [key for key,v in words.items()if all(term in v for term in query.lower().split())]
    actors=defaultdict(list)
    children=defaultdict(list)
    queries=defaultdict(set)
    for x,y in zip(rows,previous['cg'],strict=True):
        k=x['id']
        actors[x['actor']].append(k);children[x['actor'],x['group']].append(k)
        for term in [y['actor'],x['actor'],k,k[3:],*x['people'],*x['alias_ids']]:
            queries[term].add(k)
            queries[term+' '+k].add(k)
    assert list(actors)==[r['actor']for r in changes['by_actor']]
    assert all(actors[r['actor']]==r['ids']for r in changes['by_actor'])
    assert len(actors)==28 and len(children)==139 and len(rows)==242
    for q,wanted in queries.items():assert wanted<=set(matches(q)),q
    assert 'cg:yy_06' in matches('LR2001') and 'cg:yy_19'in matches('巴尼D')
    # Mirror preferred-sublevel weights. Same-ID selection wins; first record wins ties.
    def choice(current,branch,depth):
        if current in branch:return current
        labels=stages[current]
        def rank(key):return sum((1 << (3-level))for level in range(depth+1,3)if stages[key][level]==labels[level])
        return max(branch,key=rank)
    actor_checks=0; group_checks=0; number=0;targets=[]
    for x in rows:
        k=x['id']; label=x['actor']; branch=[]
        for who,ids in actors.items():
            picked=choice(k,ids,0)
            assert picked in ids and stages[picked][0]==who
            if who==label:assert picked==k
            branch.append(picked);actor_checks+=1
        assert len(set(branch))==28
        position=branch.index(k)
        for step in (-1,1):
            target=branch[(position+step)%len(branch)]
            assert stages[target][0]==list(actors)[(position+step)%len(actors)]
            targets.append((k,step,target))
        for (who,g),ids in children.items():
            if who!=label:continue
            picked=choice(k,ids,1)
            assert picked in ids and stages[picked][0]==label
            if g==x['group']:assert picked==k
            group_checks+=1
        for leaf in children[label,x['group']]:
            assert choice(k,[leaf],2)==leaf
            number+=1
    pages=[list(actors)[i:i+pagesize]for i in range(0,len(actors),pagesize)]
    assert len(pages)==5 and [a for page in pages for a in page]==list(actors)
    for n,page in enumerate(pages):
        assert pages[((n+1)%len(pages)-1)%len(pages)]==page
    negatives=read(HERE/'phase01-checks.json')['blocked_same_bytes']
    for trial in negatives:
        assert not matches(trial['id']) and not matches(trial['id'][3:])
    return dict(kind='catalog_model_only',actors=list(actors),pages=pages,groups=len(children),ids=len(rows),
               actor_checks=actor_checks,group_checks=group_checks,variant_checks=number,adjacent=len(targets),
               preferred_choices_sha256=sha(js(targets).encode()),queries=len(queries),search_hits_required=sum(map(len,queries.values())),
               rejected_same_bytes=len(negatives),source_hashes={rel(x):digest(x)for x in [UI,SCENES,active/'assembly.json',HERE/'actor-source.json',HERE/'actor-delta.json']})
if __name__=='__main__':
    assert __debug__
    result=evaluate('--release'in sys.argv)
    if '--write'in sys.argv:
        assert not REPORT.exists()
        save(REPORT,(js(result)+'\n').encode())
    else:assert read(REPORT)==result
    print('pages',list(map(len,result['pages'])),'choices',result['actor_checks'],result['group_checks'],result['variant_checks'],'queries',result['queries'])
