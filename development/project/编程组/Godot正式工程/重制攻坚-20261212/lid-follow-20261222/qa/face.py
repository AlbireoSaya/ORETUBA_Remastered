"""Capture the approved NAR16 all-ages image in the whole 100% viewer for face-boundary review."""
from pathlib import Path
import hashlib,argparse,sys,json,os
from PIL import Image
Q=Path(__file__).resolve().parent
p=Q/'observe.py'
if p.resolve(strict=True)!=p or hashlib.sha256(p.read_bytes()).hexdigest()!='41db9922857cb70c4c84a37e33a65a5e3f9f379bf31553d5459061bea56a2523':
    raise SystemExit('probe drift')
sys.path.insert(0,str(Q))
import observe as o
origin=o.source
views=['bare','open','p08','p17','p25','p35','half','p70','closed','r50','return']
def make(a,s):
    story='story' in s
    o.need(a.kind in ('dense','scriptdense') and list(s['slots'].values())==[683] and list(s['tags'].values())==['NAR16_43645' if story else 'NAR16'],'NAR16 only')
    text=origin(a,s).decode()
    def adjust(before,after):
        nonlocal text
        o.need(text.count(before)==1,before)
        text=text.replace(before,after)
    adjust('data.samples={}', 'data.samples={}\n\tdata.face={}')
    adjust('\tentry[where]=identity','''\tif where in '''+json.dumps(views)+''':
        if ref.label!="NAR16" or album._viewer._zoom!=1.0 or album._viewer._percent.text!="100%":return ""
        var name:String="NAR16-"+where+".png"
        var folder2:=folder.path_join("full")
        if DirAccess.make_dir_recursive_absolute(folder2)!=OK:return ""
        var path:=folder2.path_join(name)
        if FileAccess.file_exists(path) or frame.save_png(path)!=OK:return ""
        data.face[name]=[FileAccess.get_sha256(path),identity]
    entry[where]=identity'''.replace('    ','\t'))
    if story:
        adjust('\tpic.add_child(panel)','''\tpic.add_child(panel)
    await RenderingServer.frame_post_draw
    if panel.texture!=art or not panel.is_visible_in_tree() or panel.get_node_or_null("MotionEvent")!=null:return false
    var raw_hash:=verify_frame("bare",row,{},false)
    if raw_hash.is_empty():return false'''.replace('    ','\t'))
        adjust('details.shader=layer._mat.shader.resource_path','details.shader=layer._mat.shader.resource_path\n\tdetails.bare=raw_hash')
    else:
        adjust('if not id in FULL:return true','if not id in WITNESS:return false\n\tvar saved_art:Texture2D=pic.texture')
        adjust('details.unbound=quiet()','''details.unbound=quiet()
    if pic.texture!=saved_art or details.mode_off!="original" or not details.unbound:return false
    var raw_hash:=verify_frame("bare",row,details,false)
    await settle(4)
    if raw_hash.is_empty() or raw_hash!=verify_frame("bare2",row,details,false):return false'''.replace('    ','\t'))
        adjust('details.mode_again=viewer._motion_mode()','''details.mode_again=viewer._motion_mode()
    details.restored=pic.texture==saved_art and pic.get_node_or_null("MotionEvent")!=null and viewer._zoom==1.0
    if not details.restored:return false'''.replace('    ','\t'))
    return (text+'\n# Full viewer '+o.digest(Q/'face.py')+'\n').encode()
def audit(label):
    root=o.W/o.base.leaf(label)
    folder=root/'lids'
    complete=o.read(root/'complete.json')
    status=o.read(o.checked(folder/'result.json',complete['receipt']['result.json']))
    s=o.read(o.W/'spec'/(label+'.json'))
    o.need(list(s['slots'].values())==[683] and status['ok'] and complete['exit']==0 and o.digest(root/'run.json')==complete['run'],'identity')
    sample=next(iter(status['samples'].values()))
    if 'story' not in s:o.need(sample['restored'] and sample['unbound'] and sample['bare']==sample['bare2'] and sample['mode_off']=='original' and sample['mode_again']=='playing','original control')
    o.need(sample['bare']!=sample['closed'] and sample['half']==sample['r50'] and sample['open']==sample['return'],'frames')
    pins={}
    for name in views:
        n='NAR16-'+name+'.png'
        pin,raw=status['face'][n]
        o.need(sample[name]==raw,'readback')
        with Image.open(o.checked(folder/'full'/n,pin))as im:
            o.need(im.size==(1920,1080) and hashlib.sha256(im.tobytes()).hexdigest()==raw,'decoded pixels')
        pins[n]=pin
    o.need(set(pins)==set(status['face'])=={p.name for p in (folder/'full').iterdir()},'unexpected screen')
    rec=dict(complete=o.digest(root/'complete.json'),folder='lids/full',pck=status['pin'],label=label,raw=status['face'],sha256=pins)
    out=root/'full.json'
    if out.exists():o.need(o.read(out)==rec,'existing frame verification')
    else:o.emit(out,rec)
    print('full',label,o.digest(out))
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    for k in ('label','kind','version','delta'):cli.add_argument(k)
    for k in ('slots','uses','seat'):cli.add_argument('--'+k)
    a=cli.parse_args()
    o.source=make
    o.main(a)
    if a.seat:audit(a.label)
