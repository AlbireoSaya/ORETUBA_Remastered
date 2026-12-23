"""Bridge the lower arc as the open contour passes behind the lid."""
from base import edit, section
from speck import speck_rows, finished, publish, NAR, ATLAS, insert
from margins import HIY15

# At local x = 40..50 the original lower rim ends at y = 94..96.
# The fitted moving rim used to pass 4..6 screen pixels below that point,
# leaving the old rim exposed inside a second margin. Ease the moving rim
# onto the measured silhouette only during the middle of its sweep.
MID=' mouth=min(mouth,low+.07*w);'
LOW="""
 if((iris_slot==925||iris_slot==927) && i==0) {
  float motion_gate=smoothstep(.083,.247,t)*(1.-smoothstep(.431,.594,t));
  motion_gate*=smoothstep(179.68,184.77,p.x)*(1.-smoothstep(198.8,204.98,p.x));
  float rim_height=213.17+3.78*smoothstep(188.5,203.2,p.x);
  float rim_limit=y+.843*(rim_height-p.y);
  float intersection=max(.0,1.-abs(mouth-rim_limit)/1.18);
  float rounded=min(mouth,rim_limit)-.295*intersection*intersection;
  mouth=mix(mouth,rounded,motion_gate);
 }"""

# The upper and lower sides of the pale column in HIY15 lead to a less
# steep boundary than the short stretch immediately beside the old lash.
# Keep the actual blue grain to the right of the first dark texel.
HIY15_C=HIY15.replace(
    '275.84+.305*(p.y-148.5)-.0026','275.13+.242*(p.y-148.5)-.00204').replace(
    'smoothstep(-1.55,-.30,shadow_width)*(1.-smoothstep(2.16,3.47,shadow_width))',
    'smoothstep(-1.84,-.84,shadow_width)*(1.-smoothstep(1.36,2.32,shadow_width))').replace(
    'vec2(lip+3.13,p.y)','vec2(max(p.x,lip+1.47),p.y)').replace(
    'smoothstep(-.54,.74,shadow_width)','smoothstep(-.81,.87,shadow_width)')

NAR_C=NAR.replace('162.97,165.86','159.49,163.08').replace(
    '-3.67,-2.19','-4.9,-3.54').replace('314.9,317.25','315.28,317.56')

MIS77="""    if(iris_slot==1090 && i==0) {
        float wing_edge=smoothstep(122.25,123.26,p.x)*(1.-smoothstep(124.74,126.23,p.x));
        wing_edge*=smoothstep(147.39,148.67,p.y)*(1.-smoothstep(149.78,151.41,p.y));
        vec3 edge_color=textureLod(iris_patch,(vec2(123.56,152.84)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        pigment.a=max(pigment.a,wing_edge);
        pigment.rgb=mix(pigment.rgb,edge_color,wing_edge/max(.0001,pigment.a));
    }
"""


def curved_rows():
    rows=speck_rows()
    for row in rows:
        if HIY15 in row['after']:
            row['after']=row['after'].replace(HIY15,HIY15_C)
        if NAR in row['after']:
            row['after']=row['after'].replace(NAR,NAR_C)
    rows.append(edit([925,927],'soft_lids',MID,MID+LOW))
    for prog in ('paper','custom'):
        insert(rows,prog,ATLAS,[1090],MIS77)
        # Keep the dark outside bevel, replace the slight darkening only
        # well inside the occluding lock where the original colour is flat.
        src=section(prog,'    if(iris_slot==1079 && i==0) {')
        dst=src.replace('vec3 lock_col=mix(blue*(.47+.47*bevel),source,cool);',
                        '''float flat_side=smoothstep(178.1,182.73,p.y)*(1.-smoothstep(195.1,198.32,p.y));
        flat_side*=smoothstep(1.67,2.94,side-p.x);
        vec3 lock_col=mix(blue*(.47+(.47+.058*flat_side)*bevel),source,cool);''')
        rows.append(edit([1079],prog,src,dst))
    return rows


if __name__=='__main__':
    publish('r12',curved_rows(),finished())
