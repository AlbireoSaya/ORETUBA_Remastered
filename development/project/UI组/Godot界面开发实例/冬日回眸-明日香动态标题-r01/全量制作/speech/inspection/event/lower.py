"""Join the lower lid to the moving lash without fading through the iris.
This is confined to intermediate closures and keeps the authored clock.
"""
from __future__ import annotations
from recheck import U,sha,read

CANDIDATE={'surface.gd':'8341b2c330d3e46163f0663e412cf101d043790e1e8232b65fccfee64d688e0f',
           'paper.gdshader':'e154a6f8096c8632987a4c3c569ca101b5506398c9c112cebb34355e6bcaf523'}

# At closure 0.5 the lower occluder still lies outside the existing aperture.
# Travel along each original lower contour until it meets the upper stroke.
# The corners meet a little sooner. Keep the same direction on reopening.
SLIDE='''float bottom = smoothstep(.55,.81,shut)*smoothstep(base-aa,base+aa,y);
    if(shut>.5 && shut<1.) {
        float flank=smoothstep(.38,.94,wing);
        float progress=smoothstep(.502,.866-.038*flank,shut);
        float feather=clamp(aa*1.12,.78,1.77);
        float edge = curve.z+border+feather+@EXTRA@;
        float meet = center-.85*feather;
        float distance_down=max(0.,edge-center);
        float curve_in=flank*progress*(1.-progress)*.44*distance_down;
        float moving=mix(edge,meet,progress)-curve_in;
        bottom=smoothstep(moving-feather,moving+feather,y);
        if(shut>.85) { bottom=max(bottom,smoothstep(.85,.868,shut)); }
    }'''

def adjust(raw):
    code=raw.decode('utf8')
    original=SLIDE.splitlines()[0]
    assert code.count(original)==2
    head,tail=code.split('vec3 blend_fringe(',1)
    head=head.replace(original,SLIDE.replace('@EXTRA@','extra_edge'))
    tail=tail.replace(original,SLIDE.replace('@EXTRA@','0.'))
    return (head+'vec3 blend_fringe('+tail).encode()

def with_motion(folder,name):
    assert all(sha(folder/k)==sig for k,sig in CANDIDATE.items())
    data=(folder/name).read_bytes()
    return adjust(data) if name=='paper.gdshader' else data

