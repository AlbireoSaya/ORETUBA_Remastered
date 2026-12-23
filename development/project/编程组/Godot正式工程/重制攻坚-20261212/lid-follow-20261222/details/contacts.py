"""Small exposed slivers right at the old end of the lash.

Coordinates are confined to the affected slivers of the illustrated eyelid.
The first two vectors are the extent along and across the ink. The last
vector selects the clear neighbouring cheek or the same source lock.
"""
from reference import *

# For a slanted mark the soft edge is evaluated across its two actual axes.
INK=[
 (777,1, 363.,233., .54,.842,9.,3.5, 0.,0.),
 (977,0, 100.,569.5, .618,.786,8.8,2.93, 9.,1.),
 (977,1, 185.4,501.3, .23,.973,5.7,4.7, 5.6,8.7),
 (977,2, 525.8,193.8, .829,.56,9.64,4.85, 9.2,11.2),
 (994,0, 100.3,31.2, .68,.733,7.4,3.3, 4.7,-5.8),
 (997,1, 271.55,150., .29,.957,7.18,2.70, 5.45,-4.)]

def paint(slots):
    calls=[]
    for n,i,x,y,a,b,u,v,tx,ty in INK:
        if n not in slots:continue
        c=Card(n)
        scale=c.size*c.scale/[800.,600.]
        centre=np.array([c.left,c.top])*c.scale-c.shift+.5+[x,y]
        compression=.78 if n==977 else .68 if n==997 else 0.
        # Keep the colour donor wider than the region where we turn off the
        # old matte. Otherwise its half-alpha outline mixes the old pen back
        # into cheek and draws a new hairline arc.
        cover='touch'
        if n==977:
            cover='(1.-smoothstep(1.10,1.49,edge))*smoothstep(.05,.24,shut)'
        calls.append('''    if(iris_slot==%d && i==%d) {
        vec2 span=vec2(%.7f,%.7f);
        vec2 q=p*span-vec2(%.7f,%.7f);
        vec2 axis=vec2(%.6f,%.6f);
        float edge=length(vec2(dot(q,axis)/%.5f,dot(q,vec2(-axis.y,axis.x))/%.5f));
        if(edge<%s) {
            float touch=(1.-smoothstep(.62,1.2,edge))*smoothstep(.137,.58,shut);
            vec2 offset=(vec2(%.6f,%.6f)-q*%.5f)/span;
            vec3 next_to=textureLod(plate,(p+offset-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
            source=mix(source,next_to,%s);
            clear_eyelid*=1.-touch;
        }
    }'''%(n,i,*scale,*centre,a,b,u,v,'1.51' if n==977 else '1.2',tx,ty,compression,cover))
    if 977 in slots:
        c=Card(977)
        scale=c.size*c.scale/[800.,600.]
        base=np.array([c.left,c.top])*c.scale-c.shift+.5
        calls.append('''    if(iris_slot==977 && i==1) {
        vec2 span=vec2(%.7f,%.7f);
        vec2 q=p*span-vec2(%.7f,%.7f);
        float z=q.y-422.;
        float rim=q.x-198.4-z*(1.027-.004*z);
        float visible=smoothstep(417.,423.,q.y)*(1.-smoothstep(442.,448.,q.y));
        visible*=smoothstep(-1.02,1.22,rim)*(1.-smoothstep(14.,18.4,rim));
        visible*=smoothstep(.019,.302,shut);
        if(visible>.001) {
            float t0=413.+z*.12;
            float x0=198.4+(t0-422.)*(1.027-.004*(t0-422.));
            vec2 flow=(vec2(x0+max(.35,rim),t0)-q)/span;
            vec3 same_lock=textureLod(plate,(p+flow-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
            source=mix(source,same_lock,visible);
            clear_eyelid*=1.-visible;
        }
    }'''%(*scale,*base))
    for n,height,edge,dy in [(1068,107.,688.9,.079),(1070,85.,597.5,.021)]:
        if n not in slots:continue
        c=Card(n)
        scale=c.size*c.scale/[800.,600.]
        base=np.array([c.left,c.top])*c.scale-c.shift+.5+[edge,height]
        calls.append('''    if(iris_slot==%d && i==1) {
        vec2 span=vec2(%.7f,%.7f);
        vec2 q=p*span-vec2(%.7f,%.7f);
        float rim=q.x-q.y*%.6f;
        float narrow=smoothstep(-.75,1.15,rim)*(1.-smoothstep(10.9,13.4,rim));
        narrow*=smoothstep(-18.,-6.2,q.y)*(1.-smoothstep(11.,18.,q.y));
        narrow*=smoothstep(.009,.29,shut);
        if(narrow>.001) {
            vec2 offset=vec2(%.6f,1.)*(-23.0-.81*q.y)/span;
            vec3 hair=textureLod(plate,(p+offset-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
            source=mix(source,hair,narrow);
            clear_eyelid*=1.-narrow;
        }
    }'''%(n,*scale,*base,dy,dy))
    return '\n'+'\n'.join(calls)
