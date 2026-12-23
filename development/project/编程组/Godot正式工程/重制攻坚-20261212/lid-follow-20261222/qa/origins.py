"""In the approved all-ages viewer, follow fixed eye phases with M → Original → M and confirm real layer lifecycle."""
from pathlib import Path
import hashlib,argparse,sys
Q=Path(__file__).resolve().parent
p=Q/'observe.py'
if p.resolve(strict=True)!=p or hashlib.sha256(p.read_bytes()).hexdigest()!='41db9922857cb70c4c84a37e33a65a5e3f9f379bf31553d5459061bea56a2523':
    raise SystemExit('runner drift')
sys.path.insert(0,str(Q))
import observe
original=observe.source
def focus(a,s):
    observe.need(a.kind=='dense' and set(s['slots'].values()) in ({627},{627,683}),'reference slots only')
    text=original(a,s).decode()
    before='if not id in FULL:return true'
    observe.need(text.count(before)==1 and text.count('details.unbound=quiet()')==1,'mode anchor')
    text=text.replace(before,'if not id in WITNESS:return false\n\tvar saved_art:Texture2D=pic.texture')
    text=text.replace('details.unbound=quiet()','''details.unbound=quiet()
    if pic.texture!=saved_art or details.mode_off!="original" or not details.unbound:return false
    var first_raw:=verify_frame("bare",row,details,false)
    await settle(5)
    var second_raw:=verify_frame("bare2",row,details,false)
    if first_raw.is_empty() or first_raw!=second_raw:return false'''.replace('\n    ','\n\t'))
    text=text.replace('details.mode_again=viewer._motion_mode()','''details.mode_again=viewer._motion_mode()
    details.restored=pic.texture==saved_art and pic.get_node_or_null("MotionEvent")!=null and viewer._zoom==1.0 and viewer._percent.text=="100%"
    if not details.restored:return false'''.replace('\n    ','\n\t'))
    return (text+'\n# Original control '+observe.digest(Q/'origins.py')+'\n').encode()
observe.source=focus
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    for k in ('label','kind','version','delta'):cli.add_argument(k)
    for k in ('slots','uses','seat'):cli.add_argument('--'+k)
    observe.main(cli.parse_args())
