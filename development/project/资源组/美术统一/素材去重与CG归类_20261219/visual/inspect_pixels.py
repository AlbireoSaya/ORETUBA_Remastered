"""Read-only signal checks for individually signed and positively identified artwork.
Read actual unmodified pixels. No resizing, edits, generated artwork or thumbnails.
"""
import numpy as np
from PIL import Image
from pathlib import Path
import hashlib

def inspect_frame(frame, expected_size):
    with Image.open(frame) as im:
        if list(im.size)!=expected_size or im.format!='PNG' or im.mode not in ['RGB','RGBA'] or getattr(im,'n_frames',1)!=1:
            raise ValueError((frame, im.mode, im.size))
        im.load()
        data=np.asarray(im)
        if data.ndim!=3 or data.shape[-1] not in (3,4) or (data.shape[-1]==4 and data[:,:,3].min()!=255):
            raise ValueError((frame,'opaque frame required'))
        return data

def metrics(source, dest, row, p):
    """Match corresponding coordinates and accumulate error by strips. No raster edit."""
    src=inspect_frame(source,p['image']['size'])
    dst=inspect_frame(dest,row['size'])
    a,b=src.shape[:2]
    u,v=dst.shape[:2]
    # Only approve coextensive images via measurements. Different frames require direct inspection.
    if abs(a*v-u*b)>max(a,b):
        return dict(status='framing')
    dx=np.minimum(b-1, (np.arange(v)*b+b//2)//v)
    dy=np.minimum(a-1, (np.arange(u)*a+a//2)//u)
    total=np.zeros(256,dtype=np.int64)
    for i in range(0,u,16):
        delta=dst[i:i+16,:,:3].astype(np.int16)-src[dy[i:i+16,None],dx[None,:],:3]
        total+=np.bincount(np.abs(delta).ravel(),minlength=256)
    return dict(samples=int(total.sum()),mean_abs=round(float(total@np.arange(256)/total.sum()),4),
                fraction_over_48=round(float(total[49:].sum()/total.sum()),6))
