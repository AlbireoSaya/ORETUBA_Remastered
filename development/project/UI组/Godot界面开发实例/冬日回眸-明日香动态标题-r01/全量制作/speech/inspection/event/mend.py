"""Second small follow-up. Retain the first isolated retake and check against 09."""
from __future__ import annotations
import argparse
import delta
from delta import replacement

BOUND={
    (161,0,0):dict(pad=[11.,0.],left=[[-24,-50],[-13,-55],[-7,-58],[8,-40]],lower={0:6.4,1:10.5}),
    (161,0,1):dict(pad=[7.,7.2],right=[[-17,62.],[-5.,68.1],[10.,61.7],[59.,48]],
        upper={0:-29.1,1:-36.5,16:-19.2}),
    (166,0,1):dict(pad=[0.,10.2],right=[[-19,55],[-8,61],[2.,62.5],[14,52]],upper={16:-22.4}),
    (177,0,0):dict(pad=[10.,0.],left=[[-18,-53.5],[-6,-62.],[6,-61.],[15,-53]],lower={0:13.6,1:14.}),
    (177,0,1):dict(pad=[0.,10.],right=[[-4,67],[8,75],[23,76],[47,61]],upper={16:-2.1}),
    (101,0,0):dict(pad=[0.,14.8],right=[[-20,53.3],[-12,60.3],[-5,63.1],[6,56.]],
        upper={14:-21.2,15:-20.7,16:-19.8},lower={16:13.5}),
    (237,0,1):dict(right=[[-19,89],[2,115.],[24,121.3],[51,86]],pad=[0,2.]),
}
SHAPE={(42,0,1):16,(49,0,0):17,(101,0,0):18,(103,0,1):19,(107,0,0):20,(107,0,1):21,
       (233,0,0):22,(237,0,1):23,(161,0,1):24,(166,0,1):25,(177,0,0):26,(177,0,1):27}
previous=delta.modify

def retake(ink):
    expr=previous(ink)
    head,tail=expr.split('vec3 blend_fringe(',1)
    def change(before,after):
        nonlocal head
        head=replacement(head,before,after)
    # At anti-aliased boundaries do not apply the same fractional alpha
    # twice, which would leave a thin sliver of the skin beneath the lock.
    change('out_rgb=mix(out_rgb,reflected,lock_weight*(1.-smoothstep(-1.3,.76,d))*strength*cover);',
           '''float hair_cut=lock_weight*(1.-smoothstep(-1.3,.76,d));
        float seal=max(cover,smoothstep(.26,.5,shut)*(1.-smoothstep(-3.,-.1,d)));
        out_rgb=mix(out_rgb,mix(source,reflected,strength*seal),hair_cut);''')
    change('vec2(min(point.x,-89.5),y)','vec2(min(point.x,-87.1-.21*y),y)')
    change('float edge_x=-68.25+4.5*(1.-smoothstep(-24.,16.,y))+1.1*smoothstep(26.,54.,y);',
    '''float edge_x=-68.15+5.95*(1.-smoothstep(-29.,18.,y))+1.46*smoothstep(27.,50.,y);''')
    change('vec3(.17,.113,.16),.63*smoothstep(-2.8,-.4,d)',
           'vec3(.086,.089,.153),.94*smoothstep(-3.15,-1.2,d)')
    change('float lock_weight=smoothstep(-24.,-11.,y)*(1.-smoothstep(43.,54.,y));',
           'float lock_weight=smoothstep(-28.,-15.,y)*(1.-smoothstep(41.,52.,y));')
    change('out_rgb=mix(out_rgb,reflected,lock_weight*(1.-smoothstep(-1.18,.64,d))*strength*cover);',
           'out_rgb=mix(out_rgb,mix(source,reflected,strength*cover),lock_weight*(1.-smoothstep(-1.18,.64,d)));')
    change('out_rgb=mix(out_rgb,reflected,(1.-smoothstep(-1.35,.84,d))*strength*cover);',
           'out_rgb=mix(out_rgb,mix(source,reflected,strength*cover),(1.-smoothstep(-1.35,.84,d)));')
    change('smoothstep(.61,.79,wing)*smoothstep(.14,.52,shut)',
        'smoothstep(.39,.632,wing)*smoothstep(.12,.49,shut)')
    change('float center = mix(start_center,curve.w,shut);',
    '''if (finish_code==21) {
        // The old brow and upper ink merge for three knots on HIY24B.
        // Keep the brow at its measured position, relax the moving lash.
        float x=point.x;
        float transition=smoothstep(-49.,-33.,x)*(1.-smoothstep(-5.,7.,x));
        start_center=mix(start_center,-28.3+.145*x-.00043*x*x,transition);
        open_depth=mix(open_depth,11.85,transition);
    }
    float center = mix(start_center,curve.w,shut);''')
    change('float crease = (1.-smoothstep(.35,1.85,abs(y-center+weight*1.54)))',
    '''if (finish_code==18) {
        // Join the nose bridge at a warm gradient rather than making
        // a constant-colour stripe through the original thin nose shadow.
        float warmth=smoothstep(29.,58.,point.x);
        vec3 nose=mix(vec3(1.,.843,.754),vec3(1.,.954,.811),smoothstep(-19.,4.,y));
        skin=mix(skin,nose,warmth*.86);
    }
    float crease = (1.-smoothstep(.35,1.85,abs(y-center+weight*1.54)))''')
    change('if (cg_has_lid && style==6) {',
    '''if (finish_code>=16 && finish_code<=27 && finish_code!=18 && finish_code!=21) {
        float edge_x;
        vec3 pigment;
        float factor=1.;
        bool outer_left=finish_code==17 || finish_code==20 || finish_code==22 || finish_code==26;
        if (finish_code==16) {
            edge_x=edge_value(y,vec4(-15.,58.1,-4.,60.),vec4(10.,57.7,23.,54.7));
            pigment=vec3(.744,.429,.488);
        } else if (finish_code==17) {
            edge_x=edge_value(y,vec4(-7.,-31.5,4.,-28.7),vec4(19.,-27.4,37.,-24.2));
            pigment=mix(vec3(.114,.074,.09),vec3(.204,.145,.172),smoothstep(14.,34.,y));
        } else if (finish_code==19) {
            edge_x=edge_value(y,vec4(-29.,58.2,-11.,60.2),vec4(6.,59.,26.,54.1));
            pigment=mix(vec3(.302,.306,.541),vec3(.22,.20,.408),smoothstep(-23.,3.,y));
        } else if (finish_code==20) {
            edge_x=edge_value(y,vec4(-14.,-57.,0.,-60.),vec4(12.,-59.,29.,-53.));
            pigment=mix(vec3(.338,.212,.185),vec3(.353,.198,.172),smoothstep(-3.,16.,y));
        } else if (finish_code==22) {
            edge_x=edge_value(y,vec4(-10.,-51.7,1.,-55.2),vec4(16.,-53.6,43.,-45.9));
            pigment=mix(vec3(.155,.098,.09),vec3(.269,.184,.212),smoothstep(14.,43.,y));
            factor=smoothstep(-6.,5.,y)*(1.-smoothstep(41.,51.,y));
        } else if (finish_code==24) {
            edge_x=edge_value(y,vec4(-23.,54.,-12.,59.1),vec4(3.,59.5,25.,52.5));
            pigment=vec3(.334,.404,.403);
        } else if (finish_code==25) {
            edge_x=edge_value(y,vec4(-24.,46.,-10.,50.7),vec4(4.,51.,19.,49.1));
            pigment=vec3(.36,.422,.41);
        } else if (finish_code==26) {
            edge_x=edge_value(y,vec4(-17.,-55.,-6.,-54.3),vec4(5.,-52.6,18.,-50.1));
            pigment=vec3(.188,.135,.26);
        } else if (finish_code==27) {
            edge_x=edge_value(y,vec4(-1.,63.,9.,65.),vec4(20.,64.5,35.,59.5));
            pigment=vec3(.213,.158,.262);
        } else {
            edge_x=edge_value(y,vec4(-14.,87.9,-2.,92.2),vec4(24.,95.,43.,88.5));
            pigment=mix(vec3(.329,.389,.391),vec3(.287,.313,.344),smoothstep(21.,42.,y));
        }
        float orient=outer_left ? -1. : 1.;
        float delta_x=(edge_x-point.x)*orient;
        float reach=finish_code==23 ? 30. : 14.;
        vec3 colour_hint=nearby_ink(plate,vec2(edge_x+orient*reach,y),i);
        pigment=mix(pigment,colour_hint,.78*(1.-smoothstep(.055,.157,distance(pigment,colour_hint))));
        pigment*=1.-.49*smoothstep(-2.6,-.64,delta_x);
        float join=1.-smoothstep(-1.18,.89,delta_x);
        out_rgb=mix(out_rgb,mix(source,pigment,strength*cover),join*factor);
    }
    if (cg_has_lid && style==6) {''')
    return head+'vec3 blend_fringe('+tail

def create(number,whole=False,write=False):
    assert number>=11
    delta.MORE.update(BOUND)
    delta.OPTION.update(SHAPE)
    delta.modify=retake
    delta.generate(number,whole=whole,write=write)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--version',type=int,required=True)
    ap.add_argument('--whole',action='store_true')
    ap.add_argument('--write',action='store_true')
    args=ap.parse_args()
    create(args.version,args.whole,args.write)

