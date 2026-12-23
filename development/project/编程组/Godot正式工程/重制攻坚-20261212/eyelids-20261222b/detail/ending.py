"""Replace the old outer ink only once it moves off the lock."""
from fringe import fringe_rows, insert, ATLAS, finished, publish, FIX, GAP

# In HIY71 only the last four screen columns of the old rust-coloured
# stroke project beyond the stationary dark strand. The art on both sides
# of that crossing is vertical. Follow it down the same x coordinate.
HIY71="""    if(iris_slot==1068 && i==1 && p.x>526.45 && p.x<529.11 && p.y>135.48 && p.y<140.36) {
        float gate=smoothstep(526.45,526.89,p.x)*(1.-smoothstep(528.04,529.11,p.x));
        gate*=smoothstep(135.48,137.46,p.y)*(1.-smoothstep(139.26,140.36,p.y));
        vec3 above_lock=textureLod(plate,(vec2(p.x,134.53)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 below_lock=textureLod(plate,(vec2(p.x,141.51)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 bare_lock=mix(above_lock,below_lock,smoothstep(134.53,141.51,p.y));
        return mix(source,bare_lock,gate*smoothstep(.119,.641,shut));
    }
"""


def ending_rows():
    rows=fringe_rows()
    # The lower edge of the first sliver occupies another one to two
    # pixels for the first two sampled positions only. Keep the later
    # movement untouched and do not repaint the dark moving stroke.
    row=next(r for r in rows if GAP in r['after'])
    earlier=GAP.replace('  near_root*=smoothstep(-.61,.13,arc_gap)*(1.-smoothstep(1.57,2.42,arc_gap));',
        '''  float early_edge=smoothstep(1.36,2.02,arc_gap)*(1.-smoothstep(2.56,3.35,arc_gap));
  early_edge*=(1.-smoothstep(.176,.318,t))*smoothstep(.20,.56,result.r);
  near_root*=smoothstep(-.61,.13,arc_gap)*max(early_edge,1.-smoothstep(1.57,2.42,arc_gap));''')
    assert earlier!=GAP
    row['after']=row['after'].replace(GAP,earlier)
    insert(rows,'basic',ATLAS,[1068],HIY71)
    return rows


if __name__=='__main__':
    publish('r15',ending_rows(),finished(FIX))
