from measure import HERE,T,ROOT,roster,sha,receipt,read
import json


def run():
    data=T/'speech/inspection/body/observed-r2.json'
    entries=read(data)
    _,_,manifest=roster()
    nav={}
    paths={}
    shots={}
    runs={'parts02':'inspector','peaks01':'peaks','edges01':'edges','fit02':'fit2','retire01':'cohort','retire02':'families'}
    for label,helper in runs.items():
        path,report=receipt(label,helper,manifest)
        bundle=report['details']['landmarks' if label=='parts02' else helper]
        assert bundle['ok'] and not bundle.get('errors') and not bundle.get('failures')
        paths[label]=path
        nav[label]=bundle
    fit=paths['fit02']/'body-fit.json'
    assert nav['fit02']['sha256']==sha(fit)
    full=read(fit)
    for row in entries:
        assert row['note'] and row['shots']
        label=row['run']
        run=nav[label]
        for ref in row['shots']:
            name=('arm-' if label=='retire02' else 'body-')+ref+'.png'
            if label=='fit02':
                digest=full[ref]['png']
            elif label=='retire01':
                key=ref.split('-')[0]
                if '-mid-' in ref:
                    digest=next(a[-1]['png'] for a in run['observed'] if a[0].split('>')[0]==key and a[1]==0)
                else:
                    digest=run['refs'][key]['png']
            else:
                digest=run['saved'][name]
            assert sha(paths[label]/name)==digest,(label,name)
            shots[label+'/'+name]=digest
    return dict(notes=sha(data),observations=len(entries),count=len(shots),files=shots)


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(run(),ensure_ascii=False))
