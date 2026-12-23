"""The fine pink locks run across the top edge of the small eye atlas.

Their distinct highlights are less than one atlas texel apart. Read the
visible part of each from the real display texture, in both resolutions.
"""
from reference import *

def layer():
    c=Card(994)
    scale=c.size*c.scale/[800.,600.]
    offset=np.array([c.left,c.top])*c.scale-c.shift+.5
    function='''vec4 rim_threads(sampler2D plate,vec2 p,float shut,out float behind) {
    vec2 span=vec2(%.7f,%.7f);
    vec2 q=p*span-vec2(%.7f,%.7f);
    float x=q.x;
    float y=q.y;
    behind=0.;
    if(y < -2. || y>33. || x<16. || x>79.) {return vec4(0.);}
    float centre=0.;
    float half_span=1.;
    float donor=0.;
    float across=1.;
    if(x<32.9-.092*y) {
        centre=27.60-.187*y;
        half_span=5.16-.083*y-.0024*y*y;
        donor=27.55;
        across=5.11;
    } else if(x<49.) {
        centre=39.26-.082*y;
        half_span=4.58-.036*y-.0031*pow(max(y-6.,0.),2.);
        donor=39.25;
        across=4.55;
    } else if(x<63.-.113*y) {
        centre=57.91-.041*y;
        half_span=5.61-.055*y-.0021*y*y;
        donor=57.90;
        across=5.52;
    } else {
        centre=68.33-.145*y;
        half_span=5.61-.139*y-.0013*y*y;
        donor=68.33;
        across=5.52;
    }
    float along=(x-centre)/max(.3,half_span);
    // Pressure at the edge stays narrow even where the core contracts.
    float edge=half_span-abs(x-centre);
    float edge_u=sign(along)*(across-max(edge,0.));
    float sampling=mix(across*along,edge_u,1.-smoothstep(.7,2.2,edge));
    float sy=clamp(.36+.128*y,-.33,3.65);
    float sx=donor+sampling-(x<33.?.18:(x<49.?.072:(x<62.?.048:.129)))*sy;
    vec2 flow=(vec2(sx,sy)-q)/span;
    vec3 clean=textureLod(plate,(p+flow-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
    float opacity=smoothstep(-.95,.24,edge)*smoothstep(-.91,4.73,y);
    opacity*=1.-smoothstep(18.2,30.1,y);
    opacity*=smoothstep(.003,.089,shut);
    float original_top=14.14+.0067*(x-41.)*(x-41.);
    behind=1.-smoothstep(original_top-3.,original_top-.68,y);
    return vec4(clean,opacity);
}

'''%(*scale,*offset)
    lift='''
    vec4 locks_above=vec4(0.);
    if(iris_slot==994 && i==0) {
        float on_root=0.;
        locks_above=rim_threads(plate,p,shut,on_root);
        source=mix(source,locks_above.rgb,locks_above.a*on_root);
    }'''
    fill='''
    if(iris_slot==994 && i==0) {
        fill.rgb=mix(fill.rgb,locks_above.rgb,locks_above.a);
    }'''
    return function,lift,fill
