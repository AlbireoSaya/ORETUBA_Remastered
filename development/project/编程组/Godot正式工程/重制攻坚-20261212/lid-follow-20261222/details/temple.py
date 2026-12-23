"""Measured face contours at the temporal ends of the moving lids.

The ink of an open lash sometimes meets a dark sidelock. Only the original
sidelock is opaque: the brown nib in front of it must still be free to move.
Coordinates below refer to the same per-card local source space as fringe.py.
"""
from reference import *

# A positive distance points out of the face. The hue test resolves contacts
# where the static border and the lash occupy the same source sample.
AKI='smoothstep(.005,.019,src.b-src.g)*smoothstep(.045,.091,src.g)*(1.-smoothstep(.43,.69,src.r))'
MIS='smoothstep(.0,.034,src.b-src.r)*smoothstep(.052,.155,src.g)*(1.-smoothstep(.54,.76,src.r))'
XX='smoothstep(-.012,.031,src.b-src.g)*smoothstep(.040,.103,src.g)*(1.-smoothstep(.43,.68,src.r))'
ROSE='smoothstep(.228,.366,src.g)*smoothstep(.263,.595,src.r)*(1.-smoothstep(.825,.952,src.r))'
OCHRE='smoothstep(.14,.306,src.g)*smoothstep(.351,.58,src.r)*(1.-smoothstep(.777,.979,src.r))*smoothstep(.08,.165,src.r-src.b)'
BROWN='smoothstep(.096,.273,src.b)*(1.-smoothstep(.71,.916,src.r))'
# The first contact band is evaluated on the *original* display texture.
EDGES={
 776:[
 ('28.-.219*(y-33.)-x',AKI),
 ('y-356.3+.773*(x-500.)+.00244*(x-500.)*(x-500.)',AKI)],
 777:[
 ('28.-.219*(y-45.)-x',AKI),
 ('y-368.3+.773*(x-500.)+.00244*(x-500.)*(x-500.)',AKI)],
 933:[
 ('36.-.47*(y-42.)-x',MIS),
 ('y-339.+.931*(x-497.)+.00174*(x-497.)*(x-497.)',MIS)],
 935:[
 ('32.-.41*(y-41.)-x',MIS),
 ('y-333.+.929*(x-497.)+.00182*(x-497.)*(x-497.)',MIS)],
 977:[
 ('y-606.-.837*x',XX),
 ('x-212.-.57*(y-431.)',XX),
 ('y-225.4-.452*(x-476.)',XX),
 ('x-609.-.85*(y-29.)',XX)],
 994:[
 ('16.-.264*(y-27.)-x',ROSE),
 ('x-253.7+.719*(y-124.)',ROSE+'*smoothstep(.46,.69,src.r)')],
 996:[
 ('33.5-.517*(y-29.)+.0023*(y-29.)*(y-29.)-x',OCHRE),
 ('x-276.+.786*(y-173.)',OCHRE+'*smoothstep(.4,.64,src.r)')],
 997:[
 ('31.7-.474*(y-16.)+.0026*(y-16.)*(y-16.)-x',OCHRE),
 ('x-269.+.91*(y-163.)',OCHRE+'*smoothstep(.4,.65,src.r)')],
 1068:[
 ('18.5+.226*(y-226.)+.00064*(y-226.)*(y-226.)-x','1.'),
 ('x-688.1-.086*(y-92.)+.00077*(y-92.)*(y-92.)','1.')],
 1070:[
 ('min(116.1-y,25.9+.195*(y-94.)-.015*(y-94.)*(y-94.)-x)','1.'),
 ('x-597.6+.024*(y-90.)+.00123*(y-90.)*(y-90.)','1.')]}


def guard(slots):
    function=['float temple_gate(vec3 src,vec2 p,int i) {']
    for n in slots:
        c=Card(n)
        size=c.size*c.scale/[800.,600.]
        offset=np.array([c.left,c.top])*c.scale-c.shift+.5
        function.append('    if(iris_slot==%d) {'%n)
        function.append('        float x=p.x*%.7f-%.7f;'%(size[0],offset[0]))
        function.append('        float y=p.y*%.7f-%.7f;'%(size[1],offset[1]))
        for i,(border,condition) in enumerate(EDGES[n]):
            function.append('        if(i==%d) {'%i)
            if n in (1068,1070):
                function.append('            float contact=smoothstep(-.82,1.23,%s);'%border)
            else:
                function.append('            float contact=smoothstep(-3.4,-.36,%s);'%border)
            function.append('            return 1.-contact*(%s);'%condition)
            function.append('        }')
        function.append('    }')
    function+=['    return 1.;','}','','']
    return '\n'.join(function)


# Where the original open nib hides the silhouette there is no foreground
# pixel to keep. Continue the visible side lock between its two contacts.
# (eye, x origin, y origin, first and second tangent terms,
#  active x range, centre of the unobscured section, maximum depth)
UNDER={
 776:(1,500.,356.3,.773,.00244,487.,528.,531.2,19.1),
 777:(1,500.,368.3,.773,.00244,486.,526.,531.2,11.3),
 933:(1,497.,340.0,.931,.00174,482.,522.,525.8,14.8),
 935:(1,497.,334.0,.929,.00182,469.,511.,508.2,19.1),
 977:(2,476.,227.85,-.452,0.,450.,489.,499.5,15.1),
 994:(1,253.,124.,1.28,.004,235.,264.,271.,23.8),
 996:(1,276.,173.,1.122,.0043,245.,292.,295.2,18.5),
 997:(1,269.,163.,1.062,.0031,241.,285.,288.7,17.)}

def continue_side(slots):
    usable=[n for n in slots if n in UNDER]
    if not usable:return '',''
    function=['vec4 side_lock(sampler2D plate,vec2 p,int i,float t) {']
    for n in usable:
        c=Card(n)
        scale=c.size*c.scale/[800.,600.]
        offset=np.array([c.left,c.top])*c.scale-c.shift+.5
        index,a,b,s,q,l,r,donor,depth=UNDER[n]
        function.append('''    if(iris_slot==%d && i==%d) {
        vec2 scale=vec2(%.8f,%.8f);
        vec2 xy=p*scale-vec2(%.8f,%.8f);
        float x=xy.x;
        float u=x-%.4f;
        float d=xy.y-%.4f+u*(%.7f+u*%.8f);
        float fade=smoothstep(%.4f,%.4f,x)*(1.-smoothstep(%.4f,%.4f,x));
        fade*=smoothstep(-1.16,1.02,d)*(1.-smoothstep(%.4f,%.4f,d));
        fade*=smoothstep(.01,.26,t);
        if(fade>.0001) {
            float along=%.5f+.149*u;
            float z=along-%.4f;
            float v=%.4f-z*(%.7f+z*%.8f)+max(.24,d);
            vec2 sample_at=p+(vec2(along,v)-xy)/scale;
            return vec4(textureLod(plate,(sample_at-cg_sheet.xy)/cg_sheet.zw,0.).rgb,fade);
        }
    }'''%(n,index,*scale,*offset,a,b,s,q,l,l+6.,r-4.,r,depth-3.,depth,donor,a,b,s,q))
    function+=['    return vec4(0.);','}','','']
    apply='''
    if(clear_eyelid>.0001) {
        vec4 crossing=side_lock(plate,p,i,shut);
        source=mix(source,crossing.rgb,crossing.a*clear_eyelid);
        clear_eyelid*=1.-crossing.a;
    }'''
    return '\n'.join(function),apply
