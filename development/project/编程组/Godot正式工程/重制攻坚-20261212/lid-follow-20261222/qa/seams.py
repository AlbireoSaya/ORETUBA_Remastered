"""Expanded sheet index for independent seam review, with separate per-slot and per-sheet differences."""
from pathlib import Path
import sys,csv,io,re,json,hashlib,argparse
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from crosscheck import W,put,checked,read,need,digest,stamp
def load(name):
    need(re.fullmatch(r'[a-z0-9_-]+',name),'summary')
    summary=read(W/(name+'.json'))
    v=summary['version']
    need(re.fullmatch(r'rev[0-9]{2}',v) and not summary['missing'] and len(summary['dual_program_differences'])==0 and summary['captures']==374 and summary['eye_sheets']==823,'not complete')
    tab=checked(W/(name+'.tsv'),summary['table'])
    entries=list(csv.DictReader(tab.read_text('utf-8-sig').splitlines(),delimiter='\t'))
    pkg=read(W.parent/'release'/v/'delta.json')
    need(pkg['pck']==summary['pck'],'wrong candidate')
    sign=read(checked(Q.parent/'integration'/('r'+v[-2:])/'delta.json',pkg['integration_delta']))['signatures']
    cases={}
    for row in summary['batches']:
        lab=row['label'];folder=W/lab
        proof=read(checked(folder/'complete.json',row['complete']))
        result=read(checked(folder/'lids/result.json',row['result']))
        need(result['ok'] and row['result']==proof['receipt']['result.json'] and result['pin']==row['pack'] and not row['flags'],'case')
        cases[lab]=(proof['receipt'],result)
    out={}
    for entry in entries:
        slot,lab,tag=entry['槽位'],entry['批次'],entry['实拍标签']
        folder=W/lab/'lids'
        pins,z=cases[lab]; s=z['samples'][tag]
        need(entry['lids目录']==str(folder) and s['name']==entry['运行卡'] and int(entry['眼数'])==len(s['eyes']),'membership')
        for n,eye in enumerate(s['eyes'],1):
            key=(entry['配置'],entry['实拍位置'],entry['程序'],n)
            base=tag+'-eye%02d'%n;file=base+'.png'
            path=checked(folder/file,pins[file])
            extra={}
            for phase in ['open','p17','half','closed']:
                filename=base+'-'+phase+'.png'
                if filename in z.get('margins',{}):
                    extra[phase]=str(checked(folder/'margins'/filename,z['margins'][filename][0]))
            full=''
            if 'face' in z:
                need(slot=='683' and len(z['face'])==11,'face identity')
                for fn,pin in z['face'].items():checked(folder/'full'/fn,pin[0])
                full=str(folder/'full')
            x,y,w,h=eye['box']
            if slot=='994':need(not extra and not full and 850<=x<x+w<=1210 and 8<=y<y+h<=330,'eye-only')
            need(key not in out and len(extra) in (0,4),'invalid duplicate')
            out[key]=dict(槽位=slot,标题=entry['标题'],眼序=n,实拍标签=tag,入口=entry['入口'],程序=entry['程序'],配置=key[0],批次=lab,
                          拼图=str(path),格数=entry['格数'],左=x,上=y,宽=w,高=h,扩框开=extra.get('open',''),扩框早=extra.get('p17',''),
                          扩框半=extra.get('half',''),扩框闭=extra.get('closed',''),全屏目录=full,实拍位置=key[1],负责人=entry['负责人'],
                          运行卡=s['name'],拼图摘要=pins[file],图号签名=sign[slot],继承依据=entry['继承依据'],实际版本=entry['版本'])
    need(len(out)==823 and len({(i['运行卡'],i['眼序']) for i in out.values()})==392,'scope')
    return out,v
def main(a):
    rows,v=load(a.name)
    prior={}
    if a.prior:
        prior,old=load(a.prior)
        need(rows.keys()==prior.keys() and old<v,'unmatched prior')
    stream=io.StringIO(newline='')
    writer=csv.writer(stream,delimiter='\t',lineterminator='\n')
    writer.writerow(['图号签名更新','实拍拼图更新']+list(next(iter(rows.values()))))
    slots,changed,imgs,full=set(),set(),set(),set()
    for k,r in rows.items():
        fresh=not prior or prior[k]['图号签名']!=r['图号签名']
        change=not prior or prior[k]['拼图摘要']!=r['拼图摘要']
        if fresh:slots.add(int(r['槽位']))
        if change:changed.add(k)
        if r['扩框开']:imgs.add(r['扩框开'])
        if r['全屏目录']:full.add(r['全屏目录'])
        writer.writerow([int(fresh),int(change)]+list(r.values()))
    dest=W/('seams'+v[-2:]+'.tsv')
    sha=put(dest,stream.getvalue().encode('utf-8-sig'))
    print(dest,sha,'from',a.prior,'rows',len(rows),'changed',len(changed),'area sets',len(imgs),'full views',len(full),'slots',len(slots),sorted(slots) if prior else '')
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    cli.add_argument('name');cli.add_argument('--prior')
    main(cli.parse_args())
