"""Rerun only the two exact combinations, all engine dimensions and request-key bounds."""
from assemble import *
import measure04b as prior
def entry():
    original=(A/'tests/turns04c.gd').read_bytes()
    assert digest(original)=='c208fa3abef3e0b227e9addad16c476d2ba7a79dd00138953228ca70cd3b9dff'
    s=original.decode()
    s=sub(s,'\t\tvar catalog: Variant=player._presentation._catalog','''\t\tresult["strict"]=_strict_views(result.sizes)
\t\tvar catalog: Variant=player._presentation._catalog''')
    return (s+'\n'+plug('strict04d.gdpart')).encode()
if __name__=='__main__':
    p=entry()
    parse_all({'turns04d.gd':p})
    if '--publish' in sys.argv:
        prior.sign('turns04d.gd',p)
    else:
        (D/'r04dev/turns04d.gd').write_bytes(p)
        print(digest(p))
