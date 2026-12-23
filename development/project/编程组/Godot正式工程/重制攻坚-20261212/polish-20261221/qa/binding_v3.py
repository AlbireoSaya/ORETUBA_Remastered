"""Prove the exact scope of the eye correction and bind the new private-window run."""
from pathlib import Path
import json,sys
if not __debug__ or not sys.flags.isolated or not sys.dont_write_bytecode:raise SystemExit('use -I -B')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import binding
from combined import extract,dispatch,registration,T,OUT,E,decode,check,sha
from dense_audit import audit
from receipts import run
def collect():
    a,b=[extract('polish0'+n)for n in '23']
    old=T/'qa/binding02.json'
    check(sha(old.read_bytes())=='c3eb2d5c66e2d48e7b319aeeb14c92b64cc3bdc64ebd2370c953593d264b1efe' and binding.report()==decode(old))
    check(a['pin']==decode(old)['pck'] and b['pin']=='99b4395f9d87953b50d47e4ba94818846b1002738d086edcd49bd54ffe4d249d')
    changed=sorted(k for k in a if k.startswith('motion/') and a[k]!=b[k])
    check(changed==[E+x for x in ['contract.gd','lids.bin','lids.json','paired.gdshader','surface.gd']])
    check(dispatch(a,b) and a['links']==b['links'] and a['recipes'].keys()==b['recipes'].keys())
    pins=[]
    for label in ('polish02','polish03'):
        f=OUT/label/'delta.json'; d=decode(f)
        check(sha((OUT/(label+'.plan.json')).read_bytes())==d['plan_sha256'] and d['pck']==(a if label=='polish02' else b)['pin'])
        pins.append({'pck':d['pck'],'label':d['label'],'plan':d['plan_sha256'],'delta':sha(f.read_bytes()),'perf':d['overlay']['formal/portrait_reuse.gd']})
    check(pins[0]['perf']==pins[1]['perf'])
    added=b' // KOB71A alone has cooler ink correction and a light antialias rim\n // in the donor. Both sides of its moving stroke need the same skin.\n if(texelFetch(cg_lookup,ivec2(i,8),0).r<-.20) {strip=adjacent;}\n'
    shader=E+'paired.gdshader'
    check(b[shader].count(added)==1 and b[shader].replace(added,b'')==a[shader])
    surface=b[E+'surface.gd']
    for chunk in [b'var shade: Array = e.get("shade",[0.0,0.0,0.0])', b'shades[k] = Vector4(shade[0],shade[1],shade[2],0.)', b'_bind_lookup([roots,heads,body,field,turns,charts,spans,metrics,shades,']:
        check(surface.count(chunk)==1)
    branch={}
    for art in b['recipes'].values():
        if 'paired'not in art:continue
        red=[eye['shade'][0] for actor in art['people'] for eye in actor['eyes']]
        check(red and all((r==0 and art['group']!='KOB71A') or (r<-.21 and art['group']=='KOB71A') for r in red))
        branch[art['group']]=red
    check(len(branch)==17)
    old_samples=decode(old)['admitted_gallery']
    verify=audit('finish03')
    check(verify['pack']==b['pin'] and not verify['review'])
    now=decode(T/'qa/finish03/lids/result.json')
    prior=decode(T/'qa/finish02/lids/result.json')
    check(now['controls']==prior['controls']==decode(old)['navigation'])
    check(now['index']['groups']==168 and now['index']['count']==280)
    changes={}
    for tag,v in now['samples'].items():
        u=prior['samples'][tag]
        check(all(u[n]==v[n] for n in ['id','source','name','mode','geometry','phases_expected','owners']))
        changes[tag]=[]
        for x,y in zip(u['eyes'],v['eyes'],strict=True):
            check(x['box']==y['box'] and x['sha'][0]==y['sha'][0])
            changes[tag].append(sum(i!=j for i,j in zip(x['sha'],y['sha'],strict=True)))
    check(changes=={'AI_06':[0,0],'AI_06A':[11,0],'AI_06B':[0,0],'KOB71A':[10,10],'MIY05':[11]})
    records={}
    revised=sorted(x['group'] for k,x in a['recipes'].items() if x!=b['recipes'][k])
    check(revised==['AI_06A','MIY05'])
    for k,v in old_samples['records'].items():
        x={'id':k}
        name=v['label']
        old_reg=registration(a,x)
        new_reg=registration(b,x)
        if name not in revised:
            check(old_reg==new_reg)
        if name in now['samples']:
            obs=now['samples'][name]
            check(k==obs['id'] and obs['source']==new_reg[0]['image']['sha256'] and v['eyes']==len(obs['eyes']))
            records[k]=v|{'job':'finish03'}
        else:
            check(name!='KOB71A' and name not in revised)
            if v['shader']=='paired.gdshader':check(set(branch[name])=={0})
            else:check(a[E+v['shader']]==b[E+v['shader']])
            records[k]=v
    for s,t in [(44651,'AI_04'),(44661,'AI_06')]:
        reg=b['links']['story'][str(s)]
        check(b['recipes'][reg['id']]['group']==t and b['recipes'][reg['id']]==a['recipes'][reg['id']])
    check(len(records)==68 and sum(v['eyes']for v in records.values())==151)
    return {'versions':pins,'prior_binding':sha(old.read_bytes()),'changed':changed,'revised_masks':revised,'paired_red':branch,
         'new_run':verify,'changed_eye_frames':changes,'navigation':run('finish03')['navigation'],
         'tested_new':old_samples['new_sampled'],'tested_risk':old_samples['old_sampled'],'retained_test_count':len(records)-verify['cards'],
         'story_prior':decode(old)['story'],'threshold_prior':decode(old)['threshold'],'admitted_records':records}
if __name__=='__main__':
    r=collect()
    raw=(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n').encode()
    path=T/'qa/binding03.json'
    if path.exists():check(raw==path.read_bytes())
    else:
        with path.open('xb') as f:f.write(raw)
    print(sha(raw),r['tested_new'],r['tested_risk'],r['changed_eye_frames'])
