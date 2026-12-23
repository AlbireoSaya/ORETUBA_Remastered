"""Advance the hair/lash occlusion only as its actual margin crosses a fibre.

Use the local down vector measured on the two horizontal HIY09 locks. Use
separate widening and taper on the five HIY04 and HIY11 reference cameras.
"""
import tint,forelocks
from traces import *
from spans import wide,drape

# Only eyes showing an exposed tip in the 8/17 percent images.
CASES={'basic':{11:[2],16:[1],17:[1],18:[2],19:[2],20:[2],21:[2],
            476:[1],487:[1],488:[1],489:[1],541:[1],542:[1],543:[1],544:[1],
            546:[2],547:[2],587:[1,2],677:[2],1071:[2]},
       'soft_lids':{40:[2],41:[2],42:[2],619:[1]},'paper':{477:[1],484:[1,2]}}
def gate():
    edits=[]
    for program,spec in CASES.items():
        test=' || '.join('(iris_slot=='+str(n)+' && ('+' || '.join('i=='+str(i-1) for i in stages)+'))' for n,stages in spec.items())
        if program=='soft_lids':
            before=' result=mix(result,fill.rgb,fringe);'
            code=' if('+test+''') {
  // Reconstruct a tip only on the newly uncovered side of the brush.
  float margin=smoothstep(.61*radius,1.27*radius,center-y);
  fringe*=margin*(1.-smoothstep(.0,.29,eye));
 }
'''
        else:
            before='        result=mix(result,bridge,front);'
            code='        if('+test+''') {
            float margin=smoothstep(.58*radius,1.26*radius,center-y);
            front*=margin;
        }
'''
        edits.append(dict(files=[program+'.gdshader'],slots=sorted(spec),before=before,after=code+before))
    return edits

def address(k,i,z):
    n=active[k]
    if n==619 and i==1:
        drape(k,i,z,[(45,177),(58,159),(73,149),(87,142),(102,138),(116,136),(128,136),(141,137),(154,139)],
              [3.84,4.,4.36,4.32,4.73,4.79,4.71,4.38,4.5],[.59,.51,.42,.50,.53,.54,.61,.60,.57],mode=-3.)
    if n in (541,542,544) and i==2:
        tint.bearing(k,i,z,(-.84,1.),3.85,11,55)
        z[2,:,0]=-3.
    if n==677 and i==2:
        drape(k,i,z,[(50,158),(65,150),(79,143),(91,137),(105,135),(119,137),(134,139),(147,145),(160,153),(175,165),(188,180),(200,194),(212,214)],
              [4.0,4.25,4.36,4.54,5.1,5.2,5.31,5.19,4.85,4.88,4.73,4.4,4.2],
              [-1.05,-1.07,-1.02,-.98,-.91,-.85,-.8,-.77,-.7,-.68,-.65,-.59,-.53],mode=-3.)

FIBRE="""// Independent projection for locks running sideways in the illustration.
// The longitudinal coordinate can be either screen axis. The unoccluded
// section retains the original highlight, core and antialiased outline.
vec3 lf_fibre(sampler2D art, vec3 base, vec4 rect, vec2 p, float clear, vec3 root, vec4 point, bool lateral) {
    vec2 v=lateral?p.yx:p;
    float t=(v.y-root.z)/(point.y-root.z);
    if(t<0. || t>1.04 || clear<.001) {return base;}
    float k=4.*t*(1.-t);
    float a=mix(root.x,point.x,t)+k*(point.z-.037*(point.y-root.z));
    float b=mix(root.y,point.x,t)+k*(point.z+.031*(point.y-root.z));
    float x=min(v.x-a,b-v.x);
    if(x< -1.16) {return base;}
    float f=clamp((v.x-a)/max(b-a,.73),.0,1.);
    vec2 src=vec2(mix(root.x+.27,root.y-.27,f),root.z);
    vec2 q=((lateral?src.yx:src)+rect.zw)/rect.xy;
    vec3 thread=textureLod(art,q,0.).rgb;
    thread*=1.-.073*(1.-smoothstep(.18,1.51,x))*smoothstep(.0,.45,t);
    float alpha=smoothstep(-1.29,.72,x)*smoothstep(.0,.19,t)*clear*point.w;
    return mix(base,thread,alpha);
}
"""
def fibre_blocks():
    data={}
    def setrow(n,i,r,tag,rows,across=False):
        s=Shot(T/'qa'/r/'lids',tag,i)
        assert n==s.slot
        sw,sh=receipt(s.folder)[s.tag]['geometry'][2:4]
        rect=forelocks.vec([sw,sh,s.bx+.5-s.sx,s.by+.5-s.sy])
        lines=['    if(iris_slot=='+str(n)+' && i=='+str(i-1)+') {',
               '        vec4 panel='+rect+';',
               '        vec2 at=lf_uv*panel.xy-panel.zw;',
               '        float clear=smoothstep(.79*radius,1.36*radius,center-y)*start;']
        for a,b,c,d,e,f in rows:
            lines.append('        colour=lf_fibre(lf_art,colour,panel,at,clear,'+forelocks.vec((a,b,c))+','+forelocks.vec((d,e,f,.978))+','+('true' if across else 'false')+');')
        lines.append('    }')
        data.setdefault(s.program,[]).append((n,'\n'.join(lines)))
    setrow(484,1,'story18','HIY09_21801',[
        (121.,142.,34.,151.7,67.4,.2),(150.,178.,20.,174.51,55.76,.68),
        (188.64,214.25,18.,211.42,46.2,-.48),
        (222.31,238.11,20.,237.5,46.57,.53)],True)
    setrow(484,2,'story18','HIY09_21801',[
        (110.,121.,20.,143.55,54.91,-.43),(125.14,145.66,20.,166.4,47.98,-.97),
        (148.5,166.78,17.,190.2,39.23,-.55)],True)
    for n,tag in [(487,'HIY11'),(489,'HIY11B')]:
        setrow(n,1,'gallery21',tag,[
            (7.3,25.8,163.,40.5,195.38,.14),(23.45,36.,155.,51.15,179.08,.32),
            (39.,50.,148.,60.8,168.13,.13),(51.,63.1,144.,72.8,157.1,.43),
            (59.,69.,128.,84.53,148.27,.35),(71.1,88.,124.,100.33,145.28,.84),
            (95.,106.62,117.,122.7,137.35,.06)])
    setrow(488,1,'gallery21','HIY11A',[
        (18.7,38.5,150.,48.93,173.35,.33),(33.,45.88,138.37,59.31,158.46,.22),
        (46.,57.,128.,68.1,147.82,.54),(58.3,71.51,121.64,85.58,141.4,.48),
        (68.62,78.2,109.,93.14,132.07,.52),(82.3,99.,109.,109.93,129.58,.62)])
    setrow(476,1,'gallery21','HIY04',[
        (17.2,33.7,158.,52.38,190.02,-.2),(34.2,53.6,151.,61.83,174.07,.12),
        (62.6,74.1,135.,87.07,151.9,.24),(72.,105.6,125.,116.6,154.56,.75),
        (114.,128.,118.,138.43,139.48,.48)])
    setrow(477,1,'gallery21','HIY04A',[
        (16.44,32.89,144.4,50.2,172.1,.22),(34.,51.3,135.,61.21,156.24,.21),
        (59.,71.98,114.,88.7,137.48,.41),(77.13,104.28,112.,117.11,138.6,.81),(117.21,128.,106.7,139.82,126.84,.09)])
    out=[]
    for name,items in data.items():
        file=name+'.gdshader'
        head='vec4 lf_column(int row, int j, float f) {'
        out.append(dict(slots=sorted(set(n for n,code in items)),files=[file],before=head,after=FIBRE+head))
        head='    if(pen.a>.001) {'
        for n,code in items:out.append(dict(slots=[n],files=[file],before=head,after=code+'\n'+head))
    return out
def edits():
    prior=tint.details()
    for d in prior:
        if d['slots'] in ([40],[41],[42]) and 'lf_tip(' in d['after']:
            d['after']=d['after'].replace('lf_at,shut,','lf_at,shut*smoothstep(.178,.485,shut),')
    return prior+gate()+fibre_blocks()
