"""Logical projection for marks on decoded pixels. No texture, canvas or stage changes."""
from selection import *
import math,struct

def combine(first,second):
    return (first[0]*second[0],first[1]*second[1],first[2]*second[0]+second[2],first[3]*second[1]+second[3])
def inverse(t):return (1/t[0],1/t[1],-t[2]/t[0],-t[3]/t[1])
def mapping(rect,size):
    x,y,w,h = rect
    sx,sy = size[0]/w,size[1]/h
    return sx,sy,-x*sx,-y*sy
def f32(n):return struct.unpack('<f',struct.pack('<f',n))[0]
def viewport(v):
    x,y,w,h=map(f32,v['raster_region_xywh'])
    u,v,m,n=map(f32,v['raster_margin_xywh'])
    return [f32(x-u),f32(y-v),int(f32(w+m)),int(f32(h+n))]
def projection(row,face_only=False):
    g=row['geometry']
    c=row['composition']
    base=row['parts'][0]['raster_size']
    view=c.get('otv_native_view') or {}
    crop=c.get('source_crop') or {}
    rt=[0,0,*base]
    out=base
    kind='direct'
    if row['operation']=='np_expression':
        kind='np_face' if face_only else 'np_sidecar'
        if face_only:
            rt=[726,0,605,574.75]
            out=[400,380]
        else:
            out=[1280,720]
    elif 'hd_rect'in g:
        assert g['hd_size']==base
        x,y,x1,y1=g['hd_rect']
        rt=[x,y,x1-x,y1-y]
        out=g['native_size']
        kind='pc_r16'
    elif view:
        rt=viewport(view)
        if any(p['role'].startswith('otv_native_original_') for p in row['parts']):
            rt=view.get('edge_donor_roi_xywh',rt)
            out=[k*2 for k in view['native_size']]
            kind='vita_fragments'
        else:
            out=rt[2:]
            kind='vita_atlas'
    elif crop.get('kind')=='ota_lr201_shared_native_crop':
        rt=crop['atlas_region_xywh']
        out=list(map(int,rt[2:]))
        kind='ota_atlas'
    elif face_only:
        rt=crop.get('source_rect_raster_exact')
        if not rt:return None
        out=[int(f32(n)) for n in rt[2:]]
        kind='np_face'
    return kind,out,rt,mapping(rt,out)
