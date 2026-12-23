"""ASU08 alternate drawings at 800 by 600, paired with the 967 by 725 pose."""
from ending import ending_rows, insert, ATLAS, finished, publish, FIX
from points import Panel

# Both cards share the lower hairline and differ in cheek illumination.
# The 967-wide card uses a separate fit and a different donor position.
ASU08_LOWER="""    if((iris_slot==198||iris_slot==200) && i==1) {
        float cut_x=p.x-(665.53-1.041*(p.y-196.46));
        float old_nib=smoothstep(193.57,195.68,p.y)*(1.-smoothstep(200.08,201.83,p.y));
        old_nib*=smoothstep(-7.39,-5.12,cut_x)*(1.-smoothstep(-.74,.19,cut_x));
        vec2 chart_uv=(vec2(654.92,p.y)-iris_crop.xy)/iris_crop.zw;
        vec3 margin=textureLod(iris_patch,chart_uv,0.).rgb;
        vec2 side_uv=(vec2(659.51+clamp(cut_x,-.77,.84),202.49)-cg_sheet.xy)/cg_sheet.zw;
        vec3 hair=textureLod(plate,side_uv,0.).rgb;
        vec3 resolved=mix(margin,hair,smoothstep(-1.37,-.08,cut_x));
        pigment.a=max(pigment.a,old_nib);
        pigment.rgb=mix(pigment.rgb,resolved,old_nib/max(.0001,pigment.a));
    }
"""


def final_rows():
    for s in (198,200):
        p=Panel(s)
        assert p.desc['size']==[800,600]
        x,y=p.desc['region'][:2]
        # Include both interpolated neighbours in the measured donor strip.
        sample=p.original[192-y:203-y,653-x:656-x]
        assert sample.shape==(11,3,4) and sample[:,:,3].min()==255
        assert sample[:,:,0].min()>245
    rows=ending_rows()
    insert(rows,'basic',ATLAS,[198,200],ASU08_LOWER)
    return rows


if __name__=='__main__':
    publish('r16',final_rows(),finished(FIX))
