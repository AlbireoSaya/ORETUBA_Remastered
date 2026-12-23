"""Bridge along the original strands' outer and inner boundaries, including
the very fine dark tracing separating two grey grades of the MIS75 hair."""
import incline,veils,forelocks
from positions import *

def bridge(n,i,line,profile):
    s=view(n,i);m=receipt(s.folder)[s.tag]['geometry']
    rect=forelocks.vec((m[2],m[3],s.bx+.5-s.sx,s.by+.5-s.sy))
    head=forelocks.anchor(s.program)
    code="""                if(iris_slot=="""+str(n)+""" && i=="""+str(i-1)+""") {
                    vec4 region="""+rect+""";
                    vec4 side="""+forelocks.vec(line)+""";
                    vec4 fibre="""+forelocks.vec(profile)+""";
                    vec2 face=UV*region.xy-region.zw;
                    float ratio=clamp((face.y-side.y)/(side.w-side.y),0.,1.);
                    float x=mix(side.x,side.z,ratio)+4.*ratio*(1.-ratio)*fibre.x;
                    float u=(face.x-x)/mix(fibre.y,fibre.z,ratio);
                    if(u>-.11 && u<1.05 && ratio>.0 && ratio<1.) {
                        vec2 upper=side.xy+vec2(u*fibre.y,0.);
                        vec2 lower=side.zw+vec2(u*fibre.z,0.);
                        vec3 root=textureLod(TEXTURE,(upper+region.zw)/region.xy,0.).rgb;
                        vec3 end_colour=textureLod(TEXTURE,(lower+region.zw)/region.xy,0.).rgb;
                        vec3 both=mix(root,end_colour,smoothstep(.03,.96,ratio));
                        float mask=smoothstep(.0,.131,ratio)*(1.-smoothstep(.825,1.,ratio));
                        mask*=smoothstep(-.98,.87,face.x-x)*(1.-smoothstep(.858,1.,u));
                        mask*=smoothstep(.0,.093,shut)*fibre.w;
                        texel.rgb=mix(texel.rgb,both,mask);
                    }
                }"""
    return dict(slots=[n],files=[s.program+'.gdshader'],before=head,after=head+'\n'+code)

def gallery(b,j,v):
    v.masks.pop((716,2))
    j.spot(716,2,(166.85,211.99),(3.96,15.33),(179.2,204.3),.36,.632,.44,.931)
    # The crown of the second eye has a thin, uninterrupted drawn arch.
    # A pair of small skin samples match the light above the brow and
    # the warmer shadow over the waterline without traversing ink.
    b.parts[950,1].insert(0,('under',[(75.51,87.91,5.29,3.66),(75.1,76.4,.16,.986)]))
    b.parts[950,2]=[d for d in b.parts[950,2] if d[0]!='under']
    pieces=b.parts[950,2];b.parts[950,2]=[]
    b.code(950,2,"""        if(loc.x>49. && loc.x<110. && loc.y>91. && loc.y<134.) {
            float x=loc.x-77.;
            float brow=103.17+.409*x-.003*x*x;
            float band=loc.y-111.88-.518*x;
            float mask=smoothstep(49.,57.,loc.x)*(1.-smoothstep(97.,109.,loc.x));
            mask*=smoothstep(.2,1.7,loc.y-brow)*(1.-smoothstep(4.31,10.24,abs(band)));
            vec3 day=textureLod(lf_art,(panel.zw+vec2(44.5,106.23))/panel.xy,0.).rgb;
            vec3 shade=textureLod(lf_art,(panel.zw+vec2(76.26,159.15))/panel.xy,0.).rgb;
            float tone=.29+.41*smoothstep(56.,99.,loc.x)+.12*smoothstep(-4.,6.,band);
            colour=mix(colour,mix(day,shade,tone),mask*free_top*.996);
        }""")
    b.parts[950,2]+=pieces
    # Preserve all original outlines where hair covers the left corner.
    j.spot(1084,2,(42.5,148.63),(7.25,10.26),(25.83,147.25),.057,.27,-1.33,.962)
    j.spot(1084,2,(37.77,161.63),(4.86,10.71),(25.4,146.37),.14,.44,-.31,.977)
    b.area(1084,2,(79.53,131.56,11.06,11.63,125.29,175.69,.33,.961))
    b.lock(1084,2,
           (24.25,39.8,118.5,32.45,48.25,140.51,49.91,153.99),
           (31.81,56.03,119.62,45.78,62.63,136.52,68.99,150.53),
           (56.32,76.3,114.63,64.51,78.44,124.38,81.28,136.77),
           (86.13,98.08,113.66,91.04,100.81,119.29,104.62,127.08))
    # Trim the companion mark beside the long lash. The daylit pale
    # section at the nose is several shades brighter than the temple.
    j.spot(1085,1,(115.67,141.49),(6.76,15.46),(110.22,166.38),.122,.426,1.506,.974)
    j.spot(1088,1,(114.16,144.39),(6.3,16.59),(110.89,173.57),.118,.441,1.21,.981)
    j.spot(1077,1,(142.11,166.6),(9.79,15.54),(146.84,186.93),.073,.28,1.46,.979)
    j.spot(1077,1,(137.64,172.93),(5.1,14.04),(149.4,185.99),.173,.437,.757,.925)
    v.stay(1077,1,39.63,49.63,155.74,194.87,-1.38,4.54,.797)
    b.lock(1077,1,(92.32,112.58,123.2,94.58,107.49,136.17,98.94,148.79))
    b.lock(1071,1,(127.16,145.39,136.23,125.78,140.63,150.6,132.42,172.1))
    v.stay(1071,1,148.71,147.23,141.66,166.73,-1.06,3.89,.732)
    b.lock(1080,1,(48.29,52.61,104.34,44.37,46.62,117.18,41.89,126.27))
    b.lock(1142,1,(40.86,60.,117.91,40.76,58.94,136.53,55.03,151.74))
    b.code(1142,1,"""        if(loc.x>59. && loc.x<112. && loc.y>102. && loc.y<147.) {
            float a=smoothstep(59.,66.,loc.x)*(1.-smoothstep(100.,112.,loc.x));
            a*=smoothstep(104.,112.,loc.y)*(1.-smoothstep(123.,147.,loc.y));
            vec2 stripe=vec2(loc.x+1.71,105.3+.047*(loc.y-116.));
            vec3 bank=textureLod(lf_art,(panel.zw+stripe)/panel.xy,0.).rgb;
            colour=mix(colour,bank,a*free_top*.938);
        }""")
    b.area(670,1,(79.9,134.17,9.12,7.47,83.72,116.38,-.448,.94))
    b.lock(670,1,(58.67,80.12,123.61,56.8,75.69,141.6,60.82,161.53))

def buildall():
    b,j,v=incline.buildall()
    gallery(b,j,v)
    return b,j,v

def compose(b,j,v):
    old=veils.compose(b,j,v)
    for d in old:
        if d['slots']==[950] and 'float d=loc.x-77.;' in d['after']:
            d['after']=d['after'].replace('96.,101.,loc.x','107.5,115.,loc.x')
        if d['slots']==[1084] and '&& i==1' in d['after'] and 'lf_tip(' in d['after']:
            d['after']='\n'.join(line for line in d['after'].split('\n') if 'texel.rgb=lf_tip(' not in line)
        if d['slots']==[1089] and 'arc_ref' in d['after'] and '&& i==1' in d['after']:
            d['after']=d['before']+'\n'+bridge(1089,2,(161.04,113.22,165.62,180.42),(.17,17.03,16.29,.995))['after'].split(d['before']+'\n',1)[1]
    return old+[
        bridge(1085,2,(134.08,145.16,110.85,193.97),(-.89,22.94,22.18,.994)),
        bridge(1088,2,(134.08,134.16,110.85,182.97),(-.89,22.94,22.18,.994)),
        bridge(716,2,(177.32,218.96,151.08,253.96),(.56,13.33,12.67,.997))]
def edits():return compose(*buildall())