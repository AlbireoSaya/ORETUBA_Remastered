"""Isolate the two active M08_01 owner transfers, never repeat prior scans."""
from assemble import *
def generate():
    p=A/'tests/turns04.gd'
    assert digest(p.read_bytes())=='c39acb8486995bc6969477357e16b7c8e2debc59c3e9d1d4f8cb5fddeeace649'
    s=p.read_text('utf8')
    s=span(s,'func _lifecycle(', 'const VITA_SCENES :=','')
    s=span(s,'\tvar result := {"lifecycle":','\tvar old := str(Art.stats().mode)','\tvar result := {"adoption":[]}\n')
    s=span(s,'\tvar a := _ten("5400")','\t\tvar board := SubViewport.new()','\tif Art.available() and player._presentation and player._presentation._catalog:\n')
    s=span(s,'\t\tfor front: int in 2:', '\t\tvar catalog: Variant=player._presentation._catalog','')
    s=span(s,'\t\tfor setting: String in [','\t\tgate.remove_meta','')
    s=span(s,'\t\t\t\t["M06_02",["8718"]','\t\t\t\t["M08_01",["43402"]','')
    s=s[:s.index('const NativePage :=')]+'\n'+plug('measure04b.gdpart')
    s=sub(s,'\t\tpeople.begin_pose_pages()', '''\t\tvar left: Dictionary=people._portrait_rows(people._actors)[key]
\t\tvar right: Dictionary=people._portrait_rows(people._staged)[key]
\t\tpeople.begin_pose_pages()''')
    s=sub(s,'\t\treport["initial"]=_match_owner(first,last,active)','''\t\treport["initial"]=_match_owner(first,last,active)
\t\treport["old_page"]=_explain(gate,first,last,left,right,"old",active)''')
    s=sub(s,'\t\treport["adopted"]=_match_owner(last,first,active)','''\t\treport["adopted"]=_match_owner(last,first,active)
\t\treport["new_page"]=_explain(gate,last,first,left,right,"new",active)''')
    return s.encode()
def sign(name,data):
    parse_all({name:data})
    out=A/'tests'/name
    if not out.exists():out.open('xb').write(data)
    assert out.read_bytes()==data
    print(out.name,digest(data),len(data))
if __name__=='__main__':
    sign('turns04b.gd',generate())
