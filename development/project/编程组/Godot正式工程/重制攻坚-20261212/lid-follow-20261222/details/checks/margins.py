"""Tie full-face screenshots to the corresponding real-window eye crops."""
from screens import *
from receipt import read_one

def check(suite):
    assert suite.isalnum()
    root=T.parent/'qa'/suite
    folder=root/'lids'
    run=load(root/'run.json')
    done=load(root/'complete.json')
    receipt=load(folder/'result.json')
    assert done['exit']==0 and receipt['ok'] and receipt['pin']==run['pack']
    assert done['receipt']['result.json']==sha((folder/'result.json').read_bytes())
    assert done['run']==sha((root/'run.json').read_bytes())
    stages=[('open',0),('p17',2),('half',4),('closed',9)]
    checked={}
    for n in selected:
        # 994 is intentionally confined to the two eye rectangles.
        if n==994:continue
        c=Card(n)
        selection=[t for t,row in receipt['samples'].items() if row['name']==c.key]
        assert len(selection)==1
        tag=selection[0]
        meta,frames,pack=images(suite,c,c.gallery)
        boxes=np.array([r['box'] for r in meta['eyes']])
        for i,(X,Y,W,H) in enumerate(boxes):
            for phase,p in stages:
                name=f'{tag}-eye{i+1:02d}-{phase}.png'
                digest,x,y,w,h=receipt['margins'][name]
                f=folder/'margins'/name
                assert digest==sha(f.read_bytes())
                im=np.array(Image.open(f).convert('RGB'))
                assert im.shape==(h,w,3) and x<=X and y<=Y and X+W<=x+w and Y+H<=y+h
                assert np.array_equal(im[Y-y:Y-y+H,X-x:X-x+W],frames[i][p]),(name,p)
                if p==0:
                    original=im
                    yy,xx=np.indices((h,w))
                    outside=np.ones_like(xx,dtype=bool)
                    for a,b,u,v in boxes:
                        outside&=(xx+x<a)|(xx+x>=a+u)|(yy+y<b)|(yy+y>=b+v)
                changed=np.any(im!=original,axis=2)
                # This covers the entire face crop outside the union of all
                # measured eyes. The temple itself is *within* the eye box.
                checked[name]=[digest,int(changed.sum()),int(np.sum(changed&outside))]
    assert len(checked)==80 and not any(name.startswith('AI_34-') for name in receipt['margins'])
    return dict(suite=suite,pin=receipt['pin'],result=done['receipt']['result.json'],faces=checked)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('suite')
    cli.add_argument('--emit',action='store_true')
    opts=cli.parse_args()
    data=check(opts.suite)
    exceptions=[k for k,v in data['faces'].items() if v[2]]
    print(data['pin'],len(data['faces']),'outside box',len(exceptions),exceptions[:5])
    if opts.emit:
        out=T/'checks'/('margins-'+opts.suite+'.json')
        blob=(json.dumps(data,indent=2)+'\n').encode()
        if not out.exists():
            with out.open('xb') as f:f.write(blob)
        assert out.read_bytes()==blob
