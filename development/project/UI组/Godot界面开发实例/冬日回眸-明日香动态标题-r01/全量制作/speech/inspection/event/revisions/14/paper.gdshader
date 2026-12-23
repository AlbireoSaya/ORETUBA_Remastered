shader_type canvas_item;
render_mode unshaded;

// The source UV stays fixed, including the side extensions of wide paintings.
// A member's regions are ordered head, shoulder, sleeve, locks, supports, cuts.
uniform vec4 cg_sheet;
uniform int cg_cast_size;
uniform vec4 cg_joints[10];
uniform vec4 cg_indices_a[10];
uniform vec4 cg_indices_b[10];
uniform vec4 cg_gesture[10];
uniform vec4 cg_pulse[10];
uniform vec4 cg_zone[80];
uniform vec4 cg_turn[80];
uniform int cg_eye_count;
uniform vec4 cg_chart[8];
uniform vec4 cg_bounds[8];
uniform vec4 cg_metrics[8];
uniform vec4 cg_shades[8];
uniform vec4 cg_strands[40];
uniform vec4 cg_strand_inks[40];
uniform vec4 cg_complexion[8];
uniform vec4 cg_line[136];
uniform vec4 cg_knots[32];
uniform vec4 cg_finish[8];
uniform vec4 cg_hair_edges[32];
uniform vec4 cg_brow[16];
uniform vec4 cg_margins[8];
uniform bool cg_wire;
uniform bool cg_has_lid;
uniform sampler2D cg_original_lid : source_color, filter_linear, repeat_disable;
uniform bool cg_holds_paper;
varying float cg_affected;

#include "res://routes/eyes/skin.gdshaderinc"

float field_at(vec2 p, int j) {
	vec2 q = p - cg_zone[j].xy;
	vec2 u = cg_turn[j].xy;
	vec2 d = vec2(dot(q,u),dot(q,vec2(-u.y,u.x))) * cg_zone[j].zw;
	return cg_turn[j].z * (1.0 - smoothstep(cg_turn[j].w,1.0,length(d)));
}

vec2 actor_at(vec2 p, int i) {
	ivec4 a = ivec4(cg_indices_a[i]);
	ivec3 b = ivec3(cg_indices_b[i].xyz);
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
			vec2 n = vec2(cg_turn[j].y,-cg_turn[j].x);
			if(n.x < -0.0001) { n *= -1.0; }
			float delay = clamp(dot(p-cg_zone[j].xy,cg_turn[j].xy)*cg_zone[j].z,-1.0,1.0);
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
		free_weight *= smoothstep(cg_zone[j].z,cg_zone[j].z+cg_zone[j].w,dot(p,cg_zone[j].xy));
	}
	float h = weights.x;
	float sleeve = weights.z*(1.0-h);
	float coat = weights.y*(1.0-h)*(1.0-weights.z);
	vec2 arm = p-cg_joints[i].xy;
	vec2 up = cg_joints[i].zw;
	vec2 side = vec2(-up.y,up.x);
	float bias = cg_indices_b[i].w;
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
    if (cg_holds_paper) {
        // YY_02 only. Both lips of the roll and the curled fingers share
        // a rigid transform. Blend through the wrist, away from nose and eyes.
        vec2 tube = max(abs(p-vec2(266.,182.5))-vec2(116.,38.5), vec2(0.));
        vec2 grip = max(abs(p-vec2(263.,176.))-vec2(91.,56.),vec2(0.));
        float f = max(1.-smoothstep(3.,43.,length(tube)),
                      1.-smoothstep(3.,46.,length(grip)));
        f *= 1.-smoothstep(383.,421.,p.x);
        f *= 1.-smoothstep(345.,389.,p.x)*(1.-smoothstep(122.,151.,p.y));
        if (f>0.) {
            vec2 pivot=vec2(290.,175.);
            vec2 shift=actor_at(pivot,0)*vec2(.07,.9);
            float turn=.33*cg_gesture[0].x;
            vec2 radius=p-pivot;
            vec2 solid=shift+vec2(-radius.y,radius.x)*sin(turn)+(cos(turn)-1.)*radius;
            motion=mix(motion,solid,f);
        }
    }
	vec2 edge = min(UV,1.-UV)*cg_sheet.zw;
	motion *= smoothstep(vec2(0.),vec2(63.,65.),edge);
	VERTEX += motion / cg_sheet.zw;
	cg_affected = min(1.,length(motion)*.82);
}

// The contour table lives in a rotated face-local reference frame. Each
// contour is [top of ink, bottom of ink, bottom of aperture, closed centre].
vec4 contour_at(float x, int i) {
	vec4 b = cg_bounds[i];
	float pct = clamp((x-b.x)/(b.y-b.x),0.,1.)*16.;
	int ix = min(int(pct),15);
	float within = pct-float(ix);
	if (cg_metrics[i].w>.5) {
		// Four packed vec4s hold x[0] through x[15], b.y holds x[16].
		int n = i*4;
		if(x>=cg_knots[n+2].x) { n+=2; }
		if(x>=cg_knots[n+1].x) { n++; }
		vec4 part = cg_knots[n];
		int j = x>=part.z ? 2 : 0;
		if(x>=part[j+1]) { j++; }
		ix = (n-4*i)*4+j;
		float upper = b.y;
		if(j<3) { upper = part[j+1]; }
		else if(ix<15) { upper = cg_knots[n+1].x; }
		within = clamp((x-part[j])/max(.001,upper-part[j]),0.,1.);
	}
	return mix(cg_line[17*i+ix],cg_line[17*i+ix+1],within);
}

vec3 nearby_ink(sampler2D plate, vec2 p, int i) {
	vec2 u = cg_chart[i].zw;
	vec2 page = (u*p.x + vec2(-u.y,u.x)*p.y)/max(.0001,dot(u,u));
	vec2 uv = (cg_chart[i].xy+page/cg_metrics[i].xy-cg_sheet.xy)/cg_sheet.zw;
	return texture(plate,uv).rgb;
}

// Estimate a smooth complexion from *separated* eyelid-border samples.
// Copying each column of the drawing also copies blush, speculars and hair.
vec4 tone_point(sampler2D plate, float x, float v, float w, vec3 skin, int i) {
    vec3 sample_rgb = nearby_ink(plate,vec2(x,v),i);
    float quality = 1.-smoothstep(.075,.215,distance(sample_rgb,skin));
    quality *= 1.-smoothstep(.17,.33,abs((sample_rgb.r-sample_rgb.b)-(skin.r-skin.b)));
    return vec4(sample_rgb,1.)*(quality*w);
}

vec3 cheek_surface(sampler2D plate, vec3 base_col, vec2 point, vec4 curve, float width, int i) {
    vec4 b = cg_bounds[i];
    float u = clamp((point.x-b.x)/(b.y-b.x),0.,1.);
    vec4 sum_tones = vec4(base_col,1.)*.36;
    for(int j=0; j<5; j++) {
        float t = .12+.19*float(j);
        float x = mix(b.x,b.y,t);
        float y = contour_at(x,i).z+3.15+.185*width;
        float d = abs(t-u);
        float f = 1.-smoothstep(.0,.51,d);
        sum_tones += tone_point(plate,x,y,f,base_col,i);
    }
    vec3 below = sum_tones.rgb/max(.001,sum_tones.a);
    // The inner canthus and the temple do not necessarily share a tint.
    vec4 lateral = vec4(base_col,1.)*.38;
    float bias = smoothstep(.08,.92,u);
    lateral += tone_point(plate,b.x-.68*width,mix((curve.x+curve.z)*.5,point.y,.36),1.-bias,base_col,i);
    lateral += tone_point(plate,b.y+.68*width,mix((curve.x+curve.z)*.5,point.y,.36),bias,base_col,i);
    float y01 = smoothstep(curve.x-.3*width,curve.z,point.y);
    vec3 colour = mix(lateral.rgb/max(.001,lateral.a),below,.19+.81*y01);
    float wing_d = min(point.x-b.x,b.y-point.x);
    if(wing_d<2.62*width) {
        // Rejoin an unobstructed, illuminated temple at the actual height.
        float anchor = u<.5 ? b.x-.49*width : b.y+.49*width;
        vec4 side_tint = vec4(colour,1.)*.13;
        side_tint += tone_point(plate,anchor,point.y,.55,colour,i);
        side_tint += tone_point(plate,anchor,point.y-.41*width,.25,colour,i);
        side_tint += tone_point(plate,anchor,point.y+.41*width,.25,colour,i);
        vec3 rim_col = side_tint.rgb/max(.001,side_tint.a);
        colour = mix(colour,rim_col,1.-smoothstep(-.2*width,2.62*width,wing_d));
    }
    if(int(cg_finish[i].x)==3) {
        // CG_ASU01: the white area beside the right eye is a rim light.
        float travel = dot(point,vec2(.913545,.4067366));
        colour = mix(vec3(1.,.76,.673),vec3(1.,.992,.946),smoothstep(-7.,54.,travel));
    }
    if(int(cg_finish[i].x)==2) {
        float travel = dot(point,vec2(.825336,-.564642));
        float descend = dot(point,vec2(.564642,.825336));
        float side_dim=smoothstep(10.,53.,travel);
        colour=vec3(1.,.776,.610)-vec3(0.,.00168,.00132)*(descend+.19*travel)
              -vec3(.008,.089,.054)*side_dim;
    }
    if(int(cg_finish[i].x)==4) {
        float side=smoothstep(-3.,38.,point.x+.46*point.y);
        vec3 tint=mix(vec3(.879,.65,.63),vec3(.941,.773,.72),smoothstep(-14.,21.,point.y));
        colour=mix(tint,vec3(1.,.946,.833),side);
    }
    if(int(cg_finish[i].x)==5) {
        float light = smoothstep(-72.,27.,point.y);
        vec3 cheek = mix(vec3(.997,.938,.858),vec3(1.,.953,.876),light);
        colour=mix(cheek,vec3(.987,.899,.823),smoothstep(-20.,46.,point.x+.16*point.y));
    }
    return colour;
}

// Up to four measured points per side in the rotated eye coordinate system.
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
    vec4 rule=cg_finish[i];
    float mask=1.;
    if(rule.y>.5) {
        float left_bound=edge_value(pt.y,cg_hair_edges[4*i],cg_hair_edges[4*i+1]);
        mask*=smoothstep(left_bound-1.23,left_bound+.67,pt.x);
    }
    if(rule.z>.5) {
        float right_bound=edge_value(pt.y,cg_hair_edges[4*i+2],cg_hair_edges[4*i+3]);
        mask*=1.-smoothstep(right_bound-.74,right_bound+1.23,pt.x);
    }
    if(rule.w>.0) {
        vec4 ends_a = cg_brow[2*i];
        vec4 ends_b = cg_brow[2*i+1];
        float brow_y = edge_value(pt.x,ends_a,ends_b);
        float taper = smoothstep(ends_a.x-.9,ends_a.x+.4,pt.x)*(1.-smoothstep(ends_b.z-.4,ends_b.z+.9,pt.x));
        mask *= 1.-taper*(1.-smoothstep(rule.w-.52,rule.w+.74,abs(pt.y-brow_y)));
    }
    return mask;
}

vec3 finish_fringe(sampler2D plate, vec3 skin, vec2 pt, vec4 curve, float width, int i) {
	float root = pt.y-curve.x;
	if (root>width*3.8 || root<-.65*width) { return skin; }
	int count = int(cg_metrics[i].z);
	for (int j=0; j<count; j++) {
		vec4 knot = cg_strands[5*i+j];
        
		float extent = min(knot.w*.82,1.58*width);
        if (int(cg_finish[i].x)==29) {
            extent= j==0 ? 21.8 : (j==1 ? 15.4 : 18.2);
            if(j==0) { knot.z=10.; }
        }
        if (int(cg_finish[i].x)==9) {
            extent = j==1 ? 18.8 : 14.8;
            if (j==1) { knot.z=20.5; }
        }
		float t = clamp((root+.045*width)/max(.5,extent),0.,1.);
		if(t>=1.) { continue; }
		vec2 span = mix(knot.xy,vec2(knot.z),t*(.93+.07*t));
		float rim = min(pt.x-span.x,span.y-pt.x);
		if(rim<-.85) { continue; }
		float u = clamp((pt.x-span.x)/max(1.,span.y-span.x),0.,1.);
		float sx = mix(knot.x,knot.y,mix(u,.5,.19*t));
		float top = contour_at(sx,i).x;
		vec3 pigment = nearby_ink(plate,vec2(sx,top-.27*width),i);
		vec3 dye = cg_strand_inks[5*i+j].rgb;
		vec3 tone = mix(pigment,dye,t*.33*step(.001,dot(dye,dye)));
		tone *= 1.-.074*(1.-smoothstep(.0,1.25,rim));
		float f = smoothstep(-1.1,.84,rim)*(1.-smoothstep(.67,1.,t));
		skin = mix(skin,tone,f);
	}
	return skin;
}

vec3 misaki_strand(sampler2D src, vec2 origin, vec2 du, vec2 dv, vec2 p, vec3 skin,
		vec4 root, vec2 tip, vec3 row) {
	float t = clamp((p.y - root.z) / (tip.y - root.z), -0.45, 1.0);
	vec2 edges = mix(root.xy, vec2(tip.x), t) + root.w * t * (1.0 - t);
	float d = min(p.x - edges.x, edges.y - p.x);
	if (d < -5.0 || p.y > tip.y + 3.0) {
		return skin;
	}
	float s = clamp((p.x - edges.x) / max(0.35, edges.y - edges.x), 0.0, 1.0);
	vec3 pigment = texture(src, origin + du * mix(row.x,row.y,s) + dv * row.z).rgb;
	float shade = (1.0 - smoothstep(0.1, 4.0, abs(p.x - edges.y - 1.4))) * (1.0 - smoothstep(tip.y - 1.0, tip.y + 3.0, p.y));
	float ink = smoothstep(-1.06, 1.06, d) * (1.0 - smoothstep(tip.y - 1.0, tip.y + 0.45, p.y));
	float edge = 1.0 - smoothstep(0.0, 2.3, d);
	return mix(skin - shade * vec3(0.009,0.041,0.030), pigment * (1.0 - 0.21 * edge), ink);
}

vec3 misaki_lids(sampler2D src, vec2 origin, vec2 du, vec2 dv, vec2 p, int style) {
	float x = p.x;
	float y = p.y;
	vec3 skin;
	if (style == 11) {
		skin = mix(vec3(1.0,0.963,0.875),vec3(1.0,0.914,0.826),smoothstep(336.0,529.0,x));
		if (x < 300.0) {
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(112.1,123.2,141.0,-2.4),vec2(131,168),vec3(110,120,135));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(135,139.8,130,-0.7),vec2(149,152),vec3(128,131,116));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(145.1,166.0,127,-6.5),vec2(180,163),vec3(138.8,161.0,114.8));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(177.3,190.2,119,-2.5),vec2(199,148),vec3(176,186,116));
		} else {
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(381.8,402.9,138,-4.1),vec2(414,153.6),vec3(372.8,398.2,130.5));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(441,454.6,116,-2.6),vec2(477,143),vec3(436,447,112));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(456,482,116,-6.5),vec2(489,150),vec3(455,481,114));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(488.1,496.3,115,2.2),vec2(484,143),vec3(489,496,111));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(508.6,513.3,121,1.5),vec2(501,151),vec3(511,513,114));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(522.4,537.2,129,4.5),vec2(514,155),vec3(524,539,118));
			if (x > 545.0) {
				float side = smoothstep(152.0,198.0,y);
				float u = x + 1.5 * side;
				vec3 top = texture(src,origin + du * u + dv * 142.0).rgb;
				vec3 end = texture(src,origin + du * (u - 1.5) + dv * 206.0).rgb;
				skin = mix(skin, mix(top,end,side), smoothstep(548.8,551.4,u));
			}
		}
	} else {
		skin = mix(vec3(1.0,0.955,0.870),vec3(1.0,0.936,0.855),smoothstep(108.0,334.0,x));
		if (x < 240.0) {
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(119.2,123.4,153,-1.2),vec2(129,172),vec3(115,118,141));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(129.0,142.3,150,-3.3),vec2(145.6,177),vec3(124,139,138));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(146.5,149.5,148,-1.4),vec2(159,172),vec3(142,143,126));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(156,171.8,147,-3.5),vec2(181,176),vec3(154,169,136));
		} else {
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(302.0,306.4,163,-1.2),vec2(311.8,174),vec3(297,300,153));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(319.1,329.0,150,-2.0),vec2(337,169),vec3(314,326,139));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(335,355.6,146,-2.6),vec2(355.1,179),vec3(334.5,355.5,134));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(359.7,362.0,146,0.4),vec2(358,171),vec3(361,363,132));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(365.6,382.9,146,2.8),vec2(365,179),vec3(368,384,136));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(389,391.8,146,0.6),vec2(384,177),vec3(391,392,132));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(396.2,410.3,156,2.1),vec2(390,188),vec3(398,411,146));
			if (x > 409.0) {
				float side = smoothstep(163.0,215.0,y);
				float u = x - 4.5 * side;
				vec3 top = texture(src,origin + du * u + dv * 152.0).rgb;
				vec3 end = texture(src,origin + du * (u + 4.5) + dv * 227.0).rgb;
				skin = mix(skin, mix(top,end,side), smoothstep(411.5,414.2,u));
			}
		}
	}
	return skin;
}

float cg_lash_oval(vec2 p, vec2 radius) {
	vec2 d = p / radius;
	return 1.0 - smoothstep(0.38, 1.05, dot(d,d));
}

float cg_lash_stroke(vec2 p, vec2 a, vec2 b, float r) {
	vec2 stepper = b - a;
	float t = clamp(dot(p - a, stepper) / dot(stepper, stepper), 0.0, 1.0);
	float d = length(p - a - stepper * t) - r * (1.0 - t);
	return (1.0 - smoothstep(-0.76, 0.76, d)) * (1.0 - smoothstep(0.75, 1.0, t));
}

vec3 cg_title_lashes(vec3 base, vec2 p, float depth, float unit, float amount, float center, float aa, float weight, int style_id) {
	float joy=0.;
	float s = abs(unit);
	float half_depth = depth * 0.5;
	float local_y = p.y - center;
	float gap = abs(local_y) - half_depth;
	float band = (1.0 - smoothstep(-aa, aa, gap)) * (1.0 - smoothstep(0.84, 1.02, s));
	float root = smoothstep(0.46, 1.02, s);
	vec2 plume = vec2(s * 90.0, local_y * 11.0 / weight);
	plume.y -= (s * 90.0 - 67.0) * (unit > 0.0 ? 0.12 : 0.03);
	float tufts = cg_lash_stroke(plume, vec2(57,1), vec2(67,11), 2.4);
	tufts = max(tufts, cg_lash_stroke(plume, vec2(63,2), vec2(74,13), 2.8));
	tufts = max(tufts, cg_lash_stroke(plume, vec2(69,1), vec2(81,13), 2.6));
	tufts = max(tufts, cg_lash_stroke(plume, vec2(76,0), vec2(89,10), 2.2));
	float coverage = max(band, tufts * 0.76);
	float warmth = root * (0.33 + 0.67 * smoothstep(-0.8, 0.9, local_y / max(1.0, half_depth)));
	vec3 black = (style_id == 4 || style_id == 7) ? vec3(0.207,0.049,0.036) : vec3(0.047,0.026,0.051);
	if (style_id == 8) {
		black = vec3(0.080,0.054,0.116);
	}
	vec3 ink = mix(black, vec3(0.55,0.30,0.254), warmth);
	float reflection = cg_lash_oval(vec2(unit + 0.18, local_y / weight + 0.04),vec2(0.077,0.19));
	reflection += cg_lash_oval(vec2(unit - 0.32, local_y / weight - 0.03),vec2(0.065,0.18));
	ink = mix(ink, vec3(0.991,0.972,0.93), reflection * smoothstep(0.74,1.0,amount) * (0.40 + 0.49 * joy));
	float shadow = (1.0 - smoothstep(0.0, aa * 5.0, gap)) * (1.0 - smoothstep(0.68, 0.99, s));
	base *= vec3(1.0) - vec3(0.064,0.098,0.1) * shadow;
	return mix(base, ink, coverage * (1.0 - 0.21 * warmth));
}

vec3 finish_eye(sampler2D plate, vec3 source, vec2 p, int i, float shut) {
	vec4 b = cg_bounds[i];
	vec2 diff = (p-cg_chart[i].xy)*cg_metrics[i].xy;
	vec2 axis = cg_chart[i].zw;
	vec2 point = vec2(dot(diff,axis),dot(diff,vec2(-axis.y,axis.x)));
	float u = (point.x-b.x)/(b.y-b.x);
	float border = clamp(b.z*.23,1.1,3.8);
    vec2 wing_pad = cg_margins[i].xy;
	if(point.x<b.x-border-wing_pad.x || point.x>b.y+border+wing_pad.y) { return source; }
	vec4 curve = contour_at(point.x,i);
	float y = point.y;
	float wing = abs(2.*u-1.);
	float weight = b.z;
	int finish_code=int(cg_finish[i].x);
    float start_center=(curve.x+curve.y)*.5;
    float open_depth=curve.y-curve.x;
    // Separate the ink trajectory from the source coverage. The upper
    // envelope has kinks at the brow and the crossing hair, not in the lash.
    if (finish_code==6) {
        float k=point.x;
        float focus=smoothstep(-37.,-17.,k)*(1.-smoothstep(21.,42.,k));
        start_center=mix(start_center,.0047252*k*k+.19693*k-36.528,focus);
    }
    if (finish_code==7) {
        float d=point.x-47.5;
        float focus=smoothstep(-2.,16.,d);
        start_center=mix(start_center,-36.4+.834*d-.0039*d*d,focus);
        open_depth=mix(open_depth,18.5-5.*smoothstep(22.,48.,d),focus);
    }
    if (finish_code==21) {
        // The old brow and upper ink merge for three knots on HIY24B.
        // Keep the brow at its measured position, relax the moving lash.
        float x=point.x;
        float transition=smoothstep(-49.,-33.,x)*(1.-smoothstep(-5.,7.,x));
        start_center=mix(start_center,-28.3+.145*x-.00043*x*x,transition);
        open_depth=mix(open_depth,11.85,transition);
    }
    float center = mix(start_center,curve.w,shut);
    if(int(cg_finish[i].x)==2) {
        // AI_36 outer upper ink extends beyond the right-hand fit.
        float side_pad = smoothstep(24.,40.,point.x);
        curve.x -= 2.6*side_pad;
        curve.z += 5.3*side_pad;
    }
	float extra_edge = (.84*weight+1.6)*(1.-smoothstep(.65,.96,wing));
    if(y<min(curve.x,center-weight)-border || y>max(curve.z,center+weight)+border+extra_edge) { return source; }
	float side = smoothstep(b.x-border-wing_pad.x,b.x+.3-wing_pad.x,point.x)*(1.-smoothstep(b.y-.3+wing_pad.y,b.y+border+wing_pad.y,point.x));
	float width = mix(open_depth,weight*(1.-.35*wing*wing),shut);
	width *= (1.-smoothstep(.82,1.04,wing));
	float aa = clamp(weight*.09,.70,1.65);
	float top = 1.-smoothstep(center+width*.5-aa,center+width*.5+aa,y);
	float base = mix(curve.z,curve.w,smoothstep(.52,.96,shut));
    if(int(cg_complexion[i].w)==11 || int(cg_complexion[i].w)==12) {
        base=mix(base,min(base,center-.4),smoothstep(.105,1.01,wing)*smoothstep(.49,.72,shut));
    }
	float lower_contour=0.;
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
        if (finish_code==5) {
            float x_arc=clamp((point.x+4.)/62.,-1.,1.);
            float arc=1.-x_arc*x_arc;
            float profile=sqrt(max(0.,arc))*arc;
            float lip=meet+profile*(1.-smoothstep(.502,.875,shut))*99.;
            float along=smoothstep(.536,.706,shut);
            moving=mix(moving,lip,along);
            float pen=1.-smoothstep(.37,1.66,abs(y-moving));
            float separation=smoothstep(4.,12.,moving-center-width*.43);
            lower_contour=pen*along*separation*smoothstep(.07,.57,arc);
        }
        bottom=smoothstep(moving-feather,moving+feather,y);
        if(shut>.85) { bottom=max(bottom,smoothstep(.85,.868,shut)); }
    }
	float cover = max(top,bottom);
    if (cg_has_lid && (int(cg_complexion[i].w)==10 || int(cg_complexion[i].w)==6) && cg_margins[i].z<0.) {
        float outer_band=1.-smoothstep(.29,.47,u);
        cover=max(cover,smoothstep(.39,.632,wing)*smoothstep(.12,.49,shut)*outer_band);
    }
	cover = max(cover,smoothstep(.86,.96,shut));
	float faded = smoothstep(curve.x-border,curve.x,y)*(1.-smoothstep(curve.z+extra_edge*.11,curve.z+border+extra_edge,y));
	int style = int(cg_complexion[i].w);
	vec3 skin = cg_complexion[i].rgb+cg_shades[i].rgb*(smoothstep(.05,.95,u)*2.-1.);
	if(style==1 || style==3 || style==4 || style==7 || style==8 || style==11 || style==12) {
		if(style==11 || style==12) {
            // Reconstruct the original source-local chart coordinates using
            // the same Jacobian as nearby_ink, including non-square scaling.
            vec2 page_scale = cg_metrics[i].xy * cg_sheet.zw * max(.0001,dot(axis,axis));
            vec2 origin_uv = (cg_chart[i].xy-cg_sheet.xy)/cg_sheet.zw;
            vec2 du = axis/page_scale;
            vec2 dv = vec2(-axis.y,axis.x)/page_scale;
            skin = misaki_lids(plate,origin_uv,du,dv,point,style);
        } else {
            skin = skin_at(point,style);
        }
	} else {
        if (style==5) {
            skin=mix(vec3(1.,.812,.746),vec3(1.,.948,.825),smoothstep(413.,575.,point.x));
        } else {
            skin = cheek_surface(plate,skin,point,curve,weight,i);
            if (finish_code==28) {
                float arc=smoothstep(-76.,-32.,y)*(1.-smoothstep(6.,44.,y));
                vec3 cheek=mix(vec3(1.,.933,.855),vec3(1.,.861,.786),smoothstep(-90.,86.,point.x));
                skin=mix(skin,cheek,.81*arc*(1.-smoothstep(.63,.998,wing)));
            }
        }
        // Keep the plate where untouched skin already meets the lid. The
        // neutral sclera must not be mistaken for a skin highlight.
        float same = 1.-smoothstep(.022,.12,distance(skin,source));
        float chroma = skin.r-skin.b;
        same *= smoothstep(.16,.68,(source.r-source.b)/max(.026,chroma));
        float depth = (point.y-curve.x)/max(1.,curve.z-curve.x);
        float lip = smoothstep(.54,.95,wing)*smoothstep(.01,.38,depth);
        if(y>curve.z+border*.96) {
            // Outside the eye only join skin. Do not extend a fade across
            // an adjacent dark lock, spectacle arm or drawn blush line.
            float neighbour = 1.-smoothstep(.18,.45,distance(source,skin));
            faded *= neighbour;
        }
        skin = mix(skin,source,same*lip);
		if (cg_metrics[i].z>.5) {
			skin = finish_fringe(plate,skin,point,curve,weight,i);
		}
	}
	if(style==1 || style==7) {
        float tint_match = smoothstep(.83,.95,source.r)*smoothstep(.084,.183,source.r-source.b);
        tint_match *= 1.-smoothstep(.085,.23,distance(source,skin));
        float inside = (point.y-curve.x)/max(1.,curve.z-curve.x);
        float chamfer = smoothstep(.67,.99,inside)+.49*smoothstep(.76,.99,wing);
        skin=mix(skin,source,clamp(tint_match*chamfer,0.,1.));
    }
    if(finish_code==5) {
        float side_light=smoothstep(39.,61.,point.x+.21*y)*smoothstep(12.,53.,y);
        skin=mix(skin,vec3(1.,.965,.882),.81*side_light);
    }
    if (finish_code==14 || finish_code==15) {
        bool first=finish_code==14;
        float inner=first ? point.x : -point.x;
        float soften=smoothstep(first ? -24. : -6.,first ? 51. : 56.,inner);
        skin=mix(skin,vec3(1.,.964,.882),soften*smoothstep(-23.,26.,y));
        float highlight=smoothstep(76.,81.,y)*smoothstep(.951,.99,source.g)*smoothstep(.895,.96,source.b);
        skin=mix(skin,source,highlight);
    }
    if (finish_code==18) {
        // Join the nose bridge at a warm gradient rather than making
        // a constant-colour stripe through the original thin nose shadow.
        float warmth=smoothstep(29.,58.,point.x);
        vec3 nose=mix(vec3(1.,.843,.754),vec3(1.,.954,.811),smoothstep(-19.,4.,y));
        skin=mix(skin,nose,warmth*.86);
    }
    float crease = (1.-smoothstep(.35,1.85,abs(y-center+weight*1.54)))*(1.-smoothstep(.54,.89,wing));
	if(style==11 || style==12) {
        crease *= smoothstep(.53,.94,skin.r);
    }
    skin *= vec3(1.)-vec3(.021,.059,.044)*crease;
	float strength = smoothstep(.0,.155,shut)*side*corner_profile(point,i);
	vec3 out_rgb = mix(source,skin,cover*faded*strength);
	if (lower_contour>0.) {
        vec3 lower_ink=nearby_ink(plate,vec2(24.,99.),i);
        out_rgb=mix(out_rgb,lower_ink,.77*lower_contour*strength*faded);
    }
    float lash = (1.-smoothstep(-aa,aa,abs(y-center)-width*.5))*(1.-smoothstep(.90,1.03,wing));
	vec3 ink = mix(vec3(.067,.035,.066),vec3(.28,.107,.086),smoothstep(.46,.98,wing));
	if(style==4 || style==7) { ink += vec3(.095,.02,.0); }

    if (cg_has_lid) {
        vec2 ends=b.xy;
        float toward=cg_margins[i].z;
        if (style==2) { ends=vec2(77.,357.); }
        if (style==5) { ends=toward<0. ? vec2(88.,270.) : vec2(391.,572.); }
        if (style==6) { ends=toward<0. ? vec2(92.75+.30*clamp(y-center,-19.,24.),295.-15.*smoothstep(7.,14.,center-y)) : vec2(471.,716.); }
        if (style==10) { ends=toward<0. ? vec2(120.,352.) : vec2(490.,729.); }
        float u_lid=smoothstep(ends.x-1.5,ends.x+5.,point.x)*(1.-smoothstep(ends.y-5.,ends.y+1.5,point.x));
        float vertical=y-center;
        if (style==10 && toward<0.) {
            u_lid*=smoothstep(125.,146.,point.x+min(0.,vertical)*.44);
        }
        float longitudinal=abs(vertical)/max(1.,weight);
        float narrow=1.-smoothstep(.64,1.03,longitudinal);
        if (style==5 && toward>0.) {
            // The alternative face has comic stress lines atop the eyelid.
            narrow=1.-smoothstep(.38,.59,longitudinal);
        }
        vec2 lid_page=(axis*point.x+vec2(-axis.y,axis.x)*(curve.w+vertical))/max(.0001,dot(axis,axis));
        vec2 lash_uv=(cg_chart[i].xy+lid_page/cg_metrics[i].xy-cg_sheet.xy)/cg_sheet.zw;
        vec3 authored=texture(cg_original_lid,lash_uv).rgb;
        // Remove uncovered skin outside the brush, not its narrow light streaks.
        float arc=1.-smoothstep(.28,.49,longitudinal);
        float mark=max(arc,1.-smoothstep(.50,.92,authored.r));
        float transfer=u_lid*narrow*mark*strength;
        float approach=smoothstep(.05,.30,shut);
        vec3 inherited=mix(out_rgb,authored,transfer);
        out_rgb=mix(mix(out_rgb,ink,lash*strength),inherited,approach);
    } else if (style==1 || style==3 || style==4 || style==7 || style==11 || style==12) {
        // Reuse the very same chart-dependent manual lash routine as the
        // approved matching title. No title highlight goes on other CGs.
        float lead=(2.*u-1.)*cg_margins[i].z;
        float taper=(1.-.31*wing*wing)*(1.-smoothstep(.82,1.06,wing));
        float depth=max(0.,mix(curve.y-curve.x,weight*taper,shut));
        vec3 original_brush=cg_title_lashes(out_rgb,point,depth,lead,shut,center,aa,weight,style);
        out_rgb=mix(out_rgb,original_brush,strength);
    } else {
        // Each other eligible eye supplies its own ink and warm edge.
        // Keep a narrow core through the edges. Avoid sampling the iris white.
        float x_lid=clamp(point.x,b.x,b.y);
        float close=smoothstep(.08,.66,shut);
        float tip=smoothstep(.48,1.,wing);
        float lip=smoothstep(.4,.98,wing);
        float core=.5*width*(1.-.22*lip*close);
        float fine=(1.-smoothstep(-aa,aa,abs(y-center)-core))*(1.-smoothstep(.87,1.02,wing));
        vec3 line_colour=nearby_ink(plate,vec2(x_lid,mix(curve.x,curve.y,.60)),i);
        float confidence=1.-smoothstep(.26,.53,max(max(line_colour.r,line_colour.g),line_colour.b));
        vec3 pigment=mix(ink,line_colour,confidence*(.45+.22*tip));
        float edge=(y-center)/max(.62,.5*weight);
        pigment*=1.+.13*tip*smoothstep(-.4,.84,edge);
        out_rgb=mix(out_rgb,pigment,mix(lash,fine,close)*strength*(1.-.11*tip));
    }
	// A lash covers the edge of the hair in the open artwork. When it
    // moves out of the way, extend only this plate's adjacent hair colour
    // up to the measured cheek line. Neither adjustment paints the high pose.
    if (finish_code==5) {
        float edge_x=-68.15+5.95*(1.-smoothstep(-29.,18.,y))+1.46*smoothstep(27.,50.,y);
        float d=point.x-edge_x;
        float lock_weight=smoothstep(-28.,-15.,y)*(1.-smoothstep(41.,52.,y));
        vec3 local_tone=nearby_ink(plate,vec2(min(point.x,-87.1-.21*y),y),i);
        vec3 reflected=mix(vec3(.235,.247,.349),vec3(.318,.372,.455),smoothstep(-22.,-7.,y));
        reflected=mix(reflected,vec3(.325,.388,.463),smoothstep(36.,50.,y));
        reflected=mix(reflected,local_tone,.62*(1.-smoothstep(.045,.13,distance(reflected,local_tone))));
        reflected=mix(reflected,vec3(.086,.089,.153),.94*smoothstep(-3.15,-1.2,d));
        float hair_cut=lock_weight*(1.-smoothstep(-1.3,.76,d));
        float seal=max(cover,smoothstep(.26,.5,shut)*(1.-smoothstep(-3.,-.1,d)));
        out_rgb=mix(out_rgb,mix(source,reflected,strength*seal),hair_cut);
    }
    if (finish_code==8) {
        float edge_x=82.3-2.7*smoothstep(6.,18.,y)-10.3*smoothstep(15.,46.,y);
        float d=edge_x-point.x;
        vec3 neighbour=nearby_ink(plate,vec2(edge_x+16.,y),i);
        vec3 reflected=mix(vec3(.322,.38,.412),vec3(.353,.42,.455),smoothstep(8.,35.,y));
        reflected=mix(reflected,neighbour,.62*(1.-smoothstep(.045,.13,distance(reflected,neighbour))));
        reflected=mix(reflected,vec3(.184,.213,.241),.61*smoothstep(-2.5,-.4,d));
        float lock_weight=smoothstep(2.,10.,y)*(1.-smoothstep(33.,43.,y));
        out_rgb=mix(out_rgb,mix(source,reflected,strength*cover),lock_weight*(1.-smoothstep(-1.18,.64,d)));
    }
    if (finish_code>=10 && finish_code<=13) {
        // The open silhouette carries dark lash ink several pixels over
        // the hair. Follow the hair line hidden immediately below it.
        float edge_x;
        vec3 reflected;
        if (finish_code==10) {
            edge_x=edge_value(y,vec4(-14.,64.5,4.,67.),vec4(30.,62.,75.,47.));
            reflected=vec3(.217,.254,.395);
        } else if (finish_code==11) {
            edge_x=edge_value(y,vec4(-17.,62.,7.,66.),vec4(37.,60.6,79.,49.));
            reflected=vec3(.217,.254,.395);
        } else if (finish_code==12) {
            edge_x=edge_value(y,vec4(-23.,38.,-6.,50.),vec4(15.,46.9,40.,39.));
            reflected=mix(vec3(.22,.173,.216),vec3(.135,.102,.13),smoothstep(-4.,24.,y));
        } else {
            edge_x=edge_value(y,vec4(-13.,66.8,8.,67.4),vec4(23.,65.1,60.,61.));
            reflected=mix(vec3(.278,.290,.353),vec3(.317,.353,.42),smoothstep(-13.,12.,y));
        }
        float d=edge_x-point.x;
        vec3 neighbour=nearby_ink(plate,vec2(edge_x+17.,y),i);
        reflected=mix(reflected,neighbour,.87*(1.-smoothstep(.084,.205,distance(reflected,neighbour))));
        reflected*=1.-.43*smoothstep(-2.4,-.7,d);
        out_rgb=mix(out_rgb,mix(source,reflected,strength*cover),(1.-smoothstep(-1.35,.84,d)));
    }
    if (finish_code>=16 && finish_code<=27 && finish_code!=18 && finish_code!=21) {
        float edge_x;
        vec3 pigment;
        float factor=1.;
        bool outer_left=finish_code==17 || finish_code==20 || finish_code==22 || finish_code==26;
        if (finish_code==16) {
            edge_x=edge_value(y,vec4(-15.,58.1,-4.,60.),vec4(10.,57.7,23.,54.7));
            pigment=vec3(.744,.429,.488);
        } else if (finish_code==17) {
            edge_x=edge_value(y,vec4(-7.,-31.5,4.,-28.7),vec4(19.,-27.4,37.,-24.2));
            pigment=mix(vec3(.114,.074,.09),vec3(.204,.145,.172),smoothstep(14.,34.,y));
        } else if (finish_code==19) {
            edge_x=edge_value(y,vec4(-29.,58.2,-11.,60.2),vec4(6.,59.,26.,54.1));
            pigment=mix(vec3(.302,.306,.541),vec3(.22,.20,.408),smoothstep(-23.,3.,y));
        } else if (finish_code==20) {
            edge_x=edge_value(y,vec4(-14.,-57.,0.,-60.),vec4(12.,-59.,29.,-53.));
            pigment=mix(vec3(.338,.212,.185),vec3(.353,.198,.172),smoothstep(-3.,16.,y));
        } else if (finish_code==22) {
            edge_x=edge_value(y,vec4(-10.,-51.7,1.,-55.2),vec4(16.,-53.6,43.,-45.9));
            pigment=mix(vec3(.155,.098,.09),vec3(.269,.184,.212),smoothstep(14.,43.,y));
            factor=smoothstep(-6.,5.,y)*(1.-smoothstep(41.,51.,y));
        } else if (finish_code==24) {
            edge_x=edge_value(y,vec4(-23.,54.,-12.,59.1),vec4(3.,59.5,25.,52.5));
            pigment=vec3(.334,.404,.403);
        } else if (finish_code==25) {
            edge_x=edge_value(y,vec4(-24.,46.,-10.,50.7),vec4(4.,51.,19.,49.1));
            pigment=vec3(.36,.422,.41);
        } else if (finish_code==26) {
            edge_x=edge_value(y,vec4(-17.,-55.,-6.,-54.3),vec4(5.,-52.6,18.,-50.1));
            pigment=vec3(.188,.135,.26);
        } else if (finish_code==27) {
            edge_x=edge_value(y,vec4(.5,71.8,10.,70.2),vec4(23.,68.,37.,64.4));
            factor=smoothstep(-1.,4.,y);
            pigment=vec3(.213,.158,.262);
        } else {
            edge_x=edge_value(y,vec4(-14.,87.1,3.,90.1),vec4(22.,92.3,43.,87.1));
            pigment=mix(vec3(.329,.389,.391),vec3(.287,.313,.344),smoothstep(21.,42.,y));
        }
        float orient=outer_left ? -1. : 1.;
        float delta_x=(edge_x-point.x)*orient;
        float reach=finish_code==23 ? 30. : 14.;
        vec3 colour_hint=nearby_ink(plate,vec2(edge_x+orient*reach,y),i);
        pigment=mix(pigment,colour_hint,.78*(1.-smoothstep(.055,.157,distance(pigment,colour_hint))));
        if(finish_code==23) {
            float upper_y=-26.6+.15*y;
            float lower_y=43.+.18*y;
            vec3 above=nearby_ink(plate,vec2(point.x+.229*(y-upper_y),upper_y),i);
            vec3 below=nearby_ink(plate,vec2(point.x+.221*(y-lower_y),lower_y),i);
            float valid=1.-smoothstep(.51,.74,below.g);
            pigment=mix(above,below,valid*smoothstep(-8.,42.,y));
            pigment=mix(pigment,source,(1.-smoothstep(.025,.125,y/100.+.055))*
                smoothstep(.135,.29,source.g)*(1.-smoothstep(.47,.63,source.g)));
        }
        if(finish_code==27) {
            float sample_y=42.+.18*y;
            vec3 root=nearby_ink(plate,vec2(point.x+.185*(y-sample_y),sample_y),i);
            vec3 shadow=nearby_ink(plate,vec2(point.x+.2*(y+13.),-13.),i);
            pigment=mix(shadow,root,smoothstep(2.,24.,y));
            if (pigment.g>.56) { pigment=source; }
        }
        pigment*=1.-.49*smoothstep(-2.6,-.64,delta_x);
        float join=1.-smoothstep(-1.18,.89,delta_x);
        out_rgb=mix(out_rgb,mix(source,pigment,strength*cover),join*factor);
    }
    if (finish_code==7) {
        float profile=smoothstep(74.5,77.5,point.x)*(1.-smoothstep(82.4-.33*y,84.3-.33*y,point.x));
        float lift=smoothstep(0.034,.113,source.g)*(1.-smoothstep(.28,.47,source.g));
        float at_root=1.-smoothstep(-6.,-1.5,y);
        out_rgb=mix(out_rgb,source,profile*at_root*lift);
    }
    if (cg_has_lid && style==6) {
        // Here the closed drawing also reveals the cheek edge hidden by
        // the open lash. This uses registered positions, never a moving
        // sample of the donor's fringe or the whole alternative expression.
        bool first=cg_margins[i].z<0.;
        float zone=first ? smoothstep(264.,285.,point.x)*(1.-smoothstep(208.,235.,y)) : smoothstep(731.,750.,point.x);
        vec3 contour_colour=texture(cg_original_lid,(p-cg_sheet.xy)/cg_sheet.zw).rgb;
        out_rgb=mix(out_rgb,contour_colour,zone*strength*cover*faded);
    }
    if(style==21 || style==22) {
		// HIY10. The faint upper highlight belongs to the spectacle lens.
		float dx = point.x+(style==21 ? 9. : -2.);
		float rim = (style==21 ? -24. : -22.8)+.0037*dx*dx;
		float glass = smoothstep(rim-2.2,rim,y);
		float glint = 1.-smoothstep(.45,1.52,abs(y-rim));
		float band = side*faded*strength;
		out_rgb = mix(out_rgb,vec3(.98,.97,.99),(.19*glass+.46*glint)*band);
	}
	if(style==8) {
		vec2 tear = point-(point.x<520. ? vec2(202,350) : vec2(880,328));
		tear.y += (point.x<520. ? .30 : -.15)*tear.x;
		float wet = 1.-smoothstep(.85,1.08,length(tear/vec2(54.,30.)));
		out_rgb = mix(out_rgb,source,wet*mix(.44,1.,smoothstep(.51,.95,min(source.r,source.g))));
	}
	return out_rgb;
}

vec3 blend_fringe(sampler2D plate, vec3 skin, vec2 pt, vec4 curve, float width, int i) {
	float root = pt.y-curve.x;
	if (root>width*3.8 || root<-.65*width) { return skin; }
	int count = int(cg_metrics[i].z);
	for (int j=0; j<count; j++) {
		vec4 knot = cg_strands[5*i+j];
		float t = clamp((root+.14*width)/knot.w,0.,1.);
		if(t>=1.) { continue; }
		vec2 span = mix(knot.xy,vec2(knot.z),t*(1.47-.47*t));
		float rim = min(pt.x-span.x,span.y-pt.x);
		if(rim<-.85) { continue; }
		float u = clamp((pt.x-span.x)/max(1.,span.y-span.x),0.,1.);
		float sx = mix(knot.x,knot.y,u);
		float top = contour_at(sx,i).x;
		vec3 pigment = nearby_ink(plate,vec2(sx,top-.37*width),i);
		vec3 tone = mix(pigment,cg_strand_inks[5*i+j].rgb,t*.69);
		tone *= 1.-.14*(1.-smoothstep(.0,1.25,rim));
		float f = smoothstep(-.84,.75,rim)*(1.-smoothstep(.79,.994,t));
		skin = mix(skin,tone,f);
	}
	return skin;
}

vec3 eye_at(sampler2D plate, vec3 source, vec2 p, int i, float shut) {
	vec4 b = cg_bounds[i];
	vec2 diff = (p-cg_chart[i].xy)*cg_metrics[i].xy;
	vec2 axis = cg_chart[i].zw;
	vec2 point = vec2(dot(diff,axis),dot(diff,vec2(-axis.y,axis.x)));
	float u = (point.x-b.x)/(b.y-b.x);
	float border = clamp(b.z*.23,1.1,3.8);
	if(point.x<b.x-border || point.x>b.y+border) { return source; }
	vec4 curve = contour_at(point.x,i);
	float y = point.y;
	float wing = abs(2.*u-1.);
	float weight = b.z;
	float center = mix((curve.x+curve.y)*.5,curve.w,shut);
	if(y<min(curve.x,center-weight)-border || y>max(curve.z,center+weight)+border) { return source; }
	float side = smoothstep(b.x-border,b.x+.3,point.x)*(1.-smoothstep(b.y-.3,b.y+border,point.x));
	float width = mix(curve.y-curve.x,weight*(1.-.35*wing*wing),shut);
	width *= (1.-smoothstep(.82,1.04,wing));
	float aa = clamp(weight*.09,.70,1.65);
	float top = 1.-smoothstep(center+width*.5-aa,center+width*.5+aa,y);
	float base = mix(curve.z,curve.w,smoothstep(.52,.96,shut));
	float bottom = smoothstep(.55,.81,shut)*smoothstep(base-aa,base+aa,y);
    if(shut>.5 && shut<1.) {
        float flank=smoothstep(.38,.94,wing);
        float progress=smoothstep(.502,.866-.038*flank,shut);
        float feather=clamp(aa*1.12,.78,1.77);
        float edge = curve.z+border+feather+0.;
        float meet = center-.85*feather;
        float distance_down=max(0.,edge-center);
        float curve_in=flank*progress*(1.-progress)*.44*distance_down;
        float moving=mix(edge,meet,progress)-curve_in;
        bottom=smoothstep(moving-feather,moving+feather,y);
        if(shut>.85) { bottom=max(bottom,smoothstep(.85,.868,shut)); }
    }
	float cover = max(top,bottom);
	cover = max(cover,smoothstep(.86,.96,shut));
	float faded = smoothstep(curve.x-border,curve.x,y)*(1.-smoothstep(curve.z,curve.z+border,y));
	int style = int(cg_complexion[i].w);
	vec3 skin = cg_complexion[i].rgb+cg_shades[i].rgb*(smoothstep(.05,.95,u)*2.-1.);
	if(style==1 || style==3 || style==4 || style==5 || style==7 || style==8 || style==11 || style==12) {
		skin = skin_at(point,style);
	} else {
		// Rejoin the cheek under this column. Reject a neighbouring ribbon,
		// shadow edge, or stray fringe if its hue is outside the face.
		float foot = max(curve.z,center+weight);
		vec3 cheek = nearby_ink(plate,vec2(point.x,foot+weight*.61+1.9),i);
		float same = 1.-smoothstep(.09,.28,distance(cheek,skin));
		float loc = smoothstep(curve.x-.5*weight,foot,y);
		skin = mix(skin,cheek,same*(.26+.74*loc));
		if (cg_metrics[i].z>.5) {
			skin = blend_fringe(plate,skin,point,curve,weight,i);
		}
	}
	float crease = (1.-smoothstep(.35,1.85,abs(y-center+weight*1.54)))*(1.-smoothstep(.54,.89,wing));
	skin *= vec3(1.)-vec3(.021,.059,.044)*crease;
	float strength = smoothstep(.0,.155,shut)*side;
	vec3 out_rgb = mix(source,skin,cover*faded*strength);
	float lash = (1.-smoothstep(-aa,aa,abs(y-center)-width*.5))*(1.-smoothstep(.90,1.03,wing));
	vec3 ink = mix(vec3(.067,.035,.066),vec3(.28,.107,.086),smoothstep(.46,.98,wing));
	if(style==4 || style==7) { ink += vec3(.095,.02,.0); }
	out_rgb = mix(out_rgb,ink,lash*strength);
	if(style==21 || style==22) {
		// HIY10. The faint upper highlight belongs to the spectacle lens.
		float dx = point.x+(style==21 ? 9. : -2.);
		float rim = (style==21 ? -24. : -22.8)+.0037*dx*dx;
		float glass = smoothstep(rim-2.2,rim,y);
		float glint = 1.-smoothstep(.45,1.52,abs(y-rim));
		float band = side*faded*strength;
		out_rgb = mix(out_rgb,vec3(.98,.97,.99),(.19*glass+.46*glint)*band);
	}
	if(style==8) {
		vec2 tear = point-(point.x<520. ? vec2(202,350) : vec2(880,328));
		tear.y += (point.x<520. ? .30 : -.15)*tear.x;
		float wet = 1.-smoothstep(.85,1.08,length(tear/vec2(54.,30.)));
		out_rgb = mix(out_rgb,source,wet*mix(.44,1.,smoothstep(.51,.95,min(source.r,source.g))));
	}
	return out_rgb;
}

void fragment() {
	vec4 texel = texture(TEXTURE,UV);
	vec2 p = cg_sheet.xy+UV*cg_sheet.zw;
	for(int i=0; i<cg_eye_count; i++) {
		float shut = cg_gesture[int(cg_bounds[i].w)].w;
		if(shut>.0001) {
            if(cg_finish[i].x>.5) { texel.rgb = finish_eye(TEXTURE,texel.rgb,p,i,shut); }
            else { texel.rgb = eye_at(TEXTURE,texel.rgb,p,i,shut); }
        }
	}
	if(cg_wire) {
		vec2 grid = UV*vec2(160.,120.);
		vec2 thin = abs(fract(grid+.5)-.5)/max(fwidth(grid),vec2(.0001));
		float border = 1.-smoothstep(.0,.85,min(thin.x,thin.y));
		texel.rgb = mix(texel.rgb,vec3(.17,.99,.82),border*(.075+.58*cg_affected));
		for(int i=0; i<cg_cast_size; i++) {
			float dot_size = 1.-smoothstep(3.,4.1,length(p-cg_joints[i].xy));
			texel.rgb = mix(texel.rgb,vec3(1.,.72,.05),dot_size);
		}
	}
	COLOR = texel;
}

