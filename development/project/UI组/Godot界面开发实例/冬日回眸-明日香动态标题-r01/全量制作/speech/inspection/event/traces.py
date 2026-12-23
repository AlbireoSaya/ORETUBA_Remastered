"""Directional continuation and closing arc for the signed reinspection subset."""
from __future__ import annotations
import argparse
import delta
import mend
from delta import replacement
from lower import adjust

MODIFIED={
    (87,0,0):dict(pad=[0.,8.6],right=[[-26,41.1],[-14.,47.8],[-9.,50.2],[4.,43.]],keep_fringe=[0,1]),
    (190,0,1):dict(lower={13:23.3,14:24.6,15:22.2,16:18.7},
        right=[[6.,35.1],[14.,34.7],[22.,31.7],[30.,28.9]]),
    (202,0,0):dict(lower={14:19.2,15:18.7,16:16.1}),
    (237,0,1):dict(right=[[-19.,88.],[2.,114.],[24.,120.9],[51.,85.]],pad=[0.,2.]),
}
SPECIAL={(96,0,1):28,(126,0,0):29}
TOUCH={(80,0,1),(81,0,1),(177,0,1),(180,0,0),(237,0,1),(157,0,0)}
SELECT=sorted({n for n,i,j in set(MODIFIED)|TOUCH|set(SPECIAL)})

def repair(original):
    ink=adjust(mend.retake(original).encode()).decode()
    head,tail=ink.split('vec3 blend_fringe(',1)
    def change(before,after):
        nonlocal head
        head=replacement(head,before,after)
    # Keep the original aperture on the nose side. Only the temporal
    # corner of a rotated eye needs early contact with the lower lid.
    change('cover=max(cover,smoothstep(.39,.632,wing)*smoothstep(.12,.49,shut));',
       '''float outer_band=1.-smoothstep(.29,.47,u);
        cover=max(cover,smoothstep(.39,.632,wing)*smoothstep(.12,.49,shut)*outer_band);''')
    # The observed gap under a nearly closed stroke should be a small arc.
    # Sample the reference plate's own dark lower-lash colour in MIS72.
    change('float bottom = smoothstep(.55,.81,shut)*smoothstep(base-aa,base+aa,y);',
       '''float lower_contour=0.;
    float bottom = smoothstep(.55,.81,shut)*smoothstep(base-aa,base+aa,y);''')
    change('bottom=smoothstep(moving-feather,moving+feather,y);',
       '''if (finish_code==5) {
            float x_arc=clamp((point.x+4.)/62.,-1.,1.);
            float arc=1.-x_arc*x_arc;
            float profile=sqrt(max(0.,arc))*arc;
            float lip=meet+profile*(1.-smoothstep(.502,.875,shut))*99.;
            float along=smoothstep(.536,.706,shut);
            moving=mix(moving,lip,along);
            float pen=1.-smoothstep(.37,1.66,abs(y-moving));
            float separation=smoothstep(4.,12.,moving-center-width*.43);
            lower_contour=pen*along*separation*smoothstep(.07,.57,arc);
        }
        bottom=smoothstep(moving-feather,moving+feather,y);''')
    change('float lash = (1.-smoothstep(-aa,aa,abs(y-center)-width*.5))*(1.-smoothstep(.90,1.03,wing));',
        '''if (lower_contour>0.) {
        vec3 lower_ink=nearby_ink(plate,vec2(24.,99.),i);
        out_rgb=mix(out_rgb,lower_ink,.77*lower_contour*strength*faded);
    }
    float lash = (1.-smoothstep(-aa,aa,abs(y-center)-width*.5))*(1.-smoothstep(.90,1.03,wing));''')
    # Adjacent open-plate hair pixels are intact above the downward lash.
    # Restore the original narrow strand only. Do not stamp an invented tip.
    change('if (cg_has_lid && style==6) {',
    '''if (finish_code==7) {
        float profile=smoothstep(74.5,77.5,point.x)*(1.-smoothstep(82.4-.33*y,84.3-.33*y,point.x));
        float lift=smoothstep(0.034,.113,source.g)*(1.-smoothstep(.28,.47,source.g));
        float at_root=1.-smoothstep(-6.,-1.5,y);
        out_rgb=mix(out_rgb,source,profile*at_root*lift);
    }
    if (cg_has_lid && style==6) {''')
    change('float extent = min(knot.w*.82,1.58*width);',
        '''float extent = min(knot.w*.82,1.58*width);
        if (int(cg_finish[i].x)==29) {
            extent= j==0 ? 21.8 : (j==1 ? 15.4 : 18.2);
            if(j==0) { knot.z=10.; }
        }''')
    change('skin = cheek_surface(plate,skin,point,curve,weight,i);',
        '''skin = cheek_surface(plate,skin,point,curve,weight,i);
            if (finish_code==28) {
                float arc=smoothstep(-76.,-32.,y)*(1.-smoothstep(6.,44.,y));
                vec3 cheek=mix(vec3(1.,.933,.855),vec3(1.,.861,.786),smoothstep(-90.,86.,point.x));
                skin=mix(skin,cheek,.81*arc*(1.-smoothstep(.63,.998,wing)));
            }''')
    # Short, inclined hair strokes, measured from the same open-view plate.
    # NAR10B descends in chart x by .19 for each y. MIS51 has a steeper
    # near strand whose highlights continue above and below the old lash.
    change('edge_x=edge_value(y,vec4(-1.,63.,9.,65.),vec4(20.,64.5,35.,59.5));',
        '''edge_x=edge_value(y,vec4(.5,71.8,10.,70.2),vec4(23.,68.,37.,64.4));
            factor=smoothstep(-1.,4.,y);''')
    change('edge_x=edge_value(y,vec4(-14.,87.9,-2.,92.2),vec4(24.,95.,43.,88.5));',
        'edge_x=edge_value(y,vec4(-14.,87.1,3.,90.1),vec4(22.,92.3,43.,87.1));')
    change('pigment*=1.-.49*smoothstep(-2.6,-.64,delta_x);',
    '''if(finish_code==23) {
            float upper_y=-26.6+.15*y;
            float lower_y=43.+.18*y;
            vec3 above=nearby_ink(plate,vec2(point.x+.229*(y-upper_y),upper_y),i);
            vec3 below=nearby_ink(plate,vec2(point.x+.221*(y-lower_y),lower_y),i);
            float valid=1.-smoothstep(.51,.74,below.g);
            pigment=mix(above,below,valid*smoothstep(-8.,42.,y));
            pigment=mix(pigment,source,(1.-smoothstep(.025,.125,y/100.+.055))*
                smoothstep(.135,.29,source.g)*(1.-smoothstep(.47,.63,source.g)));
        }
        if(finish_code==27) {
            float sample_y=42.+.18*y;
            vec3 root=nearby_ink(plate,vec2(point.x+.185*(y-sample_y),sample_y),i);
            vec3 shadow=nearby_ink(plate,vec2(point.x+.2*(y+13.),-13.),i);
            pigment=mix(shadow,root,smoothstep(2.,24.,y));
            if (pigment.g>.56) { pigment=source; }
        }
        pigment*=1.-.49*smoothstep(-2.6,-.64,delta_x);''')
    return head+'vec3 blend_fringe('+tail

def create(n,whole=False,write=False):
    assert n>=14
    delta.MORE.update(mend.BOUND)
    delta.MORE.update(MODIFIED)
    delta.OPTION.update(mend.SHAPE)
    delta.OPTION.update(SPECIAL)
    delta.MASKED.update(TOUCH)
    delta.modify=repair
    delta.generate(n,whole=whole,write=write,sample=SELECT)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--version',required=True,type=int)
    ap.add_argument('--write',action='store_true')
    ap.add_argument('--whole',action='store_true')
    args=ap.parse_args()
    create(args.version,args.whole,args.write)

