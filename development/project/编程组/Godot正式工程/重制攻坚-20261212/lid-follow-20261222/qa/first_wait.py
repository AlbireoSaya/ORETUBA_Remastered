"""Expose unprimed story or prelude rendering. Select the normal Original switch before the gallery's paper program can draw."""
import argparse,sys,hashlib,os
from pathlib import Path
Q=Path(__file__).resolve().parent
src=Q/'observe.py'
if src.resolve(strict=True)!=src or hashlib.sha256(src.read_bytes()).hexdigest()!='41db9922857cb70c4c84a37e33a65a5e3f9f379bf31553d5459061bea56a2523':
    raise SystemExit('runner drift')
sys.path.insert(0,str(Q))
import observe
origin=observe.source
def acquire(a,s):
    observe.need(a.kind in ('story','cue') and list(s['slots'].values())[0]==(776 if a.kind=='story' else 1143),'cold cover')
    text=origin(a,s).decode('utf8')
    for before,after in [
       ('\tif selected().get("id")!=id:viewer._show(dest[0],dest[1])',
        '\tif selected().get("id")!=id:viewer._show(dest[0],dest[1])\n\tif viewer._motion_mode()=="pending":await RenderingServer.frame_pre_draw\n\tviewer._sync_motion()\n\tif viewer._motion_mode()=="playing":viewer._toggle_motion()\n\tif not data.has("bases"):data.bases={}\n\tdata.bases[uid]=viewer._motion_mode()'),
       ('selected().id!=id or viewer._motion_mode()!="playing"', 'selected().id!=id or viewer._motion_mode()!="original"'),
       ('if service._live.size()!=1:return false','if not service._live.is_empty() or not quiet():return false'),
       ('details.shader=layer._mat.shader.resource_path',
        'details.shader=layer._mat.shader.resource_path\n\tdetails.base_mode=viewer._motion_mode()\n\tdetails.first_draw=not layer._full_presented()')]:
        observe.need(text.count(before)==1,'missing anchor '+before)
        text=text.replace(before,after)
    return (text+'\n# First draw probe '+observe.digest(Q/'first_wait.py')+'\n').encode('utf8')
observe.source=acquire
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    for k in ('label','kind','version','delta'):cli.add_argument(k)
    for k in ('slots','uses','seat'):cli.add_argument('--'+k)
    observe.main(cli.parse_args())
