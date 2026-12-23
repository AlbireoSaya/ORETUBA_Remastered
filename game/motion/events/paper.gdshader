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
    if((iris_slot==652 || iris_slot==653) && i==0) {
        vec2 loc=lf_uv*vec2(1440.563,1080.)-vec2(391.781,291.5);
        float x0=loc.x-95.;
        float yy=148.7-.509*x0+.00917*x0*x0;
        float gate=smoothstep(74.,84.,loc.x)*(1.-smoothstep(111.,122.,loc.x));
        gate*=1.-smoothstep(1.71,4.13,abs(loc.y-yy));
        if(gate>.001) {
            vec2 uv=lf_uv-vec2(7.9,17.3)/vec2(1440.563,1080.);
            vec3 fill=textureLod(lf_art,uv,0.).rgb;
            float light=smoothstep(.609,.829,colour.r);
            colour=mix(colour,fill,gate*light*start);
        }
    }
    if(iris_slot==491) {
        vec2 base=i==0?vec2(344.781,257.5):vec2(661.781,203.5);
        vec2 loc=lf_uv*vec2(1440.563,1080.)-base;
        float x0=loc.x-(i==0?182.:93.);
        float yy=i==0?145.92+.00713*x0*x0:155.58+.00626*x0*x0;
        float extent=i==0?2.69:2.74;
        float gate=i==0?smoothstep(148.,164.,loc.x)*(1.-smoothstep(202.,220.,loc.x))
                       :smoothstep(61.,78.,loc.x)*(1.-smoothstep(116.,131.,loc.x));
        gate*=1.-smoothstep(extent,extent+2.24,abs(loc.y-yy));
        if(gate>.001) {
            vec2 st=cg_sheet.xy+lf_uv*cg_sheet.zw;
            vec2 pitch=cg_sheet.zw/vec2(1440.563,1080.);
            vec2 drift=i==0?vec2(6.3,11.24):vec2(-3.84,10.7);
            vec2 q=(st+drift*pitch-iris_crop.xy)/iris_crop.zw;
            vec3 fill=textureLod(iris_patch,q,0.).rgb;
            float away=smoothstep(1.17*w,2.64*w,center-y);
            colour=mix(colour,fill,away*gate*start);
        }
    }
    if(iris_slot==484 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,298.78136,274.5);
        vec2 at=lf_uv*panel.xy-panel.zw;
        float clear=smoothstep(.79*radius,1.36*radius,center-y)*start;
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(121.,142.,34.),vec4(151.7,67.4,0.2,0.978),true);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(150.,178.,20.),vec4(174.51,55.76,0.68,0.978),true);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(188.64,214.25,18.),vec4(211.42,46.2,-0.48,0.978),true);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(222.31,238.11,20.),vec4(237.5,46.57,0.53,0.978),true);
    }
    if(iris_slot==484 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,348.78136,129.5);
        vec2 at=lf_uv*panel.xy-panel.zw;
        float clear=smoothstep(.79*radius,1.36*radius,center-y)*start;
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(110.,121.,20.),vec4(143.55,54.91,-0.43,0.978),true);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(125.14,145.66,20.),vec4(166.4,47.98,-0.97,0.978),true);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(148.5,166.78,17.),vec4(190.2,39.23,-0.55,0.978),true);
    }
    if(iris_slot==477 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,274.78136,211.5);
        vec2 at=lf_uv*panel.xy-panel.zw;
        float clear=smoothstep(.79*radius,1.36*radius,center-y)*start;
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(16.44,32.89,144.4),vec4(50.2,172.1,0.22,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(34.,51.3,135.),vec4(61.21,156.24,0.21,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(59.,71.98,114.),vec4(88.7,137.48,0.41,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(77.13,104.28,112.),vec4(117.11,138.6,0.81,0.978),false);
        colour=lf_fibre(lf_art,colour,panel,at,clear,vec3(117.21,128.,106.7),vec4(139.82,126.84,0.09,0.978),false);
    }
    if(iris_slot==578 && i==1) {
        vec4 box=vec4(1440.56274,1080.,893.78136,156.5);
        vec2 here=lf_uv*box.xy-box.zw;
        float freed=smoothstep(.71*radius,1.33*radius,center-y)*start;
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(70.13,91.4,101.3),vec4(99.43,145.1,-0.68,0.972),false);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(105.2,131.34,104.),vec4(136.76,139.52,0.77,0.972),false);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(135.3,156.51,101.3),vec4(165.91,139.91,-0.31,0.972),false);
    }
    if(iris_slot==999 && i==1) {
        vec4 box=vec4(1440.56274,1080.,619.78136,216.5);
        vec2 here=lf_uv*box.xy-box.zw;
        float freed=smoothstep(.71*radius,1.33*radius,center-y)*start;
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(40.6,58.1,120.),vec4(59.7,209.8,0.32,0.972),false);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(75.,95.2,166.44),vec4(86.7,200.52,0.11,0.972),false);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(96.38,119.14,153.),vec4(115.35,191.32,0.79,0.972),false);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(119.43,133.,132.57),vec4(134.58,175.47,0.32,0.972),false);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(147.64,162.08,120.),vec4(161.77,174.7,0.29,0.972),false);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(163.44,182.01,121.38),vec4(179.74,162.79,0.34,0.972),false);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(183.44,205.13,111.81),vec4(206.1,158.8,0.27,0.972),false);
        colour=lf_fibre(lf_art,colour,box,here,freed,vec3(210.2,215.55,104.37),vec4(217.67,151.63,0.08,0.972),false);
    }
    if(iris_slot==477 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,274.78136,211.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(118.67,117.33,16.1,7.94),vec4(114.,110.,-0.235,0.995));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(139.18,113.3,11.52,5.38),vec4(142.08,120.05,-0.147,0.939));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(111.83,123.84,100.43),vec3(125.84,134.46,116.07),vec3(143.42,130.58,0.986));
    }
    if(iris_slot==552 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,882.78136,174.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(70.87,119.,9.65,5.54),vec4(73.,114.,0.01,0.933));
    }
    if(iris_slot==552 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,1025.78136,254.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(70.,154.38,19.88,7.25),vec4(63.,149.,-0.154,0.977));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(138.95,191.88,9.13,12.32),vec4(129.,166.,1.19,0.86));
    }
    if(iris_slot==1095 && i==0) {
        vec4 panel=vec4(1440.56274,1079.62769,494.78136,69.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(52.56,166.51,12.38,8.38),vec4(49.75,155.8,-1.24,0.97));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(75.64,149.38,9.7,7.2),vec4(75.61,138.68,-0.51,0.91));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(19.7,43.83,159.13),vec3(35.69,50.74,179.27),vec3(56.72,200.83,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(51.02,68.73,143.6),vec3(61.11,73.62,163.09),vec3(74.36,180.9,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(84.29,104.17,129.94),vec3(94.23,108.6,145.29),vec3(110.57,164.31,0.986));
    }
    if(iris_slot==1015 && i==2) {
        vec4 panel=vec4(1440.56274,1079.62769,1148.78136,0.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(99.25,111.47,13.22,23.69),vec4(82.,89.,-0.412,0.998));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(114.51,107.16,26.77,14.28),vec4(82.,89.,0.263,0.981));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(138.47,113.19,27.37,13.72),vec4(87.,90.,0.471,0.991));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(44.37,135.61,11.09,17.28),vec4(28.,119.,-0.87,0.956));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(35.13,56.29,92.77),vec3(39.05,55.21,118.31),vec3(42.66,151.59,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(63.75,75.02,93.16),vec3(65.19,74.96,109.71),vec3(72.15,126.19,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(98.24,110.61,85.11),vec3(105.41,116.91,102.32),vec3(113.63,121.1,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(118.32,127.26,90.27),vec3(123.74,131.71,106.5),vec3(129.77,121.94,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(134.19,144.69,90.22),vec3(139.59,150.26,108.39),vec3(151.19,126.54,0.986));
    }
    if(iris_slot==1084 && i==1) {
        vec4 panel=vec4(1440.56274,1079.62769,397.78136,129.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(42.51,150.05,8.69,11.72),vec4(25.83,147.25,-1.29,0.978));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(38.27,161.03,4.73,11.03),vec4(25.4,146.37,-0.28,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(17.72,35.02,132.69),vec3(32.56,45.29,144.11),vec3(55.15,155.73,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(40.91,59.97,132.79),vec3(52.23,64.01,140.32),vec3(69.74,151.56,0.986));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(79.53,131.56,11.06,11.63),vec4(125.29,175.69,0.33,0.961));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(56.32,76.3,114.63),vec3(64.51,78.44,124.38),vec3(81.28,136.77,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(86.13,98.08,113.66),vec3(91.04,100.81,119.29),vec3(104.62,127.08,0.986));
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
        if(iris_slot==491 || iris_slot==492) {strength*=1.-smoothstep(.117,.347,t);}
        colour=clamp(colour+(vec3(.043,.054,.044)*glint-pen.rgb*stroke)*strength,vec3(0.),vec3(1.));
    }
    return colour;
}

float temple_gate(vec3 src,vec2 p,int i) {
    if(iris_slot==776) {
        float x=p.x*2.4000000-1056.5000000;
        float y=p.y*2.4000000-394.5000000;
        if(i==0) {
            float contact=smoothstep(-3.4,-.36,28.-.219*(y-33.)-x);
            return 1.-contact*(smoothstep(.005,.019,src.b-src.g)*smoothstep(.045,.091,src.g)*(1.-smoothstep(.43,.69,src.r)));
        }
        if(i==1) {
            float contact=smoothstep(-3.4,-.36,y-356.3+.773*(x-500.)+.00244*(x-500.)*(x-500.));
            return 1.-contact*(smoothstep(.005,.019,src.b-src.g)*smoothstep(.045,.091,src.g)*(1.-smoothstep(.43,.69,src.r)));
        }
    }
    if(iris_slot==777) {
        float x=p.x*2.4000000-1056.5000000;
        float y=p.y*2.4000000-382.5000000;
        if(i==0) {
            float contact=smoothstep(-3.4,-.36,28.-.219*(y-45.)-x);
            return 1.-contact*(smoothstep(.005,.019,src.b-src.g)*smoothstep(.045,.091,src.g)*(1.-smoothstep(.43,.69,src.r)));
        }
        if(i==1) {
            float contact=smoothstep(-3.4,-.36,y-368.3+.773*(x-500.)+.00244*(x-500.)*(x-500.));
            return 1.-contact*(smoothstep(.005,.019,src.b-src.g)*smoothstep(.045,.091,src.g)*(1.-smoothstep(.43,.69,src.r)));
        }
    }
    if(iris_slot==935) {
        float x=p.x*2.4000000-970.5000000;
        float y=p.y*2.4000000-420.5000000;
        if(i==0) {
            float contact=smoothstep(-3.4,-.36,32.-.41*(y-41.)-x);
            return 1.-contact*(smoothstep(.0,.034,src.b-src.r)*smoothstep(.052,.155,src.g)*(1.-smoothstep(.54,.76,src.r)));
        }
        if(i==1) {
            float contact=smoothstep(-3.4,-.36,y-333.+.929*(x-497.)+.00182*(x-497.)*(x-497.));
            return 1.-contact*(smoothstep(.0,.034,src.b-src.r)*smoothstep(.052,.155,src.g)*(1.-smoothstep(.54,.76,src.r)));
        }
    }
    if(iris_slot==996) {
        float x=p.x*2.0000000-686.5000000;
        float y=p.y*2.0000000-162.5000000;
        if(i==0) {
            float contact=smoothstep(-3.4,-.36,33.5-.517*(y-29.)+.0023*(y-29.)*(y-29.)-x);
            return 1.-contact*(smoothstep(.14,.306,src.g)*smoothstep(.351,.58,src.r)*(1.-smoothstep(.777,.979,src.r))*smoothstep(.08,.165,src.r-src.b));
        }
        if(i==1) {
            float contact=smoothstep(-3.4,-.36,x-276.+.786*(y-173.));
            return 1.-contact*(smoothstep(.14,.306,src.g)*smoothstep(.351,.58,src.r)*(1.-smoothstep(.777,.979,src.r))*smoothstep(.08,.165,src.r-src.b)*smoothstep(.4,.64,src.r));
        }
    }
    if(iris_slot==997) {
        float x=p.x*2.0000000-680.5000000;
        float y=p.y*2.0000000-188.5000000;
        if(i==0) {
            float contact=smoothstep(-3.4,-.36,31.7-.474*(y-16.)+.0026*(y-16.)*(y-16.)-x);
            return 1.-contact*(smoothstep(.14,.306,src.g)*smoothstep(.351,.58,src.r)*(1.-smoothstep(.777,.979,src.r))*smoothstep(.08,.165,src.r-src.b));
        }
        if(i==1) {
            float contact=smoothstep(-3.4,-.36,x-269.+.91*(y-163.));
            return 1.-contact*(smoothstep(.14,.306,src.g)*smoothstep(.351,.58,src.r)*(1.-smoothstep(.777,.979,src.r))*smoothstep(.08,.165,src.r-src.b)*smoothstep(.4,.65,src.r));
        }
    }
    return 1.;
}

vec4 side_lock(sampler2D plate,vec2 p,int i,float t) {
    if(iris_slot==776 && i==1) {
        vec2 scale=vec2(2.40000000,2.40000000);
        vec2 xy=p*scale-vec2(1056.50000000,394.50000000);
        float x=xy.x;
        float u=x-500.0000;
        float d=xy.y-356.3000+u*(0.7730000+u*0.00244000);
        float fade=smoothstep(487.0000,493.0000,x)*(1.-smoothstep(524.0000,528.0000,x));
        fade*=smoothstep(-1.16,1.02,d)*(1.-smoothstep(16.1000,19.1000,d));
        fade*=smoothstep(.01,.26,t);
        if(fade>.0001) {
            float along=531.20000+.149*u;
            float z=along-500.0000;
            float v=356.3000-z*(0.7730000+z*0.00244000)+max(.24,d);
            vec2 sample_at=p+(vec2(along,v)-xy)/scale;
            return vec4(textureLod(plate,(sample_at-cg_sheet.xy)/cg_sheet.zw,0.).rgb,fade);
        }
    }
    if(iris_slot==777 && i==1) {
        vec2 scale=vec2(2.40000000,2.40000000);
        vec2 xy=p*scale-vec2(1056.50000000,382.50000000);
        float x=xy.x;
        float u=x-500.0000;
        float d=xy.y-368.3000+u*(0.7730000+u*0.00244000);
        float fade=smoothstep(486.0000,492.0000,x)*(1.-smoothstep(522.0000,526.0000,x));
        fade*=smoothstep(-1.16,1.02,d)*(1.-smoothstep(8.3000,11.3000,d));
        fade*=smoothstep(.01,.26,t);
        if(fade>.0001) {
            float along=531.20000+.149*u;
            float z=along-500.0000;
            float v=368.3000-z*(0.7730000+z*0.00244000)+max(.24,d);
            vec2 sample_at=p+(vec2(along,v)-xy)/scale;
            return vec4(textureLod(plate,(sample_at-cg_sheet.xy)/cg_sheet.zw,0.).rgb,fade);
        }
    }
    if(iris_slot==935 && i==1) {
        vec2 scale=vec2(2.40000000,2.40000000);
        vec2 xy=p*scale-vec2(970.50000000,420.50000000);
        float x=xy.x;
        float u=x-497.0000;
        float d=xy.y-334.0000+u*(0.9290000+u*0.00182000);
        float fade=smoothstep(469.0000,475.0000,x)*(1.-smoothstep(507.0000,511.0000,x));
        fade*=smoothstep(-1.16,1.02,d)*(1.-smoothstep(16.1000,19.1000,d));
        fade*=smoothstep(.01,.26,t);
        if(fade>.0001) {
            float along=508.20000+.149*u;
            float z=along-497.0000;
            float v=334.0000-z*(0.9290000+z*0.00182000)+max(.24,d);
            vec2 sample_at=p+(vec2(along,v)-xy)/scale;
            return vec4(textureLod(plate,(sample_at-cg_sheet.xy)/cg_sheet.zw,0.).rgb,fade);
        }
    }
    if(iris_slot==996 && i==1) {
        vec2 scale=vec2(2.00000000,2.00000000);
        vec2 xy=p*scale-vec2(686.50000000,162.50000000);
        float x=xy.x;
        float u=x-276.0000;
        float d=xy.y-173.0000+u*(1.1220000+u*0.00430000);
        float fade=smoothstep(245.0000,251.0000,x)*(1.-smoothstep(288.0000,292.0000,x));
        fade*=smoothstep(-1.16,1.02,d)*(1.-smoothstep(15.5000,18.5000,d));
        fade*=smoothstep(.01,.26,t);
        if(fade>.0001) {
            float along=295.20000+.149*u;
            float z=along-276.0000;
            float v=173.0000-z*(1.1220000+z*0.00430000)+max(.24,d);
            vec2 sample_at=p+(vec2(along,v)-xy)/scale;
            return vec4(textureLod(plate,(sample_at-cg_sheet.xy)/cg_sheet.zw,0.).rgb,fade);
        }
    }
    if(iris_slot==997 && i==1) {
        vec2 scale=vec2(2.00000000,2.00000000);
        vec2 xy=p*scale-vec2(680.50000000,188.50000000);
        float x=xy.x;
        float u=x-269.0000;
        float d=xy.y-163.0000+u*(1.0620000+u*0.00310000);
        float fade=smoothstep(241.0000,247.0000,x)*(1.-smoothstep(281.0000,285.0000,x));
        fade*=smoothstep(-1.16,1.02,d)*(1.-smoothstep(14.0000,17.0000,d));
        fade*=smoothstep(.01,.26,t);
        if(fade>.0001) {
            float along=288.70000+.149*u;
            float z=along-269.0000;
            float v=163.0000-z*(1.0620000+z*0.00310000)+max(.24,d);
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
    if(iris_slot==776) {
        if(i==0) {
            key=vec4(493.75,187.9166667,2.4,2.4);
            axis=vec4(0.9558798,0.2937582,107.2310589,3.18);
            co=vec4(-39.1359697,-1.2907862,25.4098079,-2.2357504);
            last=vec4(13.7726618,3.3902541,-0.29,-0.43);
            flow=vec2(0.,0.);
        }
        if(i==1) {
            key=vec4(619.5833333,263.5416667,2.4,2.4);
            axis=vec4(0.9101797,0.4142135,91.7401221,3.48);
            co=vec4(-32.7280759,16.6959114,35.0760581,-37.1176598);
            last=vec4(-2.2763535,20.3624016,-0.16,-0.62);
            flow=vec2(4.43,0.);
        }
    }
    if(iris_slot==777) {
        if(i==0) {
            key=vec4(498.3333333,185.2083333,2.4,2.4);
            axis=vec4(0.9674018,0.2532465,98.7180328,3.26);
            co=vec4(-50.5645681,-9.7560673,40.8207032,-0.2369676);
            last=vec4(9.7342178,9.899792,-0.23,-0.39);
            flow=vec2(0.,0.);
        }
        if(i==1) {
            key=vec4(624.7916667,250.,2.4,2.4);
            axis=vec4(0.9273164,0.3742783,89.5055864,3.36);
            co=vec4(-34.6585665,-2.6819774,30.0436173,-0.808718);
            last=vec4(4.5817824,3.4348636,-0.11,-0.49);
            flow=vec2(3.82,0.);
        }
    }
    if(iris_slot==935) {
        if(i==0) {
            key=vec4(454.5833333,203.75,2.4,2.4);
            axis=vec4(0.8879612,0.4599184,109.8020947,3.66);
            co=vec4(-37.5979759,6.2244027,27.1280849,-9.9167664);
            last=vec4(10.6068052,3.8190662,-0.28,-0.42);
            flow=vec2(0.,0.);
        }
        if(i==1) {
            key=vec4(576.25,281.25,2.4,2.4);
            axis=vec4(0.8558733,0.5171855,109.2451372,3.78);
            co=vec4(-34.341321,7.9130153,24.8411197,-18.8613984);
            last=vec4(9.5212335,10.8752253,-0.94,-1.);
            flow=vec2(2.52,0.);
        }
    }
    if(iris_slot==996) {
        if(i==0) {
            key=vec4(394.5,101.75,2.,2.);
            axis=vec4(0.8142779,0.5804753,62.0181425,2.51);
            co=vec4(-19.6202162,-2.9748364,19.156943,9.7017577);
            last=vec4(0.5561217,-6.779774,-0.42,-0.61);
            flow=vec2(0.,0.);
        }
        if(i==1) {
            key=vec4(465.75,157.75,2.,2.);
            axis=vec4(0.8613659,0.507985,45.2769257,2.83);
            co=vec4(-29.4868547,-2.8972981,18.8803928,8.701711);
            last=vec4(10.5593701,-5.8369071,-0.85,-0.67);
            flow=vec2(1.51,0.);
        }
    }
    if(iris_slot==997) {
        if(i==0) {
            key=vec4(385.,116.5,2.,2.);
            axis=vec4(0.8813751,0.4724171,70.9119172,2.76);
            co=vec4(-22.8292614,-0.0650929,17.6741507,-1.226927);
            last=vec4(5.252296,1.2823189,-0.28,-0.55);
            flow=vec2(0.,0.);
        }
        if(i==1) {
            key=vec4(456.5,164.,2.,2.);
            axis=vec4(0.7777408,0.6285851,46.9308001,2.94);
            co=vec4(-22.0397394,-6.7877992,15.1136404,15.4897861);
            last=vec4(6.9593997,-8.6883772,-0.91,-0.75);
            flow=vec2(1.54,0.);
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

vec3 iris_local(sampler2D plate, vec3 source, vec2 p, int i, float shut, out float fr_clear) {
    fr_clear=1.;
    float clear_eyelid=temple_gate(source,p,i);
    if(clear_eyelid>.0001) {
        vec4 crossing=side_lock(plate,p,i,shut);
        source=mix(source,crossing.rgb,crossing.a*clear_eyelid);
        clear_eyelid*=1.-crossing.a;
    }
    if(iris_slot==777 && i==1) {
        vec2 span=vec2(2.4000000,2.4000000);
        vec2 q=p*span-vec2(1419.5000000,615.5000000);
        vec2 axis=vec2(0.540000,0.842000);
        float edge=length(vec2(dot(q,axis)/9.00000,dot(q,vec2(-axis.y,axis.x))/3.50000));
        if(edge<1.2) {
            float touch=(1.-smoothstep(.62,1.2,edge))*smoothstep(.137,.58,shut);
            vec2 offset=(vec2(0.000000,0.000000)-q*0.00000)/span;
            vec3 next_to=textureLod(plate,(p+offset-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
            source=mix(source,next_to,touch);
            clear_eyelid*=1.-touch;
        }
    }
    if(iris_slot==997 && i==1) {
        vec2 span=vec2(2.0000000,2.0000000);
        vec2 q=p*span-vec2(952.0500000,338.5000000);
        vec2 axis=vec2(0.290000,0.957000);
        float edge=length(vec2(dot(q,axis)/7.18000,dot(q,vec2(-axis.y,axis.x))/2.70000));
        if(edge<1.2) {
            float touch=(1.-smoothstep(.62,1.2,edge))*smoothstep(.137,.58,shut);
            vec2 offset=(vec2(5.450000,-4.000000)-q*0.68000)/span;
            vec3 next_to=textureLod(plate,(p+offset-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
            source=mix(source,next_to,touch);
            clear_eyelid*=1.-touch;
        }
    }
    if(clear_eyelid<.001) {return source;}
    float beyond=0.;
    vec4 bank=crease_bank(plate,p,i,shut,beyond);
    source=mix(source,bank.rgb,bank.a*clear_eyelid);
    if(iris_slot==672 && i==0 && p.x>462.4 && p.x<470.64 && p.y>188.5 && p.y<197.51) {
        float side=470.37-.092*(p.y-193.);
        float cut=smoothstep(462.4,464.84,p.x)*(1.-smoothstep(side-1.27,side+.25,p.x));
        cut*=smoothstep(188.5,191.71,p.y)*(1.-smoothstep(194.89,197.51,p.y));
        float old_tip=smoothstep(-.051,.015,source.r-source.b);
        vec2 shade_uv=(p+vec2(-.61,5.76)-cg_sheet.xy)/cg_sheet.zw;
        vec3 cool=textureLod(plate,shade_uv,0.).rgb;
        source=mix(source,cool,cut*old_tip*smoothstep(.04,.49,shut));
    }
    vec4 b = cg_bounds[i];
    vec4 chart = cg_chart[i];
    vec2 metric = cg_metrics[i].xy;
    if(iris_slot==185 && i==0) {
        vec2 ari_uv=(p-cg_sheet.xy)/cg_sheet.zw;
        vec2 face=ari_uv*vec2(1440.5627441,1080.)+vec2(239.218643,-.5);
        if(face.x>601. && face.x<640. && face.y>406. && face.y<422.) {
            float dx=face.x-624.6;
            float top=411.36-.131*dx+.0105*dx*dx;
            float low=414.75-.082*dx+.00589*dx*dx;
            float fork1=1.-smoothstep(1.37,2.98,abs(face.y-top));
            float fork2=1.-smoothstep(1.51,2.82,abs(face.y-low));
            fork1*=1.-smoothstep(622.7,628.5,face.x);
            fork2*=1.-smoothstep(631.8,639.1,face.x);
            float dxhair=face.x-(602.28+.817*(face.y-419.));
            float fringe=smoothstep(.18,2.17,dxhair)*smoothstep(601.72,604.7,face.x);
            float amount=max(fork1,fork2)*fringe*smoothstep(.025,.121,shut);
            vec2 ref=vec2(ari_uv.x,(407.64+.11*(face.y-low))/1080.);
            vec3 reflected=textureLod(plate,ref,0.).rgb;
            reflected+=vec3(.009,.0065,.009)*smoothstep(410.1,418.3,face.y);
            source=mix(source,reflected,amount);
        }
    }
    vec2 axis = chart.zw;
    vec2 diff = (p-chart.xy)*metric;
    vec2 point = vec2(dot(diff,axis),dot(diff,vec2(-axis.y,axis.x)));
    float weight = b.z;
    if(iris_slot==496 && i==0) {
        vec2 p0=(p-vec2(171.26,188.72))/vec2(1.45,2.12);
        float stray=1.-smoothstep(.41,1.37,length(p0));
        if(stray>.0001) {
            vec3 beyond=textureLod(iris_patch,(p-iris_crop.xy)/iris_crop.zw,0.).rgb;
            source=mix(source,beyond,stray*smoothstep(.061,.34,shut));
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
    if(iris_slot==477 && i==1) {
        float art_x=(p.x-100.)/.75;
        float side=365.54+.414*(p.y-120.);
        float cut=smoothstep(-3.42,-.74,art_x-side)*(1.-smoothstep(8.7,10.62,art_x-side));
        float across=smoothstep(120.53,122.44,p.y)*(1.-smoothstep(127.48,129.83,p.y));
        vec2 lower=p+vec2(2.619,8.436);
        vec3 continuation=textureLod(plate,(lower-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        float restore=cut*across*smoothstep(.035,.38,shut);
        if(restore>.0001) {
            pigment.rgb=mix(pigment.rgb,continuation,cut*across);
            pigment.a=max(pigment.a,restore);
        }
    }

    if(iris_slot==1090 && i==0) {
        float wing_edge=smoothstep(122.25,123.26,p.x)*(1.-smoothstep(124.74,126.23,p.x));
        wing_edge*=smoothstep(147.39,148.67,p.y)*(1.-smoothstep(149.78,151.41,p.y));
        vec3 edge_color=textureLod(iris_patch,(vec2(123.56,152.84)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        pigment.a=max(pigment.a,wing_edge);
        pigment.rgb=mix(pigment.rgb,edge_color,wing_edge/max(.0001,pigment.a));
    }
    if(iris_slot==981 && i==1) {
        float depth_y=p.y-284.;
        float step_side=p.x-(302.19+.347*depth_y);
        float gate=smoothstep(280.36,283.83,p.y)*(1.-smoothstep(289.11,291.69,p.y));
        gate*=smoothstep(-1.44,-.39,step_side)*(1.-smoothstep(308.72,310.76,p.x));
        vec2 shift=vec2(298.72+max(.0,step_side),276.6);
        vec3 upper=textureLod(plate,(shift-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 ground=textureLod(iris_patch,(vec2(298.9,286.03)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        vec3 resolved=mix(ground,upper,smoothstep(-.67,.63,step_side));
        pigment.a=max(pigment.a,gate);
        pigment.rgb=mix(pigment.rgb,resolved,gate/max(.0001,pigment.a));
    }
    if(iris_slot==981 && i==3) {
        float depth_y=p.y-97.5;
        float step_side=p.x-(589.32+.866*depth_y-.041*depth_y*depth_y);
        float gate=smoothstep(95.32,98.83,p.y)*(1.-smoothstep(104.58,107.65,p.y));
        gate*=smoothstep(-2.57,-1.22,step_side)*(1.-smoothstep(595.54,597.4,p.x));
        vec2 shift=vec2(594.86+max(.0,step_side),108.75);
        vec3 upper=textureLod(plate,(shift-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 ground=textureLod(iris_patch,(vec2(585.9,102.54)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        vec3 resolved=mix(ground,upper,smoothstep(-.78,.58,step_side));
        pigment.a=max(pigment.a,gate);
        pigment.rgb=mix(pigment.rgb,resolved,gate/max(.0001,pigment.a));
    }
    if(iris_slot==498 && i==1) {
        float lip=275.13+.242*(p.y-148.5)-.00204*(p.y-148.5)*(p.y-148.5);
        float shadow_width=p.x-lip;
        float blend_side=smoothstep(139.6,143.7,p.y)*(1.-smoothstep(163.2,168.46,p.y));
        blend_side*=smoothstep(-1.84,-.84,shadow_width)*(1.-smoothstep(1.36,2.32,shadow_width));
        vec2 at=vec2(max(p.x,lip+1.47),p.y);
        vec3 side_hair=textureLod(plate,(at-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 edge_colour=textureLod(iris_patch,(vec2(lip-3.78,p.y)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        vec3 smooth_side=mix(edge_colour,side_hair,smoothstep(-.81,.87,shadow_width));
        pigment.a=max(pigment.a,blend_side);
        pigment.rgb=mix(pigment.rgb,smooth_side,blend_side/max(.0001,pigment.a));
    }
    if(iris_slot==672 && i==1) {
        float side=630.33-.568*(p.y-255.83);
        float depth_side=p.x-side;
        float cut=smoothstep(252.14,254.18,p.y)*(1.-smoothstep(257.72,260.1,p.y));
        cut*=smoothstep(-1.7,-.54,depth_side)*(1.-smoothstep(635.77,637.18,p.x));
        vec2 shade_uv=(vec2(626.33+max(.0,depth_side),263.2)-cg_sheet.xy)/cg_sheet.zw;
        vec3 follow=textureLod(plate,shade_uv,0.).rgb;
        vec3 mid=textureLod(iris_patch,(vec2(626.5,254.7)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        vec3 fitted=mix(mid,follow,smoothstep(-.92,.36,depth_side));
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
    if(iris_slot==485||iris_slot==486) {
        aa=mix(aa,i==1?1.88:1.59,smoothstep(.015,.24,shut));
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
    if(iris_slot==578||iris_slot==652||iris_slot==776||iris_slot==777||iris_slot==981||iris_slot==992||iris_slot==996||iris_slot==997||iris_slot==999||iris_slot==1089||iris_slot==1090||iris_slot==1094) {
        float rise_phase=smoothstep(.052,.34,shut)*(1.-smoothstep(.47,.925,shut));
        float crest=iris_slot==192 && i<2?.85:(iris_slot==999?.226:.462);
        crest+=.116*outer-.061*wing*wing;
        center-=weight*arc*crest*rise_phase;
        float brush_phase=smoothstep(.035,.285,shut);
        aa=max(aa,(1.27+.54*smoothstep(7.,17.,weight))*brush_phase);
        width*=1.-.118*rise_phase*smoothstep(.43,.99,wing);
    }
    width*=1.-.48*smoothstep(.65,1.,wing);
    float radius=max(.23,.5*width);
    if(iris_slot==490||iris_slot==534||iris_slot==618||iris_slot==1079||iris_slot==1090) {
        fr_clear=smoothstep(radius+.26*aa,radius+1.66*aa,center-y);
        fr_clear=max(fr_clear,smoothstep(.57,.87,shut));
    }
    if((iris_slot==188 && i==0)||(iris_slot==618 && i==1)||(iris_slot==992 && i==1)) {
        fr_clear=smoothstep(radius+.44*aa,radius+2.16*aa,center-y);
    }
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
    if(iris_slot==578||iris_slot==652||iris_slot==776||iris_slot==777||iris_slot==981||iris_slot==992||iris_slot==996||iris_slot==997||iris_slot==999||iris_slot==1089||iris_slot==1090||iris_slot==1094) {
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
    if(iris_slot==552) {
        float shoulder=exp(-30.*(x+.67)*(x+.67));
        float lead=smoothstep(.093,.275,shut)*(1.-smoothstep(.37,.635,shut));
        if(iris_slot==552) {
            lower_path+=weight*shoulder*lead*(i==0?.374:.289);
        } else {
            lower_path+=weight*shoulder*lead*(i==0?.152:.208);
        }
        aa*=1.+.289*lead*smoothstep(.52,.904,wing);
    }
    if((iris_slot==1090 && i<2)||(iris_slot==1094 && i==2)) {
        float half_step=(b.y-b.x)*.083;
        float l=contour_at(max(b.x,point.x-half_step),i).z;
        float r=contour_at(min(b.y,point.x+half_step),i).z;
        float ease=smoothstep(.114,.298,shut)*(1.-smoothstep(.349,.64,shut));
        native_floor=mix(native_floor,.5*(l+r),.7*ease);
        transition=mix(transition,smoothstep(.117,.35,shut),.689*ease);
        lower_path-=weight*.365*smoothstep(.625,.985,wing)*ease;
    }
    if((iris_slot==654 && i==1)||(iris_slot==656 && i==0)) {
        float stride_y=(b.y-b.x)*.098;
        float lo_a=contour_at(max(b.x,point.x-stride_y),i).z;
        float lo_b=contour_at(min(b.y,point.x+stride_y),i).z;
        float roll_lid=smoothstep(.103,.281,shut)*(1.-smoothstep(.353,.608,shut));
        native_floor=mix(native_floor,.5*(lo_a+lo_b),.69*roll_lid);
        transition=mix(transition,smoothstep(.115,.357,shut),.61*roll_lid);
        lower_path-=weight*.27*smoothstep(.528,.957,wing)*roll_lid;
    }
    if(iris_slot==653 && i==0) {
        float stride_y=(b.y-b.x)*.098;
        float lo_a=contour_at(max(b.x,point.x-stride_y),i).z;
        float lo_b=contour_at(min(b.y,point.x+stride_y),i).z;
        float roll_lid=smoothstep(.103,.281,shut)*(1.-smoothstep(.353,.608,shut));
        native_floor=mix(native_floor,.5*(lo_a+lo_b),.69*roll_lid);
        transition=mix(transition,smoothstep(.115,.357,shut),.61*roll_lid);
        lower_path-=weight*.27*smoothstep(.528,.957,wing)*roll_lid;
    }
    float floor_y=mix(native_floor,lower_path,transition);
    floor_y-=smoothstep(.77,.89,shut)*(radius+aa);
    float bottom=smoothstep(.14,.31,shut)*smoothstep(floor_y-aa,floor_y+aa,y);
    if(iris_slot==552) {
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
    if(iris_slot==490 && i==0) {
        float turn=smoothstep(.15,.86,shut);
        root*=1.-turn*(1.-smoothstep(-.97,-.798,x));
        radius*=1.-.21*turn*(1.-smoothstep(-.92,-.65,x));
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
    if(iris_slot==485||iris_slot==486) {
        tip_fade*=.48;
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
    if(iris_slot==999 && i==0) {
        // The secondary reflection on the brush fades as it meets the
        // water. Do not move the original glint, or sample the pupil.
        float touch=smoothstep(314.,324.,p.y)*(1.-smoothstep(229.,240.,p.x));
        gloss*=1.-touch*smoothstep(.60,.805,shut);
    }
    if(iris_slot==185 && i==1) {
        tip_fade*=1.-.83*smoothstep(.6,.87,outer)*smoothstep(.26,.67,shut);
    }
    if((iris_slot==776||iris_slot==777)&& i==1) {
        float at_lock=smoothstep(.59,.93,outer)*smoothstep(.27,.67,shut);
        tip_fade*=1.-.94*at_lock;
        core*=1.-.39*at_lock;
    }
    if(iris_slot==776||iris_slot==777||iris_slot==981||iris_slot==992||iris_slot==996||iris_slot==1089) {
        float trim=smoothstep(.55,.87,wing)*smoothstep(.104,.416,shut);
        tip_fade*=1.-.958*trim;
        core*=1.-.27*trim;
    }
    if(iris_slot==578) {
        float side_end=smoothstep(.59,.91,wing)*smoothstep(.134,.476,shut);
        tip_fade*=1.-.95*side_end;
        core*=1.-.46*side_end;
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
        if(iris_slot==491) {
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
        if(iris_slot==738 && i==0) {
            float join_edge=smoothstep(.14,.28,pigment.r)*(1.-smoothstep(.64,.78,pigment.r));
            float nearness=1.-smoothstep(-.40,1.88,ink_edge/aa);
            float touch=join_edge*nearness*(1.-smoothstep(.19,.53,shut));
            bridge=mix(bridge,min(bridge,ink+vec3(.038)),touch*.88);
            result=mix(result,min(result,bridge),.28*touch);
        }
        if(iris_slot==1018 && (i==2||i==3)) {
            float join_edge=smoothstep(.14,.28,pigment.r)*(1.-smoothstep(.64,.78,pigment.r));
            float nearness=1.-smoothstep(-.40,1.88,ink_edge/aa);
            float touch=join_edge*nearness*(1.-smoothstep(.19,.53,shut));
            bridge=mix(bridge,min(bridge,ink+vec3(.038)),touch*.88);
            result=mix(result,min(result,bridge),.28*touch);
        }
        if(iris_slot==981 && (i==1||i==3)) {
            float join_edge=smoothstep(.14,.28,pigment.r)*(1.-smoothstep(.64,.78,pigment.r));
            float nearness=1.-smoothstep(-.40,1.88,ink_edge/aa);
            float touch=join_edge*nearness*(1.-smoothstep(.19,.53,shut));
            bridge=mix(bridge,min(bridge,ink+vec3(.038)),touch*.88);
            result=mix(result,min(result,bridge),.28*touch);
        }
        if((iris_slot==534 && i==1)||(iris_slot==618 && i==1)||(iris_slot==537 && i==0)) {
            float join_edge=smoothstep(.14,.28,pigment.r)*(1.-smoothstep(.64,.78,pigment.r));
            float nearness=1.-smoothstep(-.40,1.88,ink_edge/aa);
            float touch=join_edge*nearness*(1.-smoothstep(.19,.53,shut));
            bridge=mix(bridge,min(bridge,ink+vec3(.038)),touch*.88);
            result=mix(result,min(result,bridge),.28*touch);
        }
        if(iris_slot==578||iris_slot==652||iris_slot==776||iris_slot==777||iris_slot==981||iris_slot==992||iris_slot==996||iris_slot==997||iris_slot==999||iris_slot==1089||iris_slot==1090||iris_slot==1094) {
            float eyelash_at=(y-center)/weight;
            float swept_tip=1.-smoothstep(-.53,-.052,eyelash_at);
            float emerging=1.-smoothstep(-1.05,-.49,eyelash_at);
            float dark_lock=1.-smoothstep(.36,.74,max(pigment.r,pigment.g));
            float under_ink=1.-smoothstep(-.91,.06,eyelash_at);
            float cutout=1.-smoothstep(.20,.799,depth);
            front=dark_lock*emerging*cutout;
            bridge=mix(min(result,pigment.rgb),pigment.rgb,under_ink);
        }
        if((iris_slot==477 && (i==0)) || (iris_slot==484 && (i==0 || i==1))) {
            float margin=smoothstep(.58*radius,1.26*radius,center-y);
            front*=margin;
        }
        if((iris_slot==1015 && (i==0 || i==2)) || (iris_slot==1018 && (i==1)) || (iris_slot==1095 && (i==0))) {
            float margin=smoothstep(.58*radius,1.26*radius,center-y);
            front*=margin;
        }
        if((iris_slot==861 && (i==0 || i==1)) || (iris_slot==862 && (i==0 || i==1)) || (iris_slot==1084 && (i==0 || i==1))) {
            float tip_visible=smoothstep(.58*radius,1.26*radius,center-y);
            front*=tip_visible;
        }
        if(iris_slot==776||iris_slot==777||iris_slot==935||iris_slot==996||iris_slot==997) {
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
        if((iris_slot==618 && i==1)||(iris_slot==188 && i==0)) {
            front*=fr_clear;
        }
        result=mix(result,bridge,front);
    }
    // Tighten the last fibers against steeply sloped side locks. The
    // brush must disappear behind the hair even at the fully closed angle.
    if(i==1 && (iris_slot==1085||iris_slot==1088||iris_slot==1089||iris_slot==615||iris_slot==618||iris_slot==652||iris_slot==653||iris_slot==654||iris_slot==656||iris_slot==670||iris_slot==672)) {
        float lock=(1.-smoothstep(.55,.79,pigment.r))*smoothstep(.43,.74,x);
        if(iris_slot==618 && i==1) {
            lock*=fr_clear;
        }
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
    if(iris_slot==935 && i==0) {
        float edge_y=225.8+.514*(p.x-431.);
        float feather=1.-smoothstep(.85,5.22,abs(p.y-edge_y));
        feather*=smoothstep(430.9,437.3,p.x)*(1.-smoothstep(463.,468.,p.x));
        same*=1.-feather;
    }
    if(iris_slot==935 && i==0) {
        float m=219.3+.55*(p.x-431.);
        float skim=(1.-smoothstep(1.89,4.68,abs(p.y-m)));
        skim*=smoothstep(429.9,435.1,p.x)*(1.-smoothstep(469.,475.,p.x));
        same*=1.-skim;
    }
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
    if((iris_slot==552) && i==0) {
        float glint_dist=length(p-vec2(485.725,204.900));
        uncover*=smoothstep(2.300,3.500,glint_dist);
    }
    if((iris_slot==552) && i==1) {
        float glint_dist=length(p-vec2(559.900,290.100));
        uncover*=smoothstep(2.150,3.350,glint_dist);
    }
    if((iris_slot==672) && i==1) {
        float glint_dist=length(p-vec2(607.550,265.960));
        uncover*=smoothstep(1.850,3.050,glint_dist);
    }
    if((iris_slot==777) && i==0) {
        float glint_dist=length(p-vec2(464.490,238.990));
        uncover*=smoothstep(1.920,3.120,glint_dist);
    }
    if((iris_slot==777) && i==1) {
        float glint_dist=length(p-vec2(605.200,321.670));
        uncover*=smoothstep(1.750,2.950,glint_dist);
    }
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
        float flat_side=smoothstep(178.1,182.73,p.y)*(1.-smoothstep(195.1,198.32,p.y));
        flat_side*=smoothstep(1.67,2.94,side-p.x);
        vec3 lock_col=mix(blue*(.47+(.47+.058*flat_side)*bevel),source,cool);
        result=mix(result,lock_col,strand*enter);
    }
    if((iris_slot==861||iris_slot==862) && i==1) {
        float along=p.y-149.;
        float side=362.11+.322*along-.0038*along*along;
        float margin_side=p.x-side;
        float span_side=smoothstep(-1.35,.12,margin_side)*(1.-smoothstep(5.3,7.42,margin_side));
        span_side*=smoothstep(131.4,136.15,p.y)*(1.-smoothstep(161.55,165.42,p.y));
        vec2 sample_xy=vec2(364.34+max(.0,margin_side),156.62+.16*along);
        vec3 strand=textureLod(plate,(sample_xy-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        float natural=smoothstep(142.92,147.16,p.y);
        result=mix(result,mix(strand,source,natural),span_side);
    }
    if((iris_slot==861||iris_slot==862) && i==1) {
        float lip_y=p.y-125.5;
        float lip_x=353.01+.422*lip_y-.00082*lip_y*lip_y;
        float into_side=p.x-lip_x;
        float lip=smoothstep(122.54,125.36,p.y)*(1.-smoothstep(136.3,139.2,p.y));
        lip*=smoothstep(-.53,.73,into_side)*(1.-smoothstep(364.07,366.94,p.x));
        vec2 nearby=vec2(352.19+max(.0,into_side),122.51);
        vec3 lock=textureLod(plate,(nearby-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 dim=textureLod(plate,(vec2(364.1,142.4)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        float strand_end=.94*smoothstep(125.9,132.76,p.y);
        result=mix(result,mix(lock,dim,strand_end),lip);
    }
    if(iris_slot==999) {
        vec2 paper_xy=(p-cg_sheet.xy)/cg_sheet.zw;
        vec2 in_eye=paper_xy*vec2(1440.563,1080.)+vec2(239.219,-.5);
        if(i==0) {
            vec2 hq=in_eye-vec2(533.,467.);
            if(hq.x<95. && hq.y>58. && hq.y<161.) {
                float ry=hq.y-94.;
                float z_lock=max(0.,hq.y-101.);
                float inner_lock=33.72+.128*z_lock+.00965*z_lock*z_lock;
                float contour=mix(33.8+.681*ry+.00041*ry*ry,inner_lock,smoothstep(101.,143.,hq.y));
                float inset=hq.x-contour;
                float mask=1.-smoothstep(-.99,1.21,inset);
                mask*=smoothstep(79.,97.,hq.y)*(1.-smoothstep(144.,156.,hq.y));
                // Sample the actual highlight either side of the fine
                // inner strand. Its dark outline follows the curved tangent.
                vec2 bank=vec2(20.8+clamp(inset,-10.,0.),102.3);
                vec3 hair_col=textureLod(plate,(bank+vec2(293.781,467.5))/vec2(1440.563,1080.),0.).rgb;
                vec3 rose_col=textureLod(plate,vec2(309.0,554.)/vec2(1440.563,1080.),0.).rgb;
                float line_density=1.-smoothstep(.15,1.81,abs(inset+.84));
                hair_col=mix(rose_col,hair_col,.38*(1.-smoothstep(-5.,-.6,inset)));
                vec3 fine=textureLod(plate,vec2(318.,575.)/vec2(1440.563,1080.),0.).rgb;
                hair_col=mix(hair_col,fine,.82*line_density);
                // The long parallel line on the cheek is visible on both
                // sides of the lash. Carry its width and tone through it.
                float line_at=25.87+.547*(hq.y-112.);
                float line_depth=1.-smoothstep(.54,2.21,abs(hq.x-line_at));
                vec3 line_col=textureLod(plate,vec2(323.6,588.8)/vec2(1440.563,1080.),0.).rgb;
                hair_col=mix(hair_col,line_col,.96*line_depth*smoothstep(104.,114.,hq.y));
                mask*=smoothstep(line_at-4.7,line_at-1.8,hq.x);
                float water_pass=smoothstep(.833,.974,min(source.r,source.g));
                result=mix(result,hair_col,mask*(1.-water_pass)*smoothstep(.008,.169,shut));
                // The shorter upper lock points down and inward, in front
                // of the crease. Taper both sides rather than cutting a disc.
                float along=clamp((hq.y-70.)/16.,0.,1.);
                float left_x=32.9+29.2*along-1.3*along*along;
                float right_x=56.8+5.8*along-1.8*along*along;
                float tip=smoothstep(left_x-1.,left_x+1.,hq.x)*(1.-smoothstep(right_x-1.,right_x+1.,hq.x));
                tip*=smoothstep(70.,76.,hq.y)*(1.-smoothstep(84.,87.,hq.y));
                tip*=1.-smoothstep(-1.08,-.49,(y-center)/weight);
                float rim=1.-smoothstep(.42,2.,min(hq.x-left_x,right_x-hq.x));
                vec3 warm=mix(rose_col,fine,.64*rim);
                result=mix(result,warm,tip*smoothstep(.023,.214,shut));
            }
        } else {
            vec2 hq=in_eye-vec2(870.,328.);
            // Retain the translucent original glint where the dark brush
            // passes behind it. Keep the reflection at the original UV.
            vec2 reflected=hq-vec2(224.9,107.2);
            float water=1.-smoothstep(.66,1.22,length(vec2(reflected.x+.48*reflected.y,reflected.y)/vec2(21.,14.9)));
            float light=smoothstep(.266,.548,min(source.r,source.g));
            result=mix(result,max(result,source),water*light*smoothstep(.49,.79,shut));
            if(hq.x>210. && hq.x<293. && hq.y<98.) {
                float dl=clamp(hq.y-24.,0.,62.);
                // Two forelocks frame a slit of warm skin and a reflected
                // ivory edge. The edge is part of the hair, not eyelid skin.
                float left_x=219.7+.432*dl+.0057*dl*dl;
                float right_x=255.2-.18*dl-.0019*dl*dl;
                float into_lock=min(hq.x-left_x,right_x-hq.x);
                float taper=smoothstep(-1.02,1.06,into_lock);
                taper*=1.-smoothstep(60.,65.,hq.y);
                taper*=1.-smoothstep(-.97,-.46,(y-center)/weight);
                float line_x=244.2-.062*dl+.00145*dl*dl;
                float line=smoothstep(.26,2.0,abs(hq.x-line_x));
                float rim=1.-smoothstep(.32,2.14,into_lock);
                vec3 lit=textureLod(plate,vec2(866.0,351.9)/vec2(1440.563,1080.),0.).rgb;
                vec3 dark=textureLod(plate,vec2(875.7,352.1)/vec2(1440.563,1080.),0.).rgb;
                float section=clamp((hq.x-left_x)/max(1.,right_x-left_x),0.,1.);
                float lateral=clamp(221.+31.1*section,222.,252.1);
                vec3 grad=textureLod(plate,(vec2(lateral,22.2)+vec2(630.781,328.5))/vec2(1440.563,1080.),0.).rgb;
                vec3 fore=mix(mix(lit,grad,.31),dark,max(.84*rim,.98*(1.-line)));
                float gate=smoothstep(24.,31.,hq.y);
                gate*=smoothstep(.008,.19,shut);
                float sparkle=smoothstep(.823,.962,min(source.r,source.g))*smoothstep(76.,88.,hq.y);
                result=mix(result,fore,taper*gate*(1.-sparkle));
                // Trace the long outer lock all the way to the near tear,
                // in its original texture. Use the intact stripe above the
                // moving brush only where the brush conceals the source.
                float inner=264.5+.055*dl-.00073*dl*dl;
                float side=smoothstep(-1.18,1.0,hq.x-inner)*(1.-smoothstep(282.,288.,hq.x));
                float sample_x=hq.x-.055*dl+.00073*dl*dl;
                vec3 root=textureLod(plate,(vec2(sample_x,28.5)+vec2(630.781,328.5))/vec2(1440.563,1080.),0.).rgb;
                float edge=1.-smoothstep(-.06,1.9,hq.x-inner);
                root=mix(root,dark,.47*edge);
                float inherit=smoothstep(62.,74.,hq.y);
                result=mix(result,mix(root,source,inherit),side*gate*(1.-sparkle));
            }
        }
    }
    return lf_follow(plate,(p-cg_sheet.xy)/cg_sheet.zw,chart.zw/(max(.00001,dot(chart.zw,chart.zw))*metric*cg_sheet.zw),vec2(-chart.w,chart.z)/(max(.00001,dot(chart.zw,chart.zw))*metric*cg_sheet.zw),mix(source,result,pigment.a*uncover),i,(point.x-b.x)/(b.y-b.x),y,center,.5*(curve.x+curve.y),radius,weight,shut);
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
// Artist coordinates use the registered face crop before breathing, so this
// layer is shared by story and gallery even when their screen scales differ.
float fr_interval(float q,float a,float b,float e) {
 return smoothstep(a-e,a+e,q)*(1.-smoothstep(b-e,b+e,q));
}
vec3 fr_art(sampler2D art,vec4 transform,vec2 q) {
 return textureLod(art,(q+transform.zw)/transform.xy,0.).rgb;
}
vec3 fr_tip(sampler2D art,vec4 origin,vec2 p,vec3 shown,float shut,vec3 stem,vec4 end) {
 float dt=(p.y-stem.z)/(end.y-stem.z);
 if(dt<0. || dt>1.06) {return shown;}
 float turn=4.*dt*(1.-dt);
 float left=mix(stem.x,end.x,dt)+turn*(end.z-.024*(stem.y-stem.x));
 float right=mix(stem.y,end.x,dt)+turn*(end.z+.019*(stem.y-stem.x));
 float lock=fr_interval(p.x,left,right,1.09)*smoothstep(0.,.24,dt)*(1.-smoothstep(end.y-.58,end.y+.68,p.y));
 if(lock<.001) {return shown;}
 float along=clamp((p.x-left)/max(.17,right-left),0.,1.);
 float from=mix(stem.x+.51,stem.y-.56,along);
 vec3 native=fr_art(art,origin,vec2(from,stem.z));
 float line=1.-smoothstep(.11,1.83,min(p.x-left,right-p.x));
 native*=1.-.143*line*smoothstep(.03,.49,dt);
 float fr_gate=smoothstep(.011,.207,shut)*max(smoothstep(.142,.442,shut),smoothstep(.18,.48,shown.r));
 return mix(shown,native,lock*fr_gate*end.w);
}
vec3 fr_temple(sampler2D art,vec4 origin,vec2 p,vec3 shown,float shut,vec4 bounds,vec4 section) {
 float t=(p.y-bounds.y)/(bounds.w-bounds.y);
 if(t<0. || t>1.) {return shown;}
 float border=mix(bounds.x,bounds.z,t)+4.*t*(1.-t)*section.z;
 float d=p.x-border;
 float area=fr_interval(sign(section.w)*d,.0,abs(section.w),1.24);
 area*=smoothstep(.0,.184,t)*(1.-smoothstep(.81,1.,t));
 if(area<.001) {return shown;}
 vec3 pigment=fr_art(art,origin,vec2(section.x+d,section.y));
 float fr_gate=smoothstep(.037,.255,shut)*max(smoothstep(.179,.413,shut),smoothstep(.173,.39,shown.r));
 return mix(shown,pigment,area*fr_gate);
}
vec3 fr_clean(sampler2D art,vec4 origin,vec2 p,vec3 shown,float shut,vec4 win,vec4 bank) {
 vec2 d=p-win.xy;
 d.x-=d.y*bank.z;
 float r=length(d/win.zw);
 if(r>1.0) {return shown;}
 vec3 col=fr_art(art,origin,bank.xy+d*vec2(.24,.29));
 float power=smoothstep(.081,bank.w,shut)*(1.-smoothstep(.36,1.,r));
 return mix(shown,col,power);
}


// Use an undisturbed transverse section from the same lock. Track the
// light and dark sides of the lock along its axis before returning either
// of them to a place where the original ink crossed it.
vec3 fr_bend(sampler2D art,vec4 frame,vec2 p,vec3 col,float phase,vec4 shape,vec4 footprint,vec4 feed) {
 if(p.x<footprint.x-3.1 || p.x>footprint.y+3.1) {return col;}
 float x=p.x-shape.x;
 float line=shape.y+x*x*(shape.z+x*shape.w);
 float dy=p.y-line;
 if(abs(dy)>footprint.z+footprint.w) {return col;}
 float bend=mix(feed.y,feed.z,smoothstep(footprint.x,footprint.y,p.x));
 float centre=feed.x+dy*.125;
 vec3 sample1=fr_art(art,frame,vec2(p.x-bend*(dy+centre),line-centre));
 float edge=fr_interval(p.x,footprint.x,footprint.y,2.38);
 float zone=1.-smoothstep(footprint.z,footprint.z+footprint.w,abs(dy));
 float gain=smoothstep(.031,.143,phase);
 // Extremely narrow samples wholly on the lit forehead can replace the
 // one-pixel dark centre of a stroke even in a 1:1 unfiltered presentation.
 float safety=1.;
 if(feed.w>1.) {
  safety=smoothstep(.68,.86,sample1.r);
 } else if(feed.w>0.) {
  float value=abs(sample1.r-col.r);
  safety=1.-smoothstep(.21,.48,value);
 } else {
  safety=1.-smoothstep(.39,.63,max(sample1.r,col.r));
 }
 return mix(col,sample1,zone*gain*edge*safety*min(1.,abs(feed.w)));
}

void fragment() {
	vec4 texel = texture(TEXTURE,UV);
	vec2 p = cg_sheet.xy+UV*cg_sheet.zw;
	for(int i=0; i<cg_eye_count; i++) {
		float shut = cg_gesture[int(cg_bounds[i].w)].w;
		if(shut>.0001) {
            if(iris_crop.z>0. && iris_crop.w>0.) {
                float fr_clearance=1.;
                texel.rgb=iris_local(TEXTURE,texel.rgb,p,i,shut,fr_clearance);
                if(iris_slot==1085 && i==1) {
                    vec4 region=vec4(1440.56274,1079.62769,954.78136,165.5);
                    vec4 side=vec4(134.08,145.16,110.85,193.97);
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
                if(iris_slot==1084 && i==1) {
                    vec4 atom=vec4(1440.56274,1079.62769,397.78136,129.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(39.94,171.7);
                        slip.y-=slip.x*0.63;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(4.34,5.73))));
                        gate*=smoothstep(0.21,0.496,shut)*0.994;
                        vec2 sample_uv=(vec2(43.87,181.1)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==1085 && i==0) {
                    vec4 atom=vec4(1440.56274,1079.62769,829.78136,88.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(115.67,141.49);
                        slip.y-=slip.x*1.506;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(6.76,15.46))));
                        gate*=smoothstep(0.122,0.426,shut)*0.974;
                        vec2 sample_uv=(vec2(110.22,166.38)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==552 && i==1) {
                    vec4 atom=vec4(1440.56274,1080.,1025.78136,254.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(81.,159.38);
                        slip.y-=slip.x*-0.04;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(10.04,3.47))));
                        gate*=smoothstep(0.098,0.364,shut)*0.96;
                        vec2 sample_uv=(vec2(62.71,148.81)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==1089 && i==1) {
                    vec4 region=vec4(1440.56274,1079.62769,721.78136,185.5);
                    vec4 side=vec4(161.04,113.22,165.62,180.42);
                    vec4 fibre=vec4(0.17,17.03,16.29,0.995);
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
                if(iris_slot==1089 && i==0) {
                    vec4 arc_ref=vec4(1440.56274,1079.62769,506.78136,205.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(39.53,158.,41.63,180.14),vec4(0.,-1.,0.69,-13.8));
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(45.1,165.56,55.27,186.43),vec4(54.32,187.3,-0.03,-6.48));
                }
                if(iris_slot==1095 && i==0) {
                    vec4 arc_ref=vec4(1440.56274,1079.62769,494.78136,69.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(158.43,140.,187.3,194.),vec4(161.1,145.1,1.04,10.8));
                }
                if(iris_slot==578 && i==0) {
                    vec4 arc_ref=vec4(1440.56274,1080.,755.78136,255.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(36.35,167.,67.9,202.),vec4(64.4,197.,-0.11,-11.74));
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(53.15,185.,69.61,203.),vec4(0.,-1.,-0.08,-12.1));
                }
                if(iris_slot==552 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1080.,1025.78136,254.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(158.7,233.,116.2,274.),vec4(0.,-1.,1.22,11.4));
                }
                if(iris_slot==1084 && i==1) {
                    vec4 lf_ref=vec4(1440.56274,1079.62769,410.78136,220.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_side(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec4(94.5,29.3,116.6,67.2),vec4(118.,71.21,1.38,10.2));
                }
                if(iris_slot==1084 && i==0) {
                    vec4 lf_ref=vec4(1440.56274,1079.62769,289.78136,309.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(32.,52.,23.),vec4(60.9,32.85,0.42,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(27.,30.55,26.),vec4(44.,39.5,0.73,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(12.1,30.,33.),vec4(40.94,46.3,0.11,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(13.2,19.,42.),vec4(26.8,52.5,0.04,0.95));
                }
                if(iris_slot==999 && i==0) {
                    vec2 spot=UV*vec2(1440.563,1080.)-vec2(293.781,467.5);
                    if(spot.x>20. && spot.x<80. && spot.y>106. && spot.y<161.) {
                        float z=max(0.,spot.y-101.);
                        float perimeter=mix(33.8+.681*(spot.y-94.)+.00041*(spot.y-94.)*(spot.y-94.),
                                             33.72+.128*z+.00965*z*z,smoothstep(101.,143.,spot.y));
                        float d=spot.x-perimeter;
                        float trace=25.87+.547*(spot.y-112.);
                        float lock=smoothstep(trace-4.7,trace-1.8,spot.x)*(1.-smoothstep(-.98,1.18,d));
                        lock*=smoothstep(106.,118.,spot.y)*(1.-smoothstep(145.,156.,spot.y));
                        vec3 rose=textureLod(TEXTURE,vec2(309.,554.)/vec2(1440.563,1080.),0.).rgb;
                        vec3 contour=textureLod(TEXTURE,vec2(318.,575.)/vec2(1440.563,1080.),0.).rgb;
                        float line=1.-smoothstep(.54,2.21,abs(spot.x-trace));
                        float rim=1.-smoothstep(.245,1.75,abs(d+.78));
                        vec3 strand=mix(rose,contour,max(.93*line,.84*rim));
                        texel.rgb=mix(texel.rgb,strand,lock*smoothstep(.018,.198,shut));
                    }
                }
                if(iris_slot==652 && i<2) {
                    vec2 scale=vec2(1440.563,1080.);
                    vec2 origin=i==0?vec2(405.781,409.5):vec2(592.781,289.5);
                    vec2 spot=UV*scale-origin;
                    float tween=smoothstep(.02,.23,shut);
                    if(i==0) {
                        if(spot.x>8. && spot.x<36. && spot.y>67. && spot.y<132.) {
                            // The eyebrow still crosses the side lock below
                            // the moving tip. Keep both original edges.
                            float span=smoothstep(10.,16.,spot.x)*(1.-smoothstep(26.7,31.7,spot.x));
                            span*=smoothstep(70.,78.,spot.y)*(1.-smoothstep(116.,128.,spot.y));
                            texel.rgb=mix(texel.rgb,textureLod(TEXTURE,UV,0.).rgb,span*tween);
                        }
                        if(spot.x>92. && spot.x<145. && spot.y>11. && spot.y<55.) {
                            // Rejoin the two roots without painting the dark
                            // old open rim as part of the new side lock.
                            float h=clamp(spot.y-17.,0.,37.);
                            float inner_edge=103.3+.722*h-.0016*h*h;
                            float outer_edge=114.0+.345*h-.0005*h*h;
                            float lock=min(spot.x-inner_edge,outer_edge-spot.x);
                            float second=min(spot.x-120.4-.380*h,130.3+.138*h-spot.x);
                            float edge=max(lock,second);
                            vec3 brow=textureLod(TEXTURE,(origin+vec2(109.,17.))/scale,0.).rgb;
                            vec3 temple=textureLod(TEXTURE,(origin+vec2(142.,26.))/scale,0.).rgb;
                            vec3 tint=mix(temple,texel.rgb,smoothstep(.614,.741,texel.g));
                            float rim=1.-smoothstep(.08,2.3,abs(edge));
                            vec3 hair=brow*(1.-.248*rim);
                            vec3 shade=mix(tint,hair,smoothstep(-1.07,.95,edge));
                            float zone=smoothstep(16.,23.,h+17.)*(1.-smoothstep(47.,52.6,spot.y));
                            zone*=smoothstep(97.,105.,spot.x)*(1.-smoothstep(131.2,134.8,spot.x));
                            float under=28.6+19.95*shut+36.*shut*shut;
                            zone*=1.-smoothstep(under-4.2,under+1.25,spot.y);
                            texel.rgb=mix(texel.rgb,shade,zone*tween);
                        }
                    } else if(spot.x>118. && spot.x<168. && spot.y>19. && spot.y<49.) {
                        vec3 skin=textureLod(TEXTURE,(origin+vec2(161.,19.))/scale,0.).rgb;
                        float left=127.2+1.172*(spot.y-23.)-spot.x;
                        float edge=smoothstep(-1.45,.52,left)*(1.-smoothstep(8.7,13.,left));
                        edge*=smoothstep(22.,26.,spot.y)*(1.-smoothstep(33.9,37.1,spot.y));
                        edge*=smoothstep(122.,126.,spot.x)*smoothstep(.316,.482,shut);
                        float w=abs(spot.x-159.9-.109*(spot.y-34.));
                        float inset=1.-smoothstep(1.07,2.67,w);
                        inset*=smoothstep(29.,33.,spot.y)*(1.-smoothstep(43.1,46.6,spot.y));
                        inset*=smoothstep(.515,.708,shut);
                        texel.rgb=mix(texel.rgb,skin,max(inset,edge));
                    }
                }
                 if(iris_slot==188 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.0000000,285.7813570,216.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;

  if(fpos.x>79. && fpos.x<132. && fpos.y>100. && fpos.y<133.) {
   float x=fpos.x-123.;
   float ridge=111.33+.0077*x*x;
   float off=fpos.y-ridge;
   float glaze=fr_interval(off,-1.81,2.5,1.83)*fr_interval(fpos.x,84.9,111.41,2.17);
   vec3 pigment=fr_art(TEXTURE,fref,vec2(fpos.x-.62*(off+6.1),ridge-6.1));
   float ink=1.-smoothstep(.208,.413,max(pigment.g,texel.g));
   texel.rgb=mix(texel.rgb,pigment,ink*glaze*smoothstep(.062,.284,shut));
  }
  if(fpos.x>54. && fpos.x<113. && fpos.y>121. && fpos.y<172.) {
   float zone=fr_interval(fpos.x,61.,110.,3.5);
   zone*=fr_interval(fpos.y,151.-.56*(fpos.x-63.),174.-.61*(fpos.x-63.),2.74);
   vec3 orig=textureLod(TEXTURE,UV,0.).rgb;
   float moved=1.-smoothstep(.004,.183,fr_clearance);
   float stationary=smoothstep(.065,.17,texel.r)*(1.-smoothstep(.25,.39,texel.r));
   texel.rgb=mix(texel.rgb,orig,zone*moved*stationary*(1.-smoothstep(.17,.38,shut)));
  }

 }
                 if(iris_slot==490 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.0000000,342.7813570,0.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(7.2,23.1,35.07),vec4(41.32,66.18,0.42,0.94));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(25.6,39.82,45.1),vec4(51.82,58.8,1.71,0.93));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(33.11,59.41,29.51),vec4(66.8,47.2,2.46,0.91));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(63.5,80.6,27.53),vec4(85.16,41.63,1.05,0.9));
 }
                 if(iris_slot==496 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.0000000,180.7813570,242.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(127.19,95.53,8.21,6.98),vec4(133.75,96.65,0.45,0.387));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(129.97,99.51,6.87,6.23),vec4(134.81,102.78,0.44,0.4));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(80.24,108.73,3.7,3.83),vec4(77.79,98.14,0.46,0.38));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(47.61,134.12,2.58,4.37),vec4(54.19,130.93,0.46,0.36));
 }
 if(iris_slot==496 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.0000000,317.7813570,178.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut,vec3(100.16,105.84,78.88),vec4(109.74,94.02,0.62,0.93));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(111.04,95.47,3.67,5.28),vec4(102.1,87.91,0.38,0.38));
 }
                 if(iris_slot==498 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.0000000,355.7813570,147.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut,vec3(52.42,61.14,111.62),vec4(65.99,142.71,0.7,0.91));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut,vec3(99.0,105.47,99.12),vec4(109.95,120.91,0.45,0.94));
  texel.rgb=fr_temple(TEXTURE,fref,fpos,texel.rgb,shut,vec4(118.5,85.1,144.81,139.2),vec4(117.55,85.06,0.6,12.42));
 }
                 if(iris_slot==534 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.0000000,207.7813570,275.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(81.85,103.8,96.71),vec4(125.76,128.44,0.4,0.94));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(40.2,56.48,104.13),vec4(75.13,140.8,1.34,0.93));
 }
                 if(iris_slot==618 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.0000000,511.7813570,44.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;

  if(fpos.x>38. && fpos.x<218. && fpos.y>120. && fpos.y<204.) {
   float x=fpos.x-183.;
   float ridge=139.35+.00263*x*x;
   float dy=fpos.y-ridge;
   float tape=fr_interval(dy,-2.29,2.26,2.1)*fr_interval(fpos.x,51.2,213.95,3.26);
   float tangent=.16+.387*(1.-smoothstep(62.,149.,fpos.x));
   vec3 pigment=fr_art(TEXTURE,fref,vec2(fpos.x-tangent*(dy+5.17),ridge-5.17));
   float fibre=1.-smoothstep(.39,.64,max(texel.r,pigment.r));
   texel.rgb=mix(texel.rgb,pigment,tape*fibre*smoothstep(.014,.181,shut));
  }

  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(90.1,108.6,124.02),vec4(113.17,171.47,0.53,0.92));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(126.19,142.54,122.51),vec4(141.95,164.58,0.61,0.94));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(152.27,186.02,122.19),vec4(180.44,175.23,1.36,0.95));
 }
 if(iris_slot==618 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.0000000,286.7813570,183.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;

  if(fpos.x>62. && fpos.x<144. && fpos.y>105. && fpos.y<155.) {
   float x=fpos.x-132.;
   float ridge=122.61-.086*x+.00445*x*x;
   float err=fpos.y-ridge;
   float a=fr_interval(err,-4.26,5.38,3.93)*fr_interval(fpos.x,70.17,104.5,5.12);
   vec3 light=fr_art(TEXTURE,fref,vec2(fpos.x,ridge-8.2));
   vec3 down=mix(vec3(1.,.843,.739),vec3(1.,.881,.787),smoothstep(70.,108.,fpos.x));
   vec3 gradual=mix(light,down,smoothstep(-7.92,8.44,err));
   a*=smoothstep(.816,.929,texel.r)*smoothstep(.711,.856,texel.g);
   texel.rgb=mix(texel.rgb,gradual,a*smoothstep(.12,.411,shut));
  }

 }
                 if(iris_slot==654 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.0000000,603.7813570,288.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;

  if(fpos.x>99. && fpos.x<184. && fpos.y>120. && fpos.y<180.) {
   float dx=fpos.x-130.;
   float level=fpos.y-(142.66+.0046*dx*dx);
   float zone=fr_interval(level,-8.94,8.79,6.17);
   zone*=fr_interval(fpos.x,103.6,iris_slot==654?171.4:178.3,3.71);
   vec3 high=fr_art(TEXTURE,fref,vec2(min(fpos.x,174.),126.5));
   vec3 down=mix(vec3(.997,.893,.865),vec3(.997,.964,.932),smoothstep(102.,141.,fpos.x));
   float z=smoothstep(-10.23,13.16,level);
   vec3 ramp=mix(high,down,z);
   float colour=smoothstep(.68,.92,texel.r);
   float late=smoothstep(.236,.503,shut);
   texel.rgb=mix(texel.rgb,ramp,zone*colour*late);
  }

  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut,vec3(62.44,83.13,124.0),vec4(72.43,179.48,-1.06,0.97));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut,vec3(96.51,102.12,125.0),vec4(101.8,163.6,-1.18,0.97));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut,vec3(189.31,192.17,121.0),vec4(165.4,161.65,0.78,0.99));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut,vec3(196.22,206.84,123.0),vec4(169.06,174.37,0.6,0.96));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(56.87,173.31,4.37,8.75),vec4(55.83,147.37,-0.52,0.432));
 }
                 if(iris_slot==656 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.0000000,603.7813570,275.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;

  if(fpos.x>99. && fpos.x<184. && fpos.y>120. && fpos.y<180.) {
   float dx=fpos.x-130.;
   float level=fpos.y-(142.66+.0046*dx*dx);
   float zone=fr_interval(level,-8.94,8.79,6.17);
   zone*=fr_interval(fpos.x,103.6,iris_slot==654?171.4:178.3,3.71);
   vec3 high=fr_art(TEXTURE,fref,vec2(min(fpos.x,174.),126.5));
   vec3 down=mix(vec3(.997,.893,.865),vec3(.997,.964,.932),smoothstep(102.,141.,fpos.x));
   float z=smoothstep(-10.23,13.16,level);
   vec3 ramp=mix(high,down,z);
   float colour=smoothstep(.68,.92,texel.r);
   float late=smoothstep(.236,.503,shut);
   texel.rgb=mix(texel.rgb,ramp,zone*colour*late);
  }

  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut,vec3(61.73,83.57,130.0),vec4(73.71,179.34,-1.53,0.95));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut,vec3(96.47,102.84,125.0),vec4(100.73,164.7,-0.87,0.98));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(172.68,154.64,9.38,7.52),vec4(161.27,130.47,0.53,0.385));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut,vec3(190.2,195.47,130.24),vec4(168.61,166.89,0.73,0.94));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut,vec3(198.26,209.84,129.0),vec4(173.16,181.03,0.84,0.98));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(190.47,179.67,4.46,7.43),vec4(186.67,147.72,-0.12,0.415));
 }
                 if(iris_slot==672 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.0000000,810.7813570,233.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;

  if(fpos.x>58. && fpos.x<142. && fpos.y>82. && fpos.y<129.) {
   float x=fpos.x-60.;
   float ridge=89.99+.00227*x*x+.0000352*x*x*x;
   float slope=.00454*x+.0001056*x*x;
   float d=fpos.y-ridge;
   float gap=fr_interval(d,-1.67,2.18+2.49*smoothstep(109.,123.,fpos.x),1.58)*fr_interval(fpos.x,60.95,132.56,1.99);
   // Two genuine hair outlines are narrower than the fold and nearly
   // vertical. Do not use a sample across either line.
   float first=fr_interval(fpos.x,83.98+.2*(fpos.y-92.),89.72,.87);
   float second=fr_interval(fpos.x,107.16+.4*(fpos.y-92.),110.01+.21*(fpos.y-92.),.81);
   float shade=1.-max(first,second);
   vec2 bank=vec2(fpos.x+.088*slope,ridge-4.46);
   vec3 col=fr_art(TEXTURE,fref,bank);
   vec3 high=fr_art(TEXTURE,fref,vec2(74.1,85.2));
   col=mix(high,col,smoothstep(.73,.96,col.g));
   float after=smoothstep(.068,.213,shut);
   texel.rgb=mix(texel.rgb,col,gap*shade*after);
  }

 }
 if(iris_slot==672 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.0000000,981.7813570,254.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;

  // A separate short stroke is visible between the forward locks.
  if(fpos.x>45. && fpos.x<99. && fpos.y>108. && fpos.y<127.) {
   float dx=fpos.x-69.;
   float ridge=115.32+.00604*dx*dx;
   float off=fpos.y-ridge;
   float strip=fr_interval(off,-1.91,1.65,1.58)*fr_interval(fpos.x,51.,94.44,2.03);
   vec3 prior=fr_art(TEXTURE,fref,vec2(fpos.x+.81*(off+4.79),ridge-4.79));
   float strand=1.-smoothstep(.185,.41,min(prior.g,texel.g));
   vec3 face=mix(vec3(.982,.862,.839),vec3(.996,.897,.874),smoothstep(50.,90.,fpos.x));
   vec3 lift=mix(face,prior,strand);
   float sup=strip*smoothstep(.049,.207,shut);
   texel.rgb=mix(texel.rgb,lift,sup);
  }

 }
                 if(iris_slot==992 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.0000000,1002.7813570,239.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;

  if(fpos.x>110. && fpos.x<175. && fpos.y>149. && fpos.y<216.) {
   // A reflected white line separates the ochre side lock and its ink.
   // The naturally drawn diagonal continues under the moving corner.
   float y=fpos.y;
   float edge=130.35-.818*(y-194.);
   float d=fpos.x-edge;
   float cap=smoothstep(-1.1,1.03,d)*smoothstep(176.3,185.8,y);
   float contact=smoothstep(182.6,188.39,y)*(1.-smoothstep(192.04,196.28,y));
   float inside=1.-smoothstep(4.91,7.4,d);
   vec3 adjacent=fr_art(TEXTURE,fref,vec2(127.28+d,197.76));
   vec3 raw=textureLod(TEXTURE,UV,0.).rgb;
   vec3 panel=mix(raw,adjacent,inside*contact);
   texel.rgb=mix(texel.rgb,panel,cap*mix(smoothstep(.092,.36,shut),1.,smoothstep(4.8,7.,d)));
   // Continue the actual temple edge upwards. A shorter painted pen
   // stroke used to remain in the lit gap next to this hair.
   float tangent=145.13+.123*(y-165.);
   float band=fr_interval(fpos.x,138.24,tangent,1.6)*fr_interval(y,153.79,179.68,2.87);
   vec3 warm=mix(vec3(.923,.825,.758),vec3(.902,.786,.72),smoothstep(tangent-3.,tangent+.34,fpos.x));
   band*=fr_clearance*smoothstep(.141,.438,shut);
   texel.rgb=mix(texel.rgb,warm,band);
  }

 }
 if(iris_slot==992 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.0000000,859.7813570,140.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;

  if(fpos.x>104. && fpos.x<138. && fpos.y>119. && fpos.y<158.) {
   float x=fpos.x-75.;
   float ridge=120.61+.00723*x*x+.0000156*x*x*x;
   float dist=fpos.y-ridge;
   float reach=fr_interval(fpos.x,108.67,133.1,3.93)*fr_interval(dist,-3.12,4.86,3.31);
   vec3 daylight=fr_art(TEXTURE,fref,vec2(fpos.x,ridge-6.63));
   vec3 peach=mix(vec3(1.,.905,.846),vec3(.999,.939,.855),smoothstep(107.,129.,fpos.x));
   vec3 tone=mix(daylight,peach,smoothstep(-6.68,5.91,dist));
   reach*=smoothstep(.81,.94,daylight.g)*smoothstep(.779,.921,texel.g);
   texel.rgb=mix(texel.rgb,tone,reach*smoothstep(.091,.31,shut));
  }

 }
                 if(iris_slot==1079 && i==0) {
  vec4 fref=vec4(1440.5627441,1079.6276900,432.7813570,91.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(31.69,54.62,151.0),vec4(65.3,201.46,1.36,0.96));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(55.49,73.93,130.0),vec4(84.24,168.97,1.32,0.97));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(99.44,111.07,124.72),vec4(110.48,155.41,0.83,0.98));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(114.68,119.48,123.8),vec4(119.31,151.6,1.02,0.99));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(126.92,143.58,137.1),vec4(129.26,182.8,2.34,0.94));
 }
                 if(iris_slot==1090 && i==1) {
  vec4 fref=vec4(1440.5627441,1079.6276900,226.7813570,81.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(32.3,61.42,99.0),vec4(68.48,131.27,0.16,0.91));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(61.64,79.33,95.2),vec4(85.31,120.04,0.46,0.94));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(87.1,90.04,98.8),vec4(95.2,112.1,0.36,0.97));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(93.7,97.7,99.8),vec4(101.4,110.48,0.35,0.96));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance),vec3(97.52,106.3,94.5),vec4(113.56,115.8,-0.21,0.97));
  texel.rgb=fr_temple(TEXTURE,fref,fpos,texel.rgb,shut,vec4(101.24,93.84,123.04,146.6),vec4(113.55,126.0,0.38,10.1));
  texel.rgb=fr_temple(TEXTURE,fref,fpos,texel.rgb,shut,vec4(118.53,135.9,130.68,166.9),vec4(124.39,153.8,-0.17,5.8));
 }
                 if(iris_slot==1094 && i==0) {
  vec4 fref=vec4(1440.5627441,1079.6276900,302.7813570,241.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(113.47,112.31,6.97,11.34),vec4(119.36,94.44,0.51,0.39));
 }
 if(iris_slot==1094 && i==3) {
  vec4 fref=vec4(1440.5627441,1079.6276900,1146.7813570,175.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;

  if(fpos.x>46. && fpos.x<122.5 && fpos.y>85. && fpos.y<134.) {
   float u=fpos.x-67.;
   float ridge=95.67+.078*u+.0093*u*u;
   float band=fr_interval(fpos.y-ridge,-2.3,4.3,4.8);
   float support=fr_interval(fpos.x,52.5,118.,5.8);
   float strength=band*support*smoothstep(.156,.449,shut);
   strength*=smoothstep(.75,.945,texel.r)*smoothstep(.715,.95,texel.g);
   vec3 face=mix(vec3(.982,.894,.787),vec3(.995,.846,.731),smoothstep(75.,123.,fpos.x));
   texel.rgb=mix(texel.rgb,face,strength);
  }

  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut,vec3(60.9,72.3,84.6),vec4(40.79,99.66,1.36,0.98));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(99.32,104.47,5.47,6.33),vec4(100.7,94.24,0.51,0.44));
 }
                 if(iris_slot==185 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(768.1,291.64,0.0072,-1.1e-05),vec4(701.41,773.4,2.5,2.11),vec4(5.67,0.61,0.39,0.929));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.136,.324,shut),vec3(702.63,714.53,306.51),vec4(709.95,351.37,1.58,0.947));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.136,.324,shut),vec3(717.36,723.44,292.41),vec4(719.62,321.56,1.45,0.918));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.136,.324,shut),vec3(724.86,731.46,286.61),vec4(728.57,313.27,1.85,0.921));
 }
                 if(iris_slot==188 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
 if(fpos.x>588. && fpos.x<682. && fpos.y>315. && fpos.y<386.) {
  float v=fpos.y-330.;
  float x=fpos.x-649.52;
  float d=fpos.y-(327.38+.00728*x*x-.000012*x*x*x);
  float zone=fr_interval(d,-2.21,2.86,2.11)*fr_interval(fpos.x,596.3,676.,2.31);
  float warm=smoothstep(.579,.816,texel.r);
  vec3 skin=mix(vec3(.992,.745,.642),vec3(.95,.734,.656),smoothstep(610.,660.,fpos.x));
  float outer=fr_interval(fpos.x,661.2+.29*v,677.45+.25*v,2.4)*fr_interval(fpos.y,327.24,355.02,3.42);
  outer*=smoothstep(.09,.355,shut);
  texel.rgb=mix(texel.rgb,skin,max(outer,warm*zone*smoothstep(.06,.24,shut)));
  float d1=fr_interval(fpos.x,606.+.758*(v+1.),637.8-.075*v,1.73);
  float d2=fr_interval(fpos.x,650.42+.52*v,658.29+.43*v,1.31);
  float area=fr_interval(d,-2.18,3.4,1.87)*max(d1,d2);
  vec3 head=fr_art(TEXTURE,fref,vec2(621.78+.3*(fpos.x-628.),319.56));
  texel.rgb=mix(texel.rgb,head,area*smoothstep(.021,.139,shut)*(1.-smoothstep(.26,.57,texel.r)));
 }

  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.083,.316,shut),vec3(580.57,588.89,341.41),vec4(596.74,394.05,2.11,0.98));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.083,.316,shut),vec3(614.25,637.36,331.65),vec4(634.84,364.29,1.67,0.98));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.083,.316,shut),vec3(649.74,658.25,330.81),vec4(661.84,344.05,0.29,0.988));
  
  if(fpos.y>316.140000 && fpos.y<366.210000) {
   float t=clamp((fpos.y-316.140000)/50.070000,0.,1.);
   vec2 q=mix(vec2(592.470000,631.420000),vec2(634.110000),t)+4.*t*(1.-t)*vec2(-0.430514,5.964386);
   float a=fr_interval(fpos.x,q.x,q.y,1.210000)*smoothstep(.0,.172,t)*(1.-smoothstep(.983,1.,t));
   if(a>.0003) {
    float m=clamp((fpos.x-q.x)/max(.14,q.y-q.x),.0,1.);
    float x=mix(593.000000,630.890000,m);
    vec3 shade=fr_art(TEXTURE,fref,vec2(x,316.140000));
    float rim=(1.-smoothstep(.01,1.92,min(q.y-fpos.x,fpos.x-q.x)))*smoothstep(.22,.47,t);
    shade*=1.-rim*.156;
    float use_it=smoothstep(.027,.18,shut)*max(1.-smoothstep(.249,.642,t),smoothstep(.096,.393,shut));
    texel.rgb=mix(texel.rgb,shade,0.992000*a*use_it);
   }
  }
  
  if(fpos.y>316.130000 && fpos.y<344.850000) {
   float t=clamp((fpos.y-316.130000)/28.720000,0.,1.);
   vec2 q=mix(vec2(642.080000,653.580000),vec2(660.830000),t)+4.*t*(1.-t)*vec2(-0.454680,0.944395);
   float a=fr_interval(fpos.x,q.x,q.y,1.210000)*smoothstep(.0,.172,t)*(1.-smoothstep(.983,1.,t));
   if(a>.0003) {
    float m=clamp((fpos.x-q.x)/max(.14,q.y-q.x),.0,1.);
    float x=mix(642.610000,653.050000,m);
    vec3 shade=fr_art(TEXTURE,fref,vec2(x,316.130000));
    float rim=(1.-smoothstep(.01,1.92,min(q.y-fpos.x,fpos.x-q.x)))*smoothstep(.22,.47,t);
    shade*=1.-rim*.156;
    float use_it=smoothstep(.025,.184,shut);
    texel.rgb=mix(texel.rgb,shade,0.992000*a*use_it);
   }
  }
  
 if(fpos.x>631. && fpos.x<657. && fpos.y>318. && fpos.y<337.) {
  float v=fpos.y-327.;
  float l=637.57+.413*v;
  float r=647.39+.616*v;
  float area=fr_interval(fpos.x,l,r,1.46)*(1.-smoothstep(1.91,4.21,abs(v+.033*(fpos.x-639.))));
  float along=clamp((fpos.x-l)/(r-l),0.,1.);
  vec3 tone=fr_art(TEXTURE,fref,vec2(637.53+4.57*along,321.51));
  texel.rgb=mix(texel.rgb,tone,area*smoothstep(.033,.145,shut));
 }

 }
 if(iris_slot==188 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(796.37,256.49,0.00704,3e-06),vec4(756.9,825.6,1.92,1.91),vec4(6.05,0.216,0.103,0.99));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.062,.294,shut),vec3(752.67,758.41,253.48),vec4(759.82,288.4,0.83,0.986));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.062,.294,shut),vec3(767.16,790.93,253.41),vec4(783.61,281.57,0.82,0.99));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.062,.294,shut),vec3(802.53,811.77,253.53),vec4(809.01,273.87,0.81,0.963));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(756.46,292.87,3.73,4.81),vec4(765.46,308.84,0.238,0.372));
 }
                 if(iris_slot==490 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(fr_clearance,shut)*smoothstep(.085,.329,shut),vec3(535.6,546.23,111.82),vec4(568.22,128.41,0.88,0.942));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(fr_clearance,shut)*smoothstep(.085,.329,shut),vec3(552.31,563.31,111.86),vec4(583.87,122.29,0.32,0.928));
 }
 if(iris_slot==490 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(fr_clearance,shut)*smoothstep(.091,.324,shut),vec3(611.43,633.71,20.27),vec4(648.75,47.18,0.53,0.928));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(fr_clearance,shut)*smoothstep(.091,.324,shut),vec3(642.86,657.75,26.76),vec4(665.41,38.63,-0.13,0.961));
  
 if(fpos.x>636. && fpos.x<665. && fpos.y>25. && fpos.y<46.) {
  float h=fpos.y-28.;
  float span=fr_interval(fpos.x,645.04+1.29*h,661.92+.58*h,1.18);
  vec3 tone=fr_art(TEXTURE,fref,vec2(clamp(fpos.x-.83*h,648.38,659.39),27.91));
  texel.rgb=mix(texel.rgb,tone,span*fr_interval(fpos.y,30.87,37.3,1.55)*smoothstep(.133,.472,shut));
 }

 }
                 if(iris_slot==496 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
 if(fpos.x>507. && fpos.x<552. && fpos.y>317. && fpos.y<352.) {
  float x=fpos.x-547.;
  float dy=fpos.y-(329.26+.00745*x*x);
  float shade=fr_interval(fpos.x,514.61,546.48,2.04)*fr_interval(dy,-1.6,1.88,1.68);
  vec3 body=vec3(1.,.956,.833);
  float held=smoothstep(.731,.92,texel.r);
  float angle=fr_interval(fpos.x,538.57,549.1,1.74)*fr_interval(fpos.y,336.35,345.32,1.91);
  angle*=smoothstep(.092,.267,shut);
  texel.rgb=mix(texel.rgb,body,max(angle,held*shade*smoothstep(.074,.28,shut)));
 }

 }
 if(iris_slot==496 && i==3) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.086,.298,shut),vec3(1167.78,1181.58,166.37),vec4(1179.73,193.7,-0.21,0.98));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.086,.298,shut),vec3(1190.48,1202.18,162.34),vec4(1205.34,182.74,-0.51,0.958));
 }
                 if(iris_slot==498 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
 if(fpos.x>705. && fpos.x<755. && fpos.y>227. && fpos.y<305.) {
  float t=fpos.y-248.;
  float edge=718.89+.5481*t-.00186*t*t;
  float mask=smoothstep(edge-1.11,edge+1.09,fpos.x);
  vec3 raw=textureLod(TEXTURE,UV,0.).rgb;
  float blue=smoothstep(.074,.131,raw.b-raw.r);
  vec3 tone=fr_art(TEXTURE,fref,vec2(724.48+.65*(fpos.x-edge),248.96));
  vec3 lock=mix(tone,raw,blue);
  mask*=fr_interval(fpos.y,244.46,293.15,4.03);
  texel.rgb=mix(texel.rgb,lock,mask*smoothstep(.011,.181,shut));
 }

 }
                 if(iris_slot==534 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
 if(fpos.x>452. && fpos.x<524. && fpos.y>444. && fpos.y<496.) {
  float across=fpos.x-fpos.y-.007*(fpos.y-462.);
  float u=fr_interval(across,6.47,28.95,1.41)*fr_interval(fpos.y,450.97,486.72,4.78);
  vec3 raw=textureLod(TEXTURE,UV,0.).rgb;
  float cut=smoothstep(8.89,12.21,across)*smoothstep(451.32,460.17,fpos.y);
  float line=484.37+.147*(fpos.y-468.);
  vec3 under=fr_art(TEXTURE,fref,vec2(line+across+.31,line));
  // The pale reflection and the dark edge are independent of the lash.
  vec3 paint=mix(raw,under,cut);
  texel.rgb=mix(texel.rgb,paint,u*smoothstep(.006,.116,shut));
 }
 if(fpos.x>506. && fpos.x<585. && fpos.y>357. && fpos.y<414.) {
  float v=fpos.y-380.;
  float lower=518.64+1.61*v+.01442*v*v;
  float higher=556.87+1.03*v-.00573*v*v;
  float t=clamp((fpos.x-lower)/max(.31,higher-lower),0.,1.);
  float pigment_x=487.42+49.39*t;
  vec3 tone=fr_art(TEXTURE,fref,vec2(pigment_x,355.66));
  float border=1.-smoothstep(.17,1.92,min(fpos.x-lower,higher-fpos.x));
  tone*=1.-.254*border;
  float brow=375.11-.454*(fpos.x-525.);
  float cleared=smoothstep(.33,.75,fr_clearance);
  float visible=smoothstep(.052,.215,shut);
  visible*=max(cleared,smoothstep(.234,.477,shut));
  float full=visible*smoothstep(brow+2.6,brow+8.3,fpos.y);
  full*=smoothstep(376.44,382.6,fpos.y)*(1.-smoothstep(408.1,410.74,fpos.y));
  float taper=fr_interval(fpos.x,lower,higher,1.12);
  texel.rgb=mix(texel.rgb,tone,taper*full);
 }

  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(569.48,379.71,4.4,2.11),vec4(565.98,373.83,0.14,0.271));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(573.67,387.17,4.17,3.43),vec4(578.37,395.54,0.44,0.344));
  
 if(fpos.x>489. && fpos.x<517. && fpos.y>371. && fpos.y<403.) {
  float u=fpos.x-500.;
  float brow=386.52-.572*u+.0033*u*u;
  float height=1.-smoothstep(2.71,4.32,abs(fpos.y-brow));
  float keep=height*fr_interval(fpos.x,493.08,512.48,3.11);
  texel.rgb=mix(texel.rgb,textureLod(TEXTURE,UV,0.).rgb,keep);
 }
 if(fpos.x>553. && fpos.x<585. && fpos.y>370. && fpos.y<403.) {
  float u=fpos.y-380.;
  float l=557.51+1.034*u-.00573*u*u;
  float r=570.26+.77*u-.00381*u*u;
  float face=fr_interval(fpos.x,l,r,1.33)*fr_interval(fpos.y,374.8,396.98,3.45);
  float t=clamp((fpos.x-l)/max(.1,r-l),0.,1.);
  vec3 rose=fr_art(TEXTURE,fref,vec2(556.51,374.06));
  vec3 light=fr_art(TEXTURE,fref,vec2(569.11,382.44));
  vec3 soft=mix(rose,light,smoothstep(374.5,385.7,fpos.y-.71*t));
  vec3 edge=fr_art(TEXTURE,fref,vec2(575.19,382.47));
  soft=mix(soft,edge,.35*smoothstep(.69,.99,t));
  texel.rgb=mix(texel.rgb,soft,face*smoothstep(.023,.191,shut));
 }

 }
 if(iris_slot==534 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
 if(fpos.x>641. && fpos.x<702. && fpos.y>257. && fpos.y<303.) {
  float x=fpos.x-687.57;
  float d=fpos.y-(265.93+.01129*x*x-.000054*x*x*x);
  float zone=fr_interval(d,-2.41,2.2,2.71)*fr_interval(fpos.x,646.62,697.18,2.56);
  vec3 source=fr_art(TEXTURE,fref,vec2(677.12+.19*x,259.3+.105*d));
  vec3 warm=mix(vec3(.998,.943,.839),vec3(.998,.827,.727),smoothstep(675.,695.,fpos.x));
  vec3 light=mix(source,warm,smoothstep(-3.59,4.91,d));
  float skin=smoothstep(.65,.841,texel.r);
  float protect=smoothstep(658.41,662.58,fpos.x)+(1.-smoothstep(649.,651.03,fpos.x));
  texel.rgb=mix(texel.rgb,light,skin*min(1.,protect)*zone*smoothstep(.059,.201,shut));
 }

  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.077,.33,shut),vec3(648.6,654.36,265.8),vec4(663.92,289.69,0.194,0.963));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.077,.33,shut),vec3(630.42,635.98,274.49),vec4(646.69,304.68,0.265,0.916));
 }
                 if(iris_slot==618 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(613.2,419.75,3.97,4.89),vec4(618.21,422.06,0.014,0.592));
  
 if(fpos.x>646. && fpos.x<672. && fpos.y>297. && fpos.y<308.) {
  float x=fpos.x-664.41;
  float track=302.03+.00968*x*x;
  float reach=1.-smoothstep(1.41,3.12,abs(fpos.y-track));
  float edge=fr_interval(fpos.x,649.78,668.24,1.58);
  float turn=mix(.589,.733,smoothstep(651.4,663.8,fpos.x));
  float along=297.43+(fpos.y-track)*.28;
  vec3 top=fr_art(TEXTURE,fref,vec2(fpos.x-turn*(fpos.y-along),along));
  float gap=smoothstep(.481,.702,texel.r)*smoothstep(.568,.867,top.r);
  texel.rgb=mix(texel.rgb,top,reach*edge*gap*smoothstep(.016,.128,shut));
 }

 }
 if(iris_slot==618 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
 if(fpos.x>781. && fpos.x<992. && fpos.y>172. && fpos.y<254.) {
  float x=fpos.x-928.1;
  float d=fpos.y-(182.79+.00251*x*x-.0000011*x*x*x);
  float band=fr_interval(d,-2.04,2.21,2.07)*fr_interval(fpos.x,787.78,955.78,3.23);
  float width=smoothstep(.051,.156,shut)*band;
  float u=clamp((fpos.x-804.)/161.,0.,1.);
  float slope=.651-.42*u;
  vec3 native=fr_art(TEXTURE,fref,vec2(fpos.x-slope*(d+6.7),fpos.y-d-6.7));
  vec3 peach=mix(vec3(.998,.913,.797),vec3(.999,.841,.728),u);
  float fibre=1.-smoothstep(.29,.63,max(texel.r,native.r));
  float face=smoothstep(.673,.874,texel.r);
  float visible=max(face,fibre);
  texel.rgb=mix(texel.rgb,mix(peach,native,fibre),visible*width);
  // The dark line in the first two strands is a continuation of the
  // painted fold across the lock. Recover the lock's own pencil edges.
  float top=fr_interval(d,2.91,7.52,2.09)*fr_interval(fpos.x,795.93,848.23,3.51);
  texel.rgb=mix(texel.rgb,native,top*fibre*smoothstep(.003,.169,shut));
  float v=fpos.y-178.;
  float temporal=953.04+.35*v+.00391*v*v;
  float axis=fr_interval(fpos.x,temporal,993.,1.48)*fr_interval(fpos.y,178.5,234.33,5.89);
  float inward=fpos.x-temporal;
  vec3 lock=fr_art(TEXTURE,fref,vec2(951.79+min(31.,inward),174.52));
  float scale=smoothstep(.019,.178,shut)*smoothstep(-.08,2.98,inward);
  float shade=1.-smoothstep(.009,.079,texel.g-texel.r);
  texel.rgb=mix(texel.rgb,lock,axis*scale*shade);
 }

  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance)*smoothstep(.051,.323,shut),vec3(797.82,830.28,187.91),vec4(840.41,235.78,1.61,0.968));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance)*smoothstep(.051,.323,shut),vec3(846.61,862.33,183.76),vec4(864.44,218.23,1.4,0.943));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance)*smoothstep(.051,.323,shut),vec3(875.41,893.33,175.52),vec4(894.71,211.55,1.94,0.957));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance)*smoothstep(.051,.323,shut),vec3(902.51,936.27,173.28),vec4(933.92,218.88,1.53,0.96));
  
  if(fpos.x>831.79000 && fpos.x<851.34000) {
   vec2 v=vec2(836.52,202.76);
   vec2 w=vec2(846.61,198.76)-v;
   float t=clamp(dot(fpos-v,w)/dot(w,w),.0,1.);
   vec2 q=v+w*t+vec2(0.,-0.140000)*4.*t*(1.-t);
   float reach=1.-smoothstep(0.684600,2.750000,length(fpos-q));
   vec3 pigment=mix(vec3(255.0,239.0,221.0),vec3(255.0,239.0,218.0),t)/255.;
   float gate=smoothstep(0.03000,0.17800,shut)*reach*(smoothstep(.692,.877,texel.r));
   texel.rgb=mix(texel.rgb,pigment,gate);
  }
  
  if(fpos.x>861.86000 && fpos.x<882.16000) {
   vec2 v=vec2(866.71,191.93);
   vec2 w=vec2(877.31,188.61)-v;
   float t=clamp(dot(fpos-v,w)/dot(w,w),.0,1.);
   vec2 q=v+w*t+vec2(0.,-0.310000)*4.*t*(1.-t);
   float reach=1.-smoothstep(0.735000,2.870000,length(fpos-q));
   vec3 pigment=mix(vec3(255.0,228.0,208.0),vec3(255.0,225.0,208.0),t)/255.;
   float gate=smoothstep(0.04100,0.17300,shut)*reach*(smoothstep(.667,.86,texel.r));
   texel.rgb=mix(texel.rgb,pigment,gate);
  }
  
  if(fpos.x>891.04000 && fpos.x<909.50000) {
   vec2 v=vec2(895.77,185.8);
   vec2 w=vec2(904.77,184.37)-v;
   float t=clamp(dot(fpos-v,w)/dot(w,w),.0,1.);
   vec2 q=v+w*t+vec2(0.,-0.180000)*4.*t*(1.-t);
   float reach=1.-smoothstep(0.684600,2.750000,length(fpos-q));
   vec3 pigment=mix(vec3(255.0,221.0,202.0),vec3(255.0,218.0,201.0),t)/255.;
   float gate=smoothstep(0.04400,0.15800,shut)*reach*(smoothstep(.69,.861,texel.r));
   texel.rgb=mix(texel.rgb,pigment,gate);
  }
  
  if(fpos.y>196.180000 && fpos.y<247.710000) {
   float t=clamp((fpos.y-196.180000)/51.530000,0.,1.);
   vec2 q=mix(vec2(760.840000,796.840000),vec2(817.430000),t)+4.*t*(1.-t)*vec2(-7.795227,2.349767);
   float a=fr_interval(fpos.x,q.x,q.y,1.020000)*smoothstep(.0,.172,t)*(1.-smoothstep(.983,1.,t));
   if(a>.0003) {
    float m=clamp((fpos.x-q.x)/max(.14,q.y-q.x),.0,1.);
    float x=mix(761.370000,796.310000,m);
    vec3 shade=fr_art(TEXTURE,fref,vec2(x,196.180000));
    float rim=(1.-smoothstep(.01,1.92,min(q.y-fpos.x,fpos.x-q.x)))*smoothstep(.22,.47,t);
    shade*=1.-rim*.156;
    float use_it=smoothstep(.043,.282,shut)*max(fr_clearance,smoothstep(.382,.732,shut));
    texel.rgb=mix(texel.rgb,shade,0.916000*a*use_it);
   }
  }
  
 if(fpos.x>969. && fpos.x<1003. && fpos.y>187. && fpos.y<238.) {
  float t=fpos.y-178.;
  float axis=969.92+.341*t-.00169*t*t;
  float side=fr_interval(fpos.x-axis,-2.19,7.81,2.64)*fr_interval(fpos.y,194.66,228.93,5.31);
  vec3 tone=fr_art(TEXTURE,fref,vec2(968.26+fpos.x-axis,175.13));
  texel.rgb=mix(texel.rgb,tone,side*smoothstep(.021,.161,shut));
 }

  
 if(fpos.x>977. && fpos.x<1003. && fpos.y>198. && fpos.y<226.) {
  float d=fpos.y-214.;
  float dx=fpos.x-994.4-.287*d;
  float area=fr_interval(dx,-6.53,4.41,1.21)*fr_interval(fpos.y,205.8,220.06,2.19);
  float done=smoothstep(.012,.146,shut)*(1.-smoothstep(.326,.501,shut));
  float u=fpos.x-.223*d;
  vec3 top=fr_art(TEXTURE,fref,vec2(u-3.54,197.85));
  vec3 foot=fr_art(TEXTURE,fref,vec2(u+2.23,224.47));
  vec3 at=mix(top,foot,smoothstep(197.85,224.47,fpos.y));
  float join=fr_interval(dx,-4.61,3.68,2.09)*fr_interval(d,-3.08,4.38,2.33);
  float warm=smoothstep(.006,.061,texel.r-texel.b);
  texel.rgb=mix(texel.rgb,at,max(join,warm*area)*done);
 }
 if(fpos.x>801. && fpos.x<827. && fpos.y>203. && fpos.y<227.) {
  float d=fpos.y-216.12+.67*(fpos.x-811.73);
  float area=fr_interval(fpos.x,807.8,816.58,2.04)*fr_interval(d,-1.21,1.56,1.13);
  float pink=smoothstep(.17,.32,texel.r-texel.g);
  vec3 tint=fr_art(TEXTURE,fref,vec2(810.28+.25*(fpos.x-812.),211.9));
  texel.rgb=mix(texel.rgb,tint,area*pink*smoothstep(.011,.121,shut));
 }
 if(fpos.x>858. && fpos.x<912. && fpos.y>178. && fpos.y<199.) {
  float z=fpos.x-904.02;
  float off=fpos.y-185.62+.092*z-.0024*z*z;
  float left=fr_interval(fpos.x,867.01,876.47,2.78);
  float right=fr_interval(fpos.x,902.48,906.2,1.23);
  float line=fr_interval(off,-1.52,1.47,1.24);
  float red=smoothstep(.173,.29,texel.r-texel.g);
  vec3 warm=fr_art(TEXTURE,fref,vec2(mix(872.92,903.45,right),mix(186.49,181.38,right)));
  texel.rgb=mix(texel.rgb,warm,red*line*(left+right)*smoothstep(.012,.14,shut));
 }

 }
                 if(iris_slot==652 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
  if(fpos.x>685. && fpos.x<754. && fpos.y>411. && fpos.y<478.) {
   float x=fpos.x-768.;
   float off=fpos.y-(419.22+.00608*x*x-.0000034*x*x*x);
   float span=fr_interval(fpos.x,689.3,746.7,3.9)*fr_interval(off,-2.1,3.4,3.1);
   vec3 skin=fr_art(TEXTURE,fref,vec2(713.42+.22*(fpos.x-700.),418.15+off*.31));
   span*=smoothstep(.718,.912,texel.r);
   texel.rgb=mix(texel.rgb,skin,span*smoothstep(.067,.215,shut));
  }
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.094,.39,shut),vec3(744.2,755.52,417.27),vec4(767.62,456.17,0.71,0.986));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.094,.39,shut),vec3(760.7,774.5,416.87),vec4(779.28,470.17,1.76,0.979));
  
  if(fpos.x>773. && fpos.x<801. && fpos.y>431. && fpos.y<477.) {
   float d=fpos.y-423.;
   float bound=774.91+.212*d-.00251*d*d;
   float temporal=smoothstep(bound-.43,bound+1.53,fpos.x);
   vec3 native=textureLod(TEXTURE,UV,0.).rgb;
   float skin=smoothstep(.583,.864,native.r);
   float released=smoothstep(.026,.171,shut)*(1.-smoothstep(.503,.798,shut));
   float ymask=fr_interval(fpos.y,435.45,471.09,3.23);
   texel.rgb=mix(texel.rgb,native,temporal*skin*released*ymask);
  }
  
  if(fpos.x>746. && fpos.x<783. && fpos.y>424. && fpos.y<469.) {
   float v=fpos.y-423.;
   float open_edge=427.9+.24*(fpos.x-750.);
   float unmask=1.-smoothstep(open_edge+23.*shut,open_edge+5.5+36.*shut,fpos.y);
   float left=747.12+.681*v-.00069*v*v;
   float right=757.7+.428*v-.00314*v*v;
   float strand=fr_interval(fpos.x,left,right,1.21);
   left=764.02+.525*v-.00383*v*v;
   right=775.03+.206*v-.0024*v*v;
   float weight=max(strand,fr_interval(fpos.x,left,right,1.17));
   vec3 ink=fr_art(TEXTURE,fref,vec2(mix(767.57,749.3,strand),415.18));
   float hold=weight*unmask*smoothstep(.008,.154,shut)*smoothstep(424.3,429.,fpos.y);
   hold*=smoothstep(.014,.095,texel.g)+.91*(1.-smoothstep(.014,.095,texel.g));
   texel.rgb=mix(texel.rgb,ink,hold);
  }
  
 if(fpos.x>747. && fpos.x<783. && fpos.y>428. && fpos.y<474.) {
  float d=fpos.y-423.;
  float l=747.19+.688*d-.00083*d*d;
  float r=757.37+.441*d-.00349*d*d;
  float left=764.58+.515*d-.00357*d*d;
  float right=775.48+.195*d-.00207*d*d;
  float a=fr_interval(fpos.x,l,r,1.10)*(1.-smoothstep(454.91,456.36,fpos.y));
  float b=fr_interval(fpos.x,left,right,1.01)*(1.-smoothstep(468.45,470.59,fpos.y));
  float wake=smoothstep(.006,.103,shut);
  float lower=min(469.3,446.74+44.23*shut);
  float mask=smoothstep(429.31,433.75,fpos.y)*(1.-smoothstep(lower-.36,lower+2.95,fpos.y));
  float gate=wake*mask*(1.-smoothstep(.606,.829,shut));
  float fin=459.07+1.06*(fpos.x-766.);
  float valley=fr_interval(fpos.x,min(r,767.51)-.36,left+.28,1.07);
  valley*=1.-smoothstep(fin-1.68,fin+1.31,fpos.y);
  vec3 skin=fr_art(TEXTURE,fref,vec2(779.73+.14*(fpos.x-769.),435.4));
  vec3 warm=fr_art(TEXTURE,fref,vec2(780.25,449.6));
  skin=mix(skin,warm,smoothstep(435.,458.,fpos.y));
  texel.rgb=mix(texel.rgb,skin,gate*valley);
  float shaft=max(a,b);
  vec3 guide=mix(vec3(.193,.144,.207),vec3(.232,.189,.263),a);
  guide*=.83+.17*smoothstep(.1,1.22,max(min(r-fpos.x,fpos.x-l),min(right-fpos.x,fpos.x-left)));
  texel.rgb=mix(texel.rgb,guide,shaft*gate);
  // The far lock already exists in the original painting below the last
  // red fold. Preserve that thickness and its AA where clearance ends.
  float down=fpos.y-449.;
  float outer=773.1+.395*down-.00648*down*down;
  float through=fr_interval(fpos.x,outer,781.5,1.28)*fr_interval(fpos.y,446.33,464.71,3.41);
  vec3 raw=textureLod(TEXTURE,UV,0.).rgb;
  texel.rgb=mix(texel.rgb,raw,through*(1.-smoothstep(.537,.797,shut)));
 }
 
 }
 if(iris_slot==652 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(946.3,307.04,0.00559,-1.6e-05),vec4(863.76,899.15,1.76,1.83),vec4(5.03,0.59,0.37,0.936));
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(946.3,307.04,0.00559,-1.6e-05),vec4(898.65,968.64,1.77,1.94),vec4(5.32,0.49,0.52,0.937));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(862.59,362.74,3.02,9.64),vec4(870.65,357.98,-0.105,0.341));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(867.34,346.67,3.48,7.45),vec4(863.46,343.82,-0.43,0.278));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(990.96,320.73,2.97,4.5),vec4(992.22,308.15,0.367,0.478));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.098,.388,shut),vec3(912.55,924.01,293.38),vec4(934.4,332.14,0.61,0.99));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.098,.388,shut),vec3(936.67,943.13,299.41),vec4(947.13,322.69,0.32,0.986));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.098,.388,shut),vec3(956.4,985.2,307.0),vec4(988.8,339.37,-0.034,0.923));
 }
                 if(iris_slot==653 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
  if(fpos.x>685. && fpos.x<754. && fpos.y>411. && fpos.y<478.) {
   float x=fpos.x-768.;
   float off=fpos.y-(419.22+.00608*x*x-.0000034*x*x*x);
   float span=fr_interval(fpos.x,689.3,746.7,3.9)*fr_interval(off,-2.1,3.4,3.1);
   vec3 skin=fr_art(TEXTURE,fref,vec2(713.42+.22*(fpos.x-700.),418.15+off*.31));
   span*=smoothstep(.718,.912,texel.r);
   texel.rgb=mix(texel.rgb,skin,span*smoothstep(.067,.215,shut));
  }
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.094,.39,shut),vec3(744.2,755.52,417.27),vec4(767.62,456.17,0.71,0.986));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.094,.39,shut),vec3(760.7,774.5,416.87),vec4(779.28,470.17,1.76,0.979));
  
  if(fpos.x>773. && fpos.x<801. && fpos.y>431. && fpos.y<477.) {
   float d=fpos.y-423.;
   float bound=774.91+.212*d-.00251*d*d;
   float temporal=smoothstep(bound-.43,bound+1.53,fpos.x);
   vec3 native=textureLod(TEXTURE,UV,0.).rgb;
   float skin=smoothstep(.583,.864,native.r);
   float released=smoothstep(.026,.171,shut)*(1.-smoothstep(.503,.798,shut));
   float ymask=fr_interval(fpos.y,435.45,471.09,3.23);
   texel.rgb=mix(texel.rgb,native,temporal*skin*released*ymask);
  }
  
  if(fpos.x>746. && fpos.x<783. && fpos.y>424. && fpos.y<469.) {
   float v=fpos.y-423.;
   float open_edge=427.9+.24*(fpos.x-750.);
   float unmask=1.-smoothstep(open_edge+23.*shut,open_edge+5.5+36.*shut,fpos.y);
   float left=747.12+.681*v-.00069*v*v;
   float right=757.7+.428*v-.00314*v*v;
   float strand=fr_interval(fpos.x,left,right,1.21);
   left=764.02+.525*v-.00383*v*v;
   right=775.03+.206*v-.0024*v*v;
   float weight=max(strand,fr_interval(fpos.x,left,right,1.17));
   vec3 ink=fr_art(TEXTURE,fref,vec2(mix(767.57,749.3,strand),415.18));
   float hold=weight*unmask*smoothstep(.008,.154,shut)*smoothstep(424.3,429.,fpos.y);
   hold*=smoothstep(.014,.095,texel.g)+.91*(1.-smoothstep(.014,.095,texel.g));
   texel.rgb=mix(texel.rgb,ink,hold);
  }
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.104,.528,shut),vec3(659.94,672.66,468.06),vec4(695.61,511.27,-0.37,0.957));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.104,.528,shut),vec3(646.1,654.25,495.0),vec4(690.66,537.89,-0.15,0.961));
  
 if(fpos.x>747. && fpos.x<783. && fpos.y>428. && fpos.y<474.) {
  float d=fpos.y-423.;
  float l=747.19+.688*d-.00083*d*d;
  float r=757.37+.441*d-.00349*d*d;
  float left=764.58+.515*d-.00357*d*d;
  float right=775.48+.195*d-.00207*d*d;
  float a=fr_interval(fpos.x,l,r,1.10)*(1.-smoothstep(454.91,456.36,fpos.y));
  float b=fr_interval(fpos.x,left,right,1.01)*(1.-smoothstep(468.45,470.59,fpos.y));
  float wake=smoothstep(.006,.103,shut);
  float lower=min(469.3,446.74+44.23*shut);
  float mask=smoothstep(429.31,433.75,fpos.y)*(1.-smoothstep(lower-.36,lower+2.95,fpos.y));
  float gate=wake*mask*(1.-smoothstep(.606,.829,shut));
  float fin=459.07+1.06*(fpos.x-766.);
  float valley=fr_interval(fpos.x,min(r,767.51)-.36,left+.28,1.07);
  valley*=1.-smoothstep(fin-1.68,fin+1.31,fpos.y);
  vec3 skin=fr_art(TEXTURE,fref,vec2(779.73+.14*(fpos.x-769.),435.4));
  vec3 warm=fr_art(TEXTURE,fref,vec2(780.25,449.6));
  skin=mix(skin,warm,smoothstep(435.,458.,fpos.y));
  texel.rgb=mix(texel.rgb,skin,gate*valley);
  float shaft=max(a,b);
  vec3 guide=mix(vec3(.193,.144,.207),vec3(.232,.189,.263),a);
  guide*=.83+.17*smoothstep(.1,1.22,max(min(r-fpos.x,fpos.x-l),min(right-fpos.x,fpos.x-left)));
  texel.rgb=mix(texel.rgb,guide,shaft*gate);
  // The far lock already exists in the original painting below the last
  // red fold. Preserve that thickness and its AA where clearance ends.
  float down=fpos.y-449.;
  float outer=773.1+.395*down-.00648*down*down;
  float through=fr_interval(fpos.x,outer,781.5,1.28)*fr_interval(fpos.y,446.33,464.71,3.41);
  vec3 raw=textureLod(TEXTURE,UV,0.).rgb;
  texel.rgb=mix(texel.rgb,raw,through*(1.-smoothstep(.537,.797,shut)));
 }
 
 }
 if(iris_slot==653 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(946.3,307.04,0.00559,-1.6e-05),vec4(863.76,899.15,1.76,1.83),vec4(5.03,0.59,0.37,0.936));
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(946.3,307.04,0.00559,-1.6e-05),vec4(898.65,968.64,1.77,1.94),vec4(5.32,0.49,0.52,0.937));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(862.59,362.74,3.02,9.64),vec4(870.65,357.98,-0.105,0.341));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(867.34,346.67,3.48,7.45),vec4(863.46,343.82,-0.43,0.278));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(990.96,320.73,2.97,4.5),vec4(992.22,308.15,0.367,0.478));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.098,.388,shut),vec3(912.55,924.01,293.38),vec4(934.4,332.14,0.61,0.99));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.098,.388,shut),vec3(936.67,943.13,299.41),vec4(947.13,322.69,0.32,0.986));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.098,.388,shut),vec3(956.4,985.2,307.0),vec4(988.8,339.37,-0.034,0.923));
 }
                 if(iris_slot==654 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(977.52,422.61,0.00462,4e-06),vec4(899.9,946.5,1.45,1.75),vec4(4.94,-0.08,-0.013,0.99));
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(977.52,422.61,0.00462,4e-06),vec4(945.7,1014.9,1.97,1.97),vec4(5.49,-0.006,0.08,1.1));
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(977.52,422.61,0.00462,4e-06),vec4(1011.3,1041.0,1.49,1.49),vec4(5.23,-0.52,-0.63,0.98));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(937.2,429.4,2.86,4.9),vec4(936.11,418.24,-0.051,0.33));
 }
 if(iris_slot==654 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(1202.11,473.39,0.00552,-3e-06),vec4(1163.5,1210.6,1.53,1.82),vec4(5.85,-0.57,-0.32,0.96));
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(1202.11,473.39,0.00552,-3e-06),vec4(1209.5,1253.83,1.78,1.82),vec4(5.03,-0.38,-0.54,0.98));
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(1202.11,473.39,0.00552,-3e-06),vec4(1252.3,1310.9,1.93,2.03),vec4(5.16,-0.55,-0.61,0.975));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.112,.43,shut),vec3(1194.3,1214.5,464.3),vec4(1187.2,501.14,-0.66,0.926));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.112,.43,shut),vec3(1224.9,1242.9,465.74),vec4(1215.72,499.82,0.31,0.947));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.112,.43,shut),vec3(1273.1,1298.62,479.1),vec4(1263.8,524.82,-0.39,0.892));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(1174.67,481.27,7.56,3.8),vec4(1179.87,470.72,-0.94,0.221));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(1182.34,479.78,5.11,4.32),vec4(1180.54,470.75,-0.68,0.234));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(1164.82,497.24,3.93,5.43),vec4(1166.18,491.43,-0.574,0.383));
 }
                 if(iris_slot==656 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(977.52,408.13,0.00462,4e-06),vec4(899.9,946.5,1.45,1.75),vec4(4.94,-0.08,-0.013,0.99));
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(977.52,408.13,0.00462,4e-06),vec4(945.7,1014.9,1.97,1.97),vec4(5.49,-0.006,0.08,1.1));
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(977.52,408.13,0.00462,4e-06),vec4(1011.3,1041.0,1.49,1.49),vec4(5.23,-0.52,-0.63,0.98));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(975.39,418.16,11.45,2.82),vec4(974.71,400.63,0.026,0.268));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(1006.2,424.03,4.16,5.93),vec4(1003.81,403.37,0.79,0.29));
 }
 if(iris_slot==656 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(1198.4,460.06,0.00552,-2e-06),vec4(1163.5,1210.6,1.53,1.82),vec4(5.85,-0.57,-0.32,0.96));
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(1198.4,460.06,0.00552,-2e-06),vec4(1209.5,1253.83,1.78,1.82),vec4(5.03,-0.38,-0.54,0.98));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(1179.2,479.44,4.04,7.91),vec4(1175.2,476.62,-0.68,0.302));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(1185.8,464.21,6.24,3.9),vec4(1182.06,471.87,-0.89,0.216));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(1180.16,467.97,3.1,3.86),vec4(1179.29,474.53,-0.36,0.278));
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(1199.3,459.99,0.00561,-2e-06),vec4(1251.1,1303.7,1.25,1.86),vec4(-4.25,-0.42,-0.54,0.96));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.142,.45,shut),vec3(1202.4,1221.0,450.24),vec4(1185.39,488.88,0.38,0.92));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.142,.45,shut),vec3(1231.7,1248.77,455.85),vec4(1217.44,491.42,-0.56,0.91));
 }
                 if(iris_slot==672 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
 if(fpos.x>1150. && fpos.x<1188. && fpos.y>320. && fpos.y<364.) {
  float x=fpos.x-1121.8;
  float off=fpos.y-(323.31+.00522*x*x+.00004*x*x*x);
  float w=fr_interval(off,-2.54,4.77,2.44)*fr_interval(fpos.x,1155.57,1183.9,3.2);
  vec3 lit=mix(vec3(.999,.954,.857),vec3(.999,.965,.86),smoothstep(1158.,1183.,fpos.x));
  float gate=smoothstep(.691,.864,texel.r);
  texel.rgb=mix(texel.rgb,lit,w*gate*smoothstep(.137,.343,shut));
 }

  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.081,.372,shut),vec3(1099.51,1112.45,312.08),vec4(1104.23,339.91,0.46,0.978));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.081,.372,shut),vec3(1131.4,1138.76,313.51),vec4(1138.95,337.62,0.33,0.982));
  
  if(fpos.x>1159.04000 && fpos.x<1183.40000) {
   vec2 v=vec2(1163.7,333.96);
   vec2 w=vec2(1178.74,343.35)-v;
   float t=clamp(dot(fpos-v,w)/dot(w,w),.0,1.);
   vec2 q=v+w*t+vec2(0.,-0.840000)*4.*t*(1.-t);
   float reach=1.-smoothstep(0.655200,2.680000,length(fpos-q));
   vec3 pigment=mix(vec3(255.0,245.0,221.0),vec3(255.0,246.0,221.0),t)/255.;
   float gate=smoothstep(0.06500,0.27100,shut)*reach*(smoothstep(.48,.732,texel.r));
   texel.rgb=mix(texel.rgb,pigment,gate);
  }
 }
 if(iris_slot==672 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
 if(fpos.x>1267. && fpos.x<1378. && fpos.y>353. && fpos.y<416.) {
  float x=fpos.x-1287.6;
  float off=fpos.y-(369.36+.00623*x*x-.0000091*x*x*x);
  float w=fr_interval(off,-2.56,2.36,2.18)*fr_interval(fpos.x,1273.9,1374.,3.72);
  float skin=smoothstep(.688,.856,texel.r);
  vec3 tone=mix(vec3(.998,.906,.849),vec3(.998,.831,.819),smoothstep(1263.,1350.,fpos.x));
  texel.rgb=mix(texel.rgb,tone,w*skin*smoothstep(.084,.312,shut));
 }

  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.072,.347,shut),vec3(1324.34,1347.73,363.31),vec4(1310.34,389.84,0.31,0.93));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.072,.347,shut),vec3(1367.41,1386.72,389.24),vec4(1354.44,407.14,0.38,0.94));
  
  if(fpos.x>1270.76000 && fpos.x<1297.44000) {
   vec2 v=vec2(1275.48,373.57);
   vec2 w=vec2(1292.72,370.79)-v;
   float t=clamp(dot(fpos-v,w)/dot(w,w),.0,1.);
   vec2 q=v+w*t+vec2(0.,-0.360000)*4.*t*(1.-t);
   float reach=1.-smoothstep(0.680400,2.740000,length(fpos-q));
   vec3 pigment=mix(vec3(255.0,229.0,215.0),vec3(255.0,228.0,213.0),t)/255.;
   float gate=smoothstep(0.06500,0.27100,shut)*reach*(1.);
   texel.rgb=mix(texel.rgb,pigment,gate);
  }
  
  if(fpos.x>1258.12000 && fpos.x<1282.24000) {
   vec2 v=vec2(1262.64,390.22);
   vec2 w=vec2(1277.72,382.55)-v;
   float t=clamp(dot(fpos-v,w)/dot(w,w),.0,1.);
   vec2 q=v+w*t+vec2(0.,-0.560000)*4.*t*(1.-t);
   float reach=1.-smoothstep(0.596400,2.540000,length(fpos-q));
   vec3 pigment=mix(vec3(255.0,234.0,213.0),vec3(255.0,225.0,208.0),t)/255.;
   float gate=smoothstep(0.12400,0.36800,shut)*reach*(1.);
   texel.rgb=mix(texel.rgb,pigment,gate);
  }
  
  if(fpos.x>1302.44000 && fpos.x<1320.31000) {
   vec2 v=vec2(1307.23,373.05);
   vec2 w=vec2(1315.52,374.12)-v;
   float t=clamp(dot(fpos-v,w)/dot(w,w),.0,1.);
   vec2 q=v+w*t+vec2(0.,0.260000)*4.*t*(1.-t);
   float reach=1.-smoothstep(0.709800,2.810000,length(fpos-q));
   vec3 pigment=mix(vec3(255.0,221.0,214.0),vec3(255.0,220.0,211.0),t)/255.;
   float gate=smoothstep(0.06500,0.27100,shut)*reach*(1.);
   texel.rgb=mix(texel.rgb,pigment,gate);
  }
  
  if(fpos.x>1359.37000 && fpos.x<1377.55000) {
   vec2 v=vec2(1363.99,404.33);
   vec2 w=vec2(1372.93,413.21)-v;
   float t=clamp(dot(fpos-v,w)/dot(w,w),.0,1.);
   vec2 q=v+w*t+vec2(0.,-0.430000)*4.*t*(1.-t);
   float reach=1.-smoothstep(0.638400,2.640000,length(fpos-q));
   vec3 pigment=mix(vec3(255.0,214.0,210.0),vec3(255.0,213.0,210.0),t)/255.;
   float gate=smoothstep(0.06500,0.27100,shut)*reach*(1.);
   texel.rgb=mix(texel.rgb,pigment,gate);
  }
 }
                 if(iris_slot==729 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
 if(fpos.x>968. && fpos.x<992. && fpos.y>135. && fpos.y<184.) {
  float v=fpos.y-162.53;
  float rim=983.13-.02289*v*v;
  float u=fpos.x-rim;
  float visible=smoothstep(-.85,.08,u)*fr_interval(fpos.y,141.2,177.64,3.77);
  float belt=smoothstep(-2.79,-.56,u)*(1.-smoothstep(-.47,.16,u));
  vec3 actual=textureLod(TEXTURE,UV,0.).rgb;
  vec3 ochre=mix(vec3(.916,.69,.551),vec3(.754,.483,.315),smoothstep(-2.78,-.26,u));
  float hold=fr_interval(fpos.y,147.72,170.3,2.81);
  float gain=smoothstep(.005,.171,shut);
  texel.rgb=mix(texel.rgb,ochre,belt*hold*gain);
  texel.rgb=mix(texel.rgb,actual,visible*gain);
 }

 }
                 if(iris_slot==992 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
 if(fpos.x>1202. && fpos.x<1244. && fpos.y>259. && fpos.y<303.) {
  float x=fpos.x-1173.29;
  float dy=fpos.y-(259.84+.00739*x*x+.0000097*x*x*x);
  float width=fr_interval(dy,-2.93,2.61,2.27)*fr_interval(fpos.x,1208.56,1233.41,3.37);
  vec3 light=mix(vec3(1.,.961,.857),vec3(1.,.923,.869),smoothstep(-3.64,5.74,dy));
  float skin=smoothstep(.608,.819,texel.r);
  texel.rgb=mix(texel.rgb,light,width*skin*smoothstep(.069,.232,shut));
 }

 }
 if(iris_slot==992 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance)*smoothstep(.056,.329,shut),vec3(1315.94,1333.32,327.0),vec4(1296.57,362.57,0.62,0.914));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance)*smoothstep(.056,.329,shut),vec3(1341.05,1359.26,323.71),vec4(1324.87,369.13,0.78,0.919));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance)*smoothstep(.056,.329,shut),vec3(1361.46,1384.94,340.65),vec4(1340.9,380.13,-0.73,0.96));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance)*smoothstep(.056,.329,shut),vec3(1374.75,1387.65,349.37),vec4(1364.71,380.5,0.9,0.97));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_clearance)*smoothstep(.056,.329,shut),vec3(1387.22,1396.64,359.22),vec4(1374.1,382.31,0.61,0.93));
 }
                 if(iris_slot==1079 && i==0) {
  vec4 fref=vec4(1440.5627441,1079.62769,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
  if(fpos.x>749.72000 && fpos.x<776.52000) {
   vec2 v=vec2(754.23,229.8);
   vec2 w=vec2(772.01,224.68)-v;
   float t=clamp(dot(fpos-v,w)/dot(w,w),.0,1.);
   vec2 q=v+w*t+vec2(0.,-1.320000)*4.*t*(1.-t);
   float reach=1.-smoothstep(0.592200,2.530000,length(fpos-q));
   vec3 pigment=mix(vec3(255.0,225.0,212.0),vec3(255.0,225.0,211.0),t)/255.;
   float gate=smoothstep(0.06500,0.27100,shut)*reach*(smoothstep(.644,.849,texel.r));
   texel.rgb=mix(texel.rgb,pigment,gate);
  }
  
  if(fpos.x>788.52000 && fpos.x<803.32000) {
   vec2 v=vec2(792.67,229.81);
   vec2 w=vec2(799.17,232.35)-v;
   float t=clamp(dot(fpos-v,w)/dot(w,w),.0,1.);
   vec2 q=v+w*t+vec2(0.,-0.310000)*4.*t*(1.-t);
   float reach=1.-smoothstep(0.441000,2.170000,length(fpos-q));
   vec3 pigment=mix(vec3(255.0,226.0,212.0),vec3(255.0,223.0,209.0),t)/255.;
   float gate=smoothstep(0.06500,0.27100,shut)*reach*(smoothstep(.649,.858,texel.r));
   texel.rgb=mix(texel.rgb,pigment,gate);
  }
 }
 if(iris_slot==1079 && i==1) {
  vec4 fref=vec4(1440.5627441,1079.62769,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
  if(fpos.x>1143.26000 && fpos.x<1167.76000) {
   vec2 v=vec2(1147.9,117.57);
   vec2 w=vec2(1163.12,109.7)-v;
   float t=clamp(dot(fpos-v,w)/dot(w,w),.0,1.);
   vec2 q=v+w*t+vec2(0.,-0.210000)*4.*t*(1.-t);
   float reach=1.-smoothstep(0.646800,2.660000,length(fpos-q));
   vec3 pigment=mix(vec3(255.0,229.0,212.0),vec3(255.0,230.0,211.0),t)/255.;
   float gate=smoothstep(0.06500,0.27100,shut)*reach*(1.);
   texel.rgb=mix(texel.rgb,pigment,gate);
  }
  
  if(fpos.y>71.020000 && fpos.y<128.110000) {
   float t=clamp((fpos.y-71.020000)/57.090000,0.,1.);
   vec2 q=mix(vec2(1146.820000,1156.410000),vec2(1135.590000),t)+4.*t*(1.-t)*vec2(0.653694,1.694664);
   float a=fr_interval(fpos.x,q.x,q.y,1.220000)*smoothstep(.0,.172,t)*(1.-smoothstep(.983,1.,t));
   if(a>.0003) {
    float m=clamp((fpos.x-q.x)/max(.14,q.y-q.x),.0,1.);
    float x=mix(1147.350000,1155.880000,m);
    vec3 shade=fr_art(TEXTURE,fref,vec2(x,71.020000));
    float rim=(1.-smoothstep(.01,1.92,min(q.y-fpos.x,fpos.x-q.x)))*smoothstep(.22,.47,t);
    shade*=1.-rim*.156;
    float use_it=smoothstep(.022,.225,shut)*max(smoothstep(.059,.302,shut),1.-smoothstep(.68,.9,t));
    texel.rgb=mix(texel.rgb,shade,0.919000*a*use_it);
   }
  }
 }
                 if(iris_slot==1090 && i==0) {
  vec4 fref=vec4(1440.5627441,1079.62769,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
  if(fpos.y>255.440000 && fpos.y<278.480000) {
   float t=clamp((fpos.y-255.440000)/23.040000,0.,1.);
   vec2 q=mix(vec2(405.040000,422.580000),vec2(438.730000),t)+4.*t*(1.-t)*vec2(2.481244,0.567026);
   float a=fr_interval(fpos.x,q.x,q.y,1.010000)*smoothstep(.0,.172,t)*(1.-smoothstep(.983,1.,t));
   if(a>.0003) {
    float m=clamp((fpos.x-q.x)/max(.14,q.y-q.x),.0,1.);
    float x=mix(405.570000,422.050000,m);
    vec3 shade=fr_art(TEXTURE,fref,vec2(x,255.440000));
    float rim=(1.-smoothstep(.01,1.92,min(q.y-fpos.x,fpos.x-q.x)))*smoothstep(.22,.47,t);
    shade*=1.-rim*.156;
    float use_it=smoothstep(.026,.254,shut)*max(min(fr_clearance,1.),smoothstep(.322,.7,shut));
    texel.rgb=mix(texel.rgb,shade,0.936000*a*use_it);
   }
  }
 }
 if(iris_slot==1090 && i==1) {
  vec4 fref=vec4(1440.5627441,1079.62769,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
  if(fpos.y>177.810000 && fpos.y<208.740000) {
   float t=clamp((fpos.y-177.810000)/30.930000,0.,1.);
   vec2 q=mix(vec2(489.840000,499.710000),vec2(523.960000),t)+4.*t*(1.-t)*vec2(-3.580014,-0.488940);
   float a=fr_interval(fpos.x,q.x,q.y,1.080000)*smoothstep(.0,.172,t)*(1.-smoothstep(.983,1.,t));
   if(a>.0003) {
    float m=clamp((fpos.x-q.x)/max(.14,q.y-q.x),.0,1.);
    float x=mix(490.370000,499.180000,m);
    vec3 shade=fr_art(TEXTURE,fref,vec2(x,177.810000));
    float rim=(1.-smoothstep(.01,1.92,min(q.y-fpos.x,fpos.x-q.x)))*smoothstep(.22,.47,t);
    shade*=1.-rim*.156;
    float use_it=smoothstep(.107,.357,shut)*max(min(fr_clearance,1.),smoothstep(.441,.745,shut));
    texel.rgb=mix(texel.rgb,shade,0.886000*a*use_it);
   }
  }
 }
                 if(iris_slot==1094 && i==2) {
  vec4 fref=vec4(1440.5627441,1079.62769,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.187,.516,shut),vec3(1297.66,1304.9,206.4),vec4(1296.38,228.28,0.78,0.94));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.187,.516,shut),vec3(1312.43,1319.26,206.12),vec4(1312.9,227.61,-0.92,0.97));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.187,.516,shut),vec3(1326.35,1329.41,204.19),vec4(1325.53,227.56,0.02,0.973));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.187,.516,shut),vec3(1337.32,1341.48,206.24),vec4(1340.56,231.11,-0.19,0.96));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.187,.516,shut),vec3(1345.72,1364.69,206.66),vec4(1352.48,240.65,-0.51,0.956));
  
 if(fpos.x>1355. && fpos.x<1376. && fpos.y>227. && fpos.y<269.) {
  float d=fpos.y-244.;
  float rim=1359.23+.014*d+.00524*d*d;
  float edge=smoothstep(rim-.92,rim+.56,fpos.x);
  float cap=fr_interval(fpos.y,235.32,264.24,2.11);
  vec3 native=textureLod(TEXTURE,UV,0.).rgb;
  texel.rgb=mix(texel.rgb,native,edge*cap);
 }
 if(fpos.x>1316. && fpos.x<1336. && fpos.y>202. && fpos.y<231.) {
  float d=fpos.y-212.;
  float centre=1326.64-.161*d+.0047*d*d;
  float span=1.51-.078*d;
  float hold=1.-smoothstep(span-.49,span+.83,abs(fpos.x-centre));
  float height=fr_interval(fpos.y,208.1,222.04,1.63);
  vec3 edge=fr_art(TEXTURE,fref,vec2(1327.+.7*(fpos.x-centre),208.73));
  float gain=smoothstep(.022,.171,shut);
  texel.rgb=mix(texel.rgb,edge,hold*height*gain);
 }

 }
 if(iris_slot==1094 && i==1) {
  vec4 fref=vec4(1440.5627441,1079.62769,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.125,.411,shut),vec3(752.33,766.72,373.51),vec4(744.44,391.6,0.23,0.951));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.125,.411,shut),vec3(769.91,789.2,374.76),vec4(755.82,403.33,-0.04,0.942));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.125,.411,shut),vec3(797.57,816.88,372.68),vec4(781.11,399.62,0.08,0.96));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,shut*smoothstep(.125,.411,shut),vec3(807.47,823.55,375.54),vec4(793.92,400.57,0.14,0.935));
 }
                if(iris_slot==981 && (i==1 || i==2)) {
                    vec2 scale=vec2(1440.563,1080.);
                    vec2 origin=i==1?vec2(419.781,463.5):vec2(787.781,240.5);
                    vec2 spot=UV*scale-origin;
                    if(spot.x>22. && spot.x<51. && spot.y>28. && spot.y<82.) {
                        float h=spot.y-40.;
                        float end=i==1?37.1+.084*h+.00253*h*h:30.2+.247*h+.00171*h*h;
                        float d=spot.x-end;
                        float mask=1.-smoothstep(2.55,5.63,abs(d));
                        mask*=smoothstep(37.,46.,spot.y)*(1.-smoothstep(i==1?69.:61.,i==1?77.:68.,spot.y));
                        mask*=smoothstep(.106,.348,shut);
                        vec2 root=i==1?vec2(32.,45.):vec2(20.,47.);
                        vec2 clear=i==1?vec2(42.,27.):vec2(31.,34.);
                        vec3 hair=textureLod(TEXTURE,(origin+root)/scale,0.).rgb;
                        vec3 skin=textureLod(TEXTURE,(origin+clear)/scale,0.).rgb;
                        vec3 fade=mix(hair*(.77+.24*smoothstep(.0,3.,abs(d))),skin,smoothstep(-1.07,.98,d));
                        texel.rgb=mix(texel.rgb,fade,mask);
                    }
                }
                if(iris_slot==999 && i==1) {
                    vec2 scale=vec2(1440.563,1080.);
                    vec2 origin=vec2(633.781,334.5);
                    vec2 spot=UV*scale-origin;
                    if(spot.x>180. && spot.x<264. && spot.y>76. && spot.y<131.) {
                        vec2 ellipse=spot-vec2(221.3,101.);
                        ellipse.y+=.222*ellipse.x;
                        float wet=1.-smoothstep(.715,1.171,length(ellipse/vec2(32.6,14.57)));
                        vec3 fresh=textureLod(TEXTURE,UV,0.).rgb;
                        vec3 ice=textureLod(TEXTURE,(origin+vec2(236.,110.))/scale,0.).rgb;
                        vec3 pool=mix(fresh,ice,.601*(1.-smoothstep(.58,.935,fresh.g)));
                        float seen=smoothstep(.308,.646,fresh.g);
                        texel.rgb=mix(texel.rgb,max(texel.rgb,pool),wet*seen*smoothstep(.48,.77,shut));
                    }
                }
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

