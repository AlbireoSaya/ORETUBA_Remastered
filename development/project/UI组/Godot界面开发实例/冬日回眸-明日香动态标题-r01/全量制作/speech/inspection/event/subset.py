"""Generate an inspection-only runner by applying a fixed list to the accepted probe."""
from evidence import U,build,sha,EXTRA_PINS,checked

SELECTED=[1,2,5,8,10,13,15,17,18,25,31,34,44]

def scope(selected):
    plan,_=build()
    assert len(set(selected))==len(selected) and all(plan[i-1]['n']==i and plan[i-1]['eyes']>0 for i in selected)
    path=U/'inspect.gd'
    assert sha(path)==EXTRA_PINS[path]
    src=path.read_text(encoding='utf8')
    src=src.replace('if keep:', 'if keep and tag in ["half","shut"]:')
    src=src.replace('var start:=1','var accepted:Array='+str(selected)+'\n\tvar start:=1')
    src=src.replace('for idx in range(start-1,start+count-1):','for idx in range(start-1,start+count-1):\n\t\tif not accepted.has(idx+1): continue')
    src=src.replace('total==count','total==accepted.size()')
    src=src.replace('"count":total','"count":total,"range":count,"accepted":accepted')
    return src.encode('utf8')

if __name__=='__main__':
    print(checked(U/'candidate.gd',scope(SELECTED)))

