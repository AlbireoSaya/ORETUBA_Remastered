"""Apply measured side contours and preserve the hair behind the moving margin."""
from contours import changes, edit, emit, ROOTS, SOFT_MARK, BRIDGE, CONTACT, RETURN

# The two Asuka variants have the same pose. The old lash is near black
# along these two tapered ends. Transfer the original hair colour only as
# the moving lid exposes the part of the tips behind the old lash.
ASU08 = """    if((iris_slot==198||iris_slot==200) && i==1) {
        float visible=1.-smoothstep(-.48,.13,(y-center)/weight);
        for(int j=0; j<2; j++) {
            vec2 base=j==0?vec2(662.45,172.36):vec2(666.5,181.45);
            vec2 end_lock=j==0?vec2(655.56,178.1):vec2(658.91,187.54);
            vec2 v=end_lock-base;
            float t=clamp(dot(p-base,v)/dot(v,v),0.,1.);
            float reach=length(p-base-t*v);
            float r=(j==0?1.74:2.10)*(1.-t);
            float taper=(1.-smoothstep(r-.51,r+.54,reach))*smoothstep(.12,.54,t);
            taper*=1.-smoothstep(.87,1.,t);
            vec3 original=textureLod(plate,(base-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
            result=mix(result,original,taper*visible);
        }
    }
"""

# Retain the outline of the lock on camera left. Only its section hidden
# behind the warm outer corner needs another sample from the same lock.
MIS64 = """    if(iris_slot==935 && i==0) {
        float side=417.28-.237*(p.y-191.3);
        float lock=smoothstep(183.5,187.,p.y)*(1.-smoothstep(196.65,199.4,p.y));
        lock*=1.-smoothstep(side-.67,side+.64,p.x);
        float blue=smoothstep(.002,.048,source.b-source.r);
        vec2 tap=vec2(side-4.15,p.y);
        vec3 strand=textureLod(plate,(tap-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 blue_edge=strand*(.53+.44*smoothstep(.0,2.1,side-p.x));
        result=mix(result,mix(blue_edge,source,blue),lock);
    }
"""

# Night lighting. The dark lower section of the lock and the dark open
# corner share an old stroke in the foreground. Fade the two seams at
# separate locations. Outside this strip the original colour is untouched.
HAR03 = """    if((iris_slot==469||iris_slot==470) && i==0) {
        bool first=iris_slot==469;
        float side=first?284.21+.455*(p.y-184.):285.68+.40*(p.y-185.);
        float far_side=first?279.44:283.46;
        float reach=smoothstep(far_side,far_side+2.08,p.x)*(1.-smoothstep(side-.74,side+.51,p.x));
        float low=first?183.73:185.81;
        float seam=smoothstep(low,low+2.24,p.y)*(1.-smoothstep(191.1,193.69,p.y));
        vec2 tap=first?vec2(279.67,clamp(p.y,184.9,189.58)):vec2(282.46,clamp(p.y,189.85,192.5));
        vec3 base_lock=textureLod(plate,(tap-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        float density=.72+.24*smoothstep(.14,2.11,side-p.x);
        result=mix(result,base_lock*density,reach*seam*smoothstep(.05,.56,shut));
    }
"""

# Both HiY04 eyes share the same steeply lit side lock. The end of the
# old red lash is painted across, partly outside the opaque patch. Sample
# along this lock by a few source pixels. Keep the original open drawing.
PIGMENT = '    vec4 pigment=textureLod(iris_patch,uv,0.);'


def hiy04(slot):
    return """    if(iris_slot==%d && i==1) {
        float art_x=(p.x-100.)/.75;
        float side=365.54+.414*(p.y-120.);
        float cut=smoothstep(-3.15,-1.12,art_x-side)*(1.-smoothstep(8.7,10.62,art_x-side));
        float across=smoothstep(120.53,122.44,p.y)*(1.-smoothstep(126.16,128.15,p.y));
        vec2 lower=p+vec2(2.619,8.436);
        vec3 continuation=textureLod(plate,(lower-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        float restore=cut*across*smoothstep(.035,.38,shut);
        if(restore>.0001) {
            pigment.rgb=mix(pigment.rgb,continuation,cut*across);
            pigment.a=max(pigment.a,restore);
        }
    }
""" % slot


# Isolate slots with a comparable early bright seam. This only affects the
# pixels shared by an antialiased lock edge and the moving early brush.
def bridge(test):
    return '        if('+test+') {'+CONTACT[CONTACT.index('{\n')+1:]


def revised():
    rows=changes()
    fix=ROOTS.replace('157.72,159.25','157.64,158.47').replace('168.8,170.13','171.25,172.52')
    fix=fix.replace('264.35,265.81','264.81,266.1')
    rows[7]['after']=fix+SOFT_MARK
    early=' bool high_tip=(iris_slot==481 && i==0);'
    rows.append(edit([910],early,early+"""
 if(iris_slot==910 && i==0) {
  high_tip=high_tip || (p.x>157.63 && p.x<162.6 && p.y>263.48 && p.y<270.3);
 }""",['soft_lids.gdshader']))

    basic=['basic.gdshader']
    paper=['paper.gdshader']
    for s,f in ((476,basic),(477,paper)):
        rows.append(edit([s],PIGMENT,PIGMENT+'\n'+hiy04(s),f))
    # Each replacement is anchored to 07 and is applied exactly once.
    rows[5]['after']=rows[5]['after'].replace(RETURN,ASU08+HAR03+RETURN)
    rows[5]['slots'] += [198,200,469,470]
    same='    float same=1.-smoothstep(.009,.06,distance(source,pigment.rgb));'
    rows.append(edit([935],same,MIS64+same,paper))
    rows[6]['after']=rows[6]['after'].replace(BRIDGE,bridge('iris_slot==797 && i==1')+BRIDGE)
    rows[6]['slots'] += [797]
    rows.append(edit([935,1018],BRIDGE,bridge('(iris_slot==935 && i==1)||(iris_slot==1018 && i==2)')+BRIDGE,paper))
    return rows


if __name__ == '__main__':
    emit('r03',revised())
