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
uniform vec4 cg_aperture[8];
uniform vec4 cg_edge_ink[24];
uniform vec4 cg_lower_brush[16];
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
	motion *= 0.15;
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
        if(int(cg_finish[i].x)==45 && j==0) {
            // Three separate locks. The light gap between the first and
            // second is intact skin. Pick each cross-section above the brow.
            for(int k=0;k<3;k++) {
                vec4 axis=k==0?vec4(-5.4,1.5,-6.3,-30.):(k==1?vec4(7.4,11.8,7.9,-34.):vec4(11.9,23.7,10.1,-27.8));
                vec2 pick=k==0?vec2(-3.75,4.):(k==1?vec2(8.25,13.):vec2(13.,27.25));
                float v=clamp((pt.y+44.3)/(axis.w+44.3),0.,1.);
                vec2 sides=mix(axis.xy,vec2(axis.z),v*(.88+.12*v));
                float edge=min(pt.x-sides.x,sides.y-pt.x);
                if(edge< -1.1 || v>.999) {continue;}
                float z=clamp((pt.x-sides.x)/max(.05,sides.y-sides.x),0.,1.);
                vec3 lock=nearby_ink(plate,vec2(mix(pick.x,pick.y,z),-52.),i);
                skin=mix(skin,lock,smoothstep(-.88,.55,edge)*(1.-smoothstep(.81,1.,v)));
            }
            continue;
        }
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

float cg_brush_home(vec4 home, float u) {
    float z=1.-u;
    return dot(home,vec4(z*z*z,3.*z*z*u,3.*z*u*u,u*u*u));
}
float cg_ink_width(int eye, int index) {
    int pos=clamp(index,0,8)+3;
    return cg_edge_ink[eye*3+pos/4][pos%4];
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
    float inner_bound=curve.z;
    if(finish_code==2 && point.x < -18.) {
        // AI_36's pointed white corner runs below its crease. The coverage
        // edge is independent of the open and the closing ink trajectories.
        float cx=point.x;
        float nose=cx< -25.?mix(-27.,7.6,clamp((cx+29.)*.25,0.,1.)):
                   (cx< -22.?mix(7.6,21.5,(cx+25.)/3.):mix(21.5,35.,(cx+22.)*.25));
        inner_bound=max(inner_bound,nose);
    }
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
    if(int(cg_complexion[i].w)==11 || int(cg_complexion[i].w)==12) {
        base=mix(base,min(base,center-.4),smoothstep(.105,1.01,wing)*smoothstep(.49,.72,shut));
    }
	vec4 bristle=vec4(0.);
    float lower_contour=0.;
    vec4 slit=cg_aperture[i];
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
        if (slit.z>0. && shut<.866) {
            // The aperture tapers at both corners instead of clipping a
            // rectangular strip from the source iris. Follow the upper lid.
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
        // Reproject the free margin along the actual oblique eyelid axis.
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
        // Four original line drawings have a much wider matte below
        // the actual lash. Keep the motion path on the painted edge.
        if (slit.w>5.5 && slit.w<9.5) {
            float xfr=u*2.-1.;
            float home=curve.z;
            if (slit.w==6.) {
                home=219.8+5.6*(1.-smoothstep(-.31,-.035,xfr));
                home+=3.1*smoothstep(.05,.32,xfr)-9.*smoothstep(.31,.55,xfr);
            } else if (slit.w==7.) {
                home=315.5+21.6*smoothstep(-.29,.41,xfr);
                home-=10.*(1.-smoothstep(-.66,-.47,xfr));
            } else if (slit.w==8.) {
                home=251.6+4.8*smoothstep(-.62,-.15,xfr)+6.7*smoothstep(-.17,.08,xfr);
                home-=5.3*smoothstep(.08,.24,xfr);
            } else {
                home=336.6+8.7*(1.-smoothstep(-.56,-.23,xfr))+10.3*smoothstep(-.2,.33,xfr);
            }
            float depth_rest=min(curve.z,home);
            float limit_gate=smoothstep(.065,.40,cap);
            depth_rest=mix(curve.z,depth_rest,limit_gate);
            arc_lip=mix(depth_rest,min(depth_rest,moving_lip),enter);
        }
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
        if (slit.w>5.5 && slit.w<9.5) {
            // The original stroke remains in the texture until the moving
            // arc crosses its upper border. Fade pressure in over that same
            // measured distance, so there cannot be a second ink line below.
            float travel=max(0.,arc_lip-moving_lip);
            float moved=smoothstep(-.66*aa,max(1.95*aa,.68*pen_width),travel);
            moved=max(moved,smoothstep(.425,.517,shut));
            enter_crease*=moved;
        }
        float depth=arc_lip-y;
        float top_ink=smoothstep(-aa,.54*aa,depth);
        float foot_ink=1.-smoothstep(pen_width-.62*aa,pen_width+aa,depth);
        float tail_pressure=mix(.23,.91,smoothstep(.0,.61,p_width/max(.01,weight)));
        float rim=top_ink*foot_ink*tail_pressure;
        float fine_pen=rim*(1.-smoothstep(.51,.70,shut));
        lower_contour=fine_pen*enter_crease*taper;
        // On selected close-ups the ends split into several fine painted
        // bristles. Preserve their diverging pattern in the moving local
        // frame. The open contour and the crop margin are distinct curves.
        vec4 span_ink=cg_lower_brush[2*i];
        if(span_ink.z>0. && shut>(span_ink.w<0. ? .113:.154) && shut<.72) {
            vec4 home=cg_lower_brush[2*i+1];
            float root_mode=floor(abs(span_ink.w));
            bool pointed_end=root_mode>0.;
            bool first_end=root_mode==2.;
            if (pointed_end) {span_ink.w-=sign(span_ink.w)*root_mode;}
            bool nasal=span_ink.w<0.;
            float phase=smoothstep(nasal ? .113:.154,nasal ? .176:.300,shut)*(1.-smoothstep(.515,.718,shut));
            float radial=nasal?smoothstep(.052,.775,shut):smoothstep(.17,.72,shut);
            if (root_mode==4.) {
                // The original dark roots remain visible right through the
                // first short excursion of these high-contrast lashes.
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
            // A tuft that turns through a sharp angle is not rigidly
            // attached to the pupil's tangent. Its root approaches the
            // oblique lower arc progressively, with a short lever at the
            // inner corner and a smooth join into the original central arc.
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
                // The restored lash ends in separate hairs. Do not let its
                // full central thickness carve a hole beside the eye.
                // Interpolate a single boundary in the same eye chart.
                float depth_from_tip=root_mode==4. ? min(z,1.-z) : (first_end ? z : 1.-z);
                float join_width=clamp(1.55*unit/span_size,.145,.325);
                float strand_width=smoothstep(.012,join_width,depth_from_tip);
                float contact=gate*strand_width;
                begin=mix(arc_lip,begin,contact);
                edge_slide*=gate*smoothstep(-.012,.102,depth_from_tip);
                gate*=smoothstep(-.013,.058,depth_from_tip);
            }
            // The aperture remains open up to the new margin, including
            // where the original artist left tiny pale gaps between hairs.
            float seal=smoothstep(begin-1.14*aa,begin+.84*aa,y);
            if(gate>.001 && offset> -1.70*unit && offset<.74*unit) {
                vec2 fetch=vec2(span_ink.x+v*span_size,orig+offset);
                vec3 brush_source=nearby_ink(plate,fetch,i);
                float stroke=dot(brush_source,vec3(.39,.47,.14));
                float deep=1.-smoothstep(.36,.695,stroke);
                // Sample only inside the footprint of the actual brush.
                // The top and bottom limits taper individually at its tips.
                float longitudinal=smoothstep(-1.62*unit,-.935*unit,offset)*(1.-smoothstep(.26*unit,.71*unit,offset));
                float overlap=smoothstep(-1.12*aa,.93*aa,y-inner);
                bristle=vec4(brush_source,phase*gate*longitudinal*deep*overlap);
                if (root_mode==4. && shut>.211 && shut<.332) {
                    // The foreground is already removed from the residual
                    // surface by 'mix' when it is drawn. Charge the uninked
                    // fraction here only once, including the thin tip hairs.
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
    if (cg_has_lid && (int(cg_complexion[i].w)==10 || int(cg_complexion[i].w)==6) && cg_margins[i].z<0.) {
        float outer_band=1.-smoothstep(.29,.47,u);
        cover=max(cover,smoothstep(.39,.632,wing)*smoothstep(.12,.49,shut)*outer_band);
    }
	cover = max(cover,smoothstep(.86,.96,shut));
	float faded = smoothstep(curve.x-border,curve.x,y)*(1.-smoothstep(inner_bound+extra_edge*.11,inner_bound+border+extra_edge,y));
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
        if (finish_code==41 || finish_code==42) {
            // HIY12. Each lid's lit wedge is foreshortened. Follow the
            // overlap between the bangs and sample three *skin* intervals
            // from the same forelock; never continue the open black lash.
            bool near_side=finish_code==41;
            float s=point.x;
            vec2 root_a=near_side?vec2(-14.,-19.):vec2(-19.,-16.8);
            vec2 root_b=near_side?vec2(-4.,-20.4):vec2(-4.6,-16.8);
            vec2 root_c=near_side?vec2(11.6,-15.9):vec2(20.2,-17.8);
            vec3 side_a=nearby_ink(plate,root_a,i);
            vec3 side_b=nearby_ink(plate,root_b,i);
            vec3 side_c=nearby_ink(plate,root_c,i);
            // Preserve the shadow between the central tufts without
            // sampling either the eye white or the dark hair outline.
            vec3 shadow=mix(side_a,side_b,smoothstep(root_a.x,root_b.x,s));
            float deep=smoothstep(root_b.x,root_c.x,s);
            shadow=mix(shadow,side_c,deep*(near_side?.77:.47));
            float pitch=near_side?(-8.9+.077*s):(-6.8+.053*s);
            float fringe_depth=near_side?
                2.3*(1.-smoothstep(0.,8.8,abs(s-7.6))):
                3.2*(1.-smoothstep(0.,12.2,abs(s-9.3)));
            float low=pitch+fringe_depth;
            float reach=1.-smoothstep(low-6.8,low+11.5,point.y);
            skin=mix(skin,shadow,reach*(.84+.13*smoothstep(.28,.93,wing)));
        }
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
    if (finish_code==13) {
        // Keep the nose shadow continuous where the source lash hit the cheek.
        float hot=smoothstep(13.,35.,y)*(1.-smoothstep(50.,62.,y));
        float taper=smoothstep(-48.,-43.,point.x)*(1.-smoothstep(-43.,-32.,point.x));
        vec3 nose=nearby_ink(plate,vec2(-48.1,y),i);
        float valid=smoothstep(.858,.964,nose.g);
        skin=mix(skin,nose,hot*taper*valid);
    }
    if (finish_code==18) {
        // Join the nose bridge at a warm gradient rather than making
        // a constant-colour stripe through the original thin nose shadow.
        float warmth=smoothstep(29.,58.,point.x);
        vec3 nose=mix(vec3(1.,.843,.754),vec3(1.,.954,.811),smoothstep(-19.,4.,y));
        skin=mix(skin,nose,warmth*.86);
    }
    float crease = 0.;
	if(style==11 || style==12) {
        crease *= smoothstep(.53,.94,skin.r);
    }
    skin *= vec3(1.)-vec3(.021,.059,.044)*crease;
	    if (slit.w>.5 && slit.w<4.) {
        vec2 tinted;
        float rim=(y-curve.z)/max(weight,1.);
        float cheek_depth=(y-curve.x)/max(1.,curve.z-curve.x);
        float blush=0.;
        if (slit.w==1.) {
            if (b.x<300.) {
                tinted=mix(vec2(245.,218.),vec2(224.,185.),smoothstep(.21,.42,u));
                tinted=mix(tinted,vec2(216.,173.),smoothstep(.39,.79,u));
                tinted=mix(tinted,vec2(226.,183.),smoothstep(.81,.97,u));
            } else {
                tinted=mix(vec2(206.,161.),vec2(190.,149.),smoothstep(.02,.25,u));
                tinted=mix(tinted,vec2(183.,144.),smoothstep(.22,.54,u));
                tinted=mix(tinted,vec2(201.,155.),smoothstep(.55,.89,u));
            }
            blush=smoothstep(.46,.95,cheek_depth);
            blush=max(blush,smoothstep(-1.4,-.32,rim)*.96);
        } else if (slit.w==2.) {
            // AKI61A: both wings are brighter near the nose. The source
            // lower lashes have vertical end strokes; never use their coarse
            // bounding polygon as the underlying colour of the skin.
            float h=point.x;
            float bone=smoothstep(41.,103.,y);
            if (finish_code==14) {
                float warmth=1.-smoothstep(11.,61.,abs(h+9.));
                tinted=vec2(247.,225.)-vec2(6.5,6.)*warmth*(1.-smoothstep(-6.,66.,y));
                tinted-=vec2(22.,21.)*bone*(1.-.57*smoothstep(-25.,66.,h));
                tinted-=vec2(2.4,2.0)*smoothstep(20.,68.,y);
            } else {
                float side_cheek=smoothstep(-59.,41.,h);
                tinted=mix(vec2(246.,224.),vec2(219.,196.),side_cheek);
                tinted-=vec2(19.,18.)*smoothstep(38.,97.,y)*(1.-smoothstep(-48.,30.,h));
                tinted+=vec2(4.,3.8)*smoothstep(27.,67.,y)*smoothstep(-45.,13.,h);
            }
            blush=smoothstep(-30.,6.,y);
        } else {
            tinted=mix(vec2(245.,223.),vec2(218.,200.),smoothstep(.05,.41,u));
            tinted=mix(tinted,vec2(212.,188.),smoothstep(.38,.82,u));
            blush=smoothstep(.42,.94,cheek_depth);
        }
        vec3 under=vec3(1.,tinted/255.);
        float radius=mix(.93,.68,smoothstep(.68,.99,wing));
        float threshold=slit.w==2.? .34:.40;
        float wash=1.-smoothstep(.05,.145,distance(source,under));
        float specular=smoothstep(.952,.99,source.g)*smoothstep(.918,.967,source.b);
        float start=slit.w==2.? .16:.26;
        float original=smoothstep(start,radius,rim)*wash;
        if (slit.w==2.) {
            original=max(original,smoothstep(75.,81.,y)*specular);
        }
        skin=mix(skin,mix(under,source,original),blush);
        if (rim>-.4) {
            float edge_fade=1.-smoothstep(.065,.80,rim);
            float near_cheek=1.-smoothstep(.24,.48,distance(source,under));
            float done=mix(edge_fade,min(faded,1.-smoothstep(threshold,.72,rim)),1.-near_cheek);
            faded=mix(faded,done,smoothstep(-.25,.03,rim)*(1.-smoothstep(.74,.98,wing)));
        }
    }
        if (slit.w==5. && point.x< -33.) {
        // Both the lateral lash and a lock cross the left canthus here.
        float tip=(1.-smoothstep(-43.,-33.,point.x))*(1.-smoothstep(1.,8.,y));
        cover=max(cover,tip*smoothstep(.45,.71,shut));
    }
    // The narrow canthus loses its original ink only once the new tip reaches it.
    float tip_release=smoothstep(.0,.075+.34*smoothstep(.75,.99,wing),shut);
    float strength = tip_release*side*corner_profile(point,i);
	vec3 out_rgb = mix(source,skin,cover*faded*strength);
    if (tracked && lower_contour>0.) {
        vec3 ink_at_rim=cg_edge_ink[3*i].rgb;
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
        float band_t=clamp(.54+.54*(y-center)/max(1.,width),.25,.81);
        vec3 line_colour=nearby_ink(plate,vec2(x_lid,mix(curve.x,curve.y,.56)),i);
        vec3 moving_detail=nearby_ink(plate,vec2(x_lid,mix(curve.x,curve.y,band_t)),i);
        line_colour+=.38*clamp(moving_detail-line_colour,vec3(-.044),vec3(.044));
        float confidence=1.-smoothstep(.26,.53,max(max(line_colour.r,line_colour.g),line_colour.b));
        vec3 pigment=mix(ink,line_colour,confidence*(.76-.15*close));
        if(finish_code==6) {
            // One slanted lash crosses a much lighter painted lock and a black brow.
            // Sample only the measured ink range so the lock cannot travel in the lash.
            vec3 dark=clamp(line_colour,vec3(.005),vec3(.051,.033,.037));
            pigment=mix(dark,ink,.16+.36*tip);
        }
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
        if(finish_code==23) {
            float travelled=smoothstep(.074,.704,shut);
            float sweep=mix(120.7,88.3,travelled);
            float corner=smoothstep(sweep-3.2,sweep+2.,point.x);
            float remaining=mix(smoothstep(.11,.657,shut),corner,.87);
            cover=max(remaining,cover);
        }
        out_rgb=mix(out_rgb,mix(source,pigment,strength*cover),join*factor);
    }
    if(finish_code==47 && point.x< -43.) {
        // The side lock is continuous across the old left outer eye.
        // Carry both measured cross-sections through that intersection.
        // The dark rim and highlight retain their separate directions.
        float xedge=edge_value(y,vec4(-23.8,-47.8,-6.7,-48.75),vec4(19.8,-51.1,31.7,-48.7));
        float slip=point.x-xedge;
        float in_lock=1.-smoothstep(-1.05,.83,slip);
        float hidden=smoothstep(-23.,-6.1,y)*(1.-smoothstep(13.,20.,y));
        float progress=smoothstep(-17.,19.,y);
        vec3 handle=nearby_ink(plate,vec2(-48.2+slip*.88,-24.3),i);
        vec3 exit_col=nearby_ink(plate,vec2(-51.7+slip*.89,22.6),i);
        vec3 fibre=mix(handle,exit_col,progress);
        float edge_light=1.-smoothstep(.23,1.57,abs(slip));
        fibre*=1.-.27*edge_light;
        float touch=smoothstep(.11,.68,shut);
        vec3 revealed=mix(source,fibre,hidden);
        out_rgb=mix(out_rgb,revealed,in_lock*strength*max(cover,touch));
    }
    if (finish_code==43 || finish_code==44) {
        // HIY62. The outer eyelash rests on a diagonal forelock. Across the
        // exposed area trace that same strand above and below the closed ink.
        float boundary=edge_value(y,vec4(-20.,84.,-6.,79.8),vec4(17.,67.6,49.,51.));
        float inside_hair=point.x-boundary;
        float reveal=smoothstep(-1.24,.94,inside_hair);
        // Project the colour running through this very strand into the
        // small section under the original open corner. The highlight and
        // the outline approach the face at different angles.
        float gap=point.x-boundary;
        vec3 high_col=nearby_ink(plate,vec2(82.2+gap*.96,-23.),i);
        vec3 low_col=nearby_ink(plate,vec2(57.4+gap*.98,47.),i);
        vec3 traced=mix(high_col,low_col,smoothstep(-8.,29.,y));
        float contact=1.-smoothstep(.05,1.51,abs(gap));
        traced*=1.-.37*contact;
        float covered=smoothstep(-15.,2.,y)*(1.-smoothstep(14.,36.,y));
        float dark=smoothstep(.10,.32,source.r-source.g)*(1.-smoothstep(.35,.52,source.g));
        float ink=max(covered,dark);
        vec3 pick=mix(source,traced,ink);
        float edge=smoothstep(.17,.692,shut+.137*smoothstep(1.,8.,gap));
        out_rgb=mix(out_rgb,pick,strength*reveal*max(cover,edge));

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
        // HIY10: only the narrow part found on the actual spectacle rim
        // can glint. A projected rim must not create another parallel lash.
        vec3 traced=nearby_ink(plate,point,i);
        vec3 far_side=nearby_ink(plate,point+vec2(0.,3.1),i);
        vec3 near_side=nearby_ink(plate,point-vec2(0.,3.1),i);
        float gleam=smoothstep(.08,.31,traced.g-max(far_side.g,near_side.g));
        glint*=gleam*smoothstep(.68,.94,traced.g);
		float band = side*faded*strength;
		out_rgb = mix(out_rgb,vec3(.98,.97,.99),(.19*glass+.46*glint)*band);
	}
	if(style==8) {
		vec2 tear = point-(point.x<520. ? vec2(202,350) : vec2(880,328));
		tear.y += (point.x<520. ? .30 : -.15)*tear.x;
		float wet = 1.-smoothstep(.85,1.08,length(tear/vec2(54.,30.)));
		out_rgb = mix(out_rgb,source,wet*mix(.44,1.,smoothstep(.51,.95,min(source.r,source.g))));
	}
	    if(finish_code==46 && point.x< -19.) {
        // Trace the three visible bangs independently, retaining their real
        // source cross-sections. Do not import ink from the adjacent lash.
        for(int k=0;k<3;k++) {
            vec3 crown=k==0?vec3(-86.,-74.1,-14.):(k==1?vec3(-61.,-54.8,-29.):vec3(-35.,-30.,-44.));
            vec2 end=k==0?vec2(-72.1,4.7):(k==1?vec2(-51.2,-10.2):vec2(-24.4,-26.2));
            float v=clamp((y-crown.z)/(end.y-crown.z),0.,1.);
            vec2 sides=mix(crown.xy,vec2(end.x),v*(.86+.14*v));
            float edge=min(point.x-sides.x,sides.y-point.x);
            if(edge< -1.1 || v>.999) {continue;}
            float z=clamp((point.x-sides.x)/max(.05,sides.y-sides.x),0.,1.);
            vec3 pigment=nearby_ink(plate,vec2(mix(crown.x,crown.y,z),crown.z),i);
            pigment=mix(source,pigment,smoothstep(.01,.13,v));
            float alpha=smoothstep(-1.05,.60,edge)*(1.-smoothstep(.86,1.,v));
            out_rgb=mix(out_rgb,pigment,alpha*strength);
        }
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

vec3 ai38_lock(sampler2D src, vec2 origin, vec2 du, vec2 dv, vec2 p, vec3 skin,
		vec4 root, vec2 tip, vec3 row) {
	float t = clamp((p.y - root.z) / (tip.y - root.z), -0.45, 1.0);
	vec2 easing=vec2(t*(.81+.19*t),t*(.54+.46*t));
    if (tip.x>root.y) { easing=easing.yx; }
    vec2 edges=mix(root.xy,vec2(tip.x),easing)+.68*root.w*t*(1.-t);
	float d = min(p.x - edges.x, edges.y - p.x);
	if (d < -5.0 || p.y > tip.y + 3.0) {
		return skin;
	}
	float s = clamp((p.x - edges.x) / max(0.35, edges.y - edges.x), 0.0, 1.0);
	vec3 pigment = texture(src, origin + du * mix(row.x,row.y,s) + dv * row.z).rgb;
	float shade = (1.0 - smoothstep(0.1, 4.0, abs(p.x - edges.y - 1.4))) * (1.0 - smoothstep(tip.y - 1.0, tip.y + 3.0, p.y));
	float ink = smoothstep(-1.06, 1.06, d) * (1.0 - smoothstep(tip.y - 1.0, tip.y + 0.45, p.y));
	float edge = 1.0 - smoothstep(0.0, 2.3, d);
	return mix(skin - shade * vec3(0.009,0.041,0.030), pigment * (1.0 - 0.38 * edge), ink);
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
	float shallow=cg_aperture[i].w==4.? weight*.90:0.;
    if(y<min(curve.x,center-weight)-border || y>max(curve.z,center+weight)+border+shallow) { return source; }
	float side = smoothstep(b.x-border,b.x+.3,point.x)*(1.-smoothstep(b.y-.3,b.y+border,point.x));
	float width = mix(curve.y-curve.x,weight*(1.-.35*wing*wing),shut);
	width *= (1.-smoothstep(.82,1.04,wing));
	float aa = clamp(weight*.09,.70,1.65);
	// Keep the skin/iris seam inside the opaque core, even on an oblique face.
    float core_aa=min(aa,max(.24,width*.27));
    float top = 1.-smoothstep(center-core_aa,center+core_aa,y);
	float base = mix(curve.z,curve.w,smoothstep(.52,.96,shut));
	vec4 bristle=vec4(0.);
    float lower_contour=0.;
    vec4 slit=cg_aperture[i];
    bool tracked=slit.z<0.;
    slit.z=abs(slit.z);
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
        if (slit.z>0. && shut<.866) {
            // The aperture tapers at both corners instead of clipping a
            // rectangular strip from the source iris. Follow the upper lid.
            float dx_arc=clamp((point.x-slit.x)/slit.y,-1.,1.);
            float arch=max(0.,1.-dx_arc*dx_arc);
            float profile=arch*sqrt(arch);
            float closing=smoothstep(.49,.836,shut);
            float rise=smoothstep(.614,.705,shut)*(1.-smoothstep(.82,.866,shut));
            float lip=center+.46*width+slit.z*profile*(1.-closing);
            lip-=feather*(.64+2.1*smoothstep(.73,.808,shut));
            moving=mix(moving,lip,rise);
        }
        bottom=smoothstep(moving-feather,moving+feather,y);
        if(shut>.85) { bottom=max(bottom,smoothstep(.85,.868,shut)); }
    }
    if (tracked && shut>.065 && shut<.87) {
        // Reproject the free margin along the actual oblique eyelid axis.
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
        // Four original line drawings have a much wider matte below
        // the actual lash. Keep the motion path on the painted edge.
        if (slit.w>5.5 && slit.w<9.5) {
            float xfr=u*2.-1.;
            float home=curve.z;
            if (slit.w==6.) {
                home=219.8+5.6*(1.-smoothstep(-.31,-.035,xfr));
                home+=3.1*smoothstep(.05,.32,xfr)-9.*smoothstep(.31,.55,xfr);
            } else if (slit.w==7.) {
                home=315.5+21.6*smoothstep(-.29,.41,xfr);
                home-=10.*(1.-smoothstep(-.66,-.47,xfr));
            } else if (slit.w==8.) {
                home=251.6+4.8*smoothstep(-.62,-.15,xfr)+6.7*smoothstep(-.17,.08,xfr);
                home-=5.3*smoothstep(.08,.24,xfr);
            } else {
                home=336.6+8.7*(1.-smoothstep(-.56,-.23,xfr))+10.3*smoothstep(-.2,.33,xfr);
            }
            float depth_rest=min(curve.z,home);
            float limit_gate=smoothstep(.065,.40,cap);
            depth_rest=mix(curve.z,depth_rest,limit_gate);
            arc_lip=mix(depth_rest,min(depth_rest,moving_lip),enter);
        }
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
        if (slit.w>5.5 && slit.w<9.5) {
            // The original stroke remains in the texture until the moving
            // arc crosses its upper border. Fade pressure in over that same
            // measured distance, so there cannot be a second ink line below.
            float travel=max(0.,arc_lip-moving_lip);
            float moved=smoothstep(-.66*aa,max(1.95*aa,.68*pen_width),travel);
            moved=max(moved,smoothstep(.425,.517,shut));
            enter_crease*=moved;
        }
        float depth=arc_lip-y;
        float top_ink=smoothstep(-aa,.54*aa,depth);
        float foot_ink=1.-smoothstep(pen_width-.62*aa,pen_width+aa,depth);
        float tail_pressure=mix(.23,.91,smoothstep(.0,.61,p_width/max(.01,weight)));
        float rim=top_ink*foot_ink*tail_pressure;
        float fine_pen=rim*(1.-smoothstep(.51,.70,shut));
        lower_contour=fine_pen*enter_crease*taper;
        // On selected close-ups the ends split into several fine painted
        // bristles. Preserve their diverging pattern in the moving local
        // frame. The open contour and the crop margin are distinct curves.
        vec4 span_ink=cg_lower_brush[2*i];
        if(span_ink.z>0. && shut>(span_ink.w<0. ? .113:.154) && shut<.72) {
            vec4 home=cg_lower_brush[2*i+1];
            float root_mode=floor(abs(span_ink.w));
            bool pointed_end=root_mode>0.;
            bool first_end=root_mode==2.;
            if (pointed_end) {span_ink.w-=sign(span_ink.w)*root_mode;}
            bool nasal=span_ink.w<0.;
            float phase=smoothstep(nasal ? .113:.154,nasal ? .176:.300,shut)*(1.-smoothstep(.515,.718,shut));
            float radial=nasal?smoothstep(.052,.775,shut):smoothstep(.17,.72,shut);
            if (root_mode==4.) {
                // The original dark roots remain visible right through the
                // first short excursion of these high-contrast lashes.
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
            // A tuft that turns through a sharp angle is not rigidly
            // attached to the pupil's tangent. Its root approaches the
            // oblique lower arc progressively, with a short lever at the
            // inner corner and a smooth join into the original central arc.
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
                // The restored lash ends in separate hairs. Do not let its
                // full central thickness carve a hole beside the eye.
                // Interpolate a single boundary in the same eye chart.
                float depth_from_tip=root_mode==4. ? min(z,1.-z) : (first_end ? z : 1.-z);
                float join_width=clamp(1.55*unit/span_size,.145,.325);
                float strand_width=smoothstep(.012,join_width,depth_from_tip);
                float contact=gate*strand_width;
                begin=mix(arc_lip,begin,contact);
                edge_slide*=gate*smoothstep(-.012,.102,depth_from_tip);
                gate*=smoothstep(-.013,.058,depth_from_tip);
            }
            // The aperture remains open up to the new margin, including
            // where the original artist left tiny pale gaps between hairs.
            float seal=smoothstep(begin-1.14*aa,begin+.84*aa,y);
            if(gate>.001 && offset> -1.70*unit && offset<.74*unit) {
                vec2 fetch=vec2(span_ink.x+v*span_size,orig+offset);
                vec3 brush_source=nearby_ink(plate,fetch,i);
                float stroke=dot(brush_source,vec3(.39,.47,.14));
                float deep=1.-smoothstep(.36,.695,stroke);
                // Sample only inside the footprint of the actual brush.
                // The top and bottom limits taper individually at its tips.
                float longitudinal=smoothstep(-1.62*unit,-.935*unit,offset)*(1.-smoothstep(.26*unit,.71*unit,offset));
                float overlap=smoothstep(-1.12*aa,.93*aa,y-inner);
                bristle=vec4(brush_source,phase*gate*longitudinal*deep*overlap);
                if (root_mode==4. && shut>.211 && shut<.332) {
                    // The foreground is already removed from the residual
                    // surface by 'mix' when it is drawn. Charge the uninked
                    // fraction here only once, including the thin tip hairs.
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
    if(style==8) {
        // AI_38. Pick the two unoccluded cheek planes on the same illustration
        // and follow its actual hair roots. The reflected tears remain on top.
        vec2 step_uv=cg_metrics[i].xy*cg_sheet.zw*max(.0001,dot(axis,axis));
        vec2 zero_uv=(cg_chart[i].xy-cg_sheet.xy)/cg_sheet.zw;
        vec2 du=axis/step_uv;
        vec2 dv=vec2(-axis.y,axis.x)/step_uv;
        if (point.x<520.) {
            vec3 upper_skin=nearby_ink(plate,vec2(286.,185.),i);
            vec3 lower_skin=nearby_ink(plate,vec2(336.,383.),i);
            vec3 cheek=nearby_ink(plate,vec2(371.,335.),i);
            vec3 lower_key=mix(lower_skin,cheek,smoothstep(304.,370.,point.x));
            skin=mix(upper_skin,lower_key,smoothstep(230.,352.,y));
            skin=ai38_lock(plate,zero_uv,du,dv,point,skin,vec4(96.,145.,233.,-6.),vec2(171.,328.),vec3(104.,122.,185.));
            skin=ai38_lock(plate,zero_uv,du,dv,point,skin,vec4(161.,184.,219.,-4.9),vec2(200.,254.),vec3(154.,160.,189.));
            skin=ai38_lock(plate,zero_uv,du,dv,point,skin,vec4(201.,225.,214.,-3.1),vec2(242.,247.),vec3(188.,207.,186.));
            skin=ai38_lock(plate,zero_uv,du,dv,point,skin,vec4(376.,391.,234.,-1.4),vec2(397.,275.),vec3(369.,379.,184.));
        } else {
            vec3 brow=nearby_ink(plate,vec2(773.,181.),i);
            vec3 shade=nearby_ink(plate,vec2(632.,183.),i);
            vec3 low_a=nearby_ink(plate,vec2(697.,375.),i);
            vec3 low_b=nearby_ink(plate,vec2(829.,380.),i);
            vec3 root_one=nearby_ink(plate,vec2(654.,301.),i);
            vec3 cheek_mid=mix(root_one,low_a,smoothstep(650.,702.,point.x));
            vec3 cheek=mix(cheek_mid,low_b,smoothstep(703.,815.,point.x));
            skin=mix(mix(shade,brow,smoothstep(617.,826.,point.x)),cheek,smoothstep(205.,323.,y));
            skin=ai38_lock(plate,zero_uv,du,dv,point,skin,vec4(633.,663.,223.,3.2),vec2(620.,254.),vec3(644.,661.,182.));
            skin=ai38_lock(plate,zero_uv,du,dv,point,skin,vec4(681.,757.,214.,10.),vec2(677.,262.),vec3(690.,751.,190.));
            skin=ai38_lock(plate,zero_uv,du,dv,point,skin,vec4(791.,863.,212.,12.),vec2(779.,267.),vec3(806.,873.,182.));
            skin=ai38_lock(plate,zero_uv,du,dv,point,skin,vec4(871.,875.,213.,1.3),vec2(860.,250.),vec3(868.,871.,192.));
            skin=ai38_lock(plate,zero_uv,du,dv,point,skin,vec4(894.,936.,229.,9.2),vec2(866.,277.),vec3(912.,936.,189.));
            skin=ai38_lock(plate,zero_uv,du,dv,point,skin,vec4(947.,960.,255.,2.4),vec2(920.,308.),vec3(970.,977.,189.));
        }
    }
	float crease = 0.;
	skin *= vec3(1.)-vec3(.021,.059,.044)*crease;
	    if (cg_aperture[i].w==4.) {
        vec2 underside;
        if (b.x> -70.) {
            underside=mix(vec2(251.,232.),vec2(245.,227.),smoothstep(.11,.45,u));
            underside=mix(underside,vec2(250.,232.),smoothstep(.54,.96,u));
        } else {
            underside=mix(vec2(250.,232.),vec2(243.,224.),smoothstep(.12,.50,u));
            underside=mix(underside,vec2(225.,204.),smoothstep(.49,.84,u));
        }
        float t=(y-curve.x)/max(1.,curve.z-curve.x);
        float near_edge=smoothstep(.45,.94,t);
        vec3 matched=vec3(1.,underside/255.);
        skin=mix(skin,matched,near_edge);
        float rim=(y-curve.z)/max(weight,1.);
        float shield=1.-smoothstep(.110,.31,distance(source,matched));
        float reach=1.-smoothstep(.57,.91,wing);
        float spread=mix(.50,.93,shield);
        float wash=1.-smoothstep(.24,spread,rim);
        faded=max(faded,near_edge*wash*reach);
    }
    // The narrow canthus loses its original ink only once the new tip reaches it.
    float tip_release=smoothstep(.0,.075+.34*smoothstep(.75,.99,wing),shut);
    float strength = tip_release*side;
	vec3 out_rgb = mix(source,skin,cover*faded*strength);
    if (tracked && lower_contour>0.) {
        vec3 ink_at_rim=cg_edge_ink[3*i].rgb;
        float opacity=lower_contour*strength*faded;
        out_rgb=mix(out_rgb,ink_at_rim,opacity);
    }
    if(bristle.a>0.) {
        out_rgb=mix(out_rgb,bristle.rgb,bristle.a*strength*faded);
    }
	float lash = (1.-smoothstep(-aa,aa,abs(y-center)-width*.5))*(1.-smoothstep(.90,1.03,wing));
	vec3 ink = mix(vec3(.067,.035,.066),vec3(.28,.107,.086),smoothstep(.46,.98,wing));
	if(style==4 || style==7) { ink += vec3(.095,.02,.0); }
	float band_t=clamp(.54+.54*(y-center)/max(1.,width),.25,.81);
    vec3 native_lash=nearby_ink(plate,vec2(clamp(point.x,b.x,b.y),mix(curve.x,curve.y,.56)),i);
    vec3 moving_detail=nearby_ink(plate,vec2(clamp(point.x,b.x,b.y),mix(curve.x,curve.y,band_t)),i);
    native_lash+=.38*clamp(moving_detail-native_lash,vec3(-.044),vec3(.044));
    float ink_weight=1.-smoothstep(.26,.53,max(max(native_lash.r,native_lash.g),native_lash.b));
    out_rgb=mix(out_rgb,mix(ink,native_lash,.66*ink_weight),lash*strength);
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

// Work in the same rotated chart that calibrated the source. iris_crop is in
// painting units so a cropped gallery and a wider story shot stay registered.
uniform int iris_slot = 0;
uniform int iris_fringe = 0;
uniform sampler2D iris_patch : source_color, filter_linear, repeat_disable;
uniform vec4 iris_crop = vec4(0.);

vec3 iris_local(sampler2D plate, vec3 source, vec2 p, int i, float shut) {
    vec4 b = cg_bounds[i];
    vec4 chart = cg_chart[i];
    vec2 metric = cg_metrics[i].xy;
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
    if(iris_slot==477 && i==1) {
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
    if(iris_slot==652 && i==1) {
        float flank=x-.50;
        float rim=-36.43+119.*flank-108.*flank*flank;
        a=mix(a,rim,smoothstep(.48,.69,x)*smoothstep(.0,.113,shut));
    }
    if(iris_slot==653 && i==1) {
        float flank=x-.50;
        float rim=-36.43+119.*flank-108.*flank*flank;
        a=mix(a,rim,smoothstep(.48,.69,x)*smoothstep(.0,.113,shut));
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
    vec4 slit=cg_aperture[i];
    float t=(point.x-slit.x)/max(.001,slit.y);
    float bowl=max(0.,1.-t*t);
    if(slit.y<.01){bowl=arc;}
    float roll=smoothstep(.15,.87,shut);
    float native_floor=curve.z;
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
    vec3 lower_color=cg_edge_ink[3*i].rgb;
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
    if(iris_slot==999 && i==0) {
        // The secondary reflection on the brush fades as it meets the
        // water. Do not move the original glint, or sample the pupil.
        float touch=smoothstep(314.,324.,p.y)*(1.-smoothstep(229.,240.,p.x));
        gloss*=1.-touch*smoothstep(.60,.805,shut);
    }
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
        vec3 under_drop=result;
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
            float contact=smoothstep(.52,.815,shut)*smoothstep(216.,225.,p.x);
            contact*=1.-smoothstep(339.,345.,p.y);
            vec2 neck=p-vec2(222.,348.55);
            vec2 oval=vec2(dot(neck,drop_axis),dot(neck,vec2(-drop_axis.y,drop_axis.x)));
            float edge=length(oval/vec2(25.07,12.60));
            float rim=1.-smoothstep(.942,1.063,edge);
            vec2 pool=vec2(234.35+.40*(p.x-234.35),max(p.y,335.92));
            vec3 light=textureLod(plate,(pool-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
            float clear=smoothstep(334.1,337.8,p.y)*(1.-smoothstep(238.8,241.2,p.x));
            vec3 liquid=mix(light,source,clear);
            result=mix(result,mix(under_drop,liquid,rim),contact);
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
        if((iris_slot==935 && i==1)||(iris_slot==1018 && i==2)) {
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
    if(iris_slot==1015 && i==0) {
        float side_y=p.y-232.;
        float side=183.70+.626*side_y+.019*side_y*side_y;
        float enter=smoothstep(229.8,234.3,p.y)*(1.-smoothstep(244.1,246.2,p.y));
        float span=smoothstep(180.,182.7,p.x)*(1.-smoothstep(side-.65,side+.62,p.x));
        vec2 tap=vec2(182.21+.52*(p.y-235.),p.y+3.9);
        vec3 brown=textureLod(plate,(tap-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        float original=smoothstep(.002,.022,source.b-source.g);
        vec3 strand=mix(brown*(.62+.36*smoothstep(.0,1.76,side-p.x)),source,original);
        result=mix(result,strand,span*enter);
    }
    if(iris_slot==935 && i==0) {
        float side=417.28-.237*(p.y-191.3);
        float lock=smoothstep(183.5,187.,p.y)*(1.-smoothstep(196.65,199.4,p.y));
        lock*=1.-smoothstep(side-.67,side+.64,p.x);
        float blue=smoothstep(.002,.048,source.b-source.r);
        vec2 tap=vec2(side-4.15,p.y);
        vec3 strand=textureLod(plate,(tap-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 blue_edge=strand*(.53+.44*smoothstep(.0,2.1,side-p.x));
        result=mix(result,mix(blue_edge,source,blue),lock);
    }
    float same=1.-smoothstep(.009,.06,distance(source,pigment.rgb));
    float below=smoothstep(.28,.66,(y-center)/max(1.,weight));
    // These five patches already contain the painted blush down to the
    // outer edge. Mixing in the open drawing would reintroduce old nibs.
    bool baked_cheek=iris_slot==546||iris_slot==547||iris_slot==550||iris_slot==552||iris_slot==1071;
    // Keep the open lash halo off the painted cheek.
    if(iris_slot==188||iris_slot==477||iris_slot==652||iris_slot==654||iris_slot==656||iris_slot==1015||iris_slot==1079) {
        float bare_skin=smoothstep(.86,.95,pigment.r);
        bare_skin*=1.-smoothstep(.001,.008,distance(result,pigment.rgb));
        same*=1.-bare_skin;
    }
    // Coloured light on the cheek, away from moving ink.
    if(iris_slot==185||iris_slot==498||iris_slot==738) {
        float wash=smoothstep(.70,.78,pigment.r)*smoothstep(.42,.54,pigment.g);
        wash*=1.-smoothstep(.001,.008,distance(result,pigment.rgb));
        same*=1.-wash;
    }
    if(!donor&&!baked_cheek){result=mix(result,source,same*below*smoothstep(.64,.92,depth));}
    float uncover=smoothstep(.0,.086+.135*smoothstep(.70,.99,wing),shut);
    if(iris_slot==188 && i==0) {
        float side_y=p.y-232.;
        float side=184.09+.626*side_y+.019*side_y*side_y;
        float enter=smoothstep(229.8,234.3,p.y)*(1.-smoothstep(244.1,246.2,p.y));
        float span=smoothstep(180.,182.7,p.x)*(1.-smoothstep(side-.65,side+.62,p.x));
        vec2 tap=vec2(182.21+.52*(p.y-235.),p.y+3.9);
        vec3 brown=textureLod(plate,(tap-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        float original=smoothstep(.002,.022,source.b-source.g);
        vec3 strand=mix(brown*(.62+.36*smoothstep(.0,1.76,side-p.x)),source,original);
        result=mix(result,strand,span*enter);
    }
    if(iris_slot==652 && i==1) {
        float dy=p.y-210.;
        float side=435.66-.16*dy-.005*dy*dy;
        float line=smoothstep(195.,200.5,p.y)*smoothstep(side-.96,side+.72,p.x);
        float high=1.-smoothstep(185.,191.8,p.y);
        float left=422.52+.28*(p.y-175.)+.42*max(0.,p.y-184.);
        float right=429.65+.106*(p.y-175.);
        float tip=smoothstep(left-1.8,left+.12,p.x)*(1.-smoothstep(right-.1,right+1.38,p.x));
        uncover*=1.-max(line,high*tip);
    }
    if(iris_slot==653 && i==1) {
        float dy=p.y-210.;
        float side=435.66-.16*dy-.005*dy*dy;
        float line=smoothstep(195.,200.5,p.y)*smoothstep(side-.96,side+.72,p.x);
        float high=1.-smoothstep(185.,191.8,p.y);
        float left=422.52+.28*(p.y-175.)+.42*max(0.,p.y-184.);
        float right=429.65+.106*(p.y-175.);
        float tip=smoothstep(left-1.8,left+.12,p.x)*(1.-smoothstep(right-.1,right+1.38,p.x));
        uncover*=1.-max(line,high*tip);
    }
    if(iris_slot==1079 && i==0) {
        float dy=p.y-170.;
        float side=264.12+.194*dy+.0051*dy*dy;
        float enter=smoothstep(167.,170.5,p.y)*(1.-smoothstep(199.9,203.2,p.y));
        float strand=1.-smoothstep(side-.66,side+.58,p.x);
        float cool=smoothstep(.002,.081,source.b-source.r);
        vec2 inside=vec2(260.35+.225*max(0.,p.y-186.),p.y);
        vec3 blue=textureLod(plate,(inside-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        float bevel=smoothstep(.05,2.61,side-p.x);
        vec3 lock_col=mix(blue*(.47+.47*bevel),source,cool);
        result=mix(result,lock_col,strand*enter);
    }
    return mix(source,result,pigment.a*uncover);
}

void fragment() {
	vec4 texel = texture(TEXTURE,UV);
	vec2 p = cg_sheet.xy+UV*cg_sheet.zw;
	for(int i=0; i<cg_eye_count; i++) {
		float shut = cg_gesture[int(cg_bounds[i].w)].w;
		if(shut>.0001) {
            if(iris_crop.z>0. && iris_crop.w>0.) {
                texel.rgb=iris_local(TEXTURE,texel.rgb,p,i,shut);
            } else {
            if(cg_finish[i].x>.5) { texel.rgb = finish_eye(TEXTURE,texel.rgb,p,i,shut); }
            else { texel.rgb = eye_at(TEXTURE,texel.rgb,p,i,shut); }
            }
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

