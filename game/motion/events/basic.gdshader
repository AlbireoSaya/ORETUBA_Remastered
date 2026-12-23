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

uniform bool lf_valid = false;
uniform sampler2D lf_guide : filter_nearest, repeat_disable;

// The eye normal is defined by the same chart as the moving lashes.
// Rows store measured fold height and support, upper and lower cheek
// colours on this side of the fringe, and the crease pigment/pressure.
// Independent projection for locks running sideways in the illustration.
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
// Sample the actual ink and core at the unoccluded end. Splice with
// a tangent-continuous bend at the old fold, separate for either edge.
vec3 lf_join(sampler2D art,vec3 dst,vec4 scale,vec2 p,float wait,vec3 root,vec3 through,vec3 tip) {
    vec2 q=tip.z<0.?p.yx:p;
    if(q.y<root.z || q.y>tip.y+.5 || wait<.001) {return dst;}
    float z=max(.01,through.z-root.z);
    float w=max(.01,tip.y-through.z);
    vec2 a=(through.xy-root.xy)/z;
    vec2 b=(vec2(tip.x)-through.xy)/w;
    float v=q.y-through.z;
    float r=min(min(z,w)*.69,6.4);
    float s=clamp(v/r,-1.,1.);
    float h=abs(v)<r?r*(s*s+1.)*.5:abs(v);
    vec2 edge=through.xy+(a+b)*(.5*v)+(b-a)*(.5*h);
    float d=min(q.x-edge.x,edge.y-q.x);
    if(d< -1.32) {return dst;}
    float u=clamp((q.x-edge.x)/max(.97,edge.y-edge.x),0.,1.);
    float shrink=clamp((q.y-root.z)/(tip.y-root.z),0.,1.);
    // Keep one source outline at either side as the lock comes to a point.
    float lead=mix(root.x+.16,root.y-.16,u);
    vec2 src=vec2(lead,root.z);
    vec3 pigment=textureLod(art,((tip.z<0.?src.yx:src)+scale.zw)/scale.xy,0.).rgb;
    float ink=1.-smoothstep(.0,1.43,d);
    pigment*=1.-(.074+.072*shrink)*ink*smoothstep(.0,.43,shrink);
    float mask=smoothstep(-1.09,.72,d)*smoothstep(.0,min(3.9,z*.59),q.y-root.z);
    mask*=1.-smoothstep(tip.y-.57,tip.y+.51,q.y);
    return mix(dst,pigment,mask*wait*abs(tip.z));
}
vec3 lf_under(sampler2D art,vec3 dst,vec4 scale,vec2 p,float wait,vec4 area,vec4 donor) {
    vec2 d=p-area.xy;
    d.y-=donor.z*d.x;
    float f=length(d/area.zw);
    if(f>1. || wait<.001) {return dst;}
    vec2 xy=donor.xy+vec2(.12,.17)*d;
    vec3 bank=textureLod(art,(xy+scale.zw)/scale.xy,0.).rgb;
    return mix(dst,bank,wait*(1.-smoothstep(.48,1.,f))*donor.w);
}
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
            if(below.r < -2.5) {
                // The narrow red centre is very dark on a high-contrast
                // plate. A verified pair of warm colours may differ by
                // more than a full unit of RGB distance.
                float warm=smoothstep(.14,.36,original.r);
                warm*=smoothstep(.0,.104,original.r-original.b+.053);
                warm*=smoothstep(.409,.716,high.r);
                float cast=smoothstep(.33,.73,high.g);
                float transfer=mix(solid*lift,1.,max(warm,cast));
                old=path.z*start*core*near_lash*transfer;
                // If both sides are skin, continue its warm slope into
                // the newly visible upper lid, not the eyelashes.
                vec3 bridge=mix(high,low,smoothstep(-1.17,1.92,dist));
                float related=smoothstep(.68,.91,min(high.r,low.r));
                related*=1.-smoothstep(.089,.272,length(high-low));
                restored=mix(restored,bridge,related);
            }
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
    if(iris_slot==487 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,268.78136,236.5);
        vec2 at=lf_uv*panel.xy-panel.zw;
        float clear=smoothstep(.79*radius,1.36*radius,center-y)*start;
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(7.3,25.8,163.),vec4(40.5,195.38,0.14,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(23.45,36.,155.),vec4(51.15,179.08,0.32,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(39.,50.,148.),vec4(60.8,168.13,0.13,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(51.,63.1,144.),vec4(72.8,157.1,0.43,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(59.,69.,128.),vec4(84.53,148.27,0.35,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(71.1,88.,124.),vec4(100.33,145.28,0.84,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(95.,106.62,117.),vec4(122.7,137.35,0.06,0.978),false);
    }
    if(iris_slot==489 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,268.78136,236.5);
        vec2 at=lf_uv*panel.xy-panel.zw;
        float clear=smoothstep(.79*radius,1.36*radius,center-y)*start;
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(7.3,25.8,163.),vec4(40.5,195.38,0.14,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(23.45,36.,155.),vec4(51.15,179.08,0.32,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(39.,50.,148.),vec4(60.8,168.13,0.13,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(51.,63.1,144.),vec4(72.8,157.1,0.43,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(59.,69.,128.),vec4(84.53,148.27,0.35,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(71.1,88.,124.),vec4(100.33,145.28,0.84,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(95.,106.62,117.),vec4(122.7,137.35,0.06,0.978),false);
    }
    if(iris_slot==488 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,261.78136,257.5);
        vec2 at=lf_uv*panel.xy-panel.zw;
        float clear=smoothstep(.79*radius,1.36*radius,center-y)*start;
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(18.7,38.5,150.),vec4(48.93,173.35,0.33,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(33.,45.88,138.37),vec4(59.31,158.46,0.22,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(46.,57.,128.),vec4(68.1,147.82,0.54,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(58.3,71.51,121.64),vec4(85.58,141.4,0.48,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(68.62,78.2,109.),vec4(93.14,132.07,0.52,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(82.3,99.,109.),vec4(109.93,129.58,0.62,0.978),false);
    }
    if(iris_slot==476 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,267.78136,187.5);
        vec2 at=lf_uv*panel.xy-panel.zw;
        float clear=smoothstep(.79*radius,1.36*radius,center-y)*start;
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(17.2,33.7,158.),vec4(52.38,190.02,-0.2,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(34.2,53.6,151.),vec4(61.83,174.07,0.12,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(62.6,74.1,135.),vec4(87.07,151.9,0.24,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(72.,105.6,125.),vec4(116.6,154.56,0.75,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(114.,128.,118.),vec4(138.43,139.48,0.48,0.978),false);
    }
    if(iris_slot==575 && i==1) {
        vec4 box=vec4(1440.56274,1080.,699.78136,54.5);
        vec2 here=lf_uv*box.xy-box.zw;
        float freed=smoothstep(.71*radius,1.33*radius,center-y)*start;
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(105.,113.7,67.),vec4(122.35,88.31,-0.16,0.972),true);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(115.,125.81,50.2),vec4(135.12,76.47,-0.51,0.972),true);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(125.4,137.53,43.),vec4(148.61,67.38,-0.34,0.972),true);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(137.1,145.38,31.),vec4(160.56,56.47,0.46,0.972),true);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(154.,158.,27.),vec4(169.61,48.42,0.43,0.972),true);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(164.,177.,25.),vec4(184.62,49.84,0.04,0.972),true);
    }
    if(iris_slot==576 && i==1) {
        vec4 box=vec4(1440.56274,1080.,699.78136,70.5);
        vec2 here=lf_uv*box.xy-box.zw;
        float freed=smoothstep(.71*radius,1.33*radius,center-y)*start;
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(89.,97.7,67.),vec4(106.35,88.31,-0.16,0.972),true);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(99.,109.8,50.2),vec4(119.12,76.47,-0.51,0.972),true);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(109.4,121.53,43.),vec4(132.61,67.38,-0.34,0.972),true);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(121.1,129.38,31.),vec4(144.56,56.47,0.46,0.972),true);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(138.,142.,27.),vec4(153.61,48.42,0.43,0.972),true);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(148.,161.,25.),vec4(168.62,49.84,0.04,0.972),true);
    }
    if(iris_slot==670 && i==0) {
        vec4 plane=vec4(1440.56274,1080.,801.78136,164.5);
        vec2 loc=lf_uv*plane.xy-plane.zw;
        // The short second curve points down toward the brow tail.
        float dx=loc.x-145.;
        float h=155.3+1.03*dx+.017*dx*dx;
        float a=smoothstep(131.1,138.7,loc.x)*(1.-smoothstep(152.,157.8,loc.x));
        a*=1.-smoothstep(3.46,6.38,abs(loc.y-h));
        a*=start*smoothstep(.7*radius,1.74*radius,center-y);
        if(a>.001) {
            vec2 p=vec2(136.+.15*dx,143.+.12*dx);
            vec2 q=vec2(156.+.21*dx,164.+.09*dx);
            vec3 light=textureLod(lf_art,(plane.zw+p)/plane.xy,0.).rgb;
            vec3 shade=textureLod(lf_art,(plane.zw+q)/plane.xy,0.).rgb;
            vec3 pigment=mix(light,shade,smoothstep(136.,156.,loc.x));
            colour=mix(colour,pigment,a);
        }
    }
    if(iris_slot==964 && i==0) {
        vec4 plane=vec4(1440.56274,1080.,420.78136,227.5);
        vec2 loc=lf_uv*plane.xy-plane.zw;
        // The short companion is lower than the long pencil. Its
        // original ink borders a hard shadow continuing from the temple.
        float dx=loc.x-134.;
        float h=146.82+.00645*dx*dx;
        float a=smoothstep(80.,90.,loc.x)*(1.-smoothstep(138.,143.,loc.x));
        a*=1.-smoothstep(4.6,9.3,abs(loc.y-h+2.15));
        a*=smoothstep(.61,.87,colour.r)*start*smoothstep(.94*radius,1.84*radius,center-y);
        if(a>.001) {
            vec2 from=loc-vec2(16.8,25.47);
            vec3 bank=textureLod(lf_art,(plane.zw+from)/plane.xy,0.).rgb;
            float skin=smoothstep(.84,.953,bank.r);
            colour=mix(colour,bank,a*skin);
        }
    }
    if(iris_slot==965 && i==0) {
        vec4 plane=vec4(1440.56274,1080.,430.78136,263.5);
        vec2 loc=lf_uv*plane.xy-plane.zw;
        // The short companion is lower than the long pencil. Its
        // original ink borders a hard shadow continuing from the temple.
        float dx=loc.x-134.;
        float h=149.12-.306*dx+.00509*dx*dx;
        float a=smoothstep(86.,96.,loc.x)*(1.-smoothstep(145.,150.,loc.x));
        a*=1.-smoothstep(4.6,9.3,abs(loc.y-h+2.15));
        a*=smoothstep(.61,.87,colour.r)*start*smoothstep(.94*radius,1.84*radius,center-y);
        if(a>.001) {
            vec2 from=loc-vec2(16.8,25.47);
            vec3 bank=textureLod(lf_art,(plane.zw+from)/plane.xy,0.).rgb;
            float skin=smoothstep(.84,.953,bank.r);
            colour=mix(colour,bank,a*skin);
        }
    }
    if(iris_slot==175 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,924.78136,136.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(88.7,102.51,17.78,5.35),vec4(90.46,94.7,0.65,0.95));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(31.,46.1,88.1),vec3(27.8,42.92,100.3),vec3(36.72,112.3,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(51.3,60.39,89.),vec3(47.1,55.8,99.6),vec3(45.79,115.82,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(65.2,73.2,89.),vec3(61.36,69.1,99.4),vec3(57.04,110.07,0.986));
    }
    if(iris_slot==175 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,1026.78136,182.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(42.14,46.56,93.1),vec3(45.82,49.33,102.47),vec3(52.17,112.3,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(52.92,74.96,92.),vec3(56.94,75.69,102.93),vec3(63.59,120.05,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(82.17,116.2,95.),vec3(86.44,112.55,115.8),vec3(99.26,135.63,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(117.2,134.18,101.1),vec3(113.3,128.94,124.67),vec3(111.8,146.94,0.986));
    }
    if(iris_slot==176 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,310.78136,400.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(84.28,109.45,99.76),vec3(100.8,124.47,115.61),vec3(127.76,128.81,0.986));
    }
    if(iris_slot==176 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,483.78136,273.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(88.51,143.08,10.47,6.62),vec4(87.55,129.1,-0.44,0.843));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(94.3,134.9,13.,6.2),vec4(88.6,130.3,-0.36,0.84));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(124.46,121.5,14.85,7.47),vec4(130.61,114.68,-0.13,0.98));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(148.05,121.84,16.34,5.31),vec4(131.4,115.,0.004,0.91));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(33.85,61.73,133.),vec3(42.25,65.12,158.3),vec3(64.41,185.17,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(64.28,80.57,128.46),vec3(71.49,82.13,148.68),vec3(80.87,162.51,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(91.38,111.67,118.38),vec3(95.84,112.53,134.64),vec3(110.19,151.42,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(114.5,125.39,111.11),vec3(116.7,127.6,126.31),vec3(126.98,137.73,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(132.32,156.93,110.4),vec3(137.19,157.97,122.18),vec3(151.23,140.3,0.986));
    }
    if(iris_slot==184 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,160.78136,229.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(120.11,114.36,19.41,5.56),vec4(119.,104.38,0.17,0.99));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(31.24,42.39,111.65),vec3(38.84,52.24,132.8),vec3(51.06,153.68,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(46.63,77.79,111.09),vec3(53.02,80.31,126.12),vec3(75.36,146.53,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(84.65,101.81,105.59),vec3(90.58,104.73,118.71),vec3(103.19,134.44,0.986));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(120.2,112.5,23.71,5.42),vec4(121.09,105.05,0.046,0.94));
    }
    if(iris_slot==184 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,330.78136,186.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(153.14,137.1,13.35,10.75),vec4(137.18,110.42,0.44,0.93));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(95.17,116.82,24.65,6.49),vec4(87.25,108.1,-0.16,0.9));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(140.73,119.98,20.01,7.98),vec4(134.,107.,0.29,0.97));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(27.68,39.82,118.26),vec3(35.55,47.51,134.16),vec3(47.7,153.66,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(46.01,84.61,110.18),vec3(56.24,91.5,127.09),vec3(86.12,153.67,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(92.07,126.95,104.13),vec3(106.88,136.31,124.16),vec3(132.26,148.86,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(141.48,177.5,113.33),vec3(154.18,179.12,135.61),vec3(174.84,153.83,0.986));
    }
    if(iris_slot==11 && i==0) {
        vec4 panel=vec4(1440.56274,810.,955.78136,50.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(119.83,130.93,6.5,17.42),vec4(130.66,132.03,1.3,0.94));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(79.64,98.51,96.2),vec3(69.97,90.63,106.2),vec3(60.25,117.23,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(96.7,111.56,96.84),vec3(87.13,101.75,109.13),vec3(78.49,120.34,0.986));
    }
    if(iris_slot==11 && i==1) {
        vec4 panel=vec4(1440.56274,810.,1066.78136,135.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(59.12,122.58,9.38,5.82),vec4(38.15,127.32,-0.27,0.87));
        panel.x=-panel.x;
        panel.z=-panel.z;
        loc.x=-loc.x;
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(106.92,113.51,-74.),vec3(115.97,119.31,-57.),vec3(122.15,-41.18,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(115.94,132.24,-84.),vec3(122.52,132.69,-70.),vec3(135.89,-55.81,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(134.34,151.83,-97.),vec3(143.18,152.07,-85.49),vec3(154.45,-75.84,-0.986));
        panel.x=-panel.x;
        panel.z=-panel.z;
        loc.x=-loc.x;
    }
    if(iris_slot==16 && i==0) {
        vec4 panel=vec4(1440.56274,810.,1103.78136,113.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(66.72,89.11,11.17,5.84),vec4(69.6,84.82,0.,0.995));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(84.21,97.43,11.,5.17),vec4(72.37,91.,0.7,0.856));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(83.73,104.12,95.8),vec3(79.88,102.04,108.9),vec3(77.32,118.71,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(104.7,116.17,110.85),vec3(96.32,111.04,123.9),vec3(98.82,139.04,0.986));
    }
    if(iris_slot==17 && i==0) {
        vec4 panel=vec4(1440.56274,810.,1107.78136,130.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(59.72,83.81,11.17,5.84),vec4(62.6,79.52,0.,0.995));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(77.21,92.13,11.,5.17),vec4(65.37,85.7,0.7,0.856));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(76.11,94.81,90.87),vec3(74.3,87.93,103.1),vec3(71.98,114.76,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(94.38,106.94,104.87),vec3(89.89,102.62,119.43),vec3(87.07,129.91,0.986));
    }
    if(iris_slot==16 && i==1) {
        vec4 panel=vec4(1440.56274,810.,1196.78136,184.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(55.69,106.77,13.02,5.42),vec4(45.02,108.7,0.12,0.96));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(75.14,118.16,12.42,6.21),vec4(45.11,112.73,0.47,0.915));
        panel.x=-panel.x;
        panel.z=-panel.z;
        loc.x=-loc.x;
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(99.37,110.15,-68.),vec3(107.74,114.89,-59.64),vec3(116.17,-49.72,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(103.54,115.15,-82.),vec3(111.32,119.16,-73.71),vec3(119.22,-62.71,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(115.53,122.37,-94.2),vec3(120.49,124.25,-84.62),vec3(126.84,-77.45,-0.986));
        panel.x=-panel.x;
        panel.z=-panel.z;
        loc.x=-loc.x;
    }
    if(iris_slot==17 && i==1) {
        vec4 panel=vec4(1440.56274,810.,1195.78136,213.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(49.35,88.72,13.6,6.42),vec4(40.4,81.91,0.24,0.96));
        panel.x=-panel.x;
        panel.z=-panel.z;
        loc.x=-loc.x;
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(78.32,83.94,-62.02),vec3(86.17,89.13,-56.22),vec3(93.12,-50.3,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(83.32,86.54,-74.18),vec3(89.95,93.27,-61.07),vec3(96.72,-55.04,-0.986));
        panel.x=-panel.x;
        panel.z=-panel.z;
        loc.x=-loc.x;
    }
    if(iris_slot==18 && i==0) {
        vec4 panel=vec4(1440.56274,810.,478.78136,-32.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(114.18,148.62,7.18,16.77),vec4(124.73,151.87,1.33,0.953));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(108.53,135.4,12.48,7.43),vec4(121.5,135.12,1.38,0.943));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(93.1,106.95,102.7),vec3(86.51,99.16,117.54),vec3(82.42,132.29,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(116.62,129.04,103.44),vec3(102.67,116.62,119.23),vec3(94.61,136.98,0.986));
    }
    if(iris_slot==18 && i==1) {
        vec4 panel=vec4(1440.56274,810.,576.78136,73.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(62.1,110.58,10.43,4.89),vec4(46.35,121.64,-0.18,0.96));
        panel.x=-panel.x;
        panel.z=-panel.z;
        loc.x=-loc.x;
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(102.05,109.82,-76.),vec3(108.17,112.39,-62.72),vec3(117.54,-47.6,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(107.35,120.87,-88.71),vec3(116.56,123.17,-77.56),vec3(126.77,-66.99,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(118.87,131.79,-95.76),vec3(122.7,134.51,-88.),vec3(138.18,-78.74,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(138.18,155.07,-104.21),vec3(146.04,158.64,-96.41),vec3(160.13,-88.57,-0.986));
        panel.x=-panel.x;
        panel.z=-panel.z;
        loc.x=-loc.x;
    }
    if(iris_slot==19 && i==0) {
        vec4 panel=vec4(1440.56274,810.,478.78136,-32.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(114.18,148.62,7.18,16.77),vec4(124.73,151.87,1.33,0.953));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(108.53,135.4,12.48,7.43),vec4(121.5,135.12,1.38,0.943));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(93.1,106.95,102.7),vec3(86.51,99.16,117.54),vec3(82.42,132.29,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(116.62,129.04,103.44),vec3(102.67,116.62,119.23),vec3(94.61,136.98,0.986));
    }
    if(iris_slot==19 && i==1) {
        vec4 panel=vec4(1440.56274,810.,576.78136,73.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(62.1,110.58,10.43,4.89),vec4(46.35,121.64,-0.18,0.96));
        panel.x=-panel.x;
        panel.z=-panel.z;
        loc.x=-loc.x;
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(102.05,109.82,-76.),vec3(108.17,112.39,-62.72),vec3(117.54,-47.6,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(107.35,120.87,-88.71),vec3(116.56,123.17,-77.56),vec3(126.77,-66.99,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(118.87,131.79,-95.76),vec3(122.7,134.51,-88.),vec3(138.18,-78.74,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(138.18,155.07,-104.21),vec3(146.04,158.64,-96.41),vec3(160.13,-88.57,-0.986));
        panel.x=-panel.x;
        panel.z=-panel.z;
        loc.x=-loc.x;
    }
    if(iris_slot==20 && i==0) {
        vec4 panel=vec4(1440.56274,810.,478.78136,-32.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(114.18,148.62,7.18,16.77),vec4(124.73,151.87,1.33,0.953));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(108.53,135.4,12.48,7.43),vec4(121.5,135.12,1.38,0.943));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(93.1,106.95,102.7),vec3(86.51,99.16,117.54),vec3(82.42,132.29,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(116.62,129.04,103.44),vec3(102.67,116.62,119.23),vec3(94.61,136.98,0.986));
    }
    if(iris_slot==20 && i==1) {
        vec4 panel=vec4(1440.56274,810.,576.78136,73.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(62.1,110.58,10.43,4.89),vec4(46.35,121.64,-0.18,0.96));
        panel.x=-panel.x;
        panel.z=-panel.z;
        loc.x=-loc.x;
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(102.05,109.82,-76.),vec3(108.17,112.39,-62.72),vec3(117.54,-47.6,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(107.35,120.87,-88.71),vec3(116.56,123.17,-77.56),vec3(126.77,-66.99,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(118.87,131.79,-95.76),vec3(122.7,134.51,-88.),vec3(138.18,-78.74,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(138.18,155.07,-104.21),vec3(146.04,158.64,-96.41),vec3(160.13,-88.57,-0.986));
        panel.x=-panel.x;
        panel.z=-panel.z;
        loc.x=-loc.x;
    }
    if(iris_slot==21 && i==0) {
        vec4 panel=vec4(1440.56274,810.,478.78136,-32.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(114.18,148.62,7.18,16.77),vec4(124.73,151.87,1.33,0.953));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(108.53,135.4,12.48,7.43),vec4(121.5,135.12,1.38,0.943));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(93.1,106.95,102.7),vec3(86.51,99.16,117.54),vec3(82.42,132.29,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(116.62,129.04,103.44),vec3(102.67,116.62,119.23),vec3(94.61,136.98,0.986));
    }
    if(iris_slot==21 && i==1) {
        vec4 panel=vec4(1440.56274,810.,576.78136,73.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(62.1,110.58,10.43,4.89),vec4(46.35,121.64,-0.18,0.96));
        panel.x=-panel.x;
        panel.z=-panel.z;
        loc.x=-loc.x;
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(102.05,109.82,-76.),vec3(108.17,112.39,-62.72),vec3(117.54,-47.6,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(107.35,120.87,-88.71),vec3(116.56,123.17,-77.56),vec3(126.77,-66.99,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(118.87,131.79,-95.76),vec3(122.7,134.51,-88.),vec3(138.18,-78.74,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(138.18,155.07,-104.21),vec3(146.04,158.64,-96.41),vec3(160.13,-88.57,-0.986));
        panel.x=-panel.x;
        panel.z=-panel.z;
        loc.x=-loc.x;
    }
    if(iris_slot==186 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,297.78136,307.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(89.19,109.89,17.14,7.26),vec4(92.31,101.29,-0.363,0.982));
    }
    if(iris_slot==198 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,956.78136,61.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(62.85,80.12,116.15),vec3(58.09,74.28,123.41),vec3(54.41,131.2,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(88.45,99.42,115.32),vec3(83.79,92.24,125.6),vec3(82.64,136.57,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(132.22,151.49,130.41),vec3(118.22,132.67,144.71),vec3(109.26,154.11,0.986));
    }
    if(iris_slot==200 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,956.78136,61.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(62.85,80.12,116.15),vec3(58.09,74.28,123.41),vec3(54.41,131.2,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(88.45,99.42,115.32),vec3(83.79,92.24,125.6),vec3(82.64,136.57,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(132.22,151.49,130.41),vec3(118.22,132.67,144.71),vec3(109.26,154.11,0.986));
    }
    if(iris_slot==202 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,1055.78136,101.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(49.37,108.58,9.74,6.5),vec4(39.,123.,-0.23,0.976));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(57.14,65.99,98.51),vec3(52.57,60.45,105.17),vec3(50.66,112.89,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(89.22,102.55,102.93),vec3(85.71,95.42,112.69),vec3(85.63,121.15,0.986));
    }
    if(iris_slot==204 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,1048.78136,100.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(56.37,110.58,9.74,6.5),vec4(44.5,132.2,-0.23,0.976));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(64.14,72.99,100.51),vec3(59.57,67.45,107.17),vec3(57.66,114.89,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(96.22,109.55,104.93),vec3(92.71,102.42,114.69),vec3(92.63,123.15,0.986));
    }
    if(iris_slot==205 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,1050.78136,108.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(54.37,104.58,9.74,6.5),vec4(45.,120.,-0.23,0.976));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(62.14,70.99,94.51),vec3(57.57,65.45,101.17),vec3(55.66,108.89,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(94.22,107.55,98.93),vec3(90.71,100.42,108.69),vec3(90.63,117.15,0.986));
    }
    if(iris_slot==232 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,976.78136,259.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(103.6,126.61,13.39,5.7),vec4(107.41,119.75,0.327,0.932));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(95.39,108.79,116.13),vec3(85.53,97.11,127.59),vec3(82.75,144.16,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(117.6,130.02,118.08),vec3(103.36,118.91,132.89),vec3(99.56,147.39,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(136.88,166.53,119.72),vec3(122.58,149.74,139.1),vec3(114.39,166.66,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(161.93,182.12,135.22),vec3(144.88,166.47,152.53),vec3(133.37,176.18,0.986));
    }
    if(iris_slot==233 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,299.78136,142.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(61.17,93.39,17.09,6.27),vec4(54.77,85.07,-0.46,0.98));
    }
    if(iris_slot==233 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,375.78136,77.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(39.06,51.33,93.67),vec3(46.4,55.28,103.),vec3(53.67,113.31,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(52.42,64.12,91.22),vec3(57.12,69.53,99.11),vec3(65.96,106.57,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(73.15,83.03,91.8),vec3(78.45,86.58,98.44),vec3(84.12,106.79,0.986));
    }
    if(iris_slot==234 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,299.78136,142.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(61.17,93.39,17.09,6.27),vec4(54.77,85.07,-0.46,0.98));
    }
    if(iris_slot==234 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,375.78136,77.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(39.06,51.33,93.67),vec3(46.4,55.28,103.),vec3(53.67,113.31,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(52.42,64.12,91.22),vec3(57.12,69.53,99.11),vec3(65.96,106.57,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(73.15,83.03,91.8),vec3(78.45,86.58,98.44),vec3(84.12,106.79,0.986));
    }
    if(iris_slot==476 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,267.78136,187.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(121.32,126.46,14.01,6.01),vec4(108.11,117.25,-0.187,0.96));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(110.67,123.94,113.51),vec3(124.55,135.39,130.94),vec3(145.42,146.27,0.986));
    }
    if(iris_slot==465 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,729.78136,194.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(78.65,91.37,119.),vec3(74.51,83.37,138.19),vec3(73.43,154.18,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(115.02,124.5,115.71),vec3(110.9,117.25,132.55),vec3(111.12,145.86,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(141.91,151.98,124.41),vec3(140.96,146.77,141.18),vec3(141.37,157.52,0.986));
    }
    if(iris_slot==466 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,729.78136,194.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(78.65,91.37,119.),vec3(74.51,83.37,138.19),vec3(73.43,154.18,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(115.02,124.5,115.71),vec3(110.9,117.25,132.55),vec3(111.12,145.86,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(141.91,151.98,124.41),vec3(140.96,146.77,141.18),vec3(141.37,157.52,0.986));
    }
    if(iris_slot==467 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,735.78136,240.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(41.91,52.23,101.1),vec3(41.12,47.29,121.51),vec3(42.74,143.95,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(67.28,75.81,98.45),vec3(66.34,72.64,109.33),vec3(66.83,122.82,0.986));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(89.33,117.58,19.34,7.69),vec4(84.3,107.41,0.417,0.866));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(176.63,172.1,9.23,4.88),vec4(180.39,148.1,-0.11,0.99));
        panel.x=-panel.x;
        panel.z=-panel.z;
        loc.x=-loc.x;
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(154.43,161.77,-195.38),vec3(164.61,169.6,-183.15),vec3(172.29,-174.26,-0.986));
        panel.x=-panel.x;
        panel.z=-panel.z;
        loc.x=-loc.x;
    }
    if(iris_slot==468 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,740.78136,196.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(67.26,80.97,118.08),vec3(63.27,73.13,136.38),vec3(60.79,154.43,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(101.38,109.51,123.45),vec3(98.88,105.32,138.5),vec3(98.66,155.66,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(130.45,138.24,130.),vec3(129.76,134.53,149.93),vec3(128.37,166.14,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(147.58,153.13,129.2),vec3(144.19,148.2,146.52),vec3(142.3,162.45,0.986));
    }
    if(iris_slot==541 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,794.78136,173.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(80.1,104.41,104.3),vec3(81.45,98.29,118.1),vec3(87.43,134.06,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(112.91,119.72,103.2),vec3(109.97,116.67,115.8),vec3(106.65,129.23,0.986));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(120.22,120.74,10.17,5.43),vec4(123.,114.,0.47,0.91));
    }
    if(iris_slot==542 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,792.78136,169.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(82.1,106.41,107.59),vec3(83.45,100.29,121.39),vec3(89.43,137.35,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(114.91,121.72,106.49),vec3(111.97,118.67,119.09),vec3(108.65,132.52,0.986));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(122.22,124.03,10.17,5.43),vec4(125.,116.,0.47,0.91));
    }
    if(iris_slot==544 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,792.78136,167.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(82.1,106.41,109.85),vec3(83.45,100.29,123.65),vec3(89.43,139.61,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(114.91,121.72,108.75),vec3(111.97,118.67,121.35),vec3(108.65,134.78,0.986));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(122.22,126.29,10.17,5.43),vec4(125.,119.,0.47,0.91));
    }
    if(iris_slot==543 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,798.78136,197.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(107.39,112.52,22.75,5.99),vec4(118.,96.,0.44,0.97));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(124.97,124.42,9.62,6.25),vec4(120.,113.,0.87,0.966));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(75.14,94.92,92.73),vec3(79.84,90.46,104.07),vec3(80.25,115.14,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(108.07,112.18,89.2),vec3(105.93,108.99,100.72),vec3(105.39,110.43,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(126.9,139.2,121.32),vec3(129.11,135.66,136.44),vec3(132.06,161.21,0.986));
    }
    if(iris_slot==546 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,873.78136,154.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(118.3,127.33,128.9),vec3(116.91,124.12,140.06),vec3(115.89,154.42,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(130.92,157.93,136.8),vec3(128.05,142.9,152.31),vec3(134.26,174.66,0.986));
    }
    if(iris_slot==546 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,1032.78136,221.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(138.09,155.96,138.26),vec3(136.01,149.26,156.13),vec3(134.82,181.84,0.986));
    }
    if(iris_slot==547 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,884.78136,154.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(107.3,116.33,128.9),vec3(105.91,113.12,140.06),vec3(104.89,154.42,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(119.92,146.93,136.8),vec3(117.05,131.9,152.31),vec3(123.26,174.66,0.986));
    }
    if(iris_slot==547 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,1034.78136,219.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(136.11,153.98,138.26),vec3(134.03,147.28,156.13),vec3(132.84,181.84,0.986));
    }
    if(iris_slot==550 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,877.78136,158.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(148.61,163.44,8.63,18.79),vec4(43.51,176.38,0.33,0.98));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(142.17,146.09,148.9),vec3(141.54,144.08,153.31),vec3(140.88,158.89,0.986));
    }
    if(iris_slot==550 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,1023.78136,271.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(81.79,132.66,21.67,9.85),vec4(74.,118.,0.15,0.965));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(80.73,86.78,118.51),vec3(80.16,83.62,130.09),vec3(80.61,143.33,0.986));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(69.48,136.29,10.52,5.43),vec4(74.01,118.02,0.09,0.962));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(120.48,125.12,144.92),vec3(118.72,122.22,151.94),vec3(117.73,160.91,0.986));
    }
    if(iris_slot==587 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,249.78136,39.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(37.31,50.18,115.37),vec3(52.24,66.27,137.83),vec3(63.64,149.81,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(47.51,61.91,112.22),vec3(64.12,78.75,131.24),vec3(76.81,144.12,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(58.57,75.03,109.81),vec3(74.83,87.99,125.33),vec3(89.62,138.67,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(75.07,92.92,108.52),vec3(87.98,101.77,119.84),vec3(103.32,132.92,0.986));
    }
    if(iris_slot==620 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,490.78136,68.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(56.56,167.51,12.38,8.38),vec4(53.75,156.8,-1.24,0.97));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(79.64,150.38,9.7,7.2),vec4(79.61,139.68,-0.51,0.91));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(23.7,47.83,160.13),vec3(39.69,54.74,180.27),vec3(60.72,201.83,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(55.02,72.73,144.6),vec3(65.11,77.62,164.09),vec3(78.36,181.9,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(88.29,108.17,130.94),vec3(98.23,112.6,146.29),vec3(114.57,165.31,0.986));
    }
    if(iris_slot==620 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,315.78136,203.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(90.17,136.08,26.46,8.25),vec4(102.61,116.12,-0.39,0.985));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(108.28,142.36,20.47,6.92),vec4(103.11,118.64,-0.11,0.885));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(35.53,47.46,144.21),vec3(44.54,57.08,161.22),vec3(64.13,178.41,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(47.16,69.27,136.96),vec3(65.87,79.21,151.01),vec3(83.19,162.94,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(70.71,98.31,123.47),vec3(89.03,105.94,140.91),vec3(107.44,154.22,0.986));
    }
    if(iris_slot==664 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,416.78136,547.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(61.79,78.63,98.47),vec3(63.26,73.04,109.4),vec3(67.19,121.36,0.986));
    }
    if(iris_slot==677 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,927.78136,318.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(63.4,158.33,22.46,9.82),vec4(53.61,174.38,-0.797,0.981));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(54.04,168.15,13.61,10.95),vec4(55.47,174.11,-0.94,0.99));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(167.58,176.28,20.75,23.07),vec4(191.75,171.55,-0.36,0.985));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(68.59,87.62,131.42),vec3(49.27,62.09,151.25),vec3(29.69,169.58,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(94.21,121.22,143.61),vec3(94.08,111.37,151.7),vec3(94.79,162.05,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(153.75,173.39,152.37),vec3(149.62,163.97,165.03),vec3(147.26,179.18,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(175.67,198.62,154.98),vec3(165.87,182.74,173.04),vec3(159.01,190.72,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(195.54,206.51,175.1),vec3(187.53,195.52,186.22),vec3(181.93,197.62,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(215.99,238.67,181.45),vec3(203.16,222.16,200.15),vec3(195.61,222.15,0.986));
    }
    if(iris_slot==779 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,533.78136,236.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(40.56,50.3,114.11),vec3(42.5,51.35,132.15),vec3(49.23,144.77,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(56.41,78.72,106.17),vec3(59.06,74.23,122.92),vec3(67.78,141.72,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(98.41,122.4,99.47),vec3(105.83,121.52,114.34),vec3(117.08,132.54,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(126.43,136.59,98.64),vec3(124.33,132.28,112.8),vec3(123.36,129.67,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(144.66,153.54,95.37),vec3(146.74,153.72,104.33),vec3(152.84,114.29,0.986));
    }
    if(iris_slot==797 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,738.78136,140.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(116.1,125.92,122.71),vec3(116.91,125.39,134.34),vec3(123.01,144.49,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(138.74,162.25,121.59),vec3(143.56,159.72,139.33),vec3(154.64,160.84,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(169.58,196.13,126.46),vec3(172.98,194.39,145.77),vec3(183.83,173.84,0.986));
    }
    if(iris_slot==798 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,967.78136,304.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(45.18,57.7,100.32),vec3(49.14,60.21,110.06),vec3(55.44,121.37,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(67.88,76.76,100.1),vec3(71.26,79.83,107.87),vec3(75.14,119.98,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(98.56,105.24,104.54),vec3(104.36,110.77,113.91),vec3(107.03,121.72,0.986));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(125.91,132.53,13.04,6.79),vec4(74.,198.,1.01,0.994));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(131.16,137.84,11.35,8.15),vec4(74.,198.,0.951,0.986));
    }
    if(iris_slot==986 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,1037.78136,176.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(82.09,87.3,92.22),vec3(67.11,73.05,102.64),vec3(48.91,112.92,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(91.23,94.43,96.34),vec3(78.31,81.73,111.25),vec3(68.32,121.07,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(98.71,101.53,96.19),vec3(85.13,89.01,109.61),vec3(73.34,121.71,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(101.34,110.72,108.54),vec3(88.3,98.6,121.11),vec3(80.37,138.29,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(132.24,141.83,120.09),vec3(113.86,124.74,136.32),vec3(107.17,146.18,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(133.28,142.53,131.13),vec3(116.01,126.23,148.32),vec3(111.17,162.37,0.986));
    }
    if(iris_slot==987 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,1037.78136,176.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(82.09,87.3,92.22),vec3(67.11,73.05,102.64),vec3(48.91,112.92,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(91.23,94.43,96.34),vec3(78.31,81.73,111.25),vec3(68.32,121.07,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(98.71,101.53,96.19),vec3(85.13,89.01,109.61),vec3(73.34,121.71,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(101.34,110.72,108.54),vec3(88.3,98.6,121.11),vec3(80.37,138.29,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(132.24,141.83,120.09),vec3(113.86,124.74,136.32),vec3(107.17,146.18,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(133.28,142.53,131.13),vec3(116.01,126.23,148.32),vec3(111.17,162.37,0.986));
    }
    if(iris_slot==988 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,1037.78136,176.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(82.09,87.3,92.22),vec3(67.11,73.05,102.64),vec3(48.91,112.92,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(91.23,94.43,96.34),vec3(78.31,81.73,111.25),vec3(68.32,121.07,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(98.71,101.53,96.19),vec3(85.13,89.01,109.61),vec3(73.34,121.71,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(101.34,110.72,108.54),vec3(88.3,98.6,121.11),vec3(80.37,138.29,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(132.24,141.83,120.09),vec3(113.86,124.74,136.32),vec3(107.17,146.18,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(133.28,142.53,131.13),vec3(116.01,126.23,148.32),vec3(111.17,162.37,0.986));
    }
    if(iris_slot==991 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,1001.78136,242.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(83.48,99.48,112.13),vec3(77.43,87.31,121.79),vec3(71.2,129.73,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(110.84,114.84,117.53),vec3(105.04,109.36,125.13),vec3(100.29,134.24,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(120.42,128.77,124.36),vec3(111.41,120.01,134.13),vec3(106.52,146.33,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(131.47,137.09,128.08),vec3(122.38,131.42,138.18),vec3(120.02,150.84,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(145.09,160.56,136.04),vec3(137.12,148.25,154.51),vec3(127.94,176.21,0.986));
    }
    if(iris_slot==1077 && i==0) {
        vec4 panel=vec4(1440.56274,1079.62769,779.78136,100.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(92.32,112.58,123.2),vec3(94.58,107.49,136.17),vec3(98.94,148.79,0.986));
    }
    if(iris_slot==1071 && i==0) {
        vec4 panel=vec4(1440.56274,1079.62769,875.78136,157.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(127.16,145.39,136.23),vec3(125.78,140.63,150.6),vec3(132.42,172.1,0.986));
    }
    if(iris_slot==1080 && i==0) {
        vec4 panel=vec4(1440.56274,1079.62769,853.78136,0.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(48.29,52.61,104.34),vec3(44.37,46.62,117.18),vec3(41.89,126.27,0.986));
    }
    if(iris_slot==670 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,801.78136,164.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(79.9,134.17,9.12,7.47),vec4(83.72,116.38,-0.448,0.94));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(58.67,80.12,123.61),vec3(56.8,75.69,141.6),vec3(60.82,161.53,0.986));
    }
    if(iris_slot==190 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,282.78136,106.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(17.51,31.32,71.),vec3(25.7,40.58,84.12),vec3(43.71,96.92,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(32.12,45.81,65.76),vec3(39.54,51.24,75.07),vec3(51.93,84.22,0.986));
    }
    if(iris_slot==193 && i==6) {
        vec4 panel=vec4(1440.56274,1080.,-5.21864,668.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(17.38,39.23,71.66),vec3(30.79,45.43,90.12),vec3(46.58,98.54,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(40.36,46.17,65.31),vec3(47.75,52.48,77.69),vec3(52.54,84.14,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(50.85,69.73,62.11),vec3(63.1,76.07,75.66),vec3(79.98,81.47,0.986));
    }
    if(iris_slot==193 && i==7) {
        vec4 panel=vec4(1440.56274,1080.,66.78136,643.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(34.89,40.13,62.84),vec3(36.58,39.51,69.44),vec3(38.62,76.84,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(60.28,78.8,58.83),vec3(68.74,80.05,75.62),vec3(77.54,85.96,0.986));
    }
    if(iris_slot==577 && i==3) {
        vec4 panel=vec4(1440.56274,1080.,636.78136,163.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(113.12,117.53,127.),vec3(108.33,112.08,135.7),vec3(104.35,143.5,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(119.4,137.,130.1),vec3(114.07,131.17,142.),vec3(107.44,157.91,0.986));
    }
    if(iris_slot==986 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,938.78136,88.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(102.51,121.53,15.36,6.17),vec4(110.63,110.81,0.842,0.993));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(110.08,127.76,6.83,5.54),vec4(110.63,110.81,0.892,0.975));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(93.21,99.41,99.01),vec3(86.95,93.53,110.14),vec3(82.47,125.15,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(119.54,127.13,115.35),vec3(111.21,118.67,133.07),vec3(105.94,150.01,0.986));
    }
    if(iris_slot==987 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,938.78136,87.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(102.51,122.53,15.36,6.17),vec4(110.63,111.81,0.842,0.993));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(110.08,128.76,6.83,5.54),vec4(110.63,111.81,0.892,0.975));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(93.21,99.41,100.01),vec3(86.95,93.53,111.14),vec3(82.47,126.15,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(119.54,127.13,116.35),vec3(111.21,118.67,134.07),vec3(105.94,151.01,0.986));
    }
    if(iris_slot==988 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,938.78136,87.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(102.51,122.53,15.36,6.17),vec4(110.63,111.81,0.842,0.993));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(110.08,128.76,6.83,5.54),vec4(110.63,111.81,0.892,0.975));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(93.21,99.41,100.01),vec3(86.95,93.53,111.14),vec3(82.47,126.15,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(119.54,127.13,116.35),vec3(111.21,118.67,134.07),vec3(105.94,151.01,0.986));
    }
    if(iris_slot==779 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,371.78136,315.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        if(loc.x>84. && loc.x<111. && loc.y>89. && loc.y<111.) {
            float inner=100.85+.675*(loc.y-94.);
            float lock=1.-smoothstep(-1.32,.17,loc.x-inner);
            float upper=loc.y-96.21+.064*(loc.x-97.);
            float edge=loc.y-104.57-.018*(loc.x-98.);
            float crease=(1.-smoothstep(1.88,4.17,abs(upper)))*smoothstep(84.,95.,loc.x);
            float mist=(1.-smoothstep(1.63,4.37,abs(edge)))*smoothstep(91.,97.,loc.x);
            // Both clean banks are only a few pixels wide here. Sample
            // them separately so that the new pen never borrows the old.
            vec3 top=textureLod(lf_art,(panel.zw+vec2(91.12,92.03))/panel.xy,0.).rgb;
            vec3 low=textureLod(lf_art,(panel.zw+vec2(94.23,100.73))/panel.xy,0.).rgb;
            vec3 tint_side=mix(top,low,smoothstep(97.,103.,loc.y));
            colour=mix(colour,tint_side,lock*free_top*max(crease,mist)*.995);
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
        if(iris_slot==674) {
            // The glass makes both cheek and crease blue. Visibility
            // follows the luminance of the lit plane behind the glass.
            float glass=smoothstep(.446,.754,min(colour.r,colour.g));
            glass*=1.-smoothstep(.16,.36,abs(colour.b-colour.r));
            tint=glass*.835;
            glint*=.26;
            pen.rgb=mix(pen.rgb,vec3(.207,.237,.204),.57);
        }
        if(iris_slot==175 || iris_slot==176 || iris_slot==184) {tint*=smoothstep(.79,.942,colour.r);}
        float strength=start*pen.a*tint*mix(1.,below.a,relax);
        if(iris_slot==491 || iris_slot==492) {strength*=1.-smoothstep(.117,.347,t);}
        colour=clamp(colour+(vec3(.043,.054,.044)*glint-pen.rgb*stroke)*strength,vec3(0.),vec3(1.));
    }
    return colour;
}

float temple_gate(vec3 src,vec2 p,int i) {
    if(iris_slot==933) {
        float x=p.x*2.4000000-965.5000000;
        float y=p.y*2.4000000-418.5000000;
        if(i==0) {
            float contact=smoothstep(-3.4,-.36,36.-.47*(y-42.)-x);
            return 1.-contact*(smoothstep(.0,.034,src.b-src.r)*smoothstep(.052,.155,src.g)*(1.-smoothstep(.54,.76,src.r)));
        }
        if(i==1) {
            float contact=smoothstep(-3.4,-.36,y-339.+.931*(x-497.)+.00174*(x-497.)*(x-497.));
            return 1.-contact*(smoothstep(.0,.034,src.b-src.r)*smoothstep(.052,.155,src.g)*(1.-smoothstep(.54,.76,src.r)));
        }
    }
    if(iris_slot==977) {
        float x=p.x*2.4000000-214.5000000;
        float y=p.y*2.4000000-250.5000000;
        if(i==0) {
            float contact=smoothstep(-3.4,-.36,y-606.-.837*x);
            return 1.-contact*(smoothstep(-.012,.031,src.b-src.g)*smoothstep(.040,.103,src.g)*(1.-smoothstep(.43,.68,src.r)));
        }
        if(i==1) {
            float contact=smoothstep(-3.4,-.36,x-212.-.57*(y-431.));
            return 1.-contact*(smoothstep(-.012,.031,src.b-src.g)*smoothstep(.040,.103,src.g)*(1.-smoothstep(.43,.68,src.r)));
        }
        if(i==2) {
            float contact=smoothstep(-3.4,-.36,y-225.4-.452*(x-476.));
            return 1.-contact*(smoothstep(-.012,.031,src.b-src.g)*smoothstep(.040,.103,src.g)*(1.-smoothstep(.43,.68,src.r)));
        }
        if(i==3) {
            float contact=smoothstep(-3.4,-.36,x-609.-.85*(y-29.));
            return 1.-contact*(smoothstep(-.012,.031,src.b-src.g)*smoothstep(.040,.103,src.g)*(1.-smoothstep(.43,.68,src.r)));
        }
    }
    if(iris_slot==1068) {
        float x=p.x*2.4175000-576.5000000;
        float y=p.y*2.4166667-222.5000000;
        if(i==0) {
            float contact=smoothstep(-.82,1.23,18.5+.226*(y-226.)+.00064*(y-226.)*(y-226.)-x);
            return 1.-contact*(1.);
        }
        if(i==1) {
            float contact=smoothstep(-.82,1.23,x-688.1-.086*(y-92.)+.00077*(y-92.)*(y-92.));
            return 1.-contact*(1.);
        }
    }
    return 1.;
}

vec4 side_lock(sampler2D plate,vec2 p,int i,float t) {
    if(iris_slot==933 && i==1) {
        vec2 scale=vec2(2.40000000,2.40000000);
        vec2 xy=p*scale-vec2(965.50000000,418.50000000);
        float x=xy.x;
        float u=x-497.0000;
        float d=xy.y-340.0000+u*(0.9310000+u*0.00174000);
        float fade=smoothstep(482.0000,488.0000,x)*(1.-smoothstep(518.0000,522.0000,x));
        fade*=smoothstep(-1.16,1.02,d)*(1.-smoothstep(11.8000,14.8000,d));
        fade*=smoothstep(.01,.26,t);
        if(fade>.0001) {
            float along=525.80000+.149*u;
            float z=along-497.0000;
            float v=340.0000-z*(0.9310000+z*0.00174000)+max(.24,d);
            vec2 sample_at=p+(vec2(along,v)-xy)/scale;
            return vec4(textureLod(plate,(sample_at-cg_sheet.xy)/cg_sheet.zw,0.).rgb,fade);
        }
    }
    if(iris_slot==977 && i==2) {
        vec2 scale=vec2(2.40000000,2.40000000);
        vec2 xy=p*scale-vec2(214.50000000,250.50000000);
        float x=xy.x;
        float u=x-476.0000;
        float d=xy.y-227.8500+u*(-0.4520000+u*0.00000000);
        float fade=smoothstep(450.0000,456.0000,x)*(1.-smoothstep(485.0000,489.0000,x));
        fade*=smoothstep(-1.16,1.02,d)*(1.-smoothstep(12.1000,15.1000,d));
        fade*=smoothstep(.01,.26,t);
        if(fade>.0001) {
            float along=499.50000+.149*u;
            float z=along-476.0000;
            float v=227.8500-z*(-0.4520000+z*0.00000000)+max(.24,d);
            vec2 sample_at=p+(vec2(along,v)-xy)/scale;
            return vec4(textureLod(plate,(sample_at-cg_sheet.xy)/cg_sheet.zw,0.).rgb,fade);
        }
    }
    return vec4(0.);
}

// Remove only the pen that belongs to this moving eyelid. The two
// source samples come from the same lock or the adjacent orbital skin.
vec4 crease_bank(sampler2D plate,vec2 p,int i,float t,out float beyond) {
    beyond=0.;
    vec4 key=vec4(0.);
    vec4 axis=vec4(0.);
    vec4 co=vec4(0.);
    vec4 last=vec4(0.);
    vec2 flow=vec2(0.);
    if(iris_slot==933) {
        if(i==0) {
            key=vec4(450.2083333,198.5416667,2.4,2.4);
            axis=vec4(0.9240168,0.3823518,94.154129,3.34);
            co=vec4(-29.8144587,6.7970779,14.8444992,-5.2882298);
            last=vec4(14.9663517,-1.5336303,-0.3,-0.39);
            flow=vec2(0.,0.);
        }
        if(i==1) {
            key=vec4(575.2083333,280.2083333,2.4,2.4);
            axis=vec4(0.8762159,0.4819187,114.1271221,3.74);
            co=vec4(-40.0214339,7.7532656,28.506117,-14.7331158);
            last=vec4(11.4107581,6.9458095,-0.86,-1.04);
            flow=vec2(2.94,0.);
        }
    }
    if(iris_slot==977) {
        if(i==0) {
            key=vec4(109.7916667,342.0833333,2.4,2.4);
            axis=vec4(0.5636383,-0.8260217,51.4514334,2.96);
            co=vec4(-22.8842216,-0.0082403,13.0158495,0.3870582);
            last=vec4(9.8861932,-0.3710128,1.62,1.36);
            flow=vec2(0.,0.);
        }
        if(i==1) {
            key=vec4(160.4166667,289.375,2.4,2.4);
            axis=vec4(0.787505,-0.6163083,43.8092456,2.88);
            co=vec4(-15.2057881,2.435608,5.6790403,0.5816795);
            last=vec4(9.6047925,-3.0584546,0.59,0.72);
            flow=vec2(0.,0.);
        }
        if(i==2) {
            key=vec4(283.5416667,182.7083333,2.4,2.4);
            axis=vec4(0.5225621,-0.8526013,36.3593179,2.88);
            co=vec4(-20.4459132,-2.7226086,20.7881479,-1.2843599);
            last=vec4(-0.3597743,4.0032812,1.91,1.77);
            flow=vec2(0.,0.);
        }
        if(i==3) {
            key=vec4(321.6666667,127.7083333,2.4,2.4);
            axis=vec4(0.5968643,-0.8023422,51.1003914,2.74);
            co=vec4(-25.2432172,1.1305428,17.5320874,-7.3586399);
            last=vec4(7.6985146,6.2650448,0.73,0.67);
            flow=vec2(0.,0.);
        }
    }
    if(iris_slot==1068) {
        if(i==0) {
            key=vec4(286.246122,157.2413793,2.4175,2.4166667);
            axis=vec4(0.9669498,-0.2549669,103.9350759,3.96);
            co=vec4(-57.1395765,2.3672723,45.3889095,-2.2828632);
            last=vec4(11.96893,-0.1606089,0.44,0.62);
            flow=vec2(0.,0.);
        }
        if(i==1) {
            key=vec4(455.0155119,115.2413793,2.4175,2.4166667);
            axis=vec4(0.9382803,-0.3458759,135.8869015,3.77);
            co=vec4(-45.8708029,14.6343978,37.1452662,-20.113682);
            last=vec4(9.0107107,5.3582293,-0.31,0.13);
            flow=vec2(0.,0.);
        }
    }
    if(axis.z<.001) {return vec4(0.);}
    vec2 normal=vec2(-axis.y,axis.x);
    vec2 xy=(p-key.xy)*key.zw;
    float u=dot(xy,axis.xy)/axis.z;
    if(abs(u)>1.10) {return vec4(0.);}
    float q=co.x+u*(co.y+u*(co.z+u*(co.w+u*(last.x+u*last.y))));
    float slope=(co.y+u*(2.*co.z+u*(3.*co.w+u*(4.*last.x+5.*u*last.y))))/axis.z;
    float h=axis.w+flow.x*(1.-smoothstep(-.83,-.31,u));
    if(iris_slot==1068 || iris_slot==1070) {h+=1.63;}
    float d=dot(xy,normal)-q;
    beyond=(1.-smoothstep(-.045*axis.w,.78*axis.w,d))*(1.-smoothstep(.987,1.098,abs(u)));
    float alpha=(1.-smoothstep(.85*h,1.37*h,abs(d)))*(1.-smoothstep(.986,1.095,abs(u)));
    if(alpha<.001) {return vec4(0.);}
    vec2 ray=vec2(mix(last.z,last.w,smoothstep(-.82,.91,u)),1.);
    float advance=clamp(dot(normal-slope*axis.xy,ray),.58,2.4);
    vec2 step_uv=ray/(advance*key.zw*cg_sheet.zw);
    vec2 uv=(p-cg_sheet.xy)/cg_sheet.zw;
    vec3 outer=textureLod(plate,uv-step_uv*(1.56*h+d),0.).rgb;
    vec3 inside=textureLod(plate,uv+step_uv*(1.33*h-d),0.).rgb;
    float warm=smoothstep(.74,.92,min(outer.r,inside.r));
    warm*=1.-smoothstep(.084,.29,distance(outer,inside));
    vec3 raised=mix(outer,inside,warm*smoothstep(-.99,.98,d/h));
    bool carry=iris_slot==994||iris_slot==1068||iris_slot==1070||
        (i==1&&(iris_slot==776||iris_slot==777||iris_slot==933||iris_slot==935||iris_slot==996||iris_slot==997));
    if(carry) {
        vec2 atlas_uv=(p-iris_crop.xy)/iris_crop.zw;
        if(atlas_uv.x>0. && atlas_uv.x<1. && atlas_uv.y>0. && atlas_uv.y<1.) {
            vec4 strand=textureLod(iris_patch,atlas_uv,0.);
            // Both banks and the portion revealed under the old eyelash use
            // one cross-section, even on strong changes of hair colour.
            float band=smoothstep(-1.26*h,.14*h,d)*strand.a;
            raised=mix(raised,strand.rgb,band);
        }
    }
    return vec4(raised,alpha*smoothstep(.006,.073,t));
}

vec3 iris_local(sampler2D plate, vec3 source, vec2 p, int i, float shut) {
    float clear_eyelid=temple_gate(source,p,i);
    if(clear_eyelid>.0001) {
        vec4 crossing=side_lock(plate,p,i,shut);
        source=mix(source,crossing.rgb,crossing.a*clear_eyelid);
        clear_eyelid*=1.-crossing.a;
    }
    if(iris_slot==977 && i==0) {
        vec2 span=vec2(2.4000000,2.4000000);
        vec2 q=p*span-vec2(314.5000000,820.0000000);
        vec2 axis=vec2(0.618000,0.786000);
        float edge=length(vec2(dot(q,axis)/8.80000,dot(q,vec2(-axis.y,axis.x))/2.93000));
        if(edge<1.51) {
            float touch=(1.-smoothstep(.62,1.2,edge))*smoothstep(.137,.58,shut);
            vec2 offset=(vec2(9.000000,1.000000)-q*0.78000)/span;
            vec3 next_to=textureLod(plate,(p+offset-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
            source=mix(source,next_to,(1.-smoothstep(1.10,1.49,edge))*smoothstep(.05,.24,shut));
            clear_eyelid*=1.-touch;
        }
    }
    if(iris_slot==977 && i==1) {
        vec2 span=vec2(2.4000000,2.4000000);
        vec2 q=p*span-vec2(399.9000000,751.8000000);
        vec2 axis=vec2(0.230000,0.973000);
        float edge=length(vec2(dot(q,axis)/5.70000,dot(q,vec2(-axis.y,axis.x))/4.70000));
        if(edge<1.51) {
            float touch=(1.-smoothstep(.62,1.2,edge))*smoothstep(.137,.58,shut);
            vec2 offset=(vec2(5.600000,8.700000)-q*0.78000)/span;
            vec3 next_to=textureLod(plate,(p+offset-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
            source=mix(source,next_to,(1.-smoothstep(1.10,1.49,edge))*smoothstep(.05,.24,shut));
            clear_eyelid*=1.-touch;
        }
    }
    if(iris_slot==977 && i==2) {
        vec2 span=vec2(2.4000000,2.4000000);
        vec2 q=p*span-vec2(740.3000000,444.3000000);
        vec2 axis=vec2(0.829000,0.560000);
        float edge=length(vec2(dot(q,axis)/9.64000,dot(q,vec2(-axis.y,axis.x))/4.85000));
        if(edge<1.51) {
            float touch=(1.-smoothstep(.62,1.2,edge))*smoothstep(.137,.58,shut);
            vec2 offset=(vec2(9.200000,11.200000)-q*0.78000)/span;
            vec3 next_to=textureLod(plate,(p+offset-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
            source=mix(source,next_to,(1.-smoothstep(1.10,1.49,edge))*smoothstep(.05,.24,shut));
            clear_eyelid*=1.-touch;
        }
    }
    if(iris_slot==977 && i==1) {
        vec2 span=vec2(2.4000000,2.4000000);
        vec2 q=p*span-vec2(214.5000000,250.5000000);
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
    }
    if(iris_slot==1068 && i==1) {
        vec2 span=vec2(2.4175000,2.4166667);
        vec2 q=p*span-vec2(1265.4000000,329.5000000);
        float rim=q.x-q.y*0.079000;
        float narrow=smoothstep(-.75,1.15,rim)*(1.-smoothstep(10.9,13.4,rim));
        narrow*=smoothstep(-18.,-6.2,q.y)*(1.-smoothstep(11.,18.,q.y));
        narrow*=smoothstep(.009,.29,shut);
        if(narrow>.001) {
            vec2 offset=vec2(0.079000,1.)*(-23.0-.81*q.y)/span;
            vec3 hair=textureLod(plate,(p+offset-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
            source=mix(source,hair,narrow);
            clear_eyelid*=1.-narrow;
        }
    }
    if(clear_eyelid<.001) {return source;}
    float beyond=0.;
    vec4 bank=crease_bank(plate,p,i,shut,beyond);
    source=mix(source,bank.rgb,bank.a*clear_eyelid);
    vec4 b = texelFetch(cg_lookup,ivec2(i,6),0);
    vec4 chart = texelFetch(cg_lookup,ivec2(i,5),0);
    vec2 metric = texelFetch(cg_lookup,ivec2(i,7),0).xy;
    vec2 axis = chart.zw;
    vec2 diff = (p-chart.xy)*metric;
    vec2 point = vec2(dot(diff,axis),dot(diff,vec2(-axis.y,axis.x)));
    float weight = b.z;
    if((iris_slot==677 && i==0)||(iris_slot==931 && i>0)||iris_slot==932) {
        float residual=0.;
        if(iris_slot==677) {
            residual=length((p-vec2(446.43,293.06))/vec2(1.39,2.43));
        } else if(iris_slot==931 && i==1) {
            residual=length((p-vec2(569.97,132.25))/vec2(1.66,2.65));
        } else if(i%2==1) {
            residual=length((p-vec2(336.34,200.34))/vec2(2.26,2.12));
        } else {
            residual=length((p-vec2(289.56,226.12))/vec2(1.63,1.67));
        }
        if(residual<1.49) {
            vec4 outside=textureLod(iris_patch,(p-iris_crop.xy)/iris_crop.zw,0.);
            float amount=smoothstep(.143,.318,shut)*(1.-smoothstep(.54,1.49,residual));
            source=mix(source,outside.rgb,amount*outside.a);
        }
    }
    if(point.x<b.x-1.54*weight-3. || point.x>b.y+1.54*weight+3.) {return source;}
    vec4 curve=contour_at(point.x,i);
    float y=point.y;
    bool lf_skip=y<curve.x-2.*weight-3.;
    if((lf_skip && (!lf_valid || y<curve.x-4.*weight-5.)) || y>max(curve.w,curve.z)+weight*1.94+4.) {return source;}
    vec2 uv=(p-iris_crop.xy)/iris_crop.zw;
    bool donor=iris_slot==491||iris_slot==492;
    if(uv.x<0. || uv.y<0. || uv.x>1. || uv.y>(donor?.5-1./float(textureSize(iris_patch,0).y):1.)) {if(!lf_valid){return source;} lf_skip=true;}
    vec4 pigment=textureLod(iris_patch,uv,0.);
    pigment.a*=clear_eyelid;
    pigment.rgb=mix(pigment.rgb,source,beyond);
    if(iris_slot==476 && i==1) {
        float art_x=(p.x-100.)/.75;
        float side=365.54+.414*(p.y-120.);
        float cut=smoothstep(-3.15,-1.12,art_x-side)*(1.-smoothstep(8.7,10.62,art_x-side));
        float across=smoothstep(120.53,122.44,p.y)*(1.-smoothstep(127.48,129.83,p.y));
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
        if(cg_sheet.z<700.) {
            float nick=smoothstep(303.5,305.12,p.y)*(1.-smoothstep(307.51,309.44,p.y));
            nick*=1.-smoothstep(.016,1.09,abs(art_x-533.5));
            band=max(band,nick);
        }
        float along=311.35+.2*(p.y-296.);
        vec2 at=p+vec2(-.111*sx*(along-p.y),along-p.y);
        vec3 follow=textureLod(plate,(at-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        pigment.rgb=mix(pigment.rgb,follow,band);
        pigment.a=max(pigment.a,band);
    }

    if((iris_slot==198||iris_slot==200) && i==1) {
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
    if(iris_slot==1068 && i==1 && p.x>526.45 && p.x<529.11 && p.y>135.48 && p.y<140.36) {
        float gate=smoothstep(526.45,526.89,p.x)*(1.-smoothstep(528.04,529.11,p.x));
        gate*=smoothstep(135.48,137.46,p.y)*(1.-smoothstep(139.26,140.36,p.y));
        vec3 above_lock=textureLod(plate,(vec2(p.x,134.53)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 below_lock=textureLod(plate,(vec2(p.x,141.51)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 bare_lock=mix(above_lock,below_lock,smoothstep(134.53,141.51,p.y));
        return mix(source,bare_lock,gate*smoothstep(.119,.641,shut));
    }
    if(iris_slot==1019 && i==1) {
        float cut_x=p.x-(665.69-1.027*(p.y-196.5));
        float old_nib=smoothstep(193.61,195.81,p.y)*(1.-smoothstep(199.89,201.59,p.y));
        old_nib*=smoothstep(-5.88,-4.01,cut_x)*(1.-smoothstep(-.79,.35,cut_x));
        vec3 margin=textureLod(iris_patch,(vec2(657.22,198.71)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        vec3 edge_ink=textureLod(plate,(vec2(660.16+clamp(cut_x,-.85,.95),201.99)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 resolved=mix(margin,edge_ink,smoothstep(-1.45,-.04,cut_x));
        pigment.a=max(pigment.a,old_nib);
        pigment.rgb=mix(pigment.rgb,resolved,old_nib/max(.0001,pigment.a));
    }
    if(iris_slot==1020 && i==1) {
        float cut_x=p.x-(491.18-.453*(p.y-300.));
        float old_nib=smoothstep(295.84,298.22,p.y)*(1.-smoothstep(301.54,302.98,p.y));
        old_nib*=smoothstep(488.64,490.43,p.x)*(1.-smoothstep(493.48,494.84,p.x));
        vec3 margin=textureLod(iris_patch,(vec2(488.21,299.77)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        vec2 side_uv=(vec2(495.09-.07*(p.y-300.),p.y)-cg_sheet.xy)/cg_sheet.zw;
        vec3 hair=textureLod(plate,side_uv,0.).rgb;
        vec3 resolved=mix(margin,hair,smoothstep(-.66,.72,cut_x));
        pigment.a=max(pigment.a,old_nib);
        pigment.rgb=mix(pigment.rgb,resolved,old_nib/max(.0001,pigment.a));
    }
    if(iris_slot==892 && i==3) {
        float cut_x=p.x-(694.1+.027*(p.y-191.4));
        float old_nib=smoothstep(184.48,187.98,p.y)*(1.-smoothstep(192.81,195.4,p.y));
        old_nib*=smoothstep(-1.15,-.28,cut_x)*(1.-smoothstep(2.86,4.39,cut_x));
        vec3 margin=textureLod(iris_patch,(vec2(691.66,191.28)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        vec2 side_uv=(vec2(695.49+max(.0,cut_x),196.33)-cg_sheet.xy)/cg_sheet.zw;
        vec3 hair=textureLod(plate,side_uv,0.).rgb;
        vec3 resolved=mix(margin,hair,smoothstep(-.77,.37,cut_x));
        pigment.a=max(pigment.a,old_nib);
        pigment.rgb=mix(pigment.rgb,resolved,old_nib/max(.0001,pigment.a));
    }

 if(iris_slot==192 && i==2) {
  float patch_gate=smoothstep(662.5,664.44,p.x)*(1.-smoothstep(668.03,670.48,p.x));
  patch_gate*=smoothstep(57.91,59.41,p.y)*(1.-smoothstep(61.95,63.27,p.y));
  vec3 clean=textureLod(plate,(vec2(669.51,63.41)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
  pigment.a=max(pigment.a,patch_gate);
  pigment.rgb=mix(pigment.rgb,clean,patch_gate/max(.0001,pigment.a));
 }
    if(iris_slot==933 && i==0) {
        float from_strand=p.x-(407.76-.204*(p.y-198.05));
        float brush=smoothstep(187.8,191.94,p.y)*(1.-smoothstep(198.,201.16,p.y));
        brush*=smoothstep(-.62,.68,from_strand)*(1.-smoothstep(7.33,8.96,from_strand));
        vec2 shift=vec2(406.87+.62*max(.0,from_strand),206.95);
        vec3 upper=textureLod(plate,(shift-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        pigment.a=max(pigment.a,brush);
        pigment.rgb=mix(pigment.rgb,upper,brush/max(.0001,pigment.a));
    }
    if(iris_slot==670 && i==1) {
        float side=633.94-.443*(p.y-247.5);
        float depth_side=p.x-side;
        float cut=smoothstep(238.78,242.7,p.y)*(1.-smoothstep(253.78,256.83,p.y));
        cut*=smoothstep(-2.5,-1.18,depth_side)*(1.-smoothstep(639.84,641.26,p.x));
        vec2 shade_uv=(vec2(630.47-.302*(p.y-247.5)+max(.0,depth_side),256.2+.43*(p.y-247.5))-cg_sheet.xy)/cg_sheet.zw;
        vec3 follow=textureLod(plate,shade_uv,0.).rgb;
        vec3 mid=textureLod(iris_patch,(vec2(627.5,247.4)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        vec3 fitted=mix(mid,follow,smoothstep(-.91,.35,depth_side));
        pigment.a=max(pigment.a,cut);
        pigment.rgb=mix(pigment.rgb,fitted,cut/max(.0001,pigment.a));
    }
    lf_skip=lf_skip || pigment.a<.001;
    if(lf_skip && !lf_valid) {return source;}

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
    if(iris_slot==858||iris_slot==859||iris_slot==860) {
        aa=mix(aa,1.28,smoothstep(.034,.277,shut));
    }
    if(iris_slot==233||iris_slot==234) {
        aa=mix(aa,1.17,smoothstep(.045,.28,shut));
    }
    if(iris_slot==739) {
        aa=mix(aa,1.16,smoothstep(.024,.29,shut));
    }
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
    if((iris_slot==233||iris_slot==234) && i==1) {
        float stride=(b.y-b.x)*.083;
        vec4 left=contour_at(max(b.x,point.x-stride),i);
        vec4 right=contour_at(min(b.y,point.x+stride),i);
        float near_mid=.25*(left.x+left.y+right.x+right.y);
        float drive=smoothstep(.01,.275,shut)*(1.-smoothstep(.75,.985,wing));
        a=mix(a,near_mid,.59*drive);
        w0=mix(w0,.5*(left.y-left.x+right.y-right.x),.38*drive);
    }
    float center=mix(a,meet,shut)-crown*width_swing;
    float pressure=.92-.12*x*x+.12*outer+.135*sin(4.8*u+.6);
    float width=mix(w0,weight*pressure,travel);
    if(iris_slot==192||iris_slot==195||iris_slot==196||iris_slot==197||iris_slot==577||iris_slot==615||iris_slot==662||iris_slot==663||iris_slot==664||iris_slot==779||iris_slot==797||iris_slot==798||iris_slot==889||iris_slot==964||iris_slot==965||iris_slot==977||iris_slot==986||iris_slot==987||iris_slot==988||iris_slot==991||iris_slot==1068) {
        float rise_phase=smoothstep(.052,.34,shut)*(1.-smoothstep(.47,.925,shut));
        float crest=iris_slot==192 && i<2?.85:(iris_slot==999?.226:.462);
        crest+=.116*outer-.061*wing*wing;
        center-=weight*arc*crest*rise_phase;
        float brush_phase=smoothstep(.035,.285,shut);
        aa=max(aa,(1.27+.54*smoothstep(7.,17.,weight))*brush_phase);
        width*=1.-.118*rise_phase*smoothstep(.43,.99,wing);
    }
    if(iris_slot==615) {
        // Carry the eye's tilt in its tangent frame. Let the leading wing
        // lag a little; roll the centre from convex to concave late.
        float progress=smoothstep(.036,.288,shut);
        float upper=weight*(-3.46+1.95*x*x+.697*outer+.204*outer*wing);
        float rest=weight*(1.336-.652*x*x-.11*outer+.153*sin(5.63*outer+.438));
        float arch_y=mix(upper,rest,shut)-.49*weight*arc*width_swing;
        center=mix(center,arch_y,.82*progress);
        float wing_span=1.-smoothstep(.475,.978,wing);
        float brush_width=weight*(.63+.37*wing_span+.146*sin(5.77*outer-.43));
        width=mix(width,brush_width,.86*progress);
        aa=mix(aa,2.06,progress);
    }
    width*=1.-.48*smoothstep(.65,1.,wing);
    if(iris_slot==232 && i==0) {
        // The original ink narrows obliquely, to the left of the side lock.
        float flick=smoothstep(.564,.968,shut)*smoothstep(.398,.829,x);
        width*=1.-.935*flick;
    }
    float radius=max(.23,.5*width);
    if(lf_skip) {return lf_follow(plate,(p-cg_sheet.xy)/cg_sheet.zw,chart.zw/(max(.00001,dot(chart.zw,chart.zw))*metric*cg_sheet.zw),vec2(-chart.w,chart.z)/(max(.00001,dot(chart.zw,chart.zw))*metric*cg_sheet.zw),source,i,(point.x-b.x)/(b.y-b.x),y,center,.5*(curve.x+curve.y),radius,weight,shut);}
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
    if(iris_slot==192||iris_slot==195||iris_slot==196||iris_slot==197||iris_slot==577||iris_slot==615||iris_slot==662||iris_slot==663||iris_slot==664||iris_slot==779||iris_slot==797||iris_slot==798||iris_slot==889||iris_slot==964||iris_slot==965||iris_slot==977||iris_slot==986||iris_slot==987||iris_slot==988||iris_slot==991||iris_slot==1068) {
        float lift_phase=smoothstep(.092,.38,shut)*(1.-smoothstep(.52,.857,shut));
        lower_path+=weight*lift_phase*(arc*(iris_slot==192?.53:.32)-.188*wing*wing);
    }
    if(donor) {
        // The native closed stroke ends inside both open canthi. Narrow
        // the visible iris to match those endpoints as they slide inward.
        float aspect=(i==0?1.25:1.31);
        float slide=(i==0?.063:-.084)+(iris_slot==492?(i==0?.105:-.047):0.);
        float travel_x=(x-slide)*aspect;
        float pupil=max(.0,1.-travel_x*travel_x);
        float roundoff=smoothstep(.14,.33,shut)*(1.-smoothstep(.67,.81,shut));
        float rim=mix(pupil,pupil*sqrt(max(.0,pupil)),.72*roundoff);
        float donor_floor=center+clearance*rim+.52*weight;
        donor_floor+=weight*.26*pupil*roundoff;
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
    if(iris_slot==465||iris_slot==466||iris_slot==467||iris_slot==468) {
        float pull=smoothstep(.36,.79,x)*smoothstep(.135,.312,shut);
        transition=mix(transition,1.,pull);
        float flank=smoothstep(.58,.885,x)*smoothstep(.125,.315,shut);
        lower_path=mix(lower_path,center+.58*radius,flank);
    }
    if(iris_slot==546||iris_slot==547||iris_slot==550||iris_slot==575||iris_slot==576||iris_slot==1071) {
        float shoulder=exp(-30.*(x+.67)*(x+.67));
        float lead=smoothstep(.093,.275,shut)*(1.-smoothstep(.37,.635,shut));
        if(iris_slot==550) {
            lower_path+=weight*shoulder*lead*(i==0?.374:.289);
        } else {
            lower_path+=weight*shoulder*lead*(i==0?.152:.208);
        }
        aa*=1.+.289*lead*smoothstep(.52,.904,wing);
    }
    if(iris_slot==620 && i==0) {
        float tail=1.-smoothstep(-.94,-.677,x);
        float lift=tail*smoothstep(.157,.386,shut);
        transition=mix(transition,1.,lift);
        lower_path=mix(lower_path,center+.43*radius,lift);
    }
    if((iris_slot==1068 && i==0)||iris_slot==1083) {
        float half_step=(b.y-b.x)*.083;
        float l=contour_at(max(b.x,point.x-half_step),i).z;
        float r=contour_at(min(b.y,point.x+half_step),i).z;
        float ease=smoothstep(.114,.298,shut)*(1.-smoothstep(.349,.64,shut));
        native_floor=mix(native_floor,.5*(l+r),.7*ease);
        transition=mix(transition,smoothstep(.117,.35,shut),.689*ease);
        lower_path-=weight*.365*smoothstep(.625,.985,wing)*ease;
    }
    if((iris_slot==1020 && i==2)||(iris_slot==1021 && i==0)) {
        float stride_y=(b.y-b.x)*.098;
        float lo_a=contour_at(max(b.x,point.x-stride_y),i).z;
        float lo_b=contour_at(min(b.y,point.x+stride_y),i).z;
        float roll_lid=smoothstep(.103,.281,shut)*(1.-smoothstep(.353,.608,shut));
        native_floor=mix(native_floor,.5*(lo_a+lo_b),.69*roll_lid);
        transition=mix(transition,smoothstep(.115,.357,shut),.61*roll_lid);
        lower_path-=weight*.27*smoothstep(.528,.957,wing)*roll_lid;
    }
    if(iris_slot==615) {
        // The native lower line has two abrupt corners. Its screen-space
        // centre and both canthi are measured independently of the upper.
        float bulge=clamp(x+(i==0?-.017:.028),-1.,1.);
        float lift=smoothstep(.128,.324,shut);
        float opening_bowl=1.-bulge*bulge*(.35+.65*bulge*bulge);
        float guide=center+radius+clearance*(.937-.047*outer)*opening_bowl;
        guide+=weight*.062*arc*(1.-roll);
        lower_path=mix(lower_path,guide,lift);
        transition=mix(transition,1.,lift);
    }
    if(iris_slot==232 && i==0) {
        // Let the lower skin and the moving pen meet in an arc.
        float wing_lift=smoothstep(.16,.467,shut)*smoothstep(.327,.788,x);
        lower_path=mix(lower_path,center+.69*radius,wing_lift);
    }
    float floor_y=mix(native_floor,lower_path,transition);
    floor_y-=smoothstep(.77,.89,shut)*(radius+aa);
    float bottom=smoothstep(.14,.31,shut)*smoothstep(floor_y-aa,floor_y+aa,y);
    if(iris_slot==546||iris_slot==547||iris_slot==550||iris_slot==575||iris_slot==576||iris_slot==1071) {
        float beyond=smoothstep(.0,.91,(y-floor_y)/weight);
        float brush=smoothstep(floor_y-1.21*aa,floor_y+1.21*aa,y);
        float advance=smoothstep(.112,.247,shut);
        bottom=mix(bottom,advance*brush,beyond*(1.-smoothstep(.297,.385,shut)));
    }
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
    if(lf_valid) {fold=0.;}
    float shade=1.-smoothstep(.15,1.28,abs(margin-.38));
    skin*=vec3(1.)-relief*(vec3(.007,.029,.022)*shade+vec3(.044,.126,.10)*fold);
    if(iris_slot==977) {
        // Both far eyes meet an almost vertical side lock. Taper the
        // exposed white against it as the moving rim overtakes the corner.
        float lateral=smoothstep(.57,.95,outer);
        float joining=smoothstep(.116,.396,shut);
        float lip=(y-center-radius)/max(.01,weight);
        float trim=joining*lateral*smoothstep(-.3,.46,lip);
        cover=max(cover,trim);
    }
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
    if((iris_slot==858||iris_slot==859) && i==1) {
        float edge=smoothstep(.66,.943,x)*smoothstep(.12,.64,shut);
        root*=1.-.5*edge;
    }
    if(iris_slot==991 && i==1) {
        float taper_side=smoothstep(.51,.86,x)*smoothstep(.338,.66,shut);
        radius*=1.-.72*taper_side;
        root*=1.-.946*taper_side;
    }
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
    if(iris_slot==858||iris_slot==859||iris_slot==860) {
        tip_fade*=.42;
    }
    if(iris_slot==233||iris_slot==234) {
        tip_fade*=.54;
    }
    if(iris_slot==620 && i==0) {
        tip_fade*=mix(1.,.33,(1.-smoothstep(-.93,-.72,x))*smoothstep(.16,.48,shut));
    }
    if(iris_slot==739) {
        tip_fade*=.45;
    }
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
    if((iris_slot==541||iris_slot==543||iris_slot==544) && i==1) {
        float tip_area=smoothstep(.46,.82,outer)*smoothstep(.15,.58,shut);
        tip_fade*=1.-.96*tip_area;
        core*=1.-.23*tip_area;
    }
    if((iris_slot==798||iris_slot==1019||iris_slot==1020) && i==1) {
        float tip_area=smoothstep(.52,.91,outer)*smoothstep(.16,.56,shut);
        tip_fade*=1.-.93*tip_area;
        core*=1.-.44*tip_area;
    }
    if(iris_slot==200 && i==1) {
        float outer_tail=smoothstep(.57,.92,outer)*smoothstep(.22,.73,shut);
        tip_fade*=1.-.97*outer_tail;
        core*=1.-.38*outer_tail;
    }
    if((iris_slot==176||iris_slot==186) && i==1) {
        tip_fade*=1.-.79*smoothstep(.6,.87,outer)*smoothstep(.26,.67,shut);
    }
    if((iris_slot==986||iris_slot==987||iris_slot==988) && i==1) {
        float end_lash=smoothstep(.47,.86,outer)*smoothstep(.15,.53,shut);
        tip_fade*=1.-.94*end_lash;
        core*=1.-.39*end_lash;
    }
    if((iris_slot==720||iris_slot==721||iris_slot==977) && i==2) {
        tip_fade*=1.-.72*smoothstep(.49,.84,wing)*smoothstep(.3,.73,shut);
    }
    if((iris_slot==926||iris_slot==928||iris_slot==947) && i==0) {
        tip_fade*=1.-.83*smoothstep(.52,.81,outer)*smoothstep(.43,.75,shut);
    }
    if(iris_slot==857 && i==1) {
        tip_fade*=1.-.81*smoothstep(.59,.89,outer)*smoothstep(.22,.72,shut);
    }
    if((iris_slot==495||iris_slot==497) && (i==2||i==3)) {
        tip_fade*=1.-.80*smoothstep(.47,.83,wing)*smoothstep(.24,.52,shut);
    }
    if((iris_slot==577 && i==3)||(iris_slot==623 && i==1)) {
        float exit_side=smoothstep(.64,.93,outer)*smoothstep(.39,.83,shut);
        tip_fade*=1.-.98*exit_side;
        core*=1.-.38*exit_side;
    }
    if((iris_slot==16||iris_slot==17||iris_slot==202||iris_slot==204||iris_slot==205) && i==1) {
        float nib_exit=smoothstep(.22,.48,shut)*smoothstep(.48,.82,outer);
        tip_fade*=1.-.89*nib_exit;
    }
    if((iris_slot==18||iris_slot==19||iris_slot==20||iris_slot==21||iris_slot==175) && i==1) {
        float nib_exit=smoothstep(.18,.42,shut)*smoothstep(.62,.94,outer);
        tip_fade*=1.-.92*nib_exit;
        core*=1.-.47*nib_exit;
    }
    if(iris_slot==232 && i==0) {
        float nib_exit=smoothstep(.735,.915,shut)*smoothstep(503.7,523.7,p.x);
        tip_fade*=1.-nib_exit;
        core*=1.-nib_exit;
    }
    if(iris_slot==232 && i==1) {
        tip_fade*=1.-.94*smoothstep(.59,.81,outer)*smoothstep(.53,.78,shut);
    }
    if(iris_slot==615||iris_slot==797||iris_slot==798||iris_slot==964||iris_slot==965||iris_slot==977||iris_slot==1068) {
        float trim=smoothstep(.55,.87,wing)*smoothstep(.104,.416,shut);
        tip_fade*=1.-.958*trim;
        core*=1.-.27*trim;
    }
    if(iris_slot==577) {
        float side_end=smoothstep(.59,.91,wing)*smoothstep(.134,.476,shut);
        tip_fade*=1.-.955*side_end;
        core*=1.-.35*side_end;
    }
    if(iris_slot==615) {
        float follow=smoothstep(.091,.368,shut);
        float rim=smoothstep(.39,.892,wing);
        float end_weight=1.-smoothstep(.664,.985,wing);
        // Fine translucent tips are swept at four different offsets in
        // the direction of the actual rise at each corner.
        float micro=0.;
        for(int n=0;n<4;n++) {
            float k=float(n);
            float fibre_u=clamp((wing-.425)/(.42+.026*k),0.,1.);
            float curl=(.21+.16*k)*fibre_u*fibre_u-.33+.16*k;
            float beam=height+curl*mix(.52,1.,shut);
            float sail=1.-smoothstep(.026,.134+.087*(1.-fibre_u),abs(beam));
            float fibre=sail*(1.-smoothstep(.662+.047*k,.838+.052*k,wing));
            micro=max(micro,fibre);
        }
        float fine=max(core*end_weight,micro*.883);
        core=mix(core,fine,follow*rim);
        tip_fade*=1.-.84*follow;
        ink=mix(ink,min(vec3(.40,.25,.28),ink+vec3(.107,.026,.053)),rim*follow*.64);
    }
    ink=mix(ink,min(vec3(1.),skin+.17),reflect*gloss);
    result=mix(result,ink,max(core,ends*tip_fade*travel));
    if(donor) {
        // HIY13B supplies the original closing brush, ink reflections and
        // crease. Register that tiny region to the moving margin.
        vec2 shift=(native_y-center)*vec2(-axis.y,axis.x)/max(.00001,dot(axis,axis))/metric;
        vec2 donor_uv=uv+shift/iris_crop.zw+vec2(0.,.5);
        vec4 painted=textureLod(iris_patch,donor_uv,0.);
        float brush=smoothstep(.117,.347,shut);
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
        if(iris_slot==492) {
            float matte_loss=smoothstep(.091,.302,painted.g)*smoothstep(.185,.58,underneath);
            matte_loss*=(1.-gleam)*(1.-smoothstep(.15,.69,ground.g));
            matte_loss*=1.-smoothstep(.64,.766,shut);
            painted.rgb=mix(painted.rgb,min(painted.rgb,.79*ground+vec3(.108,.046,.046)),matte_loss);
        }
        // The donor above the margin is a reddish pen painted on
        // ivory. Transfer only the pen density to the face behind the
        // lashes. Its light undercoat cannot occlude a foreground lock.
        float rim_height=(center-y)/weight;
        float pen_area=smoothstep(.546,.991,rim_height);
        float clear_base=smoothstep(.184,.459,painted.g);
        float air=max(pen_area,clear_base*smoothstep(.38,.71,rim_height));
        air*=1.-gleam;
        float ink_density=clamp(.966-painted.g,.0,.487);
        float blush=smoothstep(.065,.181,painted.r-painted.g);
        float showing=smoothstep(.503,.729,ground.r);
        float skin_ink=ink_density*blush*showing;
        vec3 creased=max(vec3(0.),ground-skin_ink*vec3(.59,.96,.91));
        painted.rgb=mix(painted.rgb,creased,air);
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
        if((iris_slot==738 && i==0)||(iris_slot==892 && (i==2||i==3))) {
            float join_edge=smoothstep(.14,.28,pigment.r)*(1.-smoothstep(.64,.78,pigment.r));
            float nearness=1.-smoothstep(-.40,1.88,ink_edge/aa);
            float touch=join_edge*nearness*(1.-smoothstep(.19,.53,shut));
            bridge=mix(bridge,min(bridge,ink+vec3(.038)),touch*.88);
            result=mix(result,min(result,bridge),.28*touch);
        }
        if((iris_slot==195||iris_slot==196||iris_slot==197) && (i==2||i==3)) {
            float join_edge=smoothstep(.14,.28,pigment.r)*(1.-smoothstep(.64,.78,pigment.r));
            float nearness=1.-smoothstep(-.40,1.88,ink_edge/aa);
            float touch=join_edge*nearness*(1.-smoothstep(.19,.53,shut));
            bridge=mix(bridge,min(bridge,ink+vec3(.038)),touch*.88);
            result=mix(result,min(result,bridge),.28*touch);
        }
        if(iris_slot==192||iris_slot==195||iris_slot==196||iris_slot==197||iris_slot==577||iris_slot==615||iris_slot==662||iris_slot==663||iris_slot==664||iris_slot==779||iris_slot==797||iris_slot==798||iris_slot==889||iris_slot==964||iris_slot==965||iris_slot==977||iris_slot==986||iris_slot==987||iris_slot==988||iris_slot==991||iris_slot==1068) {
            float eyelash_at=(y-center)/weight;
            float swept_tip=1.-smoothstep(-.53,-.052,eyelash_at);
            float emerging=1.-smoothstep(-1.05,-.49,eyelash_at);
            float dark_lock=1.-smoothstep(.36,.74,max(pigment.r,pigment.g));
            float under_ink=1.-smoothstep(-.91,.06,eyelash_at);
            float cutout=1.-smoothstep(.20,.799,depth);
            front=dark_lock*emerging*cutout;
            bridge=mix(min(result,pigment.rgb),pigment.rgb,under_ink);
        }
        if((iris_slot==11 && (i==1)) || (iris_slot==16 && (i==0)) || (iris_slot==17 && (i==0)) || (iris_slot==18 && (i==1)) || (iris_slot==19 && (i==1)) || (iris_slot==20 && (i==1)) || (iris_slot==21 && (i==1)) || (iris_slot==476 && (i==0)) || (iris_slot==487 && (i==0)) || (iris_slot==488 && (i==0)) || (iris_slot==489 && (i==0)) || (iris_slot==541 && (i==0)) || (iris_slot==542 && (i==0)) || (iris_slot==543 && (i==0)) || (iris_slot==544 && (i==0)) || (iris_slot==546 && (i==1)) || (iris_slot==547 && (i==1)) || (iris_slot==587 && (i==0 || i==1)) || (iris_slot==677 && (i==1)) || (iris_slot==1071 && (i==1))) {
            float margin=smoothstep(.58*radius,1.26*radius,center-y);
            front*=margin;
        }
        if((iris_slot==193 && (i==4 || i==5)) || (iris_slot==202 && (i==1)) || (iris_slot==204 && (i==1)) || (iris_slot==205 && (i==1)) || (iris_slot==620 && (i==0 || i==1))) {
            float margin=smoothstep(.58*radius,1.26*radius,center-y);
            front*=margin;
        }
        if((iris_slot==11 && (i==0)) || (iris_slot==190 && (i==0 || i==1)) || (iris_slot==193 && (i==6)) || (iris_slot==232 && (i==0 || i==1)) || (iris_slot==495 && (i==3)) || (iris_slot==497 && (i==3)) || (iris_slot==499 && (i==0)) || (iris_slot==623 && (i==0 || i==1 || i==2)) || (iris_slot==670 && (i==0 || i==1)) || (iris_slot==1083 && (i==1))) {
            float tip_visible=smoothstep(.58*radius,1.26*radius,center-y);
            front*=tip_visible;
        }
        if(iris_slot==1077 && i==0) {
            // No overhang on the still-open side of the upper stroke.
            front*=smoothstep(.61*radius,1.22*radius,center-y);
        }
        if(iris_slot==933||iris_slot==977||iris_slot==1068) {
            float tip_depth=(y-center)/max(.001,weight);
            float uncovered=1.-smoothstep(-1.08,-.28,tip_depth);
            float hair_value=max(pigment.r,pigment.g);
            float fibre=1.-smoothstep(.39,.80,hair_value);
            // The reflected rim on the auburn locks is lighter than the core.
            if(iris_slot==996||iris_slot==997) {
                fibre=max(fibre,(1.-smoothstep(.58,.77,pigment.g))*(1.-smoothstep(.85,.986,pigment.r)));
            }
            front=fibre*uncovered*(1.-smoothstep(.46,.82,depth));
            bridge=pigment.rgb;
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
    if(iris_slot==192||iris_slot==663||iris_slot==725) {
        float pale=smoothstep(.814,.94,pigment.r)*smoothstep(.756,.873,pigment.g);
        same*=1.-pale*(1.-smoothstep(.001,.009,distance(result,pigment.rgb)));
    }
    if(iris_slot==1068) {
        float halo=smoothstep(.80,.89,pigment.g)*smoothstep(.95,.991,pigment.r);
        halo*=1.-smoothstep(.001,.008,distance(result,pigment.rgb));
        same*=1.-halo;
    }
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
    if((iris_slot==575) && i==0) {
        float glint_dist=length(p-vec2(393.600,204.550));
        uncover*=smoothstep(2.040,3.240,glint_dist);
    }
    if((iris_slot==575) && i==1) {
        float glint_dist=length(p-vec2(463.350,129.470));
        uncover*=smoothstep(1.920,3.120,glint_dist);
    }
    if((iris_slot==576) && i==0) {
        float glint_dist=length(p-vec2(393.230,205.670));
        uncover*=smoothstep(2.040,3.240,glint_dist);
    }
    if((iris_slot==576) && i==1) {
        float glint_dist=length(p-vec2(463.030,130.850));
        uncover*=smoothstep(1.920,3.120,glint_dist);
    }
    if((iris_slot==195||iris_slot==196||iris_slot==197) && i==2) {
        float glint_dist=length(p-vec2(500.250,127.500));
        uncover*=smoothstep(1.450,2.650,glint_dist);
    }
    if((iris_slot==662) && i==0) {
        float glint_dist=length(p-vec2(238.920,159.700));
        uncover*=smoothstep(1.610,2.810,glint_dist);
    }
    if((iris_slot==193) && i==2) {
        float glint_dist=length(p-vec2(656.520,82.150));
        uncover*=smoothstep(1.300,2.500,glint_dist);
    }
    if((iris_slot==547) && i==0) {
        float glint_dist=length(p-vec2(516.950,224.600));
        uncover*=smoothstep(1.600,2.800,glint_dist);
    }
    if((iris_slot==195) && i==0) {
        float glint_dist=length(p-vec2(155.400,186.100));
        uncover*=smoothstep(1.680,2.880,glint_dist);
    }
    if((iris_slot==195) && i==1) {
        float glint_dist=length(p-vec2(211.880,142.010));
        uncover*=smoothstep(1.410,2.610,glint_dist);
    }
    if((iris_slot==196) && i==0) {
        float glint_dist=length(p-vec2(155.370,183.060));
        uncover*=smoothstep(1.680,2.880,glint_dist);
    }
    if((iris_slot==196) && i==1) {
        float glint_dist=length(p-vec2(213.680,144.720));
        uncover*=smoothstep(1.410,2.610,glint_dist);
    }
    if((iris_slot==197) && i==0) {
        float glint_dist=length(p-vec2(157.040,184.440));
        uncover*=smoothstep(1.680,2.880,glint_dist);
    }
    if((iris_slot==197) && i==1) {
        float glint_dist=length(p-vec2(214.050,147.870));
        uncover*=smoothstep(1.410,2.610,glint_dist);
    }
    if((iris_slot==662) && i==2) {
        float glint_dist=length(p-vec2(589.020,179.490));
        uncover*=smoothstep(1.540,2.740,glint_dist);
    }
    if((iris_slot==859) && i==1) {
        float glint_dist=length(p-vec2(559.320,261.240));
        uncover*=smoothstep(1.290,2.490,glint_dist);
    }
    if((iris_slot==670) && i==0) {
        float glint_dist=length(p-vec2(478.310,220.910));
        uncover*=smoothstep(2.560,3.760,glint_dist);
    }
    if((iris_slot==670) && i==1) {
        float glint_dist=length(p-vec2(599.030,266.330));
        uncover*=smoothstep(1.610,2.810,glint_dist);
    }
    if((iris_slot==587) && i==0) {
        float glint_dist=length(p-vec2(149.820,176.570));
        uncover*=smoothstep(1.280,2.480,glint_dist);
    }
    if((iris_slot==664) && i==1) {
        float glint_dist=length(p-vec2(354.888,425.580));
        uncover*=smoothstep(1.220,2.420,glint_dist);
    }
    if((iris_slot==201) && i==0) {
        float glint_dist=length(p-vec2(255.980,129.120));
        uncover*=smoothstep(1.450,2.650,glint_dist);
    }
    if((iris_slot==201) && i==1) {
        float glint_dist=length(p-vec2(545.150,122.990));
        uncover*=smoothstep(1.250,2.450,glint_dist);
    }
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
        side-=(first?.077:.186)*max(0.,p.y-190.);
        float far_side=first?279.44:283.46;
        float reach=smoothstep(far_side,far_side+2.08,p.x)*(1.-smoothstep(side-.85,side+.81,p.x));
        float low=first?183.73:185.81;
        float seam=smoothstep(low,low+2.24,p.y)*(1.-smoothstep(first?193.24:192.52,first?195.88:194.88,p.y));
        vec2 tap=first?vec2(279.67,clamp(p.y,184.9,189.58)):vec2(282.46,clamp(p.y,189.85,192.5));
        vec3 base_lock=textureLod(plate,(tap-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        float density=.72+.24*smoothstep(.14,2.11,side-p.x);
        result=mix(result,base_lock*density,reach*seam*smoothstep(.05,.56,shut));
    }
    if((iris_slot==196 || iris_slot==197) && i==0) {
        vec2 art=(p-cg_sheet.xy)/cg_sheet.zw*vec2(1440.563,1080.)+vec2(239.219,-.5);
        float lock_pos=art.x-510.32-.513*(art.y-258.);
        float preserve=1.-smoothstep(4.18,7.19,abs(lock_pos));
        preserve*=1.-smoothstep(260.35,263.8,art.y);
        result=mix(result,source,preserve);
    }
    if(iris_slot==1068 && i==1) {
        vec2 art=(p-cg_sheet.xy)/cg_sheet.zw*vec2(1440.563,1080.)-vec2(712.781,154.5);
        if(art.x>220. && art.x<248. && art.y>54. && art.y<144.) {
            float lock_x=222.86+.128*art.y-.00049*art.y*art.y;
            float drift=art.x-lock_x;
            float edge=smoothstep(-1.6,.2,drift)*(1.-smoothstep(8.7,12.6,drift));
            edge*=smoothstep(60.,80.,art.y)*(1.-smoothstep(111.,129.,art.y));
            vec2 scale=vec2(1440.563,1080.);
            vec2 zero=vec2(712.781,154.5);
            vec3 head=textureLod(plate,(zero+vec2(228.5+drift,64.0))/scale,0.).rgb;
            vec3 tail=textureLod(plate,(zero+vec2(230.1+drift,123.0))/scale,0.).rgb;
            vec3 lock=mix(head,tail,smoothstep(70.,116.,art.y));
            result=mix(result,lock,edge*smoothstep(.017,.185,shut));
        }
    }
    if(iris_slot==662 && i==2) {
        vec2 brow_xy=(p-cg_sheet.xy)/cg_sheet.zw*vec2(1440.563,1080.)-vec2(1022.781,237.5);
        float u=brow_xy.x-57.;
        float curve_y=26.95+.827*u-.0163*u*u;
        float brush=1.-smoothstep(.37,2.28,abs(brow_xy.y-curve_y));
        brush*=smoothstep(51.,56.,brow_xy.x)*(1.-smoothstep(77.,82.,brow_xy.x));
        vec3 brow_ink=textureLod(plate,vec2(1093.781,272.5)/vec2(1440.563,1080.),0.).rgb;
        result=mix(result,min(result,brow_ink),brush*smoothstep(.018,.17,shut));
    }
    return lf_follow(plate,(p-cg_sheet.xy)/cg_sheet.zw,chart.zw/(max(.00001,dot(chart.zw,chart.zw))*metric*cg_sheet.zw),vec2(-chart.w,chart.z)/(max(.00001,dot(chart.zw,chart.zw))*metric*cg_sheet.zw),mix(source,result,pigment.a*uncover),i,(point.x-b.x)/(b.y-b.x),y,center,.5*(curve.x+curve.y),radius,weight,shut);
}

vec3 tuck_side(sampler2D page, vec3 shown, vec2 art) {
    if(art.x<230. || art.x>278. || art.y<257. || art.y>322.) {return shown;}
    vec2 unit=vec2(800.,600.);
    float v=art.y-270.;
    float left=235.5+.767*(art.y-277.)+.0014*(art.y-277.)*(art.y-277.);
    float old_edge=260.47+.308*v+.00167*v*v;
    float turn=smoothstep(257.,300.,art.y);
    float new_edge=old_edge-14.45*turn-2.35*smoothstep(281.,300.,art.y);
    float section=clamp((art.x-left)/max(.65,new_edge-left),0.,1.);
    float top_y=art.y-max(0.,art.y-282.)*.872;
    float tx=top_y-270.;
    float hinge=235.5+.767*(top_y-277.)+.0014*(top_y-277.)*(top_y-277.);
    float outer=260.47+.308*tx+.00167*tx*tx;
    float tap=mix(hinge+.9,outer-1.12,section);
    float move=smoothstep(258.,284.,art.y);
    vec2 trace=mix(art+vec2(14.45*turn*section,0.),vec2(tap,top_y),move);
    vec3 strand=textureLod(page,trace/unit,0.).rgb;
    vec3 edge_ink=textureLod(page,vec2(247.0,274.4)/unit,0.).rgb;
    float border=1.-smoothstep(.06,1.27,abs(new_edge-art.x-.54));
    strand=mix(strand,edge_ink,border*.8);
    vec3 warm=textureLod(page,vec2(257.5,313.5)/unit,0.).rgb;
    vec3 fair=textureLod(page,vec2(270.5,335.5)/unit,0.).rgb;
    float light=smoothstep(252.7,269.4,art.x-.25*(art.y-293.));
    float shade=smoothstep(274.,303.,art.y)*(1.-smoothstep(303.,319.,art.y));
    vec3 face=mix(warm,fair,.12+.88*light);
    face-=vec3(.013,.037,.028)*shade*(1.-smoothstep(-.5,5.,art.x-new_edge));
    float end=(1.-smoothstep(300.,302.4,art.y))*smoothstep(left-.83,left+.37,art.x);
    float silhouette=(1.-smoothstep(new_edge-.69,new_edge+.60,art.x))*end;
    vec3 layer=mix(face,strand,silhouette);
    // The open lash is brown and the occluding hair is blue. Retain the
    // moving wing on the progressively revealed side of their junction.
    float edge_open=259.4+.42*max(0.,312.-art.y);
    float ear=smoothstep(left-1.12,left+.24,art.x);
    ear=max(ear,smoothstep(297.,301.,art.y)*smoothstep(250.5,253.6,art.x));
    float mask=(1.-smoothstep(old_edge+.18,old_edge+1.9,art.x))*ear;
    float paint=smoothstep(.011,.047,shown.b-shown.r);
    float stay=smoothstep(edge_open-.9,edge_open+1.09,art.x)*(1.-paint);
    mask*=1.-stay*smoothstep(284.,292.,art.y);
    mask*=smoothstep(257.,266.,art.y)*(1.-smoothstep(307.,317.4,art.y));
    // Keep the brow across the shifted lock on the resting drawing.
    if(iris_slot==614) {
        float db=art.y-275.54+.56*(art.x-250.5);
        float brow=(1.-smoothstep(.815,1.83,abs(db)))*(1.-smoothstep(.15,.52,shown.r));
        layer=mix(layer,min(layer,shown),brow);
    }
    return mix(shown,layer,mask);
}
// The two ends of a lock range over different colours, including a
// dark contour, an intermediate shade and sometimes a rim light.
// Project that cross-section to the nib of the individual lock.
vec3 lf_tip(sampler2D art, vec3 dst, vec4 scale_origin, vec2 loc, float shut, vec3 line0, vec4 tip) {
    float depth=tip.y-line0.z;
    float t=(loc.y-line0.z)/depth;
    if(t<0. || t>1.06) {return dst;}
    float curve=(1.-t)*t*4.;
    float x0=mix(line0.x,tip.x,t)+curve*(tip.z-.024*depth);
    float x1=mix(line0.y,tip.x,t)+curve*(tip.z+.026*depth);
    float edge=min(loc.x-x0,x1-loc.x);
    if(edge < -1.38) {return dst;}
    float a=clamp((loc.x-x0)/max(1.2,x1-x0),.0,1.);
    float src=mix(line0.x+.31,line0.y-.31,a);
    vec2 q=(vec2(src,line0.z)+scale_origin.zw)/scale_origin.xy;
    vec3 lead=textureLod(art,q,0.).rgb;
    float contour=1.-smoothstep(.14,1.92,edge);
    lead*=1.-.107*contour*smoothstep(.01,.49,t);
    float gate=smoothstep(-1.19,.97,edge)*smoothstep(.0,.29,tip.y-loc.y+.20);
    gate*=smoothstep(.0,.24,t)*smoothstep(.013,.187,shut);
    // Preserve the travelling brush while the margin still touches it.
    gate*=max(smoothstep(.12,.37,shut),smoothstep(.076,.314,dst.r));
    return mix(dst,lead,gate*tip.w);
}
// Side of a face, in the cross section of a lock at a clean point of
// the temple. Lock x at y is independent of where the current lash lies.
vec3 lf_side(sampler2D art,vec3 dst,vec4 scale_origin,vec2 loc,float shut,vec4 edge,vec4 from) {
    float t=(loc.y-edge.y)/(edge.w-edge.y);
    float x=mix(edge.x,edge.z,t)+4.*(1.-t)*t*from.z;
    float d=(loc.x-x)*sign(from.w);
    if(t<-.04 || t>1.04 || d< -1.32 || d>abs(from.w)+1.) {return dst;}
    float width=smoothstep(-.97,1.2,d)*(1.-smoothstep(abs(from.w)-2.,abs(from.w)+1.,d));
    float mask=width*smoothstep(.0,.20,t)*(1.-smoothstep(.78,1.0,t));
    vec2 row=vec2(from.x+(loc.x-x),from.y);
    vec3 lead=textureLod(art,(row+scale_origin.zw)/scale_origin.xy,0.).rgb;
    float lift=smoothstep(.008,.224,shut);
    return mix(dst,lead,mask*lift);
}
vec3 lf_touch(sampler2D art,vec3 dst,vec4 scale_origin,vec2 loc,float shut,vec4 el,vec4 from) {
    vec2 d=loc-el.xy;
    d.x-=from.z*d.y;
    float r=length(d/el.zw);
    if(r>1.1) {return dst;}
    vec2 row=from.xy+d*vec2(.34,.21);
    vec3 lead=textureLod(art,(row+scale_origin.zw)/scale_origin.xy,0.).rgb;
    float weight=1.-smoothstep(.43,1.078,r);
    return mix(dst,lead,weight*smoothstep(.104,from.w,shut));
}
// Arc through a hidden outer canthus, evaluated in the plate's own
// coordinate system. The signed width points out of this side of the face.
vec3 lf_bound(sampler2D art,vec3 dst,vec4 ref,vec2 pos,float shut,vec4 edge,vec4 profile) {
    float v=(pos.y-edge.y)/(edge.w-edge.y);
    if(v<-.01 || v>1.01) {return dst;}
    float x=mix(edge.x,edge.z,v)+4.*v*(1.-v)*profile.z;
    float dx=pos.x-x;
    float d=sign(profile.w)*dx;
    if(d< -1.49 || d>abs(profile.w)+1.5) {return dst;}
    float stamp=smoothstep(-1.05,1.21,d)*(1.-smoothstep(abs(profile.w)-2.,abs(profile.w)+1.31,d));
    float endcap=clamp(4.4/(edge.w-edge.y),.072,.295);
    stamp*=smoothstep(.0,endcap,v)*(1.-smoothstep(1.-endcap,1.,v));
    vec2 q=profile.y<0.?pos:vec2(profile.x+dx,profile.y);
    // A bright outline at a contact must not leak back into the pupil.
    vec3 paint=textureLod(art,(q+ref.zw)/ref.xy,0.).rgb;
    return mix(dst,paint,stamp*smoothstep(.006,.132,shut));
}
void fragment() {
	vec4 texel = textureLod(TEXTURE,UV,0.);
	vec2 p = cg_sheet.xy+UV*cg_sheet.zw;
	for(int i=0; i<cg_eye_count; i++) {
		float shut = cg_gesture[int(texelFetch(cg_lookup,ivec2(i,6),0).w)].w;
		if(shut>.0001) {
            if(iris_crop.z>0. && iris_crop.w>0.) {
                texel.rgb=iris_local(TEXTURE,texel.rgb,p,i,shut);
                if(iris_slot==991 && i==1) {
                    vec4 region=vec4(1440.56274,1080.,1001.78136,242.5);
                    vec4 side=vec4(158.13,155.09,114.36,217.15);
                    vec4 fibre=vec4(0.42,18.14,20.59,0.998);
                    vec2 face=UV*region.xy-region.zw;
                    float ratio=clamp((face.y-side.y)/(side.w-side.y),0.,1.);
                    float x=mix(side.x,side.z,ratio)+4.*ratio*(1.-ratio)*fibre.x;
                    float u=(face.x-x)/mix(fibre.y,fibre.z,ratio);
                    if(u>-.11 && u<1.05 && ratio>.0 && ratio<1.) {
                        vec2 upper=side.xy+vec2(u*fibre.y,0.);
                        vec2 lower=side.zw+vec2(u*fibre.z,0.);
                        vec3 root=textureLod(TEXTURE,(upper+region.zw)/region.xy,0.).rgb;
                        vec3 end_colour=textureLod(TEXTURE,(lower+region.zw)/region.xy,0.).rgb;
                        vec3 both=mix(root,end_colour,smoothstep(.03,.96,ratio));
                        float mask=smoothstep(.0,.131,ratio)*(1.-smoothstep(.825,1.,ratio));
                        mask*=smoothstep(-.98,.87,face.x-x)*(1.-smoothstep(.858,1.,u));
                        mask*=smoothstep(.0,.093,shut)*fibre.w;
                        texel.rgb=mix(texel.rgb,both,mask);
                    }
                }
                if(iris_slot==798 && i==1) {
                    vec4 region=vec4(1440.56274,1080.,967.78136,304.5);
                    vec4 side=vec4(119.11,116.62,150.45,164.44);
                    vec4 fibre=vec4(1.79,14.13,15.34,0.987);
                    vec2 face=UV*region.xy-region.zw;
                    float ratio=clamp((face.y-side.y)/(side.w-side.y),0.,1.);
                    float x=mix(side.x,side.z,ratio)+4.*ratio*(1.-ratio)*fibre.x;
                    float u=(face.x-x)/mix(fibre.y,fibre.z,ratio);
                    if(u>-.11 && u<1.05 && ratio>.0 && ratio<1.) {
                        vec2 upper=side.xy+vec2(u*fibre.y,0.);
                        vec2 lower=side.zw+vec2(u*fibre.z,0.);
                        vec3 root=textureLod(TEXTURE,(upper+region.zw)/region.xy,0.).rgb;
                        vec3 end_colour=textureLod(TEXTURE,(lower+region.zw)/region.xy,0.).rgb;
                        vec3 both=mix(root,end_colour,smoothstep(.03,.96,ratio));
                        float mask=smoothstep(.0,.131,ratio)*(1.-smoothstep(.825,1.,ratio));
                        mask*=smoothstep(-.98,.87,face.x-x)*(1.-smoothstep(.858,1.,u));
                        mask*=smoothstep(.0,.093,shut)*fibre.w;
                        texel.rgb=mix(texel.rgb,both,mask);
                    }
                }
                if(iris_slot==779 && i==1) {
                    vec4 region=vec4(1440.56274,1080.,533.78136,236.5);
                    vec4 side=vec4(154.66,103.42,156.87,143.34);
                    vec4 fibre=vec4(0.18,13.87,12.07,0.997);
                    vec2 face=UV*region.xy-region.zw;
                    float ratio=clamp((face.y-side.y)/(side.w-side.y),0.,1.);
                    float x=mix(side.x,side.z,ratio)+4.*ratio*(1.-ratio)*fibre.x;
                    float u=(face.x-x)/mix(fibre.y,fibre.z,ratio);
                    if(u>-.11 && u<1.05 && ratio>.0 && ratio<1.) {
                        vec2 upper=side.xy+vec2(u*fibre.y,0.);
                        vec2 lower=side.zw+vec2(u*fibre.z,0.);
                        vec3 root=textureLod(TEXTURE,(upper+region.zw)/region.xy,0.).rgb;
                        vec3 end_colour=textureLod(TEXTURE,(lower+region.zw)/region.xy,0.).rgb;
                        vec3 both=mix(root,end_colour,smoothstep(.03,.96,ratio));
                        float mask=smoothstep(.0,.131,ratio)*(1.-smoothstep(.825,1.,ratio));
                        mask*=smoothstep(-.98,.87,face.x-x)*(1.-smoothstep(.858,1.,u));
                        mask*=smoothstep(.0,.093,shut)*fibre.w;
                        texel.rgb=mix(texel.rgb,both,mask);
                    }
                }
                if(iris_slot==577 && i==3) {
                    vec4 region=vec4(1440.56274,1080.,636.78136,163.5);
                    vec4 side=vec4(132.43,153.64,98.34,199.);
                    vec4 fibre=vec4(1.11,12.39,13.74,0.992);
                    vec2 face=UV*region.xy-region.zw;
                    float ratio=clamp((face.y-side.y)/(side.w-side.y),0.,1.);
                    float x=mix(side.x,side.z,ratio)+4.*ratio*(1.-ratio)*fibre.x;
                    float u=(face.x-x)/mix(fibre.y,fibre.z,ratio);
                    if(u>-.11 && u<1.05 && ratio>.0 && ratio<1.) {
                        vec2 upper=side.xy+vec2(u*fibre.y,0.);
                        vec2 lower=side.zw+vec2(u*fibre.z,0.);
                        vec3 root=textureLod(TEXTURE,(upper+region.zw)/region.xy,0.).rgb;
                        vec3 end_colour=textureLod(TEXTURE,(lower+region.zw)/region.xy,0.).rgb;
                        vec3 both=mix(root,end_colour,smoothstep(.03,.96,ratio));
                        float mask=smoothstep(.0,.131,ratio)*(1.-smoothstep(.825,1.,ratio));
                        mask*=smoothstep(-.98,.87,face.x-x)*(1.-smoothstep(.858,1.,u));
                        mask*=smoothstep(.0,.093,shut)*fibre.w;
                        texel.rgb=mix(texel.rgb,both,mask);
                    }
                }
                if(iris_slot==1088 && i==1) {
                    vec4 region=vec4(1440.56274,1079.62769,954.78136,176.5);
                    vec4 side=vec4(134.08,134.16,110.85,182.97);
                    vec4 fibre=vec4(-0.89,22.94,22.18,0.994);
                    vec2 face=UV*region.xy-region.zw;
                    float ratio=clamp((face.y-side.y)/(side.w-side.y),0.,1.);
                    float x=mix(side.x,side.z,ratio)+4.*ratio*(1.-ratio)*fibre.x;
                    float u=(face.x-x)/mix(fibre.y,fibre.z,ratio);
                    if(u>-.11 && u<1.05 && ratio>.0 && ratio<1.) {
                        vec2 upper=side.xy+vec2(u*fibre.y,0.);
                        vec2 lower=side.zw+vec2(u*fibre.z,0.);
                        vec3 root=textureLod(TEXTURE,(upper+region.zw)/region.xy,0.).rgb;
                        vec3 end_colour=textureLod(TEXTURE,(lower+region.zw)/region.xy,0.).rgb;
                        vec3 both=mix(root,end_colour,smoothstep(.03,.96,ratio));
                        float mask=smoothstep(.0,.131,ratio)*(1.-smoothstep(.825,1.,ratio));
                        mask*=smoothstep(-.98,.87,face.x-x)*(1.-smoothstep(.858,1.,u));
                        mask*=smoothstep(.0,.093,shut)*fibre.w;
                        texel.rgb=mix(texel.rgb,both,mask);
                    }
                }
                if(iris_slot==205 && i==0) {
                    vec4 origin_scale=vec4(1440.56274,1080.,1050.78136,108.5);
                    vec2 p_screen=UV*origin_scale.xy-origin_scale.zw;
                    vec3 natural=textureLod(TEXTURE,UV,0.).rgb;
                    {
                        vec4 route=vec4(92.91,123.17,104.86,126.62);
                        vec3 paint=vec3(0.13,5.67,0.816);
                        float v=clamp((p_screen.y-route.z)/(route.w-route.z),0.,1.);
                        float h=mix(route.x,route.y,v)+4.*v*(1.-v)*paint.x;
                        float w=paint.y;
                        float bridge=smoothstep(.0,.231,v)*(1.-smoothstep(.8,1.,v));
                        bridge*=1.-smoothstep(w*.54,w,abs(p_screen.x-h));
                        bridge*=1.-smoothstep(paint.z-.137,paint.z+.11,natural.r);
                        texel.rgb=mix(texel.rgb,natural,bridge*smoothstep(.001,.088,shut));
                    }
                }
                if(iris_slot==1071 && i==0) {
                    vec4 origin_scale=vec4(1440.56274,1079.62769,875.78136,157.5);
                    vec2 p_screen=UV*origin_scale.xy-origin_scale.zw;
                    vec3 natural=textureLod(TEXTURE,UV,0.).rgb;
                    {
                        vec4 route=vec4(148.71,147.23,141.66,166.73);
                        vec3 paint=vec3(-1.06,3.89,0.732);
                        float v=clamp((p_screen.y-route.z)/(route.w-route.z),0.,1.);
                        float h=mix(route.x,route.y,v)+4.*v*(1.-v)*paint.x;
                        float w=paint.y;
                        float bridge=smoothstep(.0,.231,v)*(1.-smoothstep(.8,1.,v));
                        bridge*=1.-smoothstep(w*.54,w,abs(p_screen.x-h));
                        bridge*=1.-smoothstep(paint.z-.137,paint.z+.11,natural.r);
                        texel.rgb=mix(texel.rgb,natural,bridge*smoothstep(.001,.088,shut));
                    }
                }
                if(iris_slot==1077 && i==0) {
                    vec4 origin_scale=vec4(1440.56274,1079.62769,779.78136,100.5);
                    vec2 p_screen=UV*origin_scale.xy-origin_scale.zw;
                    vec3 natural=textureLod(TEXTURE,UV,0.).rgb;
                    {
                        vec4 route=vec4(39.63,49.63,155.74,194.87);
                        vec3 paint=vec3(-1.38,4.54,0.797);
                        float v=clamp((p_screen.y-route.z)/(route.w-route.z),0.,1.);
                        float h=mix(route.x,route.y,v)+4.*v*(1.-v)*paint.x;
                        float w=paint.y;
                        float bridge=smoothstep(.0,.231,v)*(1.-smoothstep(.8,1.,v));
                        bridge*=1.-smoothstep(w*.54,w,abs(p_screen.x-h));
                        bridge*=1.-smoothstep(paint.z-.137,paint.z+.11,natural.r);
                        texel.rgb=mix(texel.rgb,natural,bridge*smoothstep(.001,.088,shut));
                    }
                }
                if(iris_slot==620 && i==0) {
                    vec4 origin_scale=vec4(1440.56274,1080.,315.78136,203.5);
                    vec2 p_screen=UV*origin_scale.xy-origin_scale.zw;
                    vec3 natural=textureLod(TEXTURE,UV,0.).rgb;
                    {
                        vec4 route=vec4(115.1,152.33,119.5,165.84);
                        vec3 paint=vec3(-0.58,4.16,0.76);
                        float v=clamp((p_screen.y-route.z)/(route.w-route.z),0.,1.);
                        float h=mix(route.x,route.y,v)+4.*v*(1.-v)*paint.x;
                        float w=paint.y;
                        float bridge=smoothstep(.0,.231,v)*(1.-smoothstep(.8,1.,v));
                        bridge*=1.-smoothstep(w*.54,w,abs(p_screen.x-h));
                        bridge*=1.-smoothstep(paint.z-.137,paint.z+.11,natural.r);
                        texel.rgb=mix(texel.rgb,natural,bridge*smoothstep(.001,.088,shut));
                    }
                }
                if(iris_slot==547 && i==0) {
                    vec4 origin_scale=vec4(1440.56274,1080.,884.78136,154.5);
                    vec2 p_screen=UV*origin_scale.xy-origin_scale.zw;
                    vec3 natural=textureLod(TEXTURE,UV,0.).rgb;
                    {
                        vec4 route=vec4(147.36,143.29,157.32,194.);
                        vec3 paint=vec3(-0.32,3.51,0.75);
                        float v=clamp((p_screen.y-route.z)/(route.w-route.z),0.,1.);
                        float h=mix(route.x,route.y,v)+4.*v*(1.-v)*paint.x;
                        float w=paint.y;
                        float bridge=smoothstep(.0,.231,v)*(1.-smoothstep(.8,1.,v));
                        bridge*=1.-smoothstep(w*.54,w,abs(p_screen.x-h));
                        bridge*=1.-smoothstep(paint.z-.137,paint.z+.11,natural.r);
                        texel.rgb=mix(texel.rgb,natural,bridge*smoothstep(.001,.088,shut));
                    }
                }
                if(iris_slot==546 && i==0) {
                    vec4 origin_scale=vec4(1440.56274,1080.,873.78136,154.5);
                    vec2 p_screen=UV*origin_scale.xy-origin_scale.zw;
                    vec3 natural=textureLod(TEXTURE,UV,0.).rgb;
                    {
                        vec4 route=vec4(158.36,154.29,157.32,194.);
                        vec3 paint=vec3(-0.32,3.51,0.75);
                        float v=clamp((p_screen.y-route.z)/(route.w-route.z),0.,1.);
                        float h=mix(route.x,route.y,v)+4.*v*(1.-v)*paint.x;
                        float w=paint.y;
                        float bridge=smoothstep(.0,.231,v)*(1.-smoothstep(.8,1.,v));
                        bridge*=1.-smoothstep(w*.54,w,abs(p_screen.x-h));
                        bridge*=1.-smoothstep(paint.z-.137,paint.z+.11,natural.r);
                        texel.rgb=mix(texel.rgb,natural,bridge*smoothstep(.001,.088,shut));
                    }
                }
                if(iris_slot==543 && i==1) {
                    vec4 origin_scale=vec4(1440.56274,1080.,947.78136,256.5);
                    vec2 p_screen=UV*origin_scale.xy-origin_scale.zw;
                    vec3 natural=textureLod(TEXTURE,UV,0.).rgb;
                    {
                        vec4 route=vec4(126.45,114.67,173.44,188.68);
                        vec3 paint=vec3(-0.33,3.2,0.794);
                        float v=clamp((p_screen.y-route.z)/(route.w-route.z),0.,1.);
                        float h=mix(route.x,route.y,v)+4.*v*(1.-v)*paint.x;
                        float w=paint.y;
                        float bridge=smoothstep(.0,.231,v)*(1.-smoothstep(.8,1.,v));
                        bridge*=1.-smoothstep(w*.54,w,abs(p_screen.x-h));
                        bridge*=1.-smoothstep(paint.z-.137,paint.z+.11,natural.r);
                        texel.rgb=mix(texel.rgb,natural,bridge*smoothstep(.001,.088,shut));
                    }
                }
                if(iris_slot==543 && i==0) {
                    vec4 origin_scale=vec4(1440.56274,1080.,798.78136,197.5);
                    vec2 p_screen=UV*origin_scale.xy-origin_scale.zw;
                    vec3 natural=textureLod(TEXTURE,UV,0.).rgb;
                    {
                        vec4 route=vec4(132.33,131.18,130.28,160.31);
                        vec3 paint=vec3(-0.5,4.43,0.718);
                        float v=clamp((p_screen.y-route.z)/(route.w-route.z),0.,1.);
                        float h=mix(route.x,route.y,v)+4.*v*(1.-v)*paint.x;
                        float w=paint.y;
                        float bridge=smoothstep(.0,.231,v)*(1.-smoothstep(.8,1.,v));
                        bridge*=1.-smoothstep(w*.54,w,abs(p_screen.x-h));
                        bridge*=1.-smoothstep(paint.z-.137,paint.z+.11,natural.r);
                        texel.rgb=mix(texel.rgb,natural,bridge*smoothstep(.001,.088,shut));
                    }
                    {
                        vec4 route=vec4(131.71,132.19,131.84,162.2);
                        vec3 paint=vec3(0.09,4.33,0.692);
                        float v=clamp((p_screen.y-route.z)/(route.w-route.z),0.,1.);
                        float h=mix(route.x,route.y,v)+4.*v*(1.-v)*paint.x;
                        float w=paint.y;
                        float bridge=smoothstep(.0,.231,v)*(1.-smoothstep(.8,1.,v));
                        bridge*=1.-smoothstep(w*.54,w,abs(p_screen.x-h));
                        bridge*=1.-smoothstep(paint.z-.137,paint.z+.11,natural.r);
                        texel.rgb=mix(texel.rgb,natural,bridge*smoothstep(.001,.088,shut));
                    }
                }
                if(iris_slot==779 && i==1) {
                    vec4 atom=vec4(1440.56274,1080.,533.78136,236.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(152.39,117.84);
                        slip.y-=slip.x*0.221;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(4.81,11.07))));
                        gate*=smoothstep(0.15,0.491,shut)*0.991;
                        vec2 sample_uv=(vec2(136.24,193.41)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==670 && i==0) {
                    vec4 atom=vec4(1440.56274,1080.,801.78136,164.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(152.36,154.28);
                        slip.y-=slip.x*0.96;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(10.37,4.65))));
                        gate*=smoothstep(0.005,0.157,shut)*0.998;
                        vec2 sample_uv=(vec2(161.,159.)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==200 && i==0) {
                    vec4 atom=vec4(1440.56274,1080.,956.78136,61.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(47.13,136.74);
                        slip.y-=slip.x*-0.41;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(6.75,4.05))));
                        gate*=smoothstep(0.161,0.442,shut)*0.96;
                        vec2 sample_uv=(vec2(42.22,146.13)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                    {
                        vec2 slip=coord-vec2(127.28,161.81);
                        slip.y-=slip.x*1.661;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(6.73,11.54))));
                        gate*=smoothstep(0.194,0.426,shut)*0.98;
                        vec2 sample_uv=(vec2(121.13,182.5)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                    {
                        vec2 slip=coord-vec2(132.84,159.4);
                        slip.y-=slip.x*0.99;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(4.15,9.16))));
                        gate*=smoothstep(0.156,0.341,shut)*0.95;
                        vec2 sample_uv=(vec2(121.08,182.58)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==198 && i==0) {
                    vec4 atom=vec4(1440.56274,1080.,956.78136,61.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(47.13,136.74);
                        slip.y-=slip.x*-0.41;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(6.75,4.05))));
                        gate*=smoothstep(0.161,0.442,shut)*0.96;
                        vec2 sample_uv=(vec2(42.22,146.13)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                    {
                        vec2 slip=coord-vec2(127.28,161.81);
                        slip.y-=slip.x*1.661;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(6.73,11.54))));
                        gate*=smoothstep(0.194,0.426,shut)*0.98;
                        vec2 sample_uv=(vec2(121.13,182.5)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                    {
                        vec2 slip=coord-vec2(132.84,159.4);
                        slip.y-=slip.x*0.99;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(4.15,9.16))));
                        gate*=smoothstep(0.156,0.341,shut)*0.95;
                        vec2 sample_uv=(vec2(121.08,182.58)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==1077 && i==0) {
                    vec4 atom=vec4(1440.56274,1079.62769,779.78136,100.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(142.11,166.6);
                        slip.y-=slip.x*1.46;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(9.79,15.54))));
                        gate*=smoothstep(0.073,0.28,shut)*0.979;
                        vec2 sample_uv=(vec2(146.84,186.93)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                    {
                        vec2 slip=coord-vec2(137.64,172.93);
                        slip.y-=slip.x*0.757;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(5.1,14.04))));
                        gate*=smoothstep(0.173,0.437,shut)*0.925;
                        vec2 sample_uv=(vec2(149.4,185.99)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==1088 && i==0) {
                    vec4 atom=vec4(1440.56274,1079.62769,829.78136,94.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(114.16,144.39);
                        slip.y-=slip.x*1.21;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(6.3,16.59))));
                        gate*=smoothstep(0.118,0.441,shut)*0.981;
                        vec2 sample_uv=(vec2(110.89,173.57)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==664 && i==0) {
                    vec4 atom=vec4(1440.56274,1080.,416.78136,547.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(117.8,105.68);
                        slip.y-=slip.x*0.697;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(10.89,4.63))));
                        gate*=smoothstep(0.013,0.153,shut)*0.97;
                        vec2 sample_uv=(vec2(121.,91.)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                    {
                        vec2 slip=coord-vec2(121.29,111.64);
                        slip.y-=slip.x*1.1;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(5.21,7.23))));
                        gate*=smoothstep(0.088,0.261,shut)*0.933;
                        vec2 sample_uv=(vec2(121.,91.)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==197 && i==2) {
                    vec4 atom=vec4(1440.56274,1080.,828.78136,92.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(89.75,96.07);
                        slip.y-=slip.x*0.14;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(5.01,3.92))));
                        gate*=smoothstep(0.23,0.53,shut)*0.99;
                        vec2 sample_uv=(vec2(90.08,102.44)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==196 && i==2) {
                    vec4 atom=vec4(1440.56274,1080.,828.78136,92.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(89.75,96.07);
                        slip.y-=slip.x*0.14;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(5.01,3.92))));
                        gate*=smoothstep(0.23,0.53,shut)*0.99;
                        vec2 sample_uv=(vec2(90.08,102.44)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==195 && i==2) {
                    vec4 atom=vec4(1440.56274,1080.,828.78136,92.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(89.75,96.07);
                        slip.y-=slip.x*0.14;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(5.01,3.92))));
                        gate*=smoothstep(0.23,0.53,shut)*0.99;
                        vec2 sample_uv=(vec2(90.08,102.44)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==193 && i==6) {
                    vec4 atom=vec4(1440.56274,1080.,-5.21864,668.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(79.96,81.16);
                        slip.y-=slip.x*0.;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(3.63,3.11))));
                        gate*=smoothstep(0.32,0.57,shut)*0.99;
                        vec2 sample_uv=(vec2(86.73,79.04)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==193 && i==3) {
                    vec4 atom=vec4(1440.56274,1080.,1197.78136,0.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(79.77,61.54);
                        slip.y-=slip.x*0.;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(4.18,4.19))));
                        gate*=smoothstep(0.33,0.71,shut)*0.99;
                        vec2 sample_uv=(vec2(84.3,56.75)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==193 && i==2) {
                    vec4 atom=vec4(1440.56274,1080.,1118.78136,37.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(78.93,73.05);
                        slip.y-=slip.x*0.36;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(5.87,4.62))));
                        gate*=smoothstep(0.26,0.58,shut)*0.99;
                        vec2 sample_uv=(vec2(82.46,68.79)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==193 && i==1) {
                    vec4 atom=vec4(1440.56274,1080.,508.78136,179.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(87.4,73.62);
                        slip.y-=slip.x*0.;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(4.61,3.49))));
                        gate*=smoothstep(0.25,0.56,shut)*0.99;
                        vec2 sample_uv=(vec2(83.14,68.69)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==192 && i==5) {
                    vec4 atom=vec4(1440.56274,1080.,249.78136,520.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(78.34,76.45);
                        slip.y-=slip.x*0.63;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(3.95,4.86))));
                        gate*=smoothstep(0.31,0.57,shut)*0.99;
                        vec2 sample_uv=(vec2(79.58,81.91)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==190 && i==0) {
                    vec4 atom=vec4(1440.56274,1080.,282.78136,106.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(61.96,67.17);
                        slip.y-=slip.x*-0.29;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(10.43,4.16))));
                        gate*=smoothstep(0.035,0.24,shut)*0.99;
                        vec2 sample_uv=(vec2(56.42,60.93)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==205 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1080.,1136.78136,188.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(110.78,147.,81.58,174.),vec4(86.09,170.11,-0.33,10.86));
                }
                if(iris_slot==204 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1080.,1129.78136,164.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(117.67,170.22,88.59,196.03),vec4(92.56,192.61,-0.31,12.04));
                }
                if(iris_slot==202 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1080.,1133.78136,176.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(117.89,155.,88.47,183.54),vec4(89.71,182.26,-0.17,11.73));
                }
                if(iris_slot==988 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1080.,1037.78136,176.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(127.21,160.,91.18,198.24),vec4(99.37,190.02,1.21,15.5));
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(107.08,183.23,83.31,201.4),vec4(0.,-1.,0.49,16.84));
                }
                if(iris_slot==987 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1080.,1037.78136,176.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(127.21,160.,91.18,198.24),vec4(99.37,190.02,1.21,15.5));
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(107.08,183.23,83.31,201.4),vec4(0.,-1.,0.49,16.84));
                }
                if(iris_slot==986 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1080.,1037.78136,176.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(127.21,160.,91.18,198.24),vec4(99.37,190.02,1.21,15.5));
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(107.08,183.23,83.31,201.4),vec4(0.,-1.,0.49,16.84));
                }
                if(iris_slot==965 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1080.,692.78136,133.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(224.44,134.,238.43,202.),vec4(238.62,200.64,0.46,12.));
                }
                if(iris_slot==964 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1080.,695.78136,113.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(221.44,154.,235.43,222.),vec4(235.62,220.64,0.46,11.));
                }
                if(iris_slot==664 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1080.,542.78136,573.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(120.2,136.,101.82,177.),vec4(102.67,173.07,1.4,13.3));
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(106.87,169.,86.24,190.),vec4(0.,-1.,0.17,12.5));
                }
                if(iris_slot==620 && i==0) {
                    vec4 arc_ref=vec4(1440.56274,1080.,315.78136,203.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(47.2,180.,45.28,246.),vec4(42.37,173.03,-4.8,-9.74));
                }
                if(iris_slot==620 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1080.,490.78136,68.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(162.,140.,190.6,194.),vec4(164.54,145.1,0.77,10.8));
                }
                if(iris_slot==577 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1080.,1068.78136,278.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(142.23,154.35,127.54,205.04),vec4(130.61,199.27,0.38,9.57));
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(133.52,191.,122.9,213.),vec4(0.,-1.,-0.08,8.5));
                }
                if(iris_slot==550 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1080.,1023.78136,271.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(157.13,220.,112.11,263.9),vec4(0.,-1.,1.01,10.2));
                }
                if(iris_slot==1071 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1079.62769,1035.78136,222.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(174.4,233.,136.25,272.),vec4(0.,-1.,0.56,7.7));
                }
                if(iris_slot==547 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1080.,1034.78136,219.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(175.4,236.,137.25,275.),vec4(0.,-1.,0.56,7.7));
                }
                if(iris_slot==546 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1080.,1032.78136,221.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(177.4,234.,139.25,273.),vec4(0.,-1.,0.56,7.7));
                }
                if(iris_slot==797 && i==1) {
                    vec4 lf_ref=vec4(1440.56274,1080.,752.78136,251.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_side(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec4(189.1,37.,197.03,99.),vec4(197.59,96.,-0.73,14.68));
                }
                if(iris_slot==663 && i==1) {
                    vec4 lf_ref=vec4(1440.56274,1080.,848.78136,147.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_touch(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec4(104.12,49.35,3.48,7.34),vec4(107.34,44.17,0.123,0.475));
                }
                if(iris_slot==663 && i==0) {
                    vec4 lf_ref=vec4(1440.56274,1080.,715.78136,131.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_touch(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec4(85.2,33.24,5.,4.21),vec4(94.69,48.4,0.11,0.465));
                }
                if(iris_slot==662 && i==3) {
                    vec4 lf_ref=vec4(1440.56274,1080.,1107.78136,269.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_side(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec4(104.2,46.,104.88,74.6),vec4(104.41,46.2,-2.29,7.1));
                }
                if(iris_slot==623 && i==2) {
                    vec4 lf_ref=vec4(1440.56274,1080.,1026.78136,420.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(137.,151.2,62.),vec4(130.65,85.33,-1.04,0.95));
                }
                if(iris_slot==623 && i==1) {
                    vec4 lf_ref=vec4(1440.56274,1080.,866.78136,343.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(41.1,52.3,21.),vec4(40.1,42.,-0.13,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(61.8,71.1,21.),vec4(58.8,38.,-0.16,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(78.4,84.4,21.),vec4(76.7,34.,0.24,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(93.7,111.1,30.),vec4(98.4,62.,-0.75,0.95));
                }
                if(iris_slot==497 && i==2) {
                    vec4 lf_ref=vec4(1440.56274,1080.,781.78136,201.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(45.6,54.5,16.),vec4(60.,31.1,0.77,0.87));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(56.2,69.,12.),vec4(79.6,31.4,0.39,0.91));
                }
                if(iris_slot==495 && i==2) {
                    vec4 lf_ref=vec4(1440.56274,1080.,781.78136,199.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(45.6,54.5,18.),vec4(60.,33.1,0.77,0.87));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(56.2,69.,14.),vec4(79.6,33.4,0.39,0.91));
                }
                if(iris_slot==234 && i==1) {
                    vec4 lf_ref=vec4(1440.56274,1080.,394.78136,147.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(54.2,66.,20.),vec4(65.1,35.4,0.58,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(71.6,83.,20.),vec4(81.3,35.7,0.38,0.9));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(36.,44.,19.),vec4(51.3,34.1,0.42,0.9));
                }
                if(iris_slot==233 && i==1) {
                    vec4 lf_ref=vec4(1440.56274,1080.,394.78136,147.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(54.2,66.,20.),vec4(65.1,35.4,0.58,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(71.6,83.,20.),vec4(81.3,35.7,0.38,0.9));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(36.,44.,19.),vec4(51.3,34.1,0.42,0.9));
                }
                if(iris_slot==232 && i==0) {
                    vec4 lf_ref=vec4(1440.56274,1080.,792.78136,262.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(36.,55.6,22.),vec4(33.7,45.,-0.34,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(61.,76.,22.),vec4(58.4,38.,-0.33,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(83.1,96.2,22.),vec4(78.1,39.,-0.43,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(135.,147.,23.),vec4(126.2,41.3,-0.55,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(147.,179.,29.),vec4(132.55,69.4,-0.96,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(181.,196.,63.),vec4(166.8,93.2,1.03,0.95));
                }
                if(iris_slot==176 && i==1) {
                    vec4 lf_ref=vec4(1440.56274,1080.,493.78136,370.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_side(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec4(155.2,21.,169.25,62.),vec4(168.,57.7,0.22,10.8));
                }
                // AI33 side lock follows its source contour above.
            } else {
            texel.rgb = finish_eye(TEXTURE,texel.rgb,p,i,shut);
            }
        }
	}
    if(iris_slot==615) {texel.rgb=tuck_side(TEXTURE,texel.rgb,UV*vec2(800.,600.));}
	COLOR = texel;
}
