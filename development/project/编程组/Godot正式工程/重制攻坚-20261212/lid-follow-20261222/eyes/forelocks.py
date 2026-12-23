"""Per-strand and per-temple stops for matte and colour registration.

Numbers are keyed against the archived 100% eye receipts, then converted back
to source texture coordinates. Only the handful of indicated active eyes are
affected. No raster, source, moving clock or gesture channel is replaced.
"""
from traces import *
from collections import defaultdict

SOURCE="""// The two ends of a lock range over different colours, including a
// dark contour, an intermediate shade and sometimes a rim light.
// Project that cross-section to the nib of the individual lock.
vec3 lf_tip(sampler2D art, vec3 dst, vec4 scale_origin, vec2 loc, float shut, vec3 line0, vec4 tip) {
    float depth=tip.y-line0.z;
    float t=(loc.y-line0.z)/depth;
    if(t<0. || t>1.06) {return dst;}
    float curve=(1.-t)*t*4.;
    float x0=mix(line0.x,tip.x,t)+curve*(tip.z-.024*depth);
    float x1=mix(line0.y,tip.x,t)+curve*(tip.z+.026*depth);
    float edge=min(loc.x-x0,x1-loc.x);
    if(edge < -1.38) {return dst;}
    float a=clamp((loc.x-x0)/max(1.2,x1-x0),.0,1.);
    float src=mix(line0.x+.31,line0.y-.31,a);
    vec2 q=(vec2(src,line0.z)+scale_origin.zw)/scale_origin.xy;
    vec3 lead=textureLod(art,q,0.).rgb;
    float contour=1.-smoothstep(.14,1.92,edge);
    lead*=1.-.107*contour*smoothstep(.01,.49,t);
    float gate=smoothstep(-1.19,.97,edge)*smoothstep(.0,.29,tip.y-loc.y+.20);
    gate*=smoothstep(.0,.24,t)*smoothstep(.013,.187,shut);
    // Preserve the travelling brush while the margin still touches it.
    gate*=max(smoothstep(.12,.37,shut),smoothstep(.076,.314,dst.r));
    return mix(dst,lead,gate*tip.w);
}
// Side of a face, in the cross section of a lock at a clean point of
// the temple. Lock x at y is independent of where the current lash lies.
vec3 lf_side(sampler2D art,vec3 dst,vec4 scale_origin,vec2 loc,float shut,vec4 edge,vec4 from) {
    float t=(loc.y-edge.y)/(edge.w-edge.y);
    float x=mix(edge.x,edge.z,t)+4.*(1.-t)*t*from.z;
    float d=(loc.x-x)*sign(from.w);
    if(t<-.04 || t>1.04 || d< -1.32 || d>abs(from.w)+1.) {return dst;}
    float width=smoothstep(-.97,1.2,d)*(1.-smoothstep(abs(from.w)-2.,abs(from.w)+1.,d));
    float mask=width*smoothstep(.0,.20,t)*(1.-smoothstep(.78,1.0,t));
    vec2 row=vec2(from.x+(loc.x-x),from.y);
    vec3 lead=textureLod(art,(row+scale_origin.zw)/scale_origin.xy,0.).rgb;
    float lift=smoothstep(.008,.224,shut);
    return mix(dst,lead,mask*lift);
}
vec3 lf_touch(sampler2D art,vec3 dst,vec4 scale_origin,vec2 loc,float shut,vec4 el,vec4 from) {
    vec2 d=loc-el.xy;
    d.x-=from.z*d.y;
    float r=length(d/el.zw);
    if(r>1.1) {return dst;}
    vec2 row=from.xy+d*vec2(.34,.21);
    vec3 lead=textureLod(art,(row+scale_origin.zw)/scale_origin.xy,0.).rgb;
    float weight=1.-smoothstep(.43,1.078,r);
    return mix(dst,lead,weight*smoothstep(.104,from.w,shut));
}
"""
def dec(x):
    d=f'{x:.5f}'.rstrip('0')
    return d if '.' in d else d+'.'
def vec(args):
    return 'vec'+str(len(args))+'('+','.join(dec(x) for x in args)+')'
def anchor(name):
    if name=='aloft':return 'ink.rgb = iris_local(TEXTURE,ink.rgb,landmark,i,shut);'
    if name=='soft_lids':return 'texel.rgb = finish_eye(TEXTURE,texel.rgb,p,i,shut);'
    return 'texel.rgb=iris_local(TEXTURE,texel.rgb,p,i,shut);'
class Register:
    def __init__(self):self.rows=defaultdict(list)
    def emit(self,slot,index,owner,action,args):
        key=(slot,index,owner)
        self.rows[key].append((action,args))
    def tip(self,n,i,lo,hi,y,x,end,curve=0.,weight=.95,owner=0):
        assert hi>lo+.2 and end>y and .0<weight<=1
        self.emit(n,i,owner,'tip',[(lo,hi,y),(x,end,curve,weight)])
    def side(self,n,i,start,end,at,curvature,extent,owner=0):
        self.emit(n,i,owner,'side',[(*start,*end),(*at,curvature,extent)])
    def touch(self,n,i,spot,radii,from_xy,slope=0.,phase=.41,owner=0):
        self.emit(n,i,owner,'touch',[(*spot,*radii),(*from_xy,slope,phase)])
    def patch(self):
        result=[];tools=defaultdict(set);sets=defaultdict(list)
        for (n,i,owner),brushes in self.rows.items():
            s=eye(n,i,owner);name=s.program
            sw,sh=receipt(s.folder)[s.tag]['geometry'][2:4]
            dx,dy=(.67930,18.52818) if n==984 else (0.,0.)
            coords=(sw,sh,s.bx+.5-s.sx-dx,s.by+.5-s.sy-dy)
            out='ink.rgb' if name=='aloft' else 'texel.rgb'
            parts=['                if(iris_slot=='+str(n)+' && i=='+str(i-1)+') {',
                   '                    vec4 lf_ref='+vec(coords)+';',
                   '                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;']
            for action,args in brushes:
                tools[name].add(action)
                call='lf_'+action+'(TEXTURE,'+out+',lf_ref,lf_at,shut,'+','.join(vec(v) for v in args)+')'
                parts.append('                    '+out+'='+call+';')
            parts.append('                }')
            sets[name].append((n,'\n'.join(parts)))
        for name,items in sets.items():
            slots=sorted({s for s,_ in items})
            files=[name+'.gdshader']
            before='void fragment() {'
            result.append(dict(slots=slots,files=files,before=before,after=SOURCE+before))
            before=anchor(name)
            for n,part in items:
                result.append(dict(slots=[n],files=files,before=before,after=before+'\n'+part))
        return result

def hairs():
    g=Register()
    side,tip,touch=g.side,g.tip,g.touch
    # Flank behind the pink eye corner, and the long blue lock on the
    # smaller face. Each has a different second edge and cast shadow.
    side(176,2,(155.2,21.),(169.25,62.),(168.,57.7),.22,10.8)
    side(187,3,(136.8,34.),(151.92,81.6),(152.,82.4),.94,10.4)
    # The four large cut ends of the close-up do not point in parallel.
    for values in [(36.,55.6,22.,33.7,45.,-.34),(61.,76.,22.,58.4,38.,-.33),(83.1,96.2,22.,78.1,39.,-.43),
                   (135.,147.,23.,126.2,41.3,-.55),(147.,179.,29.,132.55,69.4,-.96),(181.,196.,63.,166.8,93.2,1.03)]:
        tip(232,1,*values)
    for values in [(71.6,83.,21.,67.8,38.46,-.88),(95.,108.1,21.,84.38,43.,-.97),(117.5,145.,21.,96.8,62.,-.86),
                   (137.,151.,40.,116.8,73.7,.92)]:
        tip(232,2,*values)
    for n in (233,234):
        tip(n,2,54.2,66.,20.,65.1,35.4,.58)
        tip(n,2,71.6,83.,20.,81.3,35.7,.38,.90)
        tip(n,2,36.,44.,19.,51.3,34.1,.42,.90)
    # Slender auburn strands are separate from the eyebrow above them.
    for n,adjust in [(495,0),(497,-2)]:
        tip(n,3,45.6,54.5,18.+adjust,60.,33.1+adjust,.77,.87)
        tip(n,3,56.2,69.,14.+adjust,79.6,33.4+adjust,.39,.91)
    # Three-person blue hair. Do not sample the secondary eyelash or
    # the bright strip of sclera at the leading side.
    tip(623,2,41.1,52.3,21.,40.1,42.,-.13)
    tip(623,2,61.8,71.1,21.,58.8,38.,-.16)
    tip(623,2,78.4,84.4,21.,76.7,34.,.24)
    tip(623,2,93.7,111.1,30.,98.4,62.,-.75)
    tip(623,3,137.,151.2,62.,130.65,85.33,-1.04)
    # A real triangular right side lock runs behind this actor's brow.
    side(662,4,(104.2,46.),(104.88,74.6),(104.41,46.2),-2.29,7.1)
    touch(663,1,(85.2,33.24),(4.2,3.8),(79.58,49.1),.14,.465,1)
    touch(663,2,(104.12,49.35),(3.48,7.34),(107.34,44.17),.123,.475,1)
    side(797,2,(187.7,47.),(198.4,93.),(198.,94.),-.76,9.2)
    # Left profile under the rotating bangs.
    tip(951,1,24.,33.8,24.,21.8,42.7,-.53)
    side(974,1,(17.1,33.5),(27.51,50.7),(13.95,30.5),-.12,-5.4)
    # OTA movement retains its source UV. The reference frame at .75 s
    # has an 18.528 px vertical displacement for the centre actor.
    tip(984,1,21.,33.96,33.,34.44,42.6,.32)
    tip(984,1,37.,40.,33.,42.1,41.8,.02)
    tip(984,2,12.,24.18,35.,23.85,46.38,.37)
    tip(984,2,28.36,34.1,35.,35.32,42.65,.07)
    tip(984,2,39.,46.,36.,46.6,45.8,.0)
    # The smallest pink and blue bangs have separate highlights and slopes.
    for a in [(26.,30.,18.,27.,33.,-.06),(34.,38.3,18.,32.3,30.,-.12),(40.,42.35,18.,37.1,28.,-.12),
              (45.3,49.3,18.,41.63,30.5,-.24),(51.3,54.,16.,48.9,30.,-.15),(59.5,62.,16.,53.,27.3,.16),
              (67.,71.,19.,62.14,31.47,.11)]:tip(1076,1,*a)
    for a in [(24.1,29.8,21.,21.,33.3,.02),(34.64,37.31,18.,30.5,30.,.05),(44.18,47.1,18.,39.22,29.,.21),
              (50.,53.14,18.,46.74,27.2,.09),(60.6,63.1,18.,58.48,27.3,.16)]:tip(1076,2,*a)
    # Grey hair at a strong diagonal. Keep the ink and the cooler rim.
    tip(1084,1,32.,52.,23.,60.9,32.85,.42)
    tip(1084,1,27.,30.55,26.,44.,39.5,.73)
    tip(1084,1,12.1,30.,33.,40.94,46.3,.11)
    tip(1084,1,13.2,19.,42.,26.8,52.5,.04)
    tip(1084,2,25.5,45.51,39.,55.7,59.8,.56)
    tip(1084,2,50.8,63.6,29.,68.1,45.74,.84)
    tip(1084,2,67.2,70.11,25.,76.81,36.6,.79)
    tip(1084,2,71.,84.51,20.,90.35,34.16,.73)
    side(1084,2,(94.5,29.3),(116.6,67.2),(118.,71.21),1.38,10.2)
    side(1134,1,(21.,64.5),(43.9,90.56),(18.2,59.0),-.49,-13.6)
    tip(1134,2,32.,39.,30.,55.6,46.1,.78,.84)
    tip(1134,2,48.3,63.,27.,71.9,39.41,.65,.92)
    tip(1134,2,74.,84.3,20.,91.2,34.65,.11,.96)
    tip(1142,3,23.4,37.26,23.,37.31,43.22,.26)
    tip(1142,3,44.3,65.8,21.8,62.44,40.9,-.41)
    return g
