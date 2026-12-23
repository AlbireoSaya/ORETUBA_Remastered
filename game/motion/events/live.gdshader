shader_type canvas_item;
render_mode unshaded;
uniform vec4 cg_sheet;
uniform sampler2D cg_lookup : filter_nearest, repeat_disable;
uniform vec4 cg_gesture[10];
uniform int cg_eye_count;
uniform int iris_slot = 0;
uniform int iris_fringe = 0;
uniform sampler2D iris_patch : source_color, filter_linear, repeat_disable;
uniform vec4 iris_crop;
vec4 local_outline(float u, int i) {
	float index_at = 16.0 * clamp(u, 0.0, 1.0);
	int j = min(15, int(index_at));
	float f = index_at - float(j);
	vec4 a = texelFetch(cg_lookup, ivec2(17*i+max(0,j-1),12), 0);
	vec4 b = texelFetch(cg_lookup, ivec2(17*i+j,12), 0);
	vec4 c = texelFetch(cg_lookup, ivec2(17*i+j+1,12), 0);
	vec4 d = texelFetch(cg_lookup, ivec2(17*i+min(16,j+2),12), 0);
	return b + 0.5*f*((c-a)+f*(2.0*a-5.0*b+4.0*c-d+f*(3.0*(b-c)+d-a)));
}
uniform bool lf_valid = false;
uniform sampler2D lf_guide : filter_nearest, repeat_disable;

// The eye normal is defined by the same chart as the moving lashes.
// Rows store measured fold height and support, upper and lower cheek
// colours on this side of the fringe, and the crease pigment/pressure.
vec4 lf_column(int row, int j, float f) {
    return mix(texelFetch(lf_guide,ivec2(j,row),0),texelFetch(lf_guide,ivec2(j+1,row),0),f);
}

vec3 lf_follow(sampler2D lf_art, vec2 lf_uv, vec2 lf_step_x, vec2 lf_step_y, vec3 colour, int i, float u, float y, float center, float home, float radius, float w, float t) {
    if(!lf_valid || u<-.14 || u>1.14 || y>center-.30*radius) {return colour;}
    float tx=clamp((u+.14)*50.,0.,64.);
    int j=min(63,int(tx));
    float f=tx-float(j);
    vec4 path=lf_column(4*i,j,f);
    vec4 above=lf_column(4*i+1,j,f);
    vec4 below=lf_column(4*i+2,j,f);
    vec4 pen=lf_column(4*i+3,j,f);
    float dist=(y-path.x)/max(.001,path.y);
    float start=smoothstep(.001,.080,t);
    if(path.z>.001 && abs(dist)<1.31) {
        if(below.r<-.5) {
        vec2 motion=lf_step_x*below.g+lf_step_y*below.b;
        vec2 upper_uv=lf_uv-motion*(y-path.x+path.y*1.045);
        vec2 lower_uv=lf_uv-motion*(y-path.x-path.y*1.045);
        vec3 high=textureLod(lf_art,upper_uv,0.).rgb;
        vec3 low=textureLod(lf_art,lower_uv,0.).rgb;
        vec3 original=textureLod(lf_art,lf_uv,0.).rgb;
        float t0=smoothstep(-1.19,1.19,dist);
        // A cast shadow that continues through the fold must retain its
        // edge. Select the side whose local colour matches that shadow.
        float mismatch=length(high-low);
        float split=smoothstep(.094,.28,mismatch);
        vec3 ref=original+vec3(.047,.071,.055);
        float favour=length(high-ref)-length(low-ref)+.105*dist;
        float bank=mix(t0,smoothstep(-.052,.052,favour),split);
        vec3 restored=mix(high,low,bank);
        float layer=1.-smoothstep(.085,.248,length(original-colour));
        float collision=length(restored-original);
        // Require agreement between independent banks before removing
        // a strong stroke. A single dark centre can have more contrast
        // than either flank, so a raw RGB distance rejects the wrong pixels.
        float same=1.-smoothstep(.11,.39,mismatch);
        float under=smoothstep(.34,.77,min(high.r,low.r));
        float tint=smoothstep(.20,.47,original.r);
        float supported=max(same,.78*under);
        float p0=.405+.38*max(tint,supported);
        float p1=.722+.44*max(tint,supported);
        float fine=1.-smoothstep(p0,p1,collision);
        fine*=1.-smoothstep(.267,.483,original.g-restored.g);
        float delta=restored.r-original.r;
        float belongs=1.-smoothstep(.32+.188*same+.128*tint,.572+.208*same+.126*tint,delta);
        float shade=smoothstep(.17,.69,restored.r);
        float light=smoothstep(.063,.214,original.g-restored.g);
        float narrow=1.-smoothstep(.612,1.21,abs(dist));
        float old=path.z*start*narrow*layer*fine*belongs;
        float strength=mix(.968,1.,shade);
        old*=1.-light*split*.59;
        if(below.r < -1.48) {
            // The artist drew the crease across these specific strands.
            // Sample the clean, upper section along its measured bearing.
            // Do not average a skin bank into the neighbouring lock.
            float core=1.-smoothstep(.628,1.166,abs(dist));
            float near_lash=smoothstep(.51*radius,1.23*radius,center-y);
            float front=1.-smoothstep(.60,.93,length(high-original));
            float valid=1.-smoothstep(.85,1.30,length(high-colour));
            float solid=mix(.76,1.,front);
            float lift=mix(.67,1.,valid);
            float keep=smoothstep(.105,.527,dist)*smoothstep(.49,.90,length(high-low));
            restored=mix(high,restored,.118*keep);
            old=path.z*start*core*near_lash*solid*lift;
            strength=1.;
        }
        colour=mix(colour,restored,old*strength);
        } else {
        // Respect local colour stops. Do not pull the pink of a cheek
        // across a blue lock, brow or rim of the moving upper lid.
        vec3 skin=mix(above.rgb,below.rgb,smoothstep(-1.1,1.11,dist));
        float opaque=smoothstep(max(.24,skin.r-.44),max(.39,skin.r-.262),colour.r);
        opaque*=smoothstep(-.053,.055,colour.r-colour.b+.045);
        float band=1.-smoothstep(.56,1.27,abs(dist));
        colour=mix(colour,skin,band*start*path.z*opaque);
        }
    }
    if(i==1) {
        // Pose registration includes the centre actor's fixed-frame rise.
        vec2 loc=lf_uv*vec2(1440.563,1080.)-vec2(773.437,324.439);
        float v=loc.y-135.;
        float xx=122.+.73*v-.0103*v*v;
        float gate=smoothstep(118.,133.,loc.y)*(1.-smoothstep(168.,175.,loc.y));
        gate*=1.-smoothstep(5.4,13.4,abs(loc.x-xx));
        gate*=1.-smoothstep(303.,310.,loc.x+loc.y);
        if(gate>.001) {
            vec3 lit=textureLod(lf_art,(vec2(773.437,324.439)+vec2(146.47,135.54))/vec2(1440.563,1080.),0.).rgb;
            vec3 shade=vec3(.978,.858,.816)+vec3(-.00017,-.00051,-.00022)*(loc.x-121.);
            float fit=smoothstep(-9.,10.,loc.x-xx);
            vec3 cheeks=mix(shade,lit,fit);
            float skin=smoothstep(.64,.836,colour.r)*smoothstep(.84*w,2.1*w,center-y);
            colour=mix(colour,cheeks,gate*skin*start);
        }
    }
    if(pen.a>.001) {
        // At opening the original arc retains its inflection. As the
        // eyelid rolls, the pen rides directly on the real lash centre.
        float relax=smoothstep(.035,.50,t);
        float gap=mix(home-path.x,above.a,relax);
        gap=max(radius+.38*w,gap);
        float z=(y-center+gap)/max(.001,path.w);
        float tint=smoothstep(.37,.84,colour.r)*smoothstep(-.063,.069,colour.r-colour.b+.024);
        float stroke=1.-smoothstep(.063,1.085,abs(z));
        float glint=1.-smoothstep(.0,.854,abs(z+.86));
        float strength=start*pen.a*tint*mix(1.,below.a,relax);
        colour=clamp(colour+(vec3(.043,.054,.044)*glint-pen.rgb*stroke)*strength,vec3(0.),vec3(1.));
    }
    return colour;
}

vec3 finish_eye(sampler2D plate, vec3 source, vec2 p, int i, float shut) {

 vec4 b=texelFetch(cg_lookup,ivec2(i,6),0);
 vec4 chart=texelFetch(cg_lookup,ivec2(i,5),0);
 vec4 metric=texelFetch(cg_lookup,ivec2(i,7),0);
 vec2 diff=(p-chart.xy)*metric.xy;
 float x=dot(diff,chart.zw);
 float y=dot(diff,vec2(-chart.w,chart.z));
 float w=b.z;
 float width=b.y-b.x;
 if(x<b.x-2.1*w || x>b.y+2.1*w || abs(y)>1.1*width || iris_crop.z<=0.) {return source;}
 vec2 tile=(p-iris_crop.xy)/iris_crop.zw;
 bool lf_skip=min(tile.x,tile.y)<0. || max(tile.x,tile.y)>1.;
 if(lf_skip && !lf_valid) {return source;}
 vec4 fill=textureLod(iris_patch,tile,0.);

 lf_skip=lf_skip || fill.a<=.0001;
 if(lf_skip && !lf_valid) {return source;}
 float u=(x-b.x)/width;
 vec4 contour=local_outline(u,i);
 vec4 arc=texelFetch(cg_lookup,ivec2(2*i,20),0);
 vec4 flow=texelFetch(cg_lookup,ivec2(2*i+1,20),0);
 float s=2.*u-1.;
 float t=clamp(shut,0.,1.);
 float soft=smoothstep(.0,.12,t);
 float k=clamp(s,-1.,1.);
 float outer=k*arc.w;
 float z=clamp((s-.014*arc.w)/.975,-1.,1.);
 float meet=arc.x+z*(arc.y-arc.z*z);
 float low=contour.z;
 float top=contour.x;
 // The chart collapses to the outer corner before the original wing ends.
 // The calibrated alpha is the boundary over that wing.
 bool high_tip=false;

 if(!high_tip && (y<min(top-1.82*w,meet-w) || y>max(low+2.3*w,meet+w))) {if(!lf_valid){return source;} lf_skip=true;}

 float aa=clamp(.125*w,.57,1.34);

 vec2 rest=texelFetch(cg_lookup,ivec2(i,17),0).xy;
 float rest_arc=rest.x+k*(rest.y+flow.z*k);
 float painted=mix(top,contour.y,.48);
 float start=mix(painted,rest_arc,smoothstep(.08,.63,t));
 float center=mix(start,meet,t)-.59*w*(1.-k*k)*4.*t*(1.-t);
 float phase=mix(k,z,t);
 float span=clamp(1.-phase*phase,0.,1.);
 float taper=pow(span,.54);
 // Lift the underside from the exact open contour. The shrinking gap is
 // continuous, including the last narrow sliver of exposed iris.

 float height=max(.01,low-painted);
 float roundness=1.-smoothstep(.68,.99,abs(s));
 float midspan=texelFetch(cg_lookup,ivec2(i,14),0).w;
 float remaining=1.-smoothstep(.13,.93,t);
 float amount=mix(height,max(.015,midspan)*max(.0,1.-.90*k*k),smoothstep(.18,.58,t));
 float swept=center+remaining*amount;
 float mouth=mix(low-.22*w,swept,smoothstep(.06,.55,t));
 mouth=min(mouth,low+.07*w);

 float bottom=max(center,mouth);
 float reveal=smoothstep(-aa,aa,y-center)*(1.-smoothstep(-aa,aa,y-bottom));
 reveal*=1.-smoothstep(.82+.08*(1.-t),1.035,abs(s));
 reveal*=smoothstep(.08*w,.63*w,bottom-center);
 float lower_keep=(1.-smoothstep(.17,.50,t))*smoothstep(-1.25*w,-.48*w,y-low);
 lower_keep*=smoothstep(-aa,aa,y-center)*roundness;

 float eye=max(reveal,lower_keep);
 // The moving margin has an opaque core and brown tapered outer hairs.
 // Its hue and pressure are bound to this eye, independently of skin.
 vec3 shade=vec3(texelFetch(cg_lookup,ivec2(3*i,19),0).w,texelFetch(cg_lookup,ivec2(3*i+1,19),0).w,texelFetch(cg_lookup,ivec2(3*i+2,19),0).w);
 float wing=smoothstep(.27,.86,outer);
 float tip=smoothstep(.52,1.,abs(s));
 vec3 pigment=shade+vec3(.055,.020,.020)*(.53+.47*tip);
 pigment+=vec3(.225,.117,.095)*(tip*.88+.11*wing);
 float pressure=mix(.54,.416,t)*(1.+.17*outer+.19*wing);
 float radius=w*pressure*taper;
    if(lf_skip) {return lf_follow(plate,(p-cg_sheet.xy)/cg_sheet.zw,chart.zw/(max(.00001,dot(chart.zw,chart.zw))*metric.xy*cg_sheet.zw),vec2(-chart.w,chart.z)/(max(.00001,dot(chart.zw,chart.zw))*metric.xy*cg_sheet.zw),source,i,u,y,center,painted,radius,w,shut);}
 float dist=abs(y-center);
 float band=1.-smoothstep(radius-aa,radius+aa,dist);
 band*=1.-smoothstep(.897,1.019,abs(s));
 float curl=wing*(1.-smoothstep(.82,1.,outer));
 float strand=abs(y-center+w*(.28+.33*outer));
 float bristle=1.-smoothstep(.025*w,.13*w+.43*aa,strand);
 bristle*=curl*(.72+.24*t);

 if(iris_slot==1143) {bristle*=.168;}
 vec3 skin=fill.rgb;
 float shadeable=smoothstep(.37,.83,skin.r);
 float shadow=(1.-smoothstep(.07*w,.83*w,dist-radius))*taper*shadeable;
 skin-=vec3(.018,.074,.065)*shadow;
 // The lid fold follows the lash and dies out before the outer wing.
 float fold=(1.-smoothstep(.016*w,.24*w+aa,abs(y-center+w*(1.12+.25*span))))*taper;
    if(lf_valid) {fold=0.;}
 skin-=vec3(.016,.078,.066)*fold*shadeable*smoothstep(.09,.63,t);
 vec3 surface=mix(skin,source,eye);
 float lower=1.-smoothstep(.065*w*roundness,.18*w*roundness+aa,abs(y-bottom));
 lower*=roundness*smoothstep(.11,.39,t)*(1.-smoothstep(.58,.81,t));
 lower*=smoothstep(.52*w,1.43*w,bottom-center);
 surface=mix(surface,pigment,.58*lower);
 vec3 result=mix(surface,pigment,max(band,bristle));
 // Two subtle glints travel on the lash, rather than leaving a fixed
 // highlight at the original eye edge.
 float pulse=1.-smoothstep(.034,.112,abs(s-.11*arc.w));
 pulse+=.63*(1.-smoothstep(.012,.05,abs(s-.295*arc.w)));
 float glint=1.-smoothstep(.025*w,.11*w+.45*aa,abs(y-center+.09*w));
 result+=vec3(.36,.27,.27)*pulse*glint*band*smoothstep(.16,.73,t);
 // Expose reconstructed portions of the bangs above the moving ink.
 // Limit the foreground to opaque coloured hair, not cheek shadows.
 float fringe=(1.-smoothstep(.28,.64,max(fill.r,fill.g)))*(1.-smoothstep(.21,.62,(y-top)/max(w,low-top)));

 if(iris_slot==1143) {
  float purple=smoothstep(.026,.112,fill.b-fill.g);
  purple*=1.-smoothstep(.519,.82,fill.r);
  float veil=(i==0?.53:.78);
  float exposed=smoothstep(-1.25,-.03,(y-center)/w);
  fringe=purple*(1.-(1.-veil)*exposed);
  float ink_under=smoothstep(.12,.38,fill.b-fill.r+.14);
  float weight=ink_under*purple;
  result=mix(result,mix(pigment,fill.rgb,veil),weight*band*.48);
 }
 if((iris_slot==1143 && (i==1))) {
  float tip_visible=smoothstep(.61*radius,1.27*radius,center-y);
  fringe*=tip_visible*(1.-smoothstep(.0,.29,eye));
 }
 result=mix(result,fill.rgb,fringe);

 return lf_follow(plate,(p-cg_sheet.xy)/cg_sheet.zw,chart.zw/(max(.00001,dot(chart.zw,chart.zw))*metric.xy*cg_sheet.zw),vec2(-chart.w,chart.z)/(max(.00001,dot(chart.zw,chart.zw))*metric.xy*cg_sheet.zw),mix(source,result,fill.a*soft),i,u,y,center,painted,radius,w,shut);
}
uniform sampler2D perf_map : filter_linear, repeat_disable;
uniform vec4 perform_a;
uniform vec4 perform_b;
uniform vec4 perform_c;
uniform float performance_beat;
uniform bool concert_mono = false;
void fragment() {
	vec2 dims = vec2(800.,600.);
	vec2 p = UV*dims;
	float friends = smoothstep(328.,473.,p.x+(.51*p.y-121.));
	float bounce = mix(perform_a.z,perform_a.w,friends);
	float corner = smoothstep(534.,634.,p.x)*(1.-smoothstep(184.,280.,p.y));
	float nearer = smoothstep(512.,575.,p.y)*(1.-smoothstep(366.,464.,p.x));
	// Each side follows a different takeoff time. Dampen only at cropped edges.
	vec2 crowd = vec2(mix(-2.63,2.08,friends)*perform_b.z+2.64*bounce,-13.52*bounce);
	crowd += vec2(-1.83,6.25)*(corner+nearer)*perform_a.x;
	crowd *= smoothstep(vec2(0.),vec2(53.,52.),min(p,dims-p));
	// On the front layer, the face and hair root have a single rigid offset.
	float hand = smoothstep(490.,700.,p.x)*(1.-smoothstep(325.,424.,p.y));
	hand = max(hand,1.-smoothstep(205.,325.,p.x));
	float face = 1.-smoothstep(131.,179.,length(p-vec2(436.,239.)));
	hand *= 1.-face;
	float core = (1.-smoothstep(319.,506.,p.y));
	float jump = mix(perform_a.x,perform_a.y,max(core,face));
	float accent = perform_b.x;
	vec2 actor = vec2(3.08*perform_b.y+3.96*jump,-14.95*jump);
	actor += hand*vec2(3.56*accent+1.64*perform_b.z,-6.69*accent);
	actor *= smoothstep(vec2(0.),vec2(40.,39.),min(p,dims-p));
	vec2 foreground = (p-actor)/dims;
	float follow = textureLod(perf_map,foreground,0.).b;
	vec2 src = (p-mix(crowd,actor,follow))/dims;
	vec4 texel = textureLod(TEXTURE,src,0.);
	vec2 art = cg_sheet.xy+src*cg_sheet.zw;
	if (all(lessThan(abs(art-vec2(433.,237.)),vec2(122.,114.)))) {
		for(int i=0; i<cg_eye_count; i++) {
			float shut = cg_gesture[int(texelFetch(cg_lookup,ivec2(i,6),0).w)].w;
			if(shut>.0001) {
				texel.rgb = finish_eye(TEXTURE,texel.rgb,art,i,shut);
			}
		}
	}
	// Broad coloured glows move in opposing sweeps. Keep a low amplitude on
	// faces, with a warm crest from the left and a cool edge on the raised arm.
	float amber = (p.x-.31*p.y)-210.-317.*perform_b.y;
	float cyan = (p.x+.49*p.y)-709.-268.*perform_b.z;
	float peak = pow(.5+.5*perform_b.w,3.);
	float left_beam = exp(-amber*amber/15872.)*(1.-smoothstep(133.,632.,p.y));
	float right_beam = exp(-cyan*cyan/12672.)*(1.-smoothstep(126.,617.,p.y));
	vec3 rays = vec3(1.,.59,.175)*left_beam+vec3(.35,.52,1.)*right_beam;
	rays += vec3(.70,.33,.45)*peak*(1.-smoothstep(0.,510.,p.y));
	float spotlight = (concert_mono ? .039 : .175)*(1.-face*.69);
	texel.rgb += (1.-texel.rgb)*spotlight*rays;
	if (concert_mono) {
		texel.rgb = vec3(dot(texel.rgb,vec3(.299,.587,.114)));
	}
	COLOR = texel;
}
