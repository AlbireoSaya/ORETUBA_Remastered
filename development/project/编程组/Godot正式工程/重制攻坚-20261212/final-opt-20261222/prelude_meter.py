"""First-use vs subsequent Prelude costs on the export, no scene output."""
from meter import *

def probe(label):
    pk,h,_=pck()
    full=pk.parse((GAME/PCK).read_bytes())
    entries=['Prelude:02_03g4.sob','Prelude:03_03c1.sob']
    records={}
    def stamps(key,groups):
        path=key+'.gd'
        assert path not in exclude
        rows=full[path].decode().splitlines(keepends=True)
        base=rows.copy()
        for name,anchors in groups:
            for j,(pos,anchor) in enumerate(anchors):
                row=base[pos-1]
                assert row.strip().startswith(anchor),(pos,anchor,row[:61])
                indent=row[:len(row)-len(row.lstrip())]
                line='var _mark:=Time.get_ticks_usec()'if not j else 'print("MS '+name+' '+str(pos)+' ",Time.get_ticks_usec()-_mark)'
                rows[pos-1]=indent+line+'\n'+rows[pos-1]
        records[path]=''.join(rows).encode()
    exclude=excluded(full)
    stamps('formal/prelude_directory_checkpoint',[('hold',[(65,'if'),(69,'var scene'),(76,'var script'),(79,'var pins'),(81,'if'),(85,'var program'),(89,'var mapping'),(94,'return')])])
    stamps('formal/prelude_opening',[('startup',[(649,'var pixel'),(660,'_catalog'),(661,'_chapter_eye'),(662,'var compiled'),(664,'if compiled'),(666,'var binary'),(673,'_flags'),(684,'return')])])
    stamps('prelude_full_flow_shell',[('shell',[(47,'discard'),(53,'var d'),(55,'if not _pin'),(56,'for g'),(67,'var ep'),(69,'var ext'),(72,'if not store'),(76,'registry')]),('load',[(117,'_registered'),(124,'if execution'),(125,'var doc'),(127,'var prog'),(129,'var by_step'),(141,'var ex'),(154,'return')])])
    t=script_for('journey')
    t=t[:t.index('\tmatch scenario:')]+'\tawait _audit_entries()\n\tfinish()\n\n'+ROUTE
    t=edit(diagnose(t),'\tdeadline=Time.get_ticks_msec()+320000','\tdeadline=Time.get_ticks_msec()+770000')
    sample=QA/(label+'.intro.pck')
    safe_write(sample,pk.encode(h,records))
    t=identity(t,False,sample)
    res=run_case(label,'entries',t.encode(),230,extra={'WFO_MOUNT':'1','STORY_FIRST':'0','STORY_OPTIONS':','.join(entries),'STORY_LIMIT':'2'})
    print([(x['id'],int(x['us']/1000))for x in res['entries']])
    batches=[]
    for line in (QA/'windows'/label/'entries/engine.log').read_text('utf8').splitlines():
        if not line.startswith('MS '):continue
        _,key,pos,cost=line.split()
        if key=='startup'and pos=='660':batches.append({})
        batches[-1].setdefault(key,[]).append((int(pos),round(float(cost)/1000,1)))
    for b in batches:print(b)

if __name__=='__main__':probe(sys.argv[1])
