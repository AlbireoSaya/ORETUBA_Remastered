"""Requested lateral checks for selected eye positions only. Only approved eye-centred regions are exported."""
from pathlib import Path
import hashlib,argparse,sys,os
from PIL import Image
Q=Path(__file__).resolve().parent
p=Q/'observe.py'
if p.resolve(strict=True)!=p or hashlib.sha256(p.read_bytes()).hexdigest()!='41db9922857cb70c4c84a37e33a65a5e3f9f379bf31553d5459061bea56a2523':
    raise SystemExit('probe drift')
sys.path.insert(0,str(Q))
import observe as o
original=o.source
ALLOW={188,534,652,653,654,656,658,1111}
REGULAR={175,176,178,184}
def source(a,s):
    o.need(a.kind in ('gallery','story') and set(s['slots'].values())<=ALLOW|REGULAR,'approved face windows')
    text=original(a,s).decode()
    where='\t\t\tvar still:Image=views[n]'
    o.need(text.count(where)==1 and 'AI_34' not in s['tags'].values(),'lead')
    tag='entry.uid' if 'story'in s else'ref.id'
    lines='''if ref.label in ["NAR01","NAR01A","NAR02","NAR02B","NAR04","ASU55","ASU01A","HIY24B"] and where in ["open","p17","half","closed"]:
    if ref.label=="AI_34":return ""
    var large:=r.grow_individual(225,128,225,186).intersection(Rect2i(0,0,1920,1080))
    var cutout:Image=frame.get_region(large)
    var path0:=folder.path_join("margins")
    if DirAccess.make_dir_recursive_absolute(path0)!=OK:return ""
    var file0:="%s-eye%02d-%s.png"%[TAGS[__TAG__],n+1,where]
    var path1:=path0.path_join(file0)
    if FileAccess.file_exists(path1) or cutout.save_png(path1)!=OK:return ""
    data.margins[file0]=[FileAccess.get_sha256(path1),large.position.x,large.position.y,large.size.x,large.size.y]'''
    lines='\n'.join('\t\t\t'+ln.replace('    ','\t')for ln in lines.replace('__TAG__',tag).splitlines())
    text=text.replace(where,lines+'\n'+where).replace('data.samples={}','data.samples={}\n\tdata.margins={}')
    return (text+'\n# Lateral review '+o.digest(Q/'rims.py')+'\n').encode()
def audit(label):
    dest=o.W/o.base.leaf(label)
    ready=o.read(dest/'complete.json')
    req=o.read(o.W/'spec'/(label+'.json'))
    z=o.read(o.checked(dest/'lids/result.json',ready['receipt']['result.json']))
    expected={v+'-eye%02d-'%(i+1)+phase+'.png'for uid,v in req['tags'].items()if req['slots'][uid] in ALLOW for i in range(len(req['eyes'][uid]))for phase in ('open','p17','half','closed')}
    folder=dest/'lids/margins'
    o.need(set(req['slots'].values())<=ALLOW|REGULAR and set(z['margins'])==expected=={p.name for p in folder.iterdir()},'scope')
    for name,(pin,x,y,w,h) in z['margins'].items():
        with Image.open(o.checked(folder/name,pin))as im:o.need(im.size==(w,h) and 0<=x<x+w<=1920 and 0<=y<y+h<=1080,'bounds')
    print('face margins verified',len(expected))
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    for k in ('label','kind','version','delta'):cli.add_argument(k)
    for k in ('slots','uses','seat'):cli.add_argument('--'+k)
    a=cli.parse_args()
    o.source=source
    o.main(a)
    if a.seat:audit(a.label)
