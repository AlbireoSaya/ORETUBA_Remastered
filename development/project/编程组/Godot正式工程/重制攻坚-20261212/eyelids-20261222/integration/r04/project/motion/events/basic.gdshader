shader_type canvas_item;
render_mode unshaded;
uniform vec4 cg_sheet;
uniform sampler2D cg_lookup : filter_nearest, repeat_disable;
uniform int cg_cast_size;



uniform vec4 cg_gesture[10];
uniform vec4 cg_pulse[10];


uniform int cg_eye_count;
uniform int cg_steps = 5;
















uniform bool cg_wire;
const bool cg_has_lid = false;
uniform sampler2D cg_original_lid : source_color, filter_linear, repeat_disable;
uniform bool cg_holds_paper;
varying float cg_affected;
float field_at(vec2 p, int j) {
	vec2 q = p - texelFetch(cg_lookup,ivec2(j,3),0).xy;
	vec2 u = texelFetch(cg_lookup,ivec2(j,4),0).xy;
	vec2 d = vec2(dot(q,u),dot(q,vec2(-u.y,u.x))) * texelFetch(cg_lookup,ivec2(j,3),0).zw;
	return texelFetch(cg_lookup,ivec2(j,4),0).z * (1.0 - smoothstep(texelFetch(cg_lookup,ivec2(j,4),0).w,1.0,length(d)));
}
vec2 actor_at(vec2 p, int i) {
	ivec4 a = ivec4(texelFetch(cg_lookup,ivec2(i,1),0));
	ivec3 b = ivec3(texelFetch(cg_lookup,ivec2(i,2),0).xyz);
	vec4 weights = vec4(0.0);
	vec2 hair = vec2(0.0);
	float loose = 0.0;
	for(int j=a.x; j<b.x; j++) {
		float f = field_at(p,j);
		if(j<a.y) {
			weights.x = max(weights.x,f);
		} else if(j<a.z) {
			weights.y = max(weights.y,f);
		} else if(j<a.w) {
			weights.z = max(weights.z,f);
		} else if(f>loose) {
			vec2 n = vec2(texelFetch(cg_lookup,ivec2(j,4),0).y,-texelFetch(cg_lookup,ivec2(j,4),0).x);
			if(n.x < -0.0001) { n *= -1.0; }
			float delay = clamp(dot(p-texelFetch(cg_lookup,ivec2(j,3),0).xy,texelFetch(cg_lookup,ivec2(j,4),0).xy)*texelFetch(cg_lookup,ivec2(j,3),0).z,-1.0,1.0);
			hair = n*f*(1.65*cg_gesture[i].y*(1.0+delay*0.28)-0.34*cg_pulse[i].z);
			loose = f;
		}
	}
	if(weights.x+weights.y+weights.z+loose<=0.00001) { return vec2(0.0); }
	for(int j=b.x; j<b.y; j++) {
		weights.w = max(weights.w,field_at(p,j));
	}
	float free_weight = 1.0-weights.w;
	for(int j=b.y; j<b.z; j++) {
		free_weight *= smoothstep(texelFetch(cg_lookup,ivec2(j,3),0).z,texelFetch(cg_lookup,ivec2(j,3),0).z+texelFetch(cg_lookup,ivec2(j,3),0).w,dot(p,texelFetch(cg_lookup,ivec2(j,3),0).xy));
	}
	float h = weights.x;
	float sleeve = weights.z*(1.0-h);
	float coat = weights.y*(1.0-h)*(1.0-weights.z);
	vec2 arm = p-texelFetch(cg_lookup,ivec2(i,0),0).xy;
	vec2 up = texelFetch(cg_lookup,ivec2(i,0),0).zw;
	vec2 side = vec2(-up.y,up.x);
	float bias = texelFetch(cg_lookup,ivec2(i,2),0).w;
	float roll = cg_gesture[i].x;
	float spread = clamp(dot(arm,side)/133.0,-1.,1.);
	vec4 breath = cg_pulse[i];
	vec2 lift = (up*(3.52+bias*spread)+side*(spread*1.02))*breath.x;
	vec2 neck = (up*2.65+side*.78*bias)*breath.y;
	neck += sin(roll)*vec2(-arm.y,arm.x)+(cos(roll)-1.)*arm;
	vec2 hand = (up*1.86+side*.27*bias)*breath.z;
	vec2 swing = (-side*1.7-up*1.10)*breath.w;
	vec2 body = lift*coat+neck*h+hand*sleeve+swing*(h+.73*coat+.52*sleeve);
	return free_weight*cg_gesture[i].z*(body+hair);
}
void vertex() {
	vec2 p = cg_sheet.xy + UV*cg_sheet.zw;
	vec2 motion = vec2(0.);
	for(int i=0; i<cg_cast_size; i++) {
		motion += actor_at(p,i);
	}
	vec2 edge = min(UV,1.-UV)*cg_sheet.zw;
	motion *= smoothstep(vec2(0.),vec2(63.,65.),edge);
	motion *= 0.15;
	VERTEX += motion / cg_sheet.zw;
	cg_affected = min(1.,length(motion)*.82);
}
vec4 contour_at(float x, int i) {
	vec4 b = texelFetch(cg_lookup,ivec2(i,6),0);
	float pct = clamp((x-b.x)/(b.y-b.x),0.,1.)*16.;
	int ix = min(int(pct),15);
	float within = pct-float(ix);
	if (true) {
		int n = i*4;
		if(x>=texelFetch(cg_lookup,ivec2(n+2,13),0).x) { n+=2; }
		if(x>=texelFetch(cg_lookup,ivec2(n+1,13),0).x) { n++; }
		vec4 part = texelFetch(cg_lookup,ivec2(n,13),0);
		int j = x>=part.z ? 2 : 0;
		if(x>=part[j+1]) { j++; }
		ix = (n-4*i)*4+j;
		float upper = b.y;
		if(j<3) { upper = part[j+1]; }
		else if(ix<15) { upper = texelFetch(cg_lookup,ivec2(n+1,13),0).x; }
		within = clamp((x-part[j])/max(.001,upper-part[j]),0.,1.);
	}
	return mix(texelFetch(cg_lookup,ivec2(17*i+ix,12),0),texelFetch(cg_lookup,ivec2(17*i+ix+1,12),0),within);
}
vec3 nearby_ink(sampler2D plate, vec2 p, int i) {
	vec2 u = texelFetch(cg_lookup,ivec2(i,5),0).zw;
	vec2 page = (u*p.x + vec2(-u.y,u.x)*p.y)/max(.0001,dot(u,u));
	vec2 uv = (texelFetch(cg_lookup,ivec2(i,5),0).xy+page/texelFetch(cg_lookup,ivec2(i,7),0).xy-cg_sheet.xy)/cg_sheet.zw;
	return textureLod(plate,uv,0.).rgb;
}
vec4 tone_point(sampler2D plate, float x, float v, float w, vec3 skin, int i) {
    vec3 sample_rgb = nearby_ink(plate,vec2(x,v),i);
    float quality = 1.-smoothstep(.075,.215,distance(sample_rgb,skin));
    quality *= 1.-smoothstep(.17,.33,abs((sample_rgb.r-sample_rgb.b)-(skin.r-skin.b)));
    return vec4(sample_rgb,1.)*(quality*w);
}
vec3 cheek_surface(sampler2D plate, vec3 base_col, vec2 point, vec4 curve, float width, int i) {
    vec4 b = texelFetch(cg_lookup,ivec2(i,6),0);
    float u = clamp((point.x-b.x)/(b.y-b.x),0.,1.);
    vec4 sum_tones = vec4(base_col,1.)*.36;
    for(int j=0; j<cg_steps; j++) {
        float t = .12+.19*float(j);
        float x = mix(b.x,b.y,t);
        float y = contour_at(x,i).z+3.15+.185*width;
        float d = abs(t-u);
        float f = 1.-smoothstep(.0,.51,d);
        sum_tones += tone_point(plate,x,y,f,base_col,i);
    }
    vec3 below = sum_tones.rgb/max(.001,sum_tones.a);
    vec4 lateral = vec4(base_col,1.)*.38;
    float bias = smoothstep(.08,.92,u);
    lateral += tone_point(plate,b.x-.68*width,mix((curve.x+curve.z)*.5,point.y,.36),1.-bias,base_col,i);
    lateral += tone_point(plate,b.y+.68*width,mix((curve.x+curve.z)*.5,point.y,.36),bias,base_col,i);
    float y01 = smoothstep(curve.x-.3*width,curve.z,point.y);
    vec3 colour = mix(lateral.rgb/max(.001,lateral.a),below,.19+.81*y01);
    float wing_d = min(point.x-b.x,b.y-point.x);
    if(wing_d<2.62*width) {
        float anchor = u<.5 ? b.x-.49*width : b.y+.49*width;
        vec4 side_tint = vec4(colour,1.)*.13;
        side_tint += tone_point(plate,anchor,point.y,.55,colour,i);
        side_tint += tone_point(plate,anchor,point.y-.41*width,.25,colour,i);
        side_tint += tone_point(plate,anchor,point.y+.41*width,.25,colour,i);
        vec3 rim_col = side_tint.rgb/max(.001,side_tint.a);
        colour = mix(colour,rim_col,1.-smoothstep(-.2*width,2.62*width,wing_d));
    }
    return colour;
}
float edge_value(float y, vec4 lower_points, vec4 upper_points) {
    vec2 a=lower_points.xy;
    vec2 b=lower_points.zw;
    if (y>b.x && upper_points.x>b.x) {
        a=b;
        b=upper_points.xy;
    }
    if (y>b.x && upper_points.z>b.x) {
        a=b;
        b=upper_points.zw;
    }
    return mix(a.y,b.y,clamp((y-a.x)/max(.001,b.x-a.x),0.,1.));
}
float corner_profile(vec2 pt, int i) {
    vec4 rule=texelFetch(cg_lookup,ivec2(i,14),0);
    float mask=1.;
    if(rule.y>.5) {
        float left_bound=edge_value(pt.y,texelFetch(cg_lookup,ivec2(4*i,15),0),texelFetch(cg_lookup,ivec2(4*i+1,15),0));
        mask*=smoothstep(left_bound-1.23,left_bound+.67,pt.x);
    }
    if(rule.z>.5) {
        float right_bound=edge_value(pt.y,texelFetch(cg_lookup,ivec2(4*i+2,15),0),texelFetch(cg_lookup,ivec2(4*i+3,15),0));
        mask*=1.-smoothstep(right_bound-.74,right_bound+1.23,pt.x);
    }
    if(rule.w>.0) {
        vec4 ends_a = texelFetch(cg_lookup,ivec2(2*i,16),0);
        vec4 ends_b = texelFetch(cg_lookup,ivec2(2*i+1,16),0);
        float brow_y = edge_value(pt.x,ends_a,ends_b);
        float taper = smoothstep(ends_a.x-.9,ends_a.x+.4,pt.x)*(1.-smoothstep(ends_b.z-.4,ends_b.z+.9,pt.x));
        mask *= 1.-taper*(1.-smoothstep(rule.w-.52,rule.w+.74,abs(pt.y-brow_y)));
    }
    return mask;
}
vec3 finish_fringe(sampler2D plate, vec3 skin, vec2 pt, vec4 curve, float width, int i) {
	float root = pt.y-curve.x;
	if (root>width*3.8 || root<-.65*width) { return skin; }
	int count = int(texelFetch(cg_lookup,ivec2(i,7),0).z);
	for (int j=0; j<count; j++) {
		vec4 knot = texelFetch(cg_lookup,ivec2(5*i+j,9),0);
		float extent = min(knot.w*.82,1.58*width);
		vec2 eye_home=texelFetch(cg_lookup,ivec2(i,5),0).xy;
        bool outer_lock=abs(knot.x-47.48)<.06 && abs(knot.y-77.52)<.06
            && abs(knot.z-77.52)<.06 && abs(knot.w-32.856)<.06
            && distance(eye_home,vec2(246.,195.))<.05;
        float strand_depth=root;
        if(outer_lock) {
            float root_chord=mix(-31.65,-7.47,clamp((pt.x-knot.x)/(knot.y-knot.x),0.,1.));
            strand_depth=pt.y-root_chord;
        }
        float t = clamp((strand_depth+.045*width)/max(.5,extent),0.,1.);
		if(t>=1.) { continue; }
		vec2 span = mix(knot.xy,vec2(knot.z),t*(.93+.07*t));
		float rim = min(pt.x-span.x,span.y-pt.x);
		if(rim<-.85) { continue; }
		float u = clamp((pt.x-span.x)/max(1.,span.y-span.x),0.,1.);
		float sx = mix(knot.x,knot.y,mix(u,.5,.19*t));
		if(outer_lock) { sx=clamp(pt.x,knot.x,knot.y); }
        float top = contour_at(sx,i).x;
		vec3 pigment = nearby_ink(plate,vec2(sx,top-.27*width),i);
		vec3 dye = texelFetch(cg_lookup,ivec2(5*i+j,10),0).rgb;
		vec3 tone = mix(pigment,dye,t*.33*step(.001,dot(dye,dye)));
		if(outer_lock) { tone=mix(tone,dye,.72*smoothstep(.02,.83,t)); }
        tone *= 1.-.074*(1.-smoothstep(.0,1.25,rim));
		float f = smoothstep(-1.1,.84,rim)*(1.-smoothstep(.67,1.,t));
		skin = mix(skin,tone,f);
	}
	return skin;
}
float cg_brush_home(vec4 home, float u) {
    float z=1.-u;
    return dot(home,vec4(z*z*z,3.*z*z*u,3.*z*u*u,u*u*u));
}
float cg_ink_width(int eye, int index) {
    int pos=clamp(index,0,8)+3;
    return texelFetch(cg_lookup,ivec2(eye*3+pos/4,19),0)[pos%4];
}
float cg_pressure(int eye, float u) {
    float xx=clamp(u*8.,0.,8.);
    int ix=min(7,int(xx));
    float t=xx-float(ix);
    float a=cg_ink_width(eye,ix-1);
    float b=cg_ink_width(eye,ix);
    float c=cg_ink_width(eye,ix+1);
    float d=cg_ink_width(eye,ix+2);
    float nib=b+.5*t*(c-a+t*(2.*a-5.*b+4.*c-d+t*(3.*(b-c)+d-a)));
    return clamp(nib,min(b,c),max(b,c));
}
vec3 finish_eye(sampler2D plate, vec3 source, vec2 p, int i, float shut) {
	vec4 b = texelFetch(cg_lookup,ivec2(i,6),0);
	vec2 diff = (p-texelFetch(cg_lookup,ivec2(i,5),0).xy)*texelFetch(cg_lookup,ivec2(i,7),0).xy;
	vec2 axis = texelFetch(cg_lookup,ivec2(i,5),0).zw;
	vec2 point = vec2(dot(diff,axis),dot(diff,vec2(-axis.y,axis.x)));
	
    // Identity and coordinates are in the original calibrated eye chart.
    // Heal only the stationary, very thin remainder outside the moving lid.
    vec2 home_xy=texelFetch(cg_lookup,ivec2(i,5),0).xy;
    float remnant=0.;
    vec3 tint=texelFetch(cg_lookup,ivec2(i,11),0).rgb;

    if(distance(home_xy,vec2(221.5,158.5))<.06 && abs(b.x+44.)<.06 && abs(b.y-45.)<.06) {
        // HIY14, eye 2. Leave the painted lock above the inner corner in place.
        float t=clamp((diff.y-1.)/21.,0.,1.);
        float rim_x=-43.25-8.*t+11.1*t*t;
        float arc=1.-smoothstep(3.45,5.7,abs(diff.x-rim_x));
        arc*=smoothstep(-.6,3.2,diff.y)*(1.-smoothstep(20.2,23.1,diff.y));
        float speck=1.-smoothstep(2.2,4.6,length(diff-vec2(-15.6,44.1)));
        remnant=max(arc,speck);
        tint=mix(nearby_ink(plate,vec2(-39.,17.),i),nearby_ink(plate,vec2(-34.,41.),i),speck);
    }
    if(distance(home_xy,vec2(470.32058,151.03448))<.07 && abs(b.x+142.)<.06 && abs(b.y-137.2)<.06) {
        // HIY71, eye 2. Only a bright antialias halo and the separate canthus.
        float h=point.y-contour_at(point.x,i).x;
        float inner=smoothstep(-151.,-143.,point.x)*(1.-smoothstep(-123.,-104.,point.x));
        float pale=smoothstep(.895,.944,source.g)*smoothstep(.953,.998,source.r);
        float rim=smoothstep(-10.,-5.8,h)*(1.-smoothstep(.3,4.,h));
        float outer=smoothstep(-117.,-99.,point.x)*(1.-smoothstep(133.,137.,point.x));
        remnant=rim*max(inner,pale*outer);
        tint+=vec3(0.,.004,.010);
    }

    if(remnant>0.) {
        source=mix(source,tint,remnant*smoothstep(.069,.247,shut));
    }
    float u = (point.x-b.x)/(b.y-b.x);
	float border = clamp(b.z*.23,1.1,3.8);
    vec2 wing_pad = texelFetch(cg_lookup,ivec2(i,17),0).xy;
	if(point.x<b.x-border-wing_pad.x || point.x>b.y+border+wing_pad.y) { return source; }
	vec4 curve = contour_at(point.x,i);
	float y = point.y;
	float wing = abs(2.*u-1.);
	float weight = b.z;
	int finish_code=1;
    float start_center=(curve.x+curve.y)*.5;
    float open_depth=curve.y-curve.x;
    float center = mix(start_center,curve.w,shut);
    float inner_bound=curve.z;
	float extra_edge = (.84*weight+1.6)*(1.-smoothstep(.65,.96,wing));
    if(y<min(curve.x,center-weight)-border || y>max(inner_bound,center+weight)+border+extra_edge) { return source; }
	float side = smoothstep(b.x-border-wing_pad.x,b.x+.3-wing_pad.x,point.x)*(1.-smoothstep(b.y-.3+wing_pad.y,b.y+border+wing_pad.y,point.x));
	float width = mix(open_depth,weight*(1.-.35*wing*wing),shut);
	width *= (1.-smoothstep(.82,1.04,wing));
	float aa = clamp(weight*.09,.70,1.65);
	// Keep the skin/iris seam inside the opaque core, even on an oblique face.
    float core_aa=min(aa,max(.24,width*.27));
    float top = 1.-smoothstep(center-core_aa,center+core_aa,y);
	float base = mix(curve.z,curve.w,smoothstep(.52,.96,shut));
	vec4 bristle=vec4(0.);
    float lower_contour=0.;
    vec4 slit=texelFetch(cg_lookup,ivec2(i,18),0);
    bool tracked=slit.z<0.;
    slit.z=abs(slit.z);
    float bottom = smoothstep(.55,.81,shut)*smoothstep(base-aa,base+aa,y);
    if(shut>.5 && shut<1.) {
        float flank=smoothstep(.38,.94,wing);
        float progress=smoothstep(.502,.866-.038*flank,shut);
        float feather=clamp(aa*1.12,.78,1.77);
        float edge = curve.z+border+feather+extra_edge;
        float meet = center-.85*feather;
        float distance_down=max(0.,edge-center);
        float curve_in=flank*progress*(1.-progress)*.44*distance_down;
        float moving=mix(edge,meet,progress)-curve_in;
        if (slit.z>0. && shut<.866) {
            float dx_arc=clamp((point.x-slit.x)/slit.y,-1.,1.);
            float arch=max(0.,1.-dx_arc*dx_arc);
            float profile=arch*sqrt(arch);
            float closing=smoothstep(.49,.836,shut);
            float rise=smoothstep(.614,.705,shut)*(1.-smoothstep(.82,.866,shut));
            float lip=center+.46*width+slit.z*profile*(1.-closing);
            lip-=feather*(.64+2.1*smoothstep(.73,.808,shut));
            moving=mix(moving,lip,rise);
            float clearance=moving-center-.46*width;
            float nib=1.-smoothstep(.22*aa,1.03*aa,abs(y-moving));
            lower_contour=.77*nib*rise*smoothstep(.11,.61,arch)*smoothstep(1.7*aa,4.2*aa,clearance);
        }
        bottom=smoothstep(moving-feather,moving+feather,y);
        if(shut>.85) { bottom=max(bottom,smoothstep(.85,.868,shut)); }
    }
    if (tracked && shut>.065 && shut<.87) {
        float local_s=clamp((point.x-slit.x)/slit.y,-1.,1.);
        float cap=max(0.,1.-local_s*local_s);
        float cap_profile=cap*(.79+.21*sqrt(cap));
        float inner=center+.475*width;
        float feather=clamp(aa*1.12,.78,1.77);
        float available=1.73*slit.z*(1.-smoothstep(.0,.923,shut));
        available*=1.-smoothstep(.655,.795,shut);
        float recess=smoothstep(.651,.795,shut)*2.1*feather;
        float moving_lip=inner+available*cap_profile-recess;
        float outer=1.-smoothstep(.07,.73,cap);
        float enter=smoothstep(.107-.03*outer,.467-.04*outer,shut);
        float arc_lip=mix(curve.z,min(curve.z,moving_lip),enter);
        
        float clearance=arc_lip-inner;
        float begins=smoothstep(.070,.253,shut);
        bottom=begins*smoothstep(arc_lip-feather,arc_lip+feather,y);
        if(shut>.842) { bottom=max(bottom,smoothstep(.842,.867,shut)); }
        float taper=smoothstep(.05,.48,cap)*smoothstep(1.3*aa,3.9*aa,clearance);
        float nib=1.-smoothstep(.17*aa,1.03*aa,abs(y-arc_lip));
        float enter_crease=smoothstep(.18,.404,shut);
        float p_width=cg_pressure(i,u)*weight;
        float narrow=1.-.962*smoothstep(.179,.755,shut);
        float pen_width=min(max(1.1*aa,p_width*narrow),.44*max(0.,clearance));
        
        float depth=arc_lip-y;
        float top_ink=smoothstep(-aa,.54*aa,depth);
        float foot_ink=1.-smoothstep(pen_width-.62*aa,pen_width+aa,depth);
        float tail_pressure=mix(.23,.91,smoothstep(.0,.61,p_width/max(.01,weight)));
        float rim=top_ink*foot_ink*tail_pressure;
        float fine_pen=rim*(1.-smoothstep(.51,.70,shut));
        lower_contour=fine_pen*enter_crease*taper;
        vec4 span_ink=texelFetch(cg_lookup,ivec2(2*i,20),0);
        if(span_ink.z>0. && shut>(span_ink.w<0. ? .113:.154) && shut<.72) {
            vec4 home=texelFetch(cg_lookup,ivec2(2*i+1,20),0);
            float root_mode=floor(abs(span_ink.w));
            bool pointed_end=root_mode>0.;
            bool first_end=root_mode==2.;
            if (pointed_end) {span_ink.w-=sign(span_ink.w)*root_mode;}
            bool nasal=span_ink.w<0.;
            float phase=smoothstep(nasal ? .113:.154,nasal ? .176:.300,shut)*(1.-smoothstep(.515,.718,shut));
            float radial=nasal?smoothstep(.052,.775,shut):smoothstep(.17,.72,shut);
            if (root_mode==4.) {
                phase=smoothstep(.211,.332,shut)*(1.-smoothstep(.515,.718,shut));
            }
            float span_size=span_ink.y-span_ink.x;
            float x0=(point.x-span_ink.x)/span_size;
            float z=.5+(x0-.5)/(1.-(nasal ? .082:span_ink.w)*radial);
            float gate=smoothstep(-.025,.035,z)*(1.-smoothstep(.965,1.025,z));
            float at_rest=cg_brush_home(home,clamp(x0,0.,1.));
            float v=clamp(z,0.,1.);
            float orig=cg_brush_home(home,v);
            float unit=span_ink.z;
            float lift=max(0.,at_rest-arc_lip);
            float curl=0.;
            if(nasal) {
                float trail=1.-smoothstep(.05,.44,x0);
                float advance=smoothstep(.017,.684,shut);
                float distance_tip=-span_ink.w*slit.z*advance;
                float support=trail*smoothstep(.106,.18,shut)*(1.-smoothstep(.475,.727,shut));
                float reach_tip=max(0.,at_rest-inner-.63*aa);
                lift=mix(lift,min(distance_tip,reach_tip),support);
                clearance=max(clearance,at_rest-lift-inner);
                curl=1.6*support;
            }
            float scale_y=1.-(nasal ? .73:.80)*radial;
            float rise_from_edge=.11*unit*radial;
            float foot=at_rest-lift-rise_from_edge+curl;
            float offset=(y-foot)/scale_y;
            float begin=foot-scale_y*unit;
            float space=begin-inner;
            float tips=smoothstep(-.06,.012,x0)*(1.-smoothstep(.987,1.06,x0));
            float edge_slide=phase*tips*smoothstep(-1.7*aa,2.5*aa,clearance);
            if (pointed_end) {
                float depth_from_tip=root_mode==4. ? min(z,1.-z) : (first_end ? z : 1.-z);
                float join_width=clamp(1.55*unit/span_size,.145,.325);
                float strand_width=smoothstep(.012,join_width,depth_from_tip);
                float contact=gate*strand_width;
                begin=mix(arc_lip,begin,contact);
                edge_slide*=gate*smoothstep(-.012,.102,depth_from_tip);
                gate*=smoothstep(-.013,.058,depth_from_tip);
            }
            float seal=smoothstep(begin-1.14*aa,begin+.84*aa,y);
            if(gate>.001 && offset> -1.70*unit && offset<.74*unit) {
                vec2 fetch=vec2(span_ink.x+v*span_size,orig+offset);
                vec3 brush_source=nearby_ink(plate,fetch,i);
                float stroke=dot(brush_source,vec3(.39,.47,.14));
                float deep=1.-smoothstep(.36,.695,stroke);
                float longitudinal=smoothstep(-1.62*unit,-.935*unit,offset)*(1.-smoothstep(.26*unit,.71*unit,offset));
                float overlap=smoothstep(-1.12*aa,.93*aa,y-inner);
                bristle=vec4(brush_source,phase*gate*longitudinal*deep*overlap);
                if (root_mode==4. && shut>.211 && shut<.332) {
                    float occupancy=clamp(gate*longitudinal*deep*overlap,0.,1.);
                    float remainder=max(1.-phase*occupancy,1e-5);
                    edge_slide*=(1.-occupancy)/remainder;
                }
            }
            bottom=mix(bottom,seal,edge_slide);
            lower_contour*=1.-edge_slide;
        }
    }
    // The uncovered iris always samples its original UV. Only lash ink travels.
    float cover = max(top,bottom);
	cover = max(cover,smoothstep(.86,.96,shut));
	float faded = smoothstep(curve.x-border,curve.x,y)*(1.-smoothstep(inner_bound+extra_edge*.11,inner_bound+border+extra_edge,y));
	int style = 0;
	vec3 skin = texelFetch(cg_lookup,ivec2(i,11),0).rgb+texelFetch(cg_lookup,ivec2(i,8),0).rgb*(smoothstep(.05,.95,u)*2.-1.);
	if (true) {
        if (true) {
            skin = cheek_surface(plate,skin,point,curve,weight,i);
        }
        float same = 1.-smoothstep(.022,.12,distance(skin,source));
        float chroma = skin.r-skin.b;
        same *= smoothstep(.16,.68,(source.r-source.b)/max(.026,chroma));
        float depth = (point.y-curve.x)/max(1.,curve.z-curve.x);
        float lip = smoothstep(.54,.95,wing)*smoothstep(.01,.38,depth);
        if(y>curve.z+border*.96) {
            float neighbour = 1.-smoothstep(.18,.45,distance(source,skin));
            faded *= neighbour;
        }
        skin = mix(skin,source,same*lip);
        		if (texelFetch(cg_lookup,ivec2(i,7),0).z>.5) {
			skin = finish_fringe(plate,skin,point,curve,weight,i);
		}
	}
    float crease = 0.;
    skin *= vec3(1.)-vec3(.021,.059,.044)*crease;
	    
        
    // The narrow canthus loses its original ink only once the new tip reaches it.
    float tip_release=smoothstep(.0,.075+.34*smoothstep(.75,.99,wing),shut);
    float strength = tip_release*side*corner_profile(point,i);
	vec3 out_rgb = mix(source,skin,cover*faded*strength);
    if (tracked && lower_contour>0.) {
        vec3 ink_at_rim=texelFetch(cg_lookup,ivec2(3*i,19),0).rgb;
        float opacity=lower_contour*strength*faded;
        out_rgb=mix(out_rgb,ink_at_rim,opacity);
    }
    if(bristle.a>0.) {
        out_rgb=mix(out_rgb,bristle.rgb,bristle.a*strength*faded);
    }
	if (!tracked && lower_contour>0.) {
        vec3 lower_ink=nearby_ink(plate,vec2(24.,99.),i);
        if (slit.z>0.) {
            vec4 sample_band=contour_at(slit.x,i);
            vec3 sampled=nearby_ink(plate,vec2(slit.x,mix(sample_band.x,sample_band.y,.62)),i);
            lower_ink=mix(skin*.41,sampled,1.-smoothstep(.30,.59,sampled.g));
        }
        out_rgb=mix(out_rgb,lower_ink,.77*lower_contour*strength*faded);
    }
    float lash = (1.-smoothstep(-aa,aa,abs(y-center)-width*.5))*(1.-smoothstep(.90,1.03,wing));
	vec3 ink = mix(vec3(.067,.035,.066),vec3(.28,.107,.086),smoothstep(.46,.98,wing));
    if (true) {
        float x_lid=clamp(point.x,b.x,b.y);
        float close=smoothstep(.08,.66,shut);
        float tip=smoothstep(.48,1.,wing);
        float lip=smoothstep(.4,.98,wing);
        float core=.5*width*(1.-.22*lip*close);
        float fine=(1.-smoothstep(-aa,aa,abs(y-center)-core))*(1.-smoothstep(.87,1.02,wing));
        float band_t=clamp(.54+.54*(y-center)/max(1.,width),.25,.81);
        vec3 line_colour=nearby_ink(plate,vec2(x_lid,mix(curve.x,curve.y,.56)),i);
        vec3 moving_detail=nearby_ink(plate,vec2(x_lid,mix(curve.x,curve.y,band_t)),i);
        line_colour+=.38*clamp(moving_detail-line_colour,vec3(-.044),vec3(.044));
        float confidence=1.-smoothstep(.26,.53,max(max(line_colour.r,line_colour.g),line_colour.b));
        vec3 pigment=mix(ink,line_colour,confidence*(.76-.15*close));
        float edge=(y-center)/max(.62,.5*weight);
        pigment*=1.+.13*tip*smoothstep(-.4,.84,edge);
        out_rgb=mix(out_rgb,pigment,mix(lash,fine,close)*strength*(1.-.11*tip));
    }
return out_rgb;
}
// Work in the same rotated chart that calibrated the source. iris_crop is in
// painting units so a cropped gallery and a wider story shot stay registered.
uniform int iris_slot = 0;
uniform int iris_fringe = 0;
uniform sampler2D iris_patch : source_color, filter_linear, repeat_disable;
uniform vec4 iris_crop = vec4(0.);

vec3 iris_local(sampler2D plate, vec3 source, vec2 p, int i, float shut) {
    vec4 b = texelFetch(cg_lookup,ivec2(i,6),0);
    vec4 chart = texelFetch(cg_lookup,ivec2(i,5),0);
    vec2 metric = texelFetch(cg_lookup,ivec2(i,7),0).xy;
    vec2 axis = chart.zw;
    vec2 diff = (p-chart.xy)*metric;
    vec2 point = vec2(dot(diff,axis),dot(diff,vec2(-axis.y,axis.x)));
    float weight = b.z;
    if(point.x<b.x-1.54*weight-3. || point.x>b.y+1.54*weight+3.) {return source;}
    vec4 curve=contour_at(point.x,i);
    float y=point.y;
    if(y<curve.x-2.0*weight-3. || y>max(curve.w,curve.z)+weight*1.94+4.) {return source;}
    vec2 uv=(p-iris_crop.xy)/iris_crop.zw;
    bool donor=iris_slot==491||iris_slot==492;
    if(uv.x<0. || uv.y<0. || uv.x>1. || uv.y>(donor?.5-1./float(textureSize(iris_patch,0).y):1.)) {return source;}
    vec4 pigment=textureLod(iris_patch,uv,0.);
    if(iris_slot==476 && i==1) {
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
    if(iris_slot==615 && i==1) {
        float sx=cg_sheet.z/800.;
        float art_x=(p.x-cg_sheet.x)/sx;
        float band=smoothstep(532.77,534.64,art_x)*(1.-smoothstep(538.95,540.28,art_x));
        band*=smoothstep(286.74,291.,p.y)*(1.-smoothstep(303.31,307.55,p.y));
        float along=311.35+.2*(p.y-296.);
        vec2 at=p+vec2(-.111*sx*(along-p.y),along-p.y);
        vec3 follow=textureLod(plate,(at-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        pigment.rgb=mix(pigment.rgb,follow,band);
        pigment.a=max(pigment.a,band);
    }

    if(pigment.a<.001) {return source;}

    float u=clamp((point.x-b.x)/(b.y-b.x),0.,1.);
    float x=2.*u-1.;
    float wing=abs(x);
    float arc=max(0.,1.-x*x);
    float outer=(i%2==0)? -x:x;
    float a=.5*(curve.x+curve.y);
    float w0=max(.28*weight,curve.y-curve.x);
    float h=max(weight,curve.z-curve.x);
    float aa=clamp(weight*.105,.68,1.72);
    float travel=smoothstep(.0,.89,shut);
    float depth=clamp((y-curve.x)/h,0.,1.);
    float width_swing=sin(3.14159265*shut);
    float tilt=(.21*outer-.13)*wing;
    float midpoint=contour_at(mix(b.x,b.y,.50),i).w;
    float left_height=contour_at(mix(b.x,b.y,.22),i).w;
    float right_height=contour_at(mix(b.x,b.y,.78),i).w;
    float pitch=(right_height-left_height)/1.12;
    float bent=(midpoint-.5*(left_height+right_height))/.3136;
    float bow=clamp(bent,.49*weight,2.7*weight);
    float goal=midpoint+clamp(pitch,-weight,weight)*x-bow*x*x;
    float meet=mix(curve.w,goal,.78)+weight*arc*(.34+tilt);
    float native_y=(iris_slot==491?49.:29.)+(i==0 ? -.093:.062)*point.x;
    native_y-=(i==0?.00098:.00135)*point.x*point.x;
    if(donor){meet=mix(meet,native_y,smoothstep(.31,.89,shut));}
    // The crown keeps its arch until the tarsus rolls over. The slanted side
    // tapers on a different schedule, avoiding a horizontal bar at mid-blink.
    float crown=arc*(.78+.19*outer)*weight;
    bool kob=iris_slot==546||iris_slot==547||iris_slot==550||iris_slot==552||iris_slot==575||iris_slot==576||iris_slot==1071;
    if(iris_slot==534&&i==1) {
        float rim=-30.+9.*x+11.*x*x;
        a=mix(a,rim,(1.-smoothstep(-.47,-.12,x))*smoothstep(.03,.18,shut));
    }
    if(kob) {
        // Five local samples soften an angular change where the original
        // rim meets the bangs. Do not move either temporal endpoint.
        float pitch_x=(b.y-b.x)*.074;
        vec4 ca=contour_at(max(b.x,point.x-pitch_x),i);
        vec4 cb=contour_at(min(b.y,point.x+pitch_x),i);
        vec4 cc=contour_at(max(b.x,point.x-pitch_x*1.73),i);
        vec4 cd=contour_at(min(b.y,point.x+pitch_x*1.73),i);
        vec4 sm=.18*curve+.25*(ca+cb)+.16*(cc+cd);
        a=mix(a,.5*(sm.x+sm.y),smoothstep(.02,.15,shut));
        if(iris_slot==552 && i==1) {
            float arch0=-36.+5.2*x+24.*x*x;
            a=mix(a,arch0,1.-smoothstep(.34,.68,wing));
        }
        aa*=1.23;
    }
    float center=mix(a,meet,shut)-crown*width_swing;
    float pressure=.92-.12*x*x+.12*outer+.135*sin(4.8*u+.6);
    float width=mix(w0,weight*pressure,travel);
    width*=1.-.48*smoothstep(.65,1.,wing);
    float radius=max(.23,.5*width);
    float taper_entry=1.;
    if(iris_slot==677 && i==1) {
        taper_entry=mix(1.,smoothstep(-.753,-.495,x),smoothstep(.08,.58,shut));
    }
    if(iris_slot==1089 || (iris_slot==999 && i==0)) {
        float ease=i==1?smoothstep(-.76,-.47,x):1.-smoothstep(.59,.862,x);
        taper_entry=mix(1.,ease,smoothstep(.16,.67,shut));
    }
    radius*=taper_entry;
    float top=1.-smoothstep(center-.69*aa,center+.69*aa,y);
    // Lift the lower rim continuously. Exposed sclera, pupil and highlights
    // remain on their original UV, including when reopening.
    vec4 slit=texelFetch(cg_lookup,ivec2(i,18),0);
    float t=(point.x-slit.x)/max(.001,slit.y);
    float bowl=max(0.,1.-t*t);
    if(slit.y<.01){bowl=arc;}
    float roll=smoothstep(.15,.87,shut);
    float native_floor=curve.z;
    if(iris_slot==615 && i==1) {
        float flank=clamp((x-.25)/.75,0.,1.);
        float guide_floor=weight*(4.44-3.27*pow(flank,1.47));
        native_floor=mix(native_floor,guide_floor,smoothstep(.11,.34,x)*smoothstep(.12,.295,shut));
    }
    float depth_at_rest=abs(slit.z);
    if(depth_at_rest<=.001) {depth_at_rest=.49*h;}
    float lower_angle=(.15-.19*x)*weight*arc;
    float clearance=1.9*depth_at_rest*pow(max(0.,1.-shut),1.12);
    clearance*=1.-smoothstep(.69,.878,shut);
    float arch=bowl*(.88+.12*sqrt(bowl));
    float opening=clearance*arch;
    float lower_path=center+radius+opening+lower_angle*(1.-roll);
    if(donor) {
        // The native closed stroke ends inside both open canthi. Narrow
        // the visible iris to match those endpoints as they slide inward.
        float aspect=(i==0?1.25:1.31);
        float slide=(i==0?.063:-.084)+(iris_slot==492?(i==0?.105:-.047):0.);
        float travel_x=(x-slide)*aspect;
        float pupil=max(.0,1.-travel_x*travel_x);
        float donor_floor=center+clearance*pupil+.52*weight;
        donor_floor-=smoothstep(.77,1.,abs(travel_x))*2.*weight;
        lower_path=mix(lower_path,donor_floor,smoothstep(.09,.34,shut));
    }
    float gap=lower_path-native_floor;
    float transition=donor?smoothstep(.13,.314,shut):smoothstep(.182,.445,shut);
    // In the first part of the stroke the lower lash remains attached to
    // its drawing. Then a smooth arc takes over, including the two corners.
    if(kob) {
        transition=smoothstep(.083,.331,shut);
        lower_path-=smoothstep(.65,.97,wing)*weight*.78;
    }
    if(iris_slot==654 || iris_slot==656) {
        // The S-shaped original rim crosses the oblique lock. At 32%
        // closure the dark open lower pen has already lifted clear of it.
        transition=smoothstep(.088,.305,shut);
        lower_path=min(lower_path,native_floor-1.48*weight);
        lower_path-=smoothstep(.74,.96,wing)*.54*weight;
    }
    float floor_y=mix(native_floor,lower_path,transition);
    floor_y-=smoothstep(.77,.89,shut)*(radius+aa);
    float bottom=smoothstep(.14,.31,shut)*smoothstep(floor_y-aa,floor_y+aa,y);
    if(iris_slot==195||iris_slot==196||iris_slot==197||iris_slot==201) {
        float gentle=max(.87,aa*1.37);
        float flick=smoothstep(floor_y-gentle,floor_y+gentle,y);
        bottom=smoothstep(.134,.284,shut)*flick;
    }
    float cover=max(max(top,bottom),smoothstep(.79,.90,shut));
    vec3 skin=pigment.rgb;
    // Lid relief is confined to the moving margin. The gradient and the
    // discontinuities of the painted shadow come from the original chart.
    float margin=(center-y)/max(weight,.01);
    float relief=smoothstep(.02,.52,shut)*smoothstep(.05,.27,depth)*arc;
    float fold=1.-smoothstep(.035,.195,abs(margin-1.11-.09*outer));
    float shade=1.-smoothstep(.15,1.28,abs(margin-.38));
    skin*=vec3(1.)-relief*(vec3(.007,.029,.022)*shade+vec3(.044,.126,.10)*fold);
    vec3 result=mix(source,skin,cover);
    float pen=max(0.,cg_pressure(i,u));
    float low_nib=max(.08*weight,min(.73,pen)*weight*(1.-.60*roll));
    float lower=(1.-smoothstep(.34*low_nib,.74*low_nib+aa,abs(y-floor_y+.32*low_nib)));
    if(iris_slot==195||iris_slot==196||iris_slot==197||iris_slot==201) {
        lower*=smoothstep(.12,.46,bowl);
    }
    lower*=smoothstep(.17,.39,shut)*(1.-smoothstep(.60,.83,shut));
    lower*=smoothstep(aa,2.8*aa,opening)*smoothstep(.02,.45,bowl);
    vec3 lower_color=texelFetch(cg_lookup,ivec2(3*i,19),0).rgb;
    if(dot(lower_color,lower_color)<.0001){lower_color=vec3(.22,.082,.064);}
    result=mix(result,lower_color,lower*(.28+.62*smoothstep(.0,.35,pen)));

    // Keep the actual upper-lash colour gradient. Only neighbouring samples
    // inside the measured band may influence the bristles, never the iris.
    float dx=clamp(point.x,b.x,b.y);
    float q=clamp((y-center)/max(1.,width),-.52,.52);
    vec3 stroke=nearby_ink(plate,vec2(dx,mix(curve.x,curve.y,.52+.34*q)),i);
    float anchor=mix(b.x,b.y,clamp(.50+.46*x,.14,.86));
    vec4 band=contour_at(anchor,i);
    vec3 middle=nearby_ink(plate,vec2(anchor,mix(band.x,band.y,.52)),i);
    float valid=1.-smoothstep(.27,.57,middle.g);
    vec4 near_a=contour_at(mix(b.x,b.y,.396),i);
    vec4 near_b=contour_at(mix(b.x,b.y,.616),i);
    vec3 ink_a=nearby_ink(plate,vec2(mix(b.x,b.y,.396),mix(near_a.x,near_a.y,.55)),i);
    vec3 ink_b=nearby_ink(plate,vec2(mix(b.x,b.y,.616),mix(near_b.x,near_b.y,.55)),i);
    vec3 guide=min(ink_a,ink_b);
    guide=mix(guide,lower_color*.68,smoothstep(.26,.47,guide.g));
    vec3 ink=mix(guide,middle,valid*(1.-smoothstep(.075,.24,distance(guide,middle)))*.64);
    float clean=1.-smoothstep(.16,.405,stroke.g);
    ink=mix(ink,stroke,clean*(.46-.19*travel)*(1.-smoothstep(.08,.29,distance(ink,stroke))));
    ink=max(ink,lower_color*.26);
    float sweep=smoothstep(.48,.97,wing);
    vec3 rust=mix(lower_color,vec3(.42,.205,.17),.48);
    ink=mix(ink,rust,sweep*(.65+.19*outer));
    float root=1.-smoothstep(.80,1.01,wing);
    if(kob) {root=1.-smoothstep(.737,.978,wing);}
    if(iris_slot==677&&i==1) {root*=smoothstep(-.723,-.63,x);}
    if(iris_slot==1089||iris_slot==999) {root*=smoothstep(.00,.30,taper_entry);}
    if(iris_slot==534&&i==1) {root*=smoothstep(-.74,-.28,x);}
    if(iris_slot==1095) {root*=1.-smoothstep(.65,.88,x);}
    float ink_edge=abs(y-center)-radius;
    float core=(1.-smoothstep(-aa,aa,ink_edge))*root;
    // Several fine, tapered filaments terminate the wide brush. Each is
    // attached to its own side of the moving curve.
    float ends=0.;
    float z=(1.-wing)*.5*(b.y-b.x)/weight;
    float height=(y-center)/weight;
    float tip_fade=clamp(.5+.4*outer,.15,.91);
    if(iris_slot==1089||iris_slot==999||iris_slot==677) {tip_fade*=taper_entry;}
    if(kob) {tip_fade*=.53;}
    if(iris_slot==677||iris_slot==534||iris_slot==1095) {tip_fade*=root;}
    for(int f=0; f<4; f++) {
        float n=float(f);
        float along=(z-.11-.24*n)/.91;
        float taper=smoothstep(.0,.87,along)*(1.-smoothstep(.68,1.28,along));
        float stem=height-(.76-.42*along-.075*n)*(.82+.18*outer);
        float fibre=1.-smoothstep(.055*taper,.11*taper+aa/weight,abs(stem));
        ends=max(ends,fibre*taper);
    }
    float reflect=1.-smoothstep(.044,.147,length(vec2((x+.213)*1.4,q*.7)));
    reflect+=1.-smoothstep(.035,.123,length(vec2((x-.325)*1.5,q*.72)));
    float gloss=smoothstep(.23,.94,shut)*mix(.37,.71,smoothstep(6.,17.,weight));
    ink=mix(ink,min(vec3(1.),skin+.17),reflect*gloss);
    result=mix(result,ink,max(core,ends*tip_fade*travel));
    if(donor) {
        // HIY13B supplies the original closing brush, ink reflections and
        // crease. Register that tiny region to the moving margin.
        vec2 shift=(native_y-center)*vec2(-axis.y,axis.x)/max(.00001,dot(axis,axis))/metric;
        vec2 donor_uv=uv+shift/iris_crop.zw+vec2(0.,.5);
        vec4 painted=textureLod(iris_patch,donor_uv,0.);
        float brush=step(.232,shut);
        float replace=brush;
        float underneath=smoothstep(-.20*weight,.34*weight,y-center);
        // The only highlights surrounded by ink are the original two
        // glints. Restrict their mask to their donor-space footprints.
        vec2 src_xy=((p+shift)-vec2(100.,0.))/vec2(.75,1.);
        vec2 s1=i==0?vec2(265.4,292.7):vec2(431.4,263.7);
        vec2 s2=i==0?vec2(290.2,286.1):vec2(462.,261.7);
        float d1=length((src_xy-s1)/vec2(6.9,4.4));
        float d2=length((src_xy-s2)/vec2(6.1,4.4));
        float gleam=1.-smoothstep(.7,1.08,min(d1,d2));
        float nib=max(gleam,1.-smoothstep(.21,.51,painted.g));
        float lower_fringe=1.-underneath*(1.-nib);
        painted.a*=mix(lower_fringe,1.,smoothstep(.744,.854,shut));
        // Match the translated brush in its own alpha. Eliminate the
        // procedural line behind the reflected ink before contact.
        float edge_side=abs(x-(i==0?.061:-.078));
        float seal=smoothstep(.63,.785,edge_side)*smoothstep(.16,.335,shut);
        vec3 ground=mix(source,pigment.rgb,max(seal,max(top,bottom)));
        ground=mix(ground,pigment.rgb,smoothstep(.735,.86,shut));
        result=mix(result,ground,replace);
        result=mix(result,painted.rgb,painted.a*brush);
    }
    if(iris_slot==999) {
        // Original tear glints stay in front of the moving lid.
        vec2 drop=p-(i==0?vec2(222.,348.):vec2(483.,244.));
        vec2 drop_axis=i==0?vec2(.70,-.714):vec2(.962,-.272);
        vec2 drop_radius=i==0?vec2(24.3,12.9):vec2(24.7,12.5);
        vec2 qdrop=vec2(dot(drop,drop_axis),dot(drop,vec2(-drop_axis.y,drop_axis.x)))/drop_radius;
        float wet=1.-smoothstep(.83,1.07,length(qdrop));
        vec2 sparkle=p-(i==0?vec2(237.,334.):vec2(468.,239.));
        float flare=1.-smoothstep(.72,1.18,length(sparkle/vec2(7.4,6.5)));
        float alpha=max(wet,flare)*smoothstep(.32,.88,min(source.r,source.g));
        result=mix(result,source,alpha);
        if(i==0) {
            // Where the pink lid takes the place of the dark pupil, carry
            // the translucent rim of the original drop through its centre.
            vec2 tear_rim=p-vec2(231.1,332.7);
            vec2 drop_uv=(p+vec2(-1.2,5.)-cg_sheet.xy)/cg_sheet.zw;
            vec3 water=textureLod(plate,drop_uv,0.).rgb;
            float falloff=1.-smoothstep(.66,1.12,length(tear_rim/vec2(6.3,5.5)));
            falloff*=smoothstep(.48,.76,shut)*smoothstep(.68,.88,water.g);
            result=mix(result,max(result,water),falloff*.96);
        }
    }
    if(!donor) {
        // Project the overhanging locks in front of the moving upper
        // stroke, including its very first narrow step.
        float fringe=1.-smoothstep(.45,.735,max(pigment.r,pigment.g));
        float front=fringe*(1.-smoothstep(.30,.72,depth));
        if(iris_fringe>0||iris_slot==576||iris_slot==1071) {
            front=1.-smoothstep(.24,.60,pigment.r);
        }
        float at_lash=1.-smoothstep(.14,.75,ink_edge/aa);
        vec3 bridge=mix(pigment.rgb,min(pigment.rgb,result),at_lash*(1.-smoothstep(.51,.93,front)));
        bool overlap=kob||iris_slot==195||iris_slot==196||iris_slot==197||iris_slot==201||iris_slot==464||iris_slot==537||iris_slot==469||iris_slot==470||iris_slot==476||iris_slot==477;
        if(overlap) {
            // A lock only appears below the brush after the brush has
            // travelled past it. Do not draw the antialiasing halo twice.
            float trail=1.-smoothstep(-.24,.30,(y-center)/weight);
            front*=mix(trail,1.,smoothstep(.18,.43,shut));
            float veil=smoothstep(.12,.38,shut);
            float contact=1.-smoothstep(.14,1.5,ink_edge/aa);
            bridge=mix(bridge,min(pigment.rgb,result),contact*(1.-veil));
        }
        if(((iris_slot==195||iris_slot==196||iris_slot==197) && i==2) ||
                ((iris_slot==779||iris_slot==459||iris_slot==460) && i==1)) {
            float pressure_edge=smoothstep(.135,.373,pigment.r)*(1.-smoothstep(.57,.81,pigment.r));
            float touch=(1.-smoothstep(-.27,1.34,ink_edge/aa))*(1.-smoothstep(.26,.57,shut));
            bridge=mix(bridge,min(bridge,ink+vec3(.062)),pressure_edge*touch*.93);
        }
        if(iris_slot==797 && i==1) {
            float pressure_edge=smoothstep(.135,.373,pigment.r)*(1.-smoothstep(.57,.81,pigment.r));
            float touch=(1.-smoothstep(-.27,1.34,ink_edge/aa))*(1.-smoothstep(.26,.57,shut));
            bridge=mix(bridge,min(bridge,ink+vec3(.062)),pressure_edge*touch*.93);
        }
        result=mix(result,bridge,front);
    }
    // Tighten the last fibers against steeply sloped side locks. The
    // brush must disappear behind the hair even at the fully closed angle.
    if(i==1 && (iris_slot==1085||iris_slot==1088||iris_slot==1089||iris_slot==615||iris_slot==618||iris_slot==652||iris_slot==653||iris_slot==654||iris_slot==656||iris_slot==670||iris_slot==672)) {
        float lock=(1.-smoothstep(.55,.79,pigment.r))*smoothstep(.43,.74,x);
        result=mix(result,pigment.rgb,lock*smoothstep(.0,.125,shut));
    }
    if(iris_slot==654||iris_slot==656) {
        vec2 art=(p-vec2(100.,0.))/vec2(.75,1.);
        // Preserve the complete tapered foreground, including the near-
        // white strip of reflected light just inside the blue braid.
        float boundary=583.7-(art.y-320.)*.405;
        float sideguard=i==1?smoothstep(-1.,1.,art.x-boundary):1.-smoothstep(362.,364.5,art.x);
        result=mix(result,pigment.rgb,sideguard*smoothstep(.0,.085,shut));
    }
    float same=1.-smoothstep(.009,.06,distance(source,pigment.rgb));
    float below=smoothstep(.28,.66,(y-center)/max(1.,weight));
    // These five patches already contain the painted blush down to the
    // outer edge. Mixing in the open drawing would reintroduce old nibs.
    bool baked_cheek=iris_slot==546||iris_slot==547||iris_slot==550||iris_slot==552||iris_slot==1071;
    // Keep the open lash halo off the painted cheek.
    if(iris_slot==176||iris_slot==184||iris_slot==190||iris_slot==193||iris_slot==195||iris_slot==196||iris_slot==197||iris_slot==198||iris_slot==200||iris_slot==201||iris_slot==469||iris_slot==470||iris_slot==476||iris_slot==487||iris_slot==489||iris_slot==575||iris_slot==576||iris_slot==615||iris_slot==662||iris_slot==677||iris_slot==797||iris_slot==798||iris_slot==892||iris_slot==964||iris_slot==965||iris_slot==998||iris_slot==1000||iris_slot==1019||iris_slot==1020||iris_slot==1021||iris_slot==1077||iris_slot==1080) {
        float bare_skin=smoothstep(.86,.95,pigment.r);
        bare_skin*=1.-smoothstep(.001,.008,distance(result,pigment.rgb));
        same*=1.-bare_skin;
    }
    // Coloured light on the cheek, away from moving ink.
    if(iris_slot==186||iris_slot==499||iris_slot==541||iris_slot==542||iris_slot==543||iris_slot==544||iris_slot==737||iris_slot==738||iris_slot==740) {
        float wash=smoothstep(.70,.78,pigment.r)*smoothstep(.42,.54,pigment.g);
        wash*=1.-smoothstep(.001,.008,distance(result,pigment.rgb));
        same*=1.-wash;
    }
    if(!donor&&!baked_cheek){result=mix(result,source,same*below*smoothstep(.64,.92,depth));}
    float uncover=smoothstep(.0,.086+.135*smoothstep(.70,.99,wing),shut);
    if(iris_slot==184 && i==1) {
        uncover*=1.-smoothstep(183.2,187.2,p.y)*smoothstep(282.04,283.06,p.x);
    }
    if((iris_slot==459||iris_slot==460) && i==0) {
        float side=423.78+.671*(p.y-162.7);
        float guard=smoothstep(159.2,162.3,p.y)*(1.-smoothstep(169.8,171.4,p.y));
        uncover*=1.-guard*(1.-smoothstep(side-.72,side+.64,p.x));
    }
    if(iris_slot==779 && i==0) {
        vec2 art=(p-vec2(100.,0.))/vec2(.75,1.);
        float side=228.25+.605*(art.y-254.);
        float edge=smoothstep(251.6,255.1,art.y)*(1.-smoothstep(264.5,266.4,art.y));
        float strip=(1.-smoothstep(side-.59,side+.7,art.x))*edge;
        vec2 inside=vec2(100.+.75*(225.9+.31*(art.y-258.)),max(262.9,art.y));
        vec3 hair=textureLod(plate,(inside-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 trace=mix(hair*(.65+.35*smoothstep(.15,1.5,side-art.x)),source,smoothstep(.039,.115,source.g));
        result=mix(result,trace,strip);
    }
    if(iris_slot==1077 && i==1) {
        // Leave the taper and reflected light over the cheek intact.
        float side=585.-1.42*(p.y-230.);
        uncover*=1.-smoothstep(221.9,227.2,p.y)*smoothstep(side-1.4,side+.2,p.x);
    }
    if((iris_slot==459||iris_slot==460||iris_slot==779) && i==1) {
        vec2 base=iris_slot==779?vec2(370.60,199.2):vec2(505.6,110.60);
        vec2 tip=iris_slot==779?vec2(371.74,205.3):vec2(511.15,116.42);
        vec2 aim=tip-base;
        float rise=clamp(dot(p-base,aim)/dot(aim,aim),0.,1.);
        float wing_d=length(p-base-aim*rise);
        float narrow=(iris_slot==779?2.37:2.01)*(1.-rise);
        float point_alpha=(1.-smoothstep(narrow-.57,narrow+.61,wing_d))*smoothstep(.12,.74,rise);
        point_alpha*=1.-smoothstep(.86,1.,rise);
        vec3 tuft=textureLod(iris_patch,(base-iris_crop.xy)/iris_crop.zw,0.).rgb;
        float visible=1.-smoothstep(-.53,.17,(y-center)/weight);
        result=mix(result,tuft,point_alpha*visible);
    }
    if((iris_slot==198||iris_slot==200) && i==1) {
        float visible=1.-smoothstep(-.48,.13,(y-center)/weight);
        for(int j=0; j<2; j++) {
            vec2 base=j==0?vec2(662.45,172.36):vec2(666.5,181.45);
            vec2 end_lock=j==0?vec2(655.56,178.1):vec2(658.91,187.54);
            vec2 v=end_lock-base;
            float along_tip=clamp(dot(p-base,v)/dot(v,v),0.,1.);
            float reach=length(p-base-along_tip*v);
            float r=(j==0?1.74:2.10)*(1.-along_tip);
            float taper=(1.-smoothstep(r-.51,r+.54,reach))*smoothstep(.12,.54,along_tip);
            taper*=1.-smoothstep(.87,1.,along_tip);
            vec3 original=textureLod(plate,(base-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
            result=mix(result,original,taper*visible);
        }
    }
    if((iris_slot==469||iris_slot==470) && i==0) {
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
    return mix(source,result,pigment.a*uncover);
}

void fragment() {
	vec4 texel = textureLod(TEXTURE,UV,0.);
	vec2 p = cg_sheet.xy+UV*cg_sheet.zw;
	for(int i=0; i<cg_eye_count; i++) {
		float shut = cg_gesture[int(texelFetch(cg_lookup,ivec2(i,6),0).w)].w;
		if(shut>.0001) {
            if(iris_crop.z>0. && iris_crop.w>0.) {
                texel.rgb=iris_local(TEXTURE,texel.rgb,p,i,shut);
            } else {
            texel.rgb = finish_eye(TEXTURE,texel.rgb,p,i,shut);
            }
        }
	}
	COLOR = texel;
}
