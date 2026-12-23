"""Validate M toggles and original artwork. Cold labels select a permitted variant before first draw."""
from pathlib import Path
import sys
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from win_e import checked,need
def switches(body,a,spec):
    need(a.kind=='gallery' and a.candidate,'fixed candidate gallery only')
    token='if not id in FULL:return true'
    need(body.count(token)==1,'toggle probe drift')
    body=body.replace(token,'if selected().get("id")!=id:return false')
    if a.label.startswith('coldg'):
        need(len(spec['cards'])==1,'one cold card')
        target='\tawait settle(4)\n\tif not check(guarded_view(),"opened"):return'
        need(body.count(target)==1,'startup drift')
        body=body.replace(target,'\tif not check(guarded_view(),"opened"):return')
    return body
if __name__=='__main__':
    code=checked(Q/'observe.py','a204ee48aa436527033da2778d37f4e88347bfe5c7612ee5b221d04d2e1a2e8c').read_text('utf8')
    token='    # A group may start'
    need(code.count(token)==1,'probe signature')
    code=code.replace(token,'    body=switches(body,a,spec)\n'+token)
    key='            need(details["open"]'
    need(code.count(key)==1,'verification signature')
    code=code.replace(key,'            need(details["unbound"] and details["mode_off"]=="original" and details["mode_again"]=="playing","mode switch")\n'+key)
    exec(compile(code,str(Q/'observe.py'),'exec'),globals())
