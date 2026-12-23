"""Restore the measured edge of the cheek and the shadow of the temple.

At a hidden crossing, sample a parallel section of the same strand on the
original painting. In visible areas retain the actual UV, including ink.
All coordinates are bound to one unscaled receipt and one eye number.
"""
import expose,forelocks,tint
from positions import *
from collections import defaultdict
from spans import drape

BOUND="""// Arc through a hidden outer canthus, evaluated in the plate's own
// coordinate system. The signed width points out of this side of the face.
vec3 lf_bound(sampler2D art,vec3 dst,vec4 ref,vec2 pos,float shut,vec4 edge,vec4 profile) {
    float v=(pos.y-edge.y)/(edge.w-edge.y);
    if(v<-.01 || v>1.01) {return dst;}
    float x=mix(edge.x,edge.z,v)+4.*v*(1.-v)*profile.z;
    float dx=pos.x-x;
    float d=sign(profile.w)*dx;
    if(d< -1.49 || d>abs(profile.w)+1.5) {return dst;}
    float stamp=smoothstep(-1.05,1.21,d)*(1.-smoothstep(abs(profile.w)-2.,abs(profile.w)+1.31,d));
    float endcap=clamp(4.4/(edge.w-edge.y),.072,.295);
    stamp*=smoothstep(.0,endcap,v)*(1.-smoothstep(1.-endcap,1.,v));
    vec2 q=profile.y<0.?pos:vec2(profile.x+dx,profile.y);
    // A bright outline at a contact must not leak back into the pupil.
    vec3 paint=textureLod(art,(q+ref.zw)/ref.xy,0.).rgb;
    return mix(dst,paint,stamp*smoothstep(.006,.132,shut));
}
"""
class Margins:
    def __init__(self):self.rows=defaultdict(list)
    def add(self,n,i,line,bow=0.,extent=10.,source=(0.,-1.)):
        assert line[3]>line[1] and abs(extent)>2
        self.rows[n,i].append((line,(*source,bow,extent)))
    def edits(self):
        byprog=defaultdict(list)
        for (n,i),rows in self.rows.items():
            s=view(n,i);m=receipt(s.folder)[s.tag]['geometry']
            ref=(m[2],m[3],s.bx+.5-s.sx,s.by+.5-s.sy)
            lines=['                if(iris_slot=='+str(n)+' && i=='+str(i-1)+') {',
                  '                    vec4 arc_ref='+forelocks.vec(ref)+';',
                  '                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;']
            for line,prof in rows:
                lines.append('                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,'+
                    forelocks.vec(line)+','+forelocks.vec(prof)+');')
            lines.append('                }')
            byprog[s.program].append((n,'\n'.join(lines)))
        result=[]
        for name,items in byprog.items():
            head='void fragment() {'
            files=[name+'.gdshader']
            result.append(dict(slots=sorted({n for n,b in items}),files=files,before=head,after=BOUND+head))
            before=forelocks.anchor(name)
            for n,code in items:result.append(dict(slots=[n],files=files,before=before,after=before+'\n'+code))
        return result
def borders():
    m=Margins(); add=m.add
    # The edge goes behind the old upper lash, then reappears in front
    # of the sclera. Preserve the ink at the lower crossing.
    add(187,2,(108.12,118.,123.84,190.),-.53,14.6,(122.87,177.))
    add(187,2,(119.75,158.,124.91,192.),-.04,12.)
    add(187,1,(20.7,202.7,73.6,251.),-.72,-10.28)
    # KOB02 and its second rendition retain the slender trailing lock.
    for n,dx,dy in [(546,0,0),(547,-2,2),(1071,-3,-1)]:
        add(n,2,(177.4+dx,234.+dy,139.25+dx,273.+dy),.56,7.7)
    add(550,2,(157.13,220.,112.11,263.9),1.01,10.2)
    add(552,2,(158.7,233.,116.2,274.),1.22,11.4)
    # First two of four independent eyes in the double portrait.
    add(577,2,(142.23,154.35,127.54,205.04),.38,9.57,(130.61,199.27))
    add(577,2,(133.52,191.,122.9,213.),-.08,8.5)
    add(578,1,(36.35,167.,67.9,202.),-.11,-11.74,(64.4,197.))
    add(578,1,(53.15,185.,69.61,203.),-.08,-12.1)
    # Long blue and purple locks on the temple, above and below the
    # contact with the former lash. These three plates have different crops.
    add(619,1,(154.8,140.,183.89,194.),.59,10.8,(157.54,145.1))
    add(620,2,(162.,140.,190.6,194.),.77,10.8,(164.54,145.1))
    add(1095,1,(158.43,140.,187.3,194.),1.04,10.8,(161.1,145.1))
    add(620,1,(47.2,180.,45.28,246.),-4.8,-9.74,(42.37,173.03))
    add(664,2,(120.2,136.,101.82,177.),1.4,13.3,(102.67,173.07))
    add(664,2,(106.87,169.,86.24,190.),.17,12.5)
    # Both NAR66 poses differ by a crop of three horizontal pixels and
    # twenty vertical. Rejoin the inked edge along the hair highlight.
    add(964,2,(221.44,154.,235.43,222.),.46,11.,(235.62,220.64))
    add(965,2,(224.44,134.,238.43,202.),.46,12.,(238.62,200.64))
    add(974,1,(36.,85.,44.91,112.21),1.03,-8.26)
    # The yellow rim light on the right is part of the hair, not skin.
    for n in (986,987,988):
        add(n,2,(127.21,160.,91.18,198.24),1.21,15.5,(99.37,190.02))
        add(n,2,(107.08,183.23,83.31,201.4),.49,16.84)
    add(991,2,(143.32,159.,118.52,211.),1.73,18.,(121.76,205.52))
    add(991,2,(134.2,190.,117.3,211.7),.21,13.3)
    # The two ASU10 eyes and its side-look diff are not symmetric.
    add(202,2,(117.89,155.,88.47,183.54),-.17,11.73,(89.71,182.26))
    add(204,2,(117.67,170.22,88.59,196.03),-.31,12.04,(92.56,192.61))
    add(205,2,(110.78,147.,81.58,174.),-.33,10.86,(86.09,170.11))
    # Actual edge of the ear and its inner line behind the brow.
    add(1089,1,(39.53,158.,41.63,180.14),.69,-13.8)
    add(1089,1,(45.1,165.56,55.27,186.43),-.03,-6.48,(54.32,187.3))
    add(1089,2,(161.75,115.76,166.34,183.),.21,13.06,(166.09,183.03))
    return m.edits()
def address(k,i,z):
    n=active[k]
    if n==620 and i==2 or n==1095 and i==1:
        shift=7 if n==620 else 3
        drop=0 if n==620 else -1
        drape(k,i,z,[(x+shift,y+drop) for x,y in [(45,177),(58,159),(73,149),(87,142),(102,138),(116,136),(128,136),(141,137),(154,139)]],
            [3.84,4.,4.36,4.32,4.73,4.79,4.71,4.38,4.5],[.59,.51,.42,.50,.53,.54,.61,.60,.57],mode=-3.)
    if n==1089 and i==1:
        drape(k,i,z,[(58,140),(73,125),(85,116),(96,110),(110,106.5),(121,105.6),(133,106.3),(144,108.1),(153,111.3)],
              4.56,[.53,.42,.39,.35,.42,.43,.52,.61,.66],mode=-3.)
    if n==716 and i==1:
        drape(k,i,z,[(43,143),(55,136),(65,131),(75,128),(85,125),(96,123),(109,122),(123,122.9),(137,125),(151,131),(169,140),(182,152)],
              [3.25,3.69,4.36,4.51,4.88,4.82,5.,5.1,5.2,5.,4.2,4.03],[.01,.02,.003,.011,.09,.08,-.31,-.4,-.39,-.48,-.63,-.72],mode=-3.)
    if n==964 and i==1:
        drape(k,i,z,[(55,187),(65,175),(75,164),(85,155),(95,147),(105,142),(115,137),(125,134),(134,133.35),(145,134.02),(158,138.)],
              [3.3,3.9,4.03,4.56,4.9,5.12,6.,7.23,7.76,7.2,5.84],[.68,.71,.69,.68,.68,.64,.64,.59,.61,.64,.61],mode=-3.)
    if n==965 and i==1:
        drape(k,i,z,[(51,193),(65,177),(75,169),(85,162),(95,155),(105,150),(115,146),(125,142),(135,138.65),(145,136.45),(155,134.76),(169,133.67)],
              [3.6,4.04,4.09,4.28,4.36,4.66,5.05,5.42,5.33,5.,4.43,3.7],[.89,.86,.85,.73,.72,.69,.63,.53,.57,.56,.44,.43],mode=-3.)
    if n in (187,1015) and i==1:
        tint.bearing(k,i,z,(.73,1.),3.64,8,55)
        z[2,:,0]=-3.
    if n in (575,576) and i==2:
        tint.bearing(k,i,z,(.38,1.),3.44,9,54)
        z[2,:,0]=-3.
    if n==577 and i in [1,2]:
        tint.bearing(k,i,z,((.19 if i==1 else .014),1.),3.59,8,55)
        z[2,:,0]=-3.
    if n==578 and i==2:
        tint.bearing(k,i,z,(.71,1.),3.35,8,54)
        z[2,:,0]=-3.
def edits():
    prior=expose.edits()
    for d in prior:
        if d['slots']==[797] and 'lf_side(' in d['after']:
            # Move the old convex cut back onto the observed diagonal.
            d['after']=d['after'].replace('vec4(187.7,47.,198.4,93.),vec4(198.,94.,-0.76,9.2)','vec4(189.1,37.,197.03,99.),vec4(197.59,96.,-0.73,14.68)')
    extends={'basic':{193:[5,6],202:[2],204:[2],205:[2],620:[1,2]},'paper':{1015:[1,3],1018:[2],1095:[1]},'soft_lids':{187:[1,2,3]}}
    for d in prior:
        program=d['files'][0].split('.')[0]
        if program not in extends or 'float margin=smoothstep(' not in d['after']:continue
        test=' || '.join('(iris_slot=='+str(n)+' && ('+' || '.join('i=='+str(i-1) for i in stages)+'))' for n,stages in extends[program].items())
        d['after']=d['after'].replace('if((iris_slot==','if('+test+' || (iris_slot==',1)
        d['slots']=sorted(set(d['slots'])|set(extends[program]))
    return prior+borders()
