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

// Uniform Catmull-Rom interpolation of the original outline, in source pixels.
// The destination lash below is analytic, independent of the sampled eye outline.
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
uniform int iris_fringe = 0;
uniform int iris_slot = 0;
uniform sampler2D iris_patch : source_color, filter_linear, repeat_disable;
uniform vec4 iris_crop;
uniform bool lf_valid = false;
uniform sampler2D lf_guide : filter_nearest, repeat_disable;

// The eye normal is defined by the same chart as the moving lashes.
// Rows store measured fold height and support, upper and lower cheek
// colours on this side of the fringe, and the crease pigment/pressure.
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
    if(iris_slot==178 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,702.78136,188.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        if(loc.x>88. && loc.x<144. && loc.y>115. && loc.y<176.) {
            float a=smoothstep(88.,98.,loc.x)*(1.-smoothstep(134.,143.,loc.x));
            a*=smoothstep(116.,126.,loc.y)*(1.-smoothstep(141.,176.,loc.y));
            vec2 probe=vec2(clamp(loc.x-1.38,94.3,135.91),114.51+.067*(loc.y-127.));
            vec3 paint=textureLod(lf_art,(panel.zw+probe)/panel.xy,0.).rgb;
            colour=mix(colour,paint,a*free_top*.979);
        }
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(53.45,58.9,116.25),vec3(53.34,58.21,134.32),vec3(56.46,151.21,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(60.3,70.71,115.41),vec3(60.6,69.82,133.56),vec3(66.23,151.21,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(73.6,91.61,113.5),vec3(74.82,90.72,133.08),vec3(84.2,153.16,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(139.42,147.28,122.7),vec3(140.21,147.83,140.25),vec3(142.69,158.68,0.986));
    }
    if(iris_slot==178 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,911.78136,234.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(100.52,128.14,28.31,7.12),vec4(105.3,119.1,0.06,0.85));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(148.02,139.45,25.51,9.2),vec4(103.93,116.27,0.5,0.92));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(38.45,46.91,121.32),vec3(34.3,41.89,139.59),vec3(27.4,164.6,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(56.91,65.46,119.3),vec3(52.65,58.78,135.66),vec3(39.43,157.56,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(68.64,98.63,118.02),vec3(63.18,89.07,134.61),vec3(62.77,157.41,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(109.92,136.71,115.92),vec3(103.29,123.37,135.66),vec3(97.03,157.7,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(141.1,166.87,118.22),vec3(129.54,147.34,139.29),vec3(124.88,162.73,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(167.38,188.32,126.63),vec3(154.46,173.5,148.03),vec3(147.45,175.28,0.986));
    }
    if(iris_slot==12 && i==0) {
        vec4 panel=vec4(1440.56274,810.,119.78136,116.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(62.9,80.44,20.12,6.79),vec4(57.21,76.31,-0.38,0.99));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(71.81,82.46,13.4,6.08),vec4(73.28,77.14,0.08,0.88));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(74.42,100.76,22.),vec3(92.27,115.34,41.),vec3(123.4,59.1,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(108.57,134.15,23.),vec3(125.15,142.25,39.38),vec3(143.12,49.5,-0.986));
    }
    if(iris_slot==12 && i==1) {
        vec4 panel=vec4(1440.56274,810.,210.78136,30.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(64.65,87.45,16.2,6.45),vec4(65.98,81.38,-0.24,0.93));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(32.41,57.34,76.6),vec3(45.34,60.42,93.94),vec3(61.18,109.73,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(68.64,97.38,75.71),vec3(81.4,99.32,90.99),vec3(96.67,103.84,0.986));
    }
    if(iris_slot==40 && i==0) {
        vec4 panel=vec4(1440.56274,810.,255.78136,81.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(72.13,89.53,19.76,6.28),vec4(71.63,81.26,-0.26,0.96));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(84.06,89.98,12.93,6.03),vec4(80.41,80.67,0.149,0.94));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(79.44,110.38,33.34),vec3(96.44,116.64,44.36),vec3(124.09,64.83,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(114.37,139.71,28.23),vec3(126.34,141.16,37.15),vec3(144.26,49.92,-0.986));
    }
    if(iris_slot==40 && i==1) {
        vec4 panel=vec4(1440.56274,810.,388.78136,4.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(81.07,86.29,16.28,5.99),vec4(81.28,76.61,0.08,0.97));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(21.42,35.36,78.61),vec3(26.27,43.29,102.17),vec3(43.32,119.7,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(41.17,76.27,80.51),vec3(46.97,77.72,94.86),vec3(69.62,112.64,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(83.77,106.3,77.94),vec3(90.96,109.7,94.94),vec3(104.72,109.21,0.986));
    }
    if(iris_slot==41 && i==0) {
        vec4 panel=vec4(1440.56274,810.,255.78136,81.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(72.13,89.53,19.76,6.28),vec4(71.63,81.26,-0.26,0.96));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(84.06,89.98,12.93,6.03),vec4(80.41,80.67,0.149,0.94));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(79.44,110.38,33.34),vec3(96.44,116.64,44.36),vec3(124.09,64.83,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(114.37,139.71,28.23),vec3(126.34,141.16,37.15),vec3(144.26,49.92,-0.986));
    }
    if(iris_slot==41 && i==1) {
        vec4 panel=vec4(1440.56274,810.,388.78136,4.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(81.07,86.29,16.28,5.99),vec4(81.28,76.61,0.08,0.97));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(21.42,35.36,78.61),vec3(26.27,43.29,102.17),vec3(43.32,119.7,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(41.17,76.27,80.51),vec3(46.97,77.72,94.86),vec3(69.62,112.64,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(83.77,106.3,77.94),vec3(90.96,109.7,94.94),vec3(104.72,109.21,0.986));
    }
    if(iris_slot==42 && i==0) {
        vec4 panel=vec4(1440.56274,810.,255.78136,81.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(72.13,89.53,19.76,6.28),vec4(71.63,81.26,-0.26,0.96));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(84.06,89.98,12.93,6.03),vec4(80.41,80.67,0.149,0.94));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(79.44,110.38,33.34),vec3(96.44,116.64,44.36),vec3(124.09,64.83,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(114.37,139.71,28.23),vec3(126.34,141.16,37.15),vec3(144.26,49.92,-0.986));
    }
    if(iris_slot==42 && i==1) {
        vec4 panel=vec4(1440.56274,810.,388.78136,4.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(81.07,86.29,16.28,5.99),vec4(81.28,76.61,0.08,0.97));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(21.42,35.36,78.61),vec3(26.27,43.29,102.17),vec3(43.32,119.7,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(41.17,76.27,80.51),vec3(46.97,77.72,94.86),vec3(69.62,112.64,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(83.77,106.3,77.94),vec3(90.96,109.7,94.94),vec3(104.72,109.21,0.986));
    }
    if(iris_slot==187 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,292.78136,204.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(123.18,127.22,25.83,7.16),vec4(129.41,119.04,0.116,0.932));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(40.15,53.84,130.44),vec3(46.5,64.1,151.28),vec3(76.41,178.81,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(61.89,100.92,115.89),vec3(78.51,110.35,137.83),vec3(112.13,158.43,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(109.91,122.39,115.51),vec3(118.46,128.8,127.78),vec3(128.37,137.55,0.986));
    }
    if(iris_slot==187 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,475.78136,140.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(79.2,120.73,35.58,7.87),vec4(81.28,109.04,0.02,0.87));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(33.58,42.07,113.63),vec3(38.38,46.78,136.03),vec3(46.98,155.25,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(48.31,76.21,108.36),vec3(53.6,79.22,129.35),vec3(68.94,154.57,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(84.73,95.59,109.),vec3(88.66,98.73,123.59),vec3(95.36,137.2,0.986));
    }
    if(iris_slot==187 && i==2) {
        vec4 panel=vec4(1440.56274,1080.,1152.78136,0.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(87.58,98.38,22.31,8.19),vec4(82.4,90.61,-0.34,0.932));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(116.14,98.32,31.17,9.72),vec4(85.77,87.62,0.007,0.891));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(31.71,52.5,92.01),vec3(34.71,52.48,110.66),vec3(38.58,142.31,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(58.57,70.27,87.15),vec3(61.47,72.91,105.08),vec3(73.64,124.82,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(92.38,106.53,83.7),vec3(97.5,111.15,96.39),vec3(108.32,115.74,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(110.13,122.33,83.6),vec3(115.52,126.33,100.4),vec3(125.43,114.4,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(128.41,139.35,85.27),vec3(133.06,144.3,101.74),vec3(143.9,118.67,0.986));
    }
    if(iris_slot==950 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,373.78136,115.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(75.51,87.91,5.29,3.66),vec4(75.1,76.4,0.16,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(58.77,70.44,79.99),vec3(57.91,67.43,87.79),vec3(58.97,99.74,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(99.34,104.78,82.51),vec3(92.76,98.29,94.2),vec3(82.79,106.36,0.986));
    }
    if(iris_slot==950 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,466.78136,157.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        if(loc.x>49. && loc.x<110. && loc.y>91. && loc.y<134.) {
            float x=loc.x-77.;
            float brow=103.17+.409*x-.003*x*x;
            float band=loc.y-111.88-.518*x;
            float mask=smoothstep(49.,57.,loc.x)*(1.-smoothstep(97.,109.,loc.x));
            mask*=smoothstep(.2,1.7,loc.y-brow)*(1.-smoothstep(4.31,10.24,abs(band)));
            vec3 day=textureLod(lf_art,(panel.zw+vec2(44.5,106.23))/panel.xy,0.).rgb;
            vec3 shade=textureLod(lf_art,(panel.zw+vec2(76.26,159.15))/panel.xy,0.).rgb;
            float tone=.29+.41*smoothstep(56.,99.,loc.x)+.12*smoothstep(-4.,6.,band);
            colour=mix(colour,mix(day,shade,tone),mask*free_top*.996);
        }
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(73.11,94.46,89.49),vec3(70.43,84.55,99.5),vec3(64.22,111.32,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(97.76,110.1,92.24),vec3(90.61,100.41,107.82),vec3(80.79,120.28,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(107.1,128.25,98.01),vec3(97.69,115.15,111.81),vec3(97.36,125.52,0.986));
    }
    if(iris_slot==480 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,465.78136,182.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        {
            vec4 rim=vec4(31.,102.,168.,180.);
            vec2 inside=min(loc-rim.xy,rim.zw-loc);
            if(min(inside.x,inside.y)>.0 && colour.r>.777) {
                vec4 shadow=vec4(90.,119.,-0.72,11.81);
                float q=loc.x-shadow.x-(loc.y-shadow.y)*shadow.z;
                vec2 warp=vec2(.033,.047)*(loc-(rim.xy+rim.zw)*.5);
                vec3 bank0=textureLod(lf_art,(vec2(49.,124.)+warp+panel.zw)/panel.xy,0.).rgb;
                vec3 bank1=textureLod(lf_art,(vec2(117.,105.)+warp+panel.zw)/panel.xy,0.).rgb;
                vec3 bloom=mix(bank0,bank1,smoothstep(-shadow.w,shadow.w,q));
                float mask=smoothstep(.0,12.,inside.x)*smoothstep(.0,16.,inside.y);
                mask*=smoothstep(.777,.941,colour.r);
                colour=mix(colour,bloom,mask*free_top*.952);
            }
        }
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(31.59,169.11,8.37,14.94),vec4(18.44,170.84,-1.12,0.99));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(42.24,162.15,9.8,8.63),vec4(18.44,170.44,-0.99,0.98));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(119.92,147.27,23.59),vec3(140.18,156.81,46.55),vec3(165.46,71.87,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(154.18,161.26,23.14),vec3(165.07,169.28,41.22),vec3(173.05,57.73,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(105.07,120.67,49.24),vec3(122.74,131.46,76.25),vec3(139.25,90.29,-0.986));
    }
    if(iris_slot==481 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,470.78136,199.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        {
            vec4 rim=vec4(37.,83.,167.,157.);
            vec2 inside=min(loc-rim.xy,rim.zw-loc);
            if(min(inside.x,inside.y)>.0 && colour.r>.777) {
                vec4 shadow=vec4(86.,106.,-0.67,12.77);
                float q=loc.x-shadow.x-(loc.y-shadow.y)*shadow.z;
                vec2 warp=vec2(.033,.047)*(loc-(rim.xy+rim.zw)*.5);
                vec3 bank0=textureLod(lf_art,(vec2(48.,110.)+warp+panel.zw)/panel.xy,0.).rgb;
                vec3 bank1=textureLod(lf_art,(vec2(111.,92.)+warp+panel.zw)/panel.xy,0.).rgb;
                vec3 bloom=mix(bank0,bank1,smoothstep(-shadow.w,shadow.w,q));
                float mask=smoothstep(.0,12.,inside.x)*smoothstep(.0,16.,inside.y);
                mask*=smoothstep(.777,.941,colour.r);
                colour=mix(colour,bloom,mask*free_top*.952);
            }
        }
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(29.49,155.81,7.11,12.61),vec4(21.18,151.75,-1.04,0.978));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(38.08,146.72,8.38,11.4),vec4(30.51,140.53,-0.84,0.987));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(111.91,133.8,28.15),vec3(128.21,140.64,47.87),vec3(149.16,72.59,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(139.21,145.93,22.25),vec3(150.91,155.84,41.41),vec3(160.67,60.18,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(80.47,109.53,59.7),vec3(111.08,118.04,78.39),vec3(123.14,90.27,-0.986));
    }
    if(iris_slot==480 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,276.78136,282.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        {
            vec4 rim=vec4(54.,105.,162.,161.);
            vec2 inside=min(loc-rim.xy,rim.zw-loc);
            if(min(inside.x,inside.y)>.0 && colour.r>.777) {
                vec4 shadow=vec4(89.,125.,-0.24,12.48);
                float q=loc.x-shadow.x-(loc.y-shadow.y)*shadow.z;
                vec2 warp=vec2(.033,.047)*(loc-(rim.xy+rim.zw)*.5);
                vec3 bank0=textureLod(lf_art,(vec2(49.,129.)+warp+panel.zw)/panel.xy,0.).rgb;
                vec3 bank1=textureLod(lf_art,(vec2(151.,150.)+warp+panel.zw)/panel.xy,0.).rgb;
                vec3 bloom=mix(bank0,bank1,smoothstep(-shadow.w,shadow.w,q));
                float mask=smoothstep(.0,12.,inside.x)*smoothstep(.0,16.,inside.y);
                mask*=smoothstep(.777,.941,colour.r);
                colour=mix(colour,bloom,mask*free_top*.952);
            }
        }
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(94.67,122.52,72.42),vec3(114.82,131.42,95.12),vec3(140.24,111.29,-0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(100.36,111.27,98.88),vec3(111.57,119.55,113.15),vec3(127.1,132.9,-0.986));
    }
    if(iris_slot==481 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,279.78136,312.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        {
            vec4 rim=vec4(48.,89.,155.,149.);
            vec2 inside=min(loc-rim.xy,rim.zw-loc);
            if(min(inside.x,inside.y)>.0 && colour.r>.777) {
                vec4 shadow=vec4(74.,111.,-0.33,13.11);
                float q=loc.x-shadow.x-(loc.y-shadow.y)*shadow.z;
                vec2 warp=vec2(.033,.047)*(loc-(rim.xy+rim.zw)*.5);
                vec3 bank0=textureLod(lf_art,(vec2(48.,106.)+warp+panel.zw)/panel.xy,0.).rgb;
                vec3 bank1=textureLod(lf_art,(vec2(144.,120.)+warp+panel.zw)/panel.xy,0.).rgb;
                vec3 bloom=mix(bank0,bank1,smoothstep(-shadow.w,shadow.w,q));
                float mask=smoothstep(.0,12.,inside.x)*smoothstep(.0,16.,inside.y);
                mask*=smoothstep(.777,.941,colour.r);
                colour=mix(colour,bloom,mask*free_top*.952);
            }
        }
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(125.66,103.52,17.35,8.85),vec4(115.38,96.12,0.12,0.985));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(80.89,99.28,89.75),vec3(97.32,105.17,106.47),vec3(110.81,118.91,-0.986));
    }
    if(iris_slot==910 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,376.78136,166.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(65.39,134.76,5.41,15.47),vec4(82.5,104.61,0.15,0.91));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(27.77,52.38,108.34),vec3(44.81,62.8,132.14),vec3(66.74,147.11,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(61.68,73.24,104.8),vec3(70.31,80.91,118.61),vec3(82.75,134.46,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(24.47,32.27,140.66),vec3(35.1,41.27,155.71),vec3(42.17,167.6,0.986));
    }
    if(iris_slot==911 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,376.78136,172.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(65.39,128.87,5.41,15.47),vec4(82.5,98.72,0.15,0.91));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(27.77,52.38,102.45),vec3(44.81,62.8,126.25),vec3(66.74,141.22,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(61.68,73.24,98.91),vec3(70.31,80.91,112.72),vec3(82.75,128.57,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(24.47,32.27,134.77),vec3(35.1,41.27,149.82),vec3(42.17,161.71,0.986));
    }
    if(iris_slot==619 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,497.78136,68.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(49.56,167.51,12.38,8.38),vec4(46.75,156.8,-1.24,0.97));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(72.64,150.38,9.7,7.2),vec4(72.61,139.68,-0.51,0.91));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(16.7,40.83,160.13),vec3(32.69,47.74,180.27),vec3(53.72,201.83,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(48.02,65.73,144.6),vec3(58.11,70.62,164.09),vec3(71.36,181.9,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(81.29,101.17,130.94),vec3(91.23,105.6,146.29),vec3(107.57,165.31,0.986));
    }
    if(iris_slot==716 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,764.78136,212.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        if(loc.x>97. && loc.x<159. && loc.y>110. && loc.y<173.) {
            float a=smoothstep(97.,104.,loc.x)*(1.-smoothstep(146.,159.,loc.x));
            a*=smoothstep(111.,123.,loc.y)*(1.-smoothstep(137.,173.,loc.y));
            vec2 bank=vec2(clamp(loc.x+.137*(loc.y-110.),99.7,157.24),111.52+.074*(loc.y-131.));
            vec3 layer=textureLod(lf_art,(bank+panel.zw)/panel.xy,0.).rgb;
            colour=mix(colour,layer,a*free_top*.98);
        }
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(56.7,68.86,121.34),vec3(57.93,66.41,141.12),vec3(64.11,156.33,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(82.11,96.18,116.89),vec3(84.84,95.08,133.62),vec3(91.52,147.98,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(170.23,189.11,131.56),vec3(159.12,175.12,146.08),vec3(151.44,164.99,0.986));
    }
    if(iris_slot==716 && i==1) {
        vec4 panel=vec4(1440.56274,1080.,985.78136,276.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(165.89,191.88,9.57,17.55),vec4(178.63,204.12,0.67,0.974));
        colour=lf_under(lf_art,colour,panel,loc,free_top,vec4(148.33,162.87,19.81,7.64),vec4(120.18,120.49,0.872,0.91));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(87.38,100.48,129.06),vec3(76.59,87.57,145.23),vec3(71.47,163.28,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(117.93,137.59,137.61),vec3(113.08,128.23,151.37),vec3(116.49,168.06,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(152.68,182.43,149.87),vec3(143.11,164.7,165.87),vec3(139.94,180.42,0.986));
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(174.13,192.86,173.11),vec3(161.29,176.24,185.56),vec3(151.17,197.87,0.986));
    }
    if(iris_slot==1142 && i==0) {
        vec4 panel=vec4(1440.56274,1080.,800.78136,97.5);
        vec2 loc=lf_uv*panel.xy-panel.zw;
        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);
        colour=lf_join(lf_art,colour,panel,loc,free_top,vec3(40.86,60.,117.91),vec3(40.76,58.94,136.53),vec3(55.03,151.74,0.986));
        if(loc.x>59. && loc.x<112. && loc.y>102. && loc.y<147.) {
            float a=smoothstep(59.,66.,loc.x)*(1.-smoothstep(100.,112.,loc.x));
            a*=smoothstep(104.,112.,loc.y)*(1.-smoothstep(123.,147.,loc.y));
            vec2 stripe=vec2(loc.x+1.71,105.3+.047*(loc.y-116.));
            vec3 bank=textureLod(lf_art,(panel.zw+stripe)/panel.xy,0.).rgb;
            colour=mix(colour,bank,a*free_top*.938);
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
        if(iris_slot==178) {tint*=smoothstep(.79,.942,colour.r);}
        float strength=start*pen.a*tint*mix(1.,below.a,relax);
        colour=clamp(colour+(vec3(.043,.054,.044)*glint-pen.rgb*stroke)*strength,vec3(0.),vec3(1.));
    }
    return colour;
}

float temple_gate(vec3 src,vec2 p,int i) {
    if(iris_slot==994) {
        float x=p.x*2.0000000-748.5000000;
        float y=p.y*2.0000000-158.5000000;
        if(i==0) {
            float contact=smoothstep(-3.4,-.36,16.-.264*(y-27.)-x);
            return 1.-contact*(smoothstep(.228,.366,src.g)*smoothstep(.263,.595,src.r)*(1.-smoothstep(.825,.952,src.r)));
        }
        if(i==1) {
            float contact=smoothstep(-3.4,-.36,x-253.7+.719*(y-124.));
            return 1.-contact*(smoothstep(.228,.366,src.g)*smoothstep(.263,.595,src.r)*(1.-smoothstep(.825,.952,src.r))*smoothstep(.46,.69,src.r));
        }
    }
    if(iris_slot==1070) {
        float x=p.x*2.4175000-678.5000000;
        float y=p.y*2.4166667-422.5000000;
        if(i==0) {
            float contact=smoothstep(-.82,1.23,min(116.1-y,25.9+.195*(y-94.)-.015*(y-94.)*(y-94.)-x));
            return 1.-contact*(1.);
        }
        if(i==1) {
            float contact=smoothstep(-.82,1.23,x-597.6+.024*(y-90.)+.00123*(y-90.)*(y-90.));
            return 1.-contact*(1.);
        }
    }
    return 1.;
}

vec4 side_lock(sampler2D plate,vec2 p,int i,float t) {
    if(iris_slot==994 && i==1) {
        vec2 scale=vec2(2.00000000,2.00000000);
        vec2 xy=p*scale-vec2(748.50000000,158.50000000);
        float x=xy.x;
        float u=x-253.0000;
        float d=xy.y-124.0000+u*(1.2800000+u*0.00400000);
        float fade=smoothstep(235.0000,241.0000,x)*(1.-smoothstep(260.0000,264.0000,x));
        fade*=smoothstep(-1.16,1.02,d)*(1.-smoothstep(20.8000,23.8000,d));
        fade*=smoothstep(.01,.26,t);
        if(fade>.0001) {
            float along=271.00000+.149*u;
            float z=along-253.0000;
            float v=124.0000-z*(1.2800000+z*0.00400000)+max(.24,d);
            vec2 sample_at=p+(vec2(along,v)-xy)/scale;
            return vec4(textureLod(plate,(sample_at-cg_sheet.xy)/cg_sheet.zw,0.).rgb,fade);
        }
    }
    return vec4(0.);
}

vec4 rim_threads(sampler2D plate,vec2 p,float shut,out float behind) {
    vec2 span=vec2(2.0000000,2.0000000);
    vec2 q=p*span-vec2(748.5000000,158.5000000);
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

// Remove only the pen that belongs to this moving eyelid. The two
// source samples come from the same lock or the adjacent orbital skin.
vec4 crease_bank(sampler2D plate,vec2 p,int i,float t,out float beyond) {
    beyond=0.;
    vec4 key=vec4(0.);
    vec4 axis=vec4(0.);
    vec4 co=vec4(0.);
    vec4 last=vec4(0.);
    vec2 flow=vec2(0.);
    if(iris_slot==994) {
        if(i==0) {
            key=vec4(404.75,94.75,2.,2.);
            axis=vec4(0.974008,0.2265135,44.1474801,2.69);
            co=vec4(-18.7620899,5.4767215,1.7578175,3.4439836);
            last=vec4(16.6300074,-8.7477758,-0.23,-0.21);
            flow=vec2(1.03,0.);
        }
        if(i==1) {
            key=vec4(479.25,131.,2.,2.);
            axis=vec4(0.9456866,0.3250798,50.7567729,2.92);
            co=vec4(-29.729843,2.3429466,15.2100247,7.9758628);
            last=vec4(14.8307953,-10.4549695,-0.68,-0.84);
            flow=vec2(0.62,0.);
        }
    }
    if(iris_slot==1070) {
        if(i==0) {
            key=vec4(327.4043433,209.3793103,2.4175,2.4166667);
            axis=vec4(0.9837878,-0.1793363,97.5820168,3.94);
            co=vec4(-44.1893968,8.4602683,22.5742595,-22.5496399);
            last=vec4(21.3300006,13.9109178,0.53,0.68);
            flow=vec2(0.,0.);
        }
        if(i==1) {
            key=vec4(479.6277146,192.,2.4175,2.4166667);
            axis=vec4(0.9942739,-0.1068612,107.6162163,3.49);
            co=vec4(-34.3436857,4.541217,22.0666338,-3.2949024);
            last=vec4(12.2047943,-1.2442466,-0.72,-0.09);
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

vec3 finish_eye(sampler2D plate, vec3 source, vec2 p, int i, float shut, out float fr_readable) {
 fr_readable=1.;
    float clear_eyelid=temple_gate(source,p,i);
    if(clear_eyelid>.0001) {
        vec4 crossing=side_lock(plate,p,i,shut);
        source=mix(source,crossing.rgb,crossing.a*clear_eyelid);
        clear_eyelid*=1.-crossing.a;
    }
    if(iris_slot==994 && i==0) {
        vec2 span=vec2(2.0000000,2.0000000);
        vec2 q=p*span-vec2(848.8000000,189.7000000);
        vec2 axis=vec2(0.680000,0.733000);
        float edge=length(vec2(dot(q,axis)/7.40000,dot(q,vec2(-axis.y,axis.x))/3.30000));
        if(edge<1.2) {
            float touch=(1.-smoothstep(.62,1.2,edge))*smoothstep(.137,.58,shut);
            vec2 offset=(vec2(4.700000,-5.800000)-q*0.00000)/span;
            vec3 next_to=textureLod(plate,(p+offset-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
            source=mix(source,next_to,touch);
            clear_eyelid*=1.-touch;
        }
    }
    if(iris_slot==1070 && i==1) {
        vec2 span=vec2(2.4175000,2.4166667);
        vec2 q=p*span-vec2(1276.0000000,507.5000000);
        float rim=q.x-q.y*0.021000;
        float narrow=smoothstep(-.75,1.15,rim)*(1.-smoothstep(10.9,13.4,rim));
        narrow*=smoothstep(-18.,-6.2,q.y)*(1.-smoothstep(11.,18.,q.y));
        narrow*=smoothstep(.009,.29,shut);
        if(narrow>.001) {
            vec2 offset=vec2(0.021000,1.)*(-23.0-.81*q.y)/span;
            vec3 hair=textureLod(plate,(p+offset-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
            source=mix(source,hair,narrow);
            clear_eyelid*=1.-narrow;
        }
    }
    if(clear_eyelid<.001) {return source;}
    float beyond=0.;
    vec4 bank=crease_bank(plate,p,i,shut,beyond);
    source=mix(source,bank.rgb,bank.a*clear_eyelid);
    vec4 locks_above=vec4(0.);
    if(iris_slot==994 && i==0) {
        float on_root=0.;
        locks_above=rim_threads(plate,p,shut,on_root);
        source=mix(source,locks_above.rgb,locks_above.a*on_root);
    }
 if(iris_slot==579 && i==1 && p.x>207.25 && p.x<211.97 && p.y>129.31 && p.y<134.87) {
  float warmth=smoothstep(207.25,208.54,p.x)*(1.-smoothstep(210.93,211.97,p.x));
  warmth*=smoothstep(129.31,131.63,p.y)*(1.-smoothstep(133.32,134.87,p.y));
  vec3 part_top=textureLod(plate,(vec2(p.x-.1,129.49)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
  vec3 part_bottom=textureLod(plate,(vec2(p.x+.1,134.93)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
  vec3 lock=mix(part_top,part_bottom,smoothstep(129.46,134.86,p.y));
  return mix(source,lock,warmth*smoothstep(.029,.381,shut));
 }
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
    fill.a*=clear_eyelid;
    fill.rgb=mix(fill.rgb,source,beyond);
    if(iris_slot==994 && i==0) {
        fill.rgb=mix(fill.rgb,locks_above.rgb,locks_above.a);
    }
 if(iris_slot==910 && i==0) {
  float across=265.87+.716*(p.x-158.);
  float side=smoothstep(157.64,158.47,p.x)*(1.-smoothstep(164.5,166.42,p.x));
  side*=smoothstep(263.5,265.3,p.y)*(1.-smoothstep(272.3,274.22,p.y));
  float blue=smoothstep(-.017,.026,source.b-source.r);
  vec2 nearby=vec2(157.17,clamp(p.y-.52*(p.x-158.),266.,271.));
  vec3 bank=textureLod(plate,(nearby-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
  float dark=smoothstep(-.68,.69,p.y-across);
  vec3 skin_edge=textureLod(iris_patch,(vec2(164.7,266.3)-iris_crop.xy)/iris_crop.zw,0.).rgb;
  fill.rgb=mix(fill.rgb,mix(skin_edge,mix(bank,source,blue),dark),side);
  fill.a=max(fill.a,side);
 }
 if(iris_slot==911 && i==0) {
  // Follow the real fine lock across its two light gaps. The old chart
  // supplied a second stroke just above this one, detached from its root.
  float cross_fade=smoothstep(255.2,257.8,p.y)*(1.-smoothstep(264.81,266.1,p.y));
  float taper=1.-smoothstep(164.19,165.51,p.x);
  fill.a*=1.-taper*cross_fade;
  float remove_tip=cross_fade*smoothstep(163.21,164.5,p.x)*(1.-smoothstep(171.25,172.52,p.x));
  vec3 backing=textureLod(iris_patch,(vec2(p.x,265.62)-iris_crop.xy)/iris_crop.zw,0.).rgb;
  fill.rgb=mix(fill.rgb,backing,remove_tip);
 }
 if(iris_slot==683 && i==0) {
  float edge=155.76+.93*(p.y-234.4);
  float bridge=smoothstep(232.16,234.6,p.y)*(1.-smoothstep(236.7,238.63,p.y));
  bridge*=1.-smoothstep(edge-.79,edge+.46,p.x);
  vec2 inside=p+vec2(-2.6,.74);
  vec3 dark_strand=textureLod(plate,(inside-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
  fill.rgb=mix(fill.rgb,dark_strand,bridge);
 }
 if(iris_slot==658 && i==0) {
  float split_y=255.07+.548*(p.x-259.);
  float dy_side=p.y-split_y;
  float patch_span=smoothstep(249.43,252.57,p.x)*(1.-smoothstep(266.6,269.12,p.x));
  patch_span*=smoothstep(-6.06,-4.82,dy_side)*(1.-smoothstep(1.15,2.55,dy_side));
  float warmth=smoothstep(246.63,248.86,p.y);
  float weight_side=patch_span*warmth*smoothstep(.015,.50,shut);
  vec2 bank_uv=(p+vec2(-1.7,5.85)-cg_sheet.xy)/cg_sheet.zw;
  vec3 bank=textureLod(plate,bank_uv,0.).rgb;
  vec3 ground=textureLod(iris_patch,(vec2(262.45,252.3)-iris_crop.xy)/iris_crop.zw,0.).rgb;
  float tint=smoothstep(251.,261.4,p.x);
  ground-=vec3(.003,.052,.035)*(1.-tint);
  vec3 match_side=mix(ground,bank,smoothstep(-.83,.76,dy_side));
  fill.a=max(fill.a,weight_side);
  fill.rgb=mix(fill.rgb,match_side,weight_side/max(.0001,fill.a));
 }
 if(iris_slot==910 && i==1) {
  float across_y=158.31+.511*(p.x-275.);
  float gate_side=smoothstep(270.66,272.51,p.x)*(1.-smoothstep(281.85,283.33,p.x));
  gate_side*=smoothstep(-2.23,-1.24,p.y-across_y)*(1.-smoothstep(.79,1.74,p.y-across_y));
  float old_tip=1.-smoothstep(.04,.46,source.r-.53)*smoothstep(.31,.92,across_y-p.y);
  float expose=old_tip*gate_side*smoothstep(.035,.60,shut);
  vec2 lift_to=vec2(273.74+.06*(p.x-274.),155.12+.184*(p.x-274.));
  vec3 at_lock=textureLod(plate,(lift_to-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
  vec3 under=textureLod(iris_patch,(vec2(273.86,162.37)-iris_crop.xy)/iris_crop.zw,0.).rgb;
  vec3 strand_tip=mix(at_lock,under,smoothstep(-.32,.86,p.y-across_y));
  fill.a=max(fill.a,expose);
  fill.rgb=mix(fill.rgb,strand_tip,expose/max(.0001,fill.a));
 }
 if(iris_slot==1142 && i==0) {
  float ring=smoothstep(524.87,525.77,p.x)*(1.-smoothstep(526.82,527.69,p.x));
  ring*=smoothstep(125.98,127.74,p.y)*(1.-smoothstep(130.04,131.39,p.y));
  vec3 clean=textureLod(iris_patch,(vec2(527.19,130.26)-iris_crop.xy)/iris_crop.zw,0.).rgb;
  fill.a=max(fill.a,ring);
  fill.rgb=mix(fill.rgb,clean,ring/max(.0001,fill.a));
 }
 if(iris_slot==192 && i==2) {
  float patch_gate=smoothstep(662.5,664.44,p.x)*(1.-smoothstep(668.03,670.48,p.x));
  patch_gate*=smoothstep(57.91,59.41,p.y)*(1.-smoothstep(61.95,63.27,p.y));
  vec3 clean=textureLod(plate,(vec2(669.51,63.41)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
  fill.a=max(fill.a,patch_gate);
  fill.rgb=mix(fill.rgb,clean,patch_gate/max(.0001,fill.a));
 }
 if(iris_slot==783 && i==0) {
  float tail=smoothstep(175.24,176.93,p.x)*(1.-smoothstep(177.82,178.89,p.x));
  tail*=smoothstep(355.18,356.94,p.y)*(1.-smoothstep(358.68,360.31,p.y));
  vec3 clean=textureLod(plate,(vec2(179.66,p.y)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
  fill.a=max(fill.a,tail);
  fill.rgb=mix(fill.rgb,clean,tail/max(.0001,fill.a));
 }
 if(iris_slot==948 && i==1) {
  float from_side=p.x-(311.55-.87*(p.y-169.));
  float patch_gate=smoothstep(159.49,163.08,p.y)*(1.-smoothstep(170.81,173.98,p.y));
  patch_gate*=smoothstep(-4.9,-3.54,from_side)*(1.-smoothstep(315.28,317.56,p.x));
  vec2 lock_uv=(vec2(305.83+max(.0,from_side),177.15)-cg_sheet.xy)/cg_sheet.zw;
  vec3 strand=textureLod(plate,lock_uv,0.).rgb;
  vec3 soft_skin=textureLod(iris_patch,(vec2(306.46,168.69)-iris_crop.xy)/iris_crop.zw,0.).rgb;
  vec3 resolved=mix(soft_skin,strand,smoothstep(-.72,.63,from_side));
  fill.a=max(fill.a,patch_gate);
  fill.rgb=mix(fill.rgb,resolved,patch_gate/max(.0001,fill.a));
 }
 if(iris_slot==1142 && i==0) {
  float lower_grain=smoothstep(145.57,148.93,p.y)*smoothstep(528.14,531.55,p.x);
  float upper_grain=(1.-smoothstep(128.14,130.02,p.y))*smoothstep(529.78,531.36,p.x);
  float intact=smoothstep(.025,.063,source.b-source.r)*smoothstep(530.91,532.92,p.x);
  fill.a*=1.-max(max(lower_grain,upper_grain),intact);
 }
 if(iris_slot==718 && i==2) {
  float red=length((p-vec2(654.79,292.53))/vec2(1.69,3.49));
  if(red<1.53) {
   vec2 near_skin=vec2(658.65,clamp(p.y,290.6,294.62));
   vec3 tone=textureLod(iris_patch,(near_skin-iris_crop.xy)/iris_crop.zw,0.).rgb;
   float lift=(1.-smoothstep(.5,1.53,red))*smoothstep(.102,.38,shut);
   source=mix(source,tone,lift);
  }
 }
 if(iris_slot==187 && i==0) {
  float corner=smoothstep(230.15,232.36,p.y)*(1.-smoothstep(236.,238.15,p.y));
  float lock=181.88+.232*(p.y-232.1);
  fill.a*=mix(1.,smoothstep(lock-.25,lock+.85,p.x),corner);
 }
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
 bool high_tip=(iris_slot==481 && i==0);
 if((iris_slot==40||iris_slot==41||iris_slot==42) && i==1) {
  high_tip=high_tip || (p.x>230.31 && p.x<233.04 && p.y>85.64 && p.y<88.72);
 }
 if((iris_slot==40||iris_slot==41||iris_slot==42) && i==1) {
  high_tip=high_tip || (p.x>231.02 && p.x<232.83 && p.y>84.03 && p.y<=85.64);
 }
 if(iris_slot==910 && i==0) {
  high_tip=high_tip || (p.x>157.63 && p.x<162.6 && p.y>263.48 && p.y<270.3);
 }
 if(iris_slot==658 && i==0) {
  high_tip=high_tip || (p.x>249.42 && p.x<269.13 && p.y>247.38 && p.y<261.36);
 }
 if(iris_slot==910 && i==1) {
  high_tip=high_tip || (p.x>270.64 && p.x<283.35 && p.y>154.6 && p.y<162.17);
 }
 if(!high_tip && (y<min(top-1.82*w,meet-w) || y>max(low+2.3*w,meet+w))) {if(!lf_valid){return source;} lf_skip=true;}

 float aa=clamp(.125*w,.57,1.34);
 if((iris_slot==910) && i==1) {
     float glint_dist=length(p-vec2(283.640,200.610));
     soft*=smoothstep(1.850,3.050,glint_dist);
 }
 if((iris_slot==1000) && i==0) {
     float glint_dist=length(p-vec2(431.400,235.430));
     soft*=smoothstep(1.430,2.630,glint_dist);
 }
 if((iris_slot==1000) && i==1) {
     float glint_dist=length(p-vec2(486.020,251.020));
     soft*=smoothstep(1.230,2.430,glint_dist);
 }
 if(iris_slot==739||iris_slot==1076) {
  aa=mix(aa,iris_slot==739?1.32:1.09,smoothstep(.044,.245,t));
 }
 if((iris_slot==683) && i==1) {
     float glint_dist=length(p-vec2(276.800,192.930));
     soft*=smoothstep(1.990,3.190,glint_dist);
 }
 if((iris_slot==719) && i==1) {
     float glint_dist=length(p-vec2(499.680,174.580));
     soft*=smoothstep(0.880,2.080,glint_dist);
 }
 if((iris_slot==978) && i==0) {
     float glint_dist=length(p-vec2(106.230,163.430));
     soft*=smoothstep(0.910,2.110,glint_dist);
 }
 if((iris_slot==857) && i==1) {
     float glint_dist=length(p-vec2(562.160,259.170));
     soft*=smoothstep(0.970,2.170,glint_dist);
 }
 if((iris_slot==663) && i==1) {
     float glint_dist=length(p-vec2(484.255,129.500));
     soft*=smoothstep(0.990,2.190,glint_dist);
 }
 if((iris_slot==948) && i==0) {
     float glint_dist=length(p-vec2(232.120,140.830));
     soft*=smoothstep(1.290,2.490,glint_dist);
 }
 if((iris_slot==948) && i==1) {
     float glint_dist=length(p-vec2(292.990,174.500));
     soft*=smoothstep(0.990,2.190,glint_dist);
 }
 if((iris_slot==1096) && i==1) {
     float glint_dist=length(p-vec2(562.440,155.750));
     soft*=smoothstep(0.910,2.110,glint_dist);
 }
 vec2 rest=texelFetch(cg_lookup,ivec2(i,17),0).xy;
 float rest_arc=rest.x+k*(rest.y+flow.z*k);
 float painted=mix(top,contour.y,.48);
 float start=mix(painted,rest_arc,smoothstep(.08,.63,t));
 float center=mix(start,meet,t)-.59*w*(1.-k*k)*4.*t*(1.-t);
 float phase=mix(k,z,t);
 float span=clamp(1.-phase*phase,0.,1.);
 float taper=pow(span,.54);
 if(iris_slot==192||iris_slot==663||iris_slot==683||iris_slot==910||iris_slot==911||iris_slot==948||iris_slot==1134) {
  float turn=smoothstep(.049,.32,t)*(1.-smoothstep(.45,.928,t));
  float rise=iris_slot==192?(i==0?.86:(i==1?.99:.48)):(i==0?.49:.59);
  float slope=i==0?.238:(i==1?.176:.104);
  center-=w*(rise+slope*outer)*span*turn;
  aa=mix(aa,1.24,smoothstep(.055,.263,t));
 }
 // Lift the underside from the exact open contour. The shrinking gap is
 // continuous, including the last narrow sliver of exposed iris.
 if(iris_slot==663||iris_slot==998||iris_slot==1000||iris_slot==725||iris_slot==948||iris_slot==619||iris_slot==1134) {
  float bend=smoothstep(.093,.318,t)*(1.-smoothstep(.47,.68,t));
  bend*=smoothstep(.087,.29,abs(s))*(1.-smoothstep(.83,1.06,abs(s)));
  float limb=local_outline(clamp(u-.073,0.,1.),i).z+local_outline(clamp(u+.073,0.,1.),i).z;
  float end=local_outline(clamp(u-.149,0.,1.),i).z+local_outline(clamp(u+.149,0.,1.),i).z;
  float tidy=.18*low+.252*limb+.158*end;
  float press=iris_slot==998||iris_slot==1000||iris_slot==663?.96:.72;
  low=mix(low,tidy,bend*press);
  aa+=.266*bend;
 }
 float height=max(.01,low-painted);
 float roundness=1.-smoothstep(.68,.99,abs(s));
 float midspan=texelFetch(cg_lookup,ivec2(i,14),0).w;
 float remaining=1.-smoothstep(.13,.93,t);
 float amount=mix(height,max(.015,midspan)*max(.0,1.-.90*k*k),smoothstep(.18,.58,t));
 float swept=center+remaining*amount;
 float mouth=mix(low-.22*w,swept,smoothstep(.06,.55,t));
 mouth=min(mouth,low+.07*w);
 if((iris_slot==925||iris_slot==927) && i==0) {
  float motion_gate=smoothstep(.083,.247,t)*(1.-smoothstep(.431,.594,t));
  motion_gate*=smoothstep(179.68,184.77,p.x)*(1.-smoothstep(198.8,204.98,p.x));
  float rim_height=213.17+3.78*smoothstep(188.5,203.2,p.x);
  float rim_limit=y+.843*(rim_height-p.y);
  float intersection=max(.0,1.-abs(mouth-rim_limit)/1.18);
  float rounded=min(mouth,rim_limit)-.295*intersection*intersection;
  mouth=mix(mouth,rounded,motion_gate);
 }
 float bottom=max(center,mouth);
 if(iris_slot==1111) {
  // The source lower rim reaches the nasal wing sharply. Contract its
  // visible area towards the current lash, so it cannot form an upright spur.
  float near_nose=(i==1?-s:s);
  float gate=smoothstep(.53,.83,near_nose)*smoothstep(.037,.265,t);
  float limit=center+min(height,midspan)*max(.0,1.-near_nose*near_nose)*remaining;
  bottom=mix(bottom,min(bottom,limit),gate);
 }
 if(iris_slot==192||iris_slot==663||iris_slot==683||iris_slot==910||iris_slot==911||iris_slot==948||iris_slot==1134) {
  float lead=smoothstep(.078,.357,t)*(1.-smoothstep(.52,.865,t));
  bottom+=w*(i<2?.38:.21)*lead*span;
  bottom-=w*.22*smoothstep(.55,.974,abs(k))*lead;
 }
 float reveal=smoothstep(-aa,aa,y-center)*(1.-smoothstep(-aa,aa,y-bottom));
 reveal*=1.-smoothstep(.82+.08*(1.-t),1.035,abs(s));
 reveal*=smoothstep(.08*w,.63*w,bottom-center);
 float lower_keep=(1.-smoothstep(.17,.50,t))*smoothstep(-1.25*w,-.48*w,y-low);
 lower_keep*=smoothstep(-aa,aa,y-center)*roundness;
 if(iris_slot==663||iris_slot==998||iris_slot==1000||iris_slot==725||iris_slot==948||iris_slot==619||iris_slot==1134) {
  float rise=smoothstep(.127,.362,t);
  float edge=smoothstep(.081,.45,abs(s));
  lower_keep*=1.-rise*(.53+.47*edge);
 }
 if(iris_slot==481 && i==0) {
  float outer_edge=smoothstep(.776,.992,s)*smoothstep(.046,.256,t);
  reveal*=1.-.83*outer_edge;
 }
 if(iris_slot==1111) {
  float wing_side=(i==1?-s:s);
  float smooth_tip=smoothstep(.52,.79,wing_side)*smoothstep(.046,.29,t);
  lower_keep*=1.-smooth_tip*smoothstep(bottom-.11*w,bottom+.094*w,y);
 }
 float eye=max(reveal,lower_keep);
 // The moving margin has an opaque core and brown tapered outer hairs.
 // Its hue and pressure are bound to this eye, independently of skin.
 vec3 shade=vec3(texelFetch(cg_lookup,ivec2(3*i,19),0).w,texelFetch(cg_lookup,ivec2(3*i+1,19),0).w,texelFetch(cg_lookup,ivec2(3*i+2,19),0).w);
 float wing=smoothstep(.27,.86,outer);
 float tip=smoothstep(.52,1.,abs(s));
 vec3 pigment=shade+vec3(.055,.020,.020)*(.53+.47*tip);
 pigment+=vec3(.225,.117,.095)*(tip*.88+.11*wing);
 float pressure=mix(.54,.416,t)*(1.+.17*outer+.19*wing);
 float radius=w*pressure*taper*(iris_slot==739?1.22:1.0);
    if(lf_skip) {return lf_follow(plate,(p-cg_sheet.xy)/cg_sheet.zw,chart.zw/(max(.00001,dot(chart.zw,chart.zw))*metric.xy*cg_sheet.zw),vec2(-chart.w,chart.z)/(max(.00001,dot(chart.zw,chart.zw))*metric.xy*cg_sheet.zw),source,i,u,y,center,painted,radius,w,shut);}
 float dist=abs(y-center);
 if(iris_slot==658 || iris_slot==683 || iris_slot==1111) {
  float crossed=smoothstep(radius+.03*w,radius+max(.46*w,1.85),center-y);
  float after=smoothstep(.18*w,.62*w,y-bottom)*smoothstep(.494,.891,t);
  fr_readable=max(crossed,after)*(1.-smoothstep(.002,.093,eye));
  fr_readable=max(fr_readable,smoothstep(.79,.957,t));
 }
 float band=1.-smoothstep(radius-aa,radius+aa,dist);
 band*=1.-smoothstep(.897,1.019,abs(s));
 float curl=wing*(1.-smoothstep(.82,1.,outer));
 float strand=abs(y-center+w*(.28+.33*outer));
 float bristle=1.-smoothstep(.025*w,.13*w+.43*aa,strand);
 bristle*=curl*(.72+.24*t);
 if(iris_slot==739||iris_slot==1076) {
  bristle*=.434;
 }
 if((iris_slot==192 && i==2)||(iris_slot==948 && i==1)) {
  float trim=smoothstep(.56,.896,t)*smoothstep(.653,.965,outer);
  bristle*=1.-.773*trim;
  band*=1.-.388*trim;
 }
 if(iris_slot==579 && i==1) {
  float fade=smoothstep(.53,.89,t)*smoothstep(196.38,201.2,p.x);
  bristle*=1.-fade;
  band*=1.-fade*smoothstep(200.3,202.34,p.x);
 }

 if(iris_slot==673||iris_slot==716||iris_slot==949||iris_slot==950||iris_slot==951||iris_slot==1070||iris_slot==1111||iris_slot==1143) {bristle*=.168;}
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
 if(iris_slot==1111) {
  float inner=(i==1?-s:s);
  lower*=1.-smoothstep(.48,.78,inner);
 }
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
 if(iris_slot==579) {
  // Leave dark-on-dark junctions with the live ink until it moves past the root.
  fringe*=smoothstep(.10,.36,t);
 }
 if((iris_slot==192||iris_slot==663||iris_slot==683||iris_slot==910||iris_slot==911||iris_slot==948||iris_slot==1134)) {
  fringe*=1.-smoothstep(-1.02,-.49,(y-center)/w);
 }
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
 if(iris_slot==673||iris_slot==716||iris_slot==949||iris_slot==950||iris_slot==951||iris_slot==1070||iris_slot==1111) {
  fringe*=1.-smoothstep(-1.02,-.38,(y-center)/w);
  float paint=1.-smoothstep(.403,.752,max(fill.r,fill.g));
  float coverage=1.-smoothstep(-.95,-.37,(y-center)/w);
  fringe=max(fringe,paint*coverage);
 }
 if((iris_slot==40 && (i==1)) || (iris_slot==41 && (i==1)) || (iris_slot==42 && (i==1)) || (iris_slot==619 && (i==0))) {
  // Reconstruct a tip only on the newly uncovered side of the brush.
  float margin=smoothstep(.61*radius,1.27*radius,center-y);
  fringe*=margin*(1.-smoothstep(.0,.29,eye));
 }
 if((iris_slot==187 && (i==0 || i==1 || i==2))) {
  // Reconstruct a tip only on the newly uncovered side of the brush.
  float margin=smoothstep(.61*radius,1.27*radius,center-y);
  fringe*=margin*(1.-smoothstep(.0,.29,eye));
 }
 if((iris_slot==12 && (i==1)) || (iris_slot==40 && (i==0)) || (iris_slot==41 && (i==0)) || (iris_slot==42 && (i==0)) || (iris_slot==974 && (i==0 || i==1)) || (iris_slot==1142 && (i==0 || i==1 || i==2))) {
  float tip_visible=smoothstep(.61*radius,1.27*radius,center-y);
  fringe*=tip_visible*(1.-smoothstep(.0,.29,eye));
 }
 if(iris_slot==994 || iris_slot==1070) {
  float edge_lift=1.-smoothstep(-1.04,-.34,(y-center)/w);
  float hair_value=1.-smoothstep(.46,.80,max(fill.r,fill.g));
  if(iris_slot==994) {
   hair_value=max(hair_value,(1.-smoothstep(.64,.815,fill.g))*smoothstep(-.062,.014,fill.b-fill.g));
  }
  fringe=hair_value*edge_lift*(1.-smoothstep(.27,.68,(y-top)/max(w,low-top)));
 }
 if(iris_slot==658) {fringe*=fr_readable;}
 result=mix(result,fill.rgb,fringe);
 if((iris_slot==192||iris_slot==663||iris_slot==683||iris_slot==910||iris_slot==911||iris_slot==948||iris_slot==1134)) {
  float depth_lock=(y-center)/w;
  float reveal_tip=1.-smoothstep(-.52,.01,depth_lock);
  float touch=1.-smoothstep(-.38,.49,depth_lock);
  float paint=1.-smoothstep(.40,.78,max(fill.r,fill.g));
  float coverage=1.-smoothstep(-1.02,-.47,depth_lock);
  vec3 lock_tone=mix(min(result,fill.rgb),fill.rgb,touch);
  result=mix(result,lock_tone,paint*coverage);
 }
 if(iris_slot==579 && i==1) {
  float lock_x=200.02+.184*(p.y-127.5);
  float lock_width=mix(1.12,.16,smoothstep(127.68,134.12,p.y));
  float taper_lock=1.-smoothstep(lock_width-.51,lock_width+.6,abs(p.x-lock_x));
  taper_lock*=smoothstep(126.96,129.89,p.y)*(1.-smoothstep(133.08,134.86,p.y));
  vec3 lock_ink=textureLod(iris_patch,(vec2(200.46,127.53)-iris_crop.xy)/iris_crop.zw,0.).rgb;
  result=mix(result,lock_ink,.86*taper_lock*smoothstep(.045,.345,t));
 }
 if(iris_slot==910 && i==1) {
  float arc_gap=p.y-(158.31+.511*(p.x-275.));
  float near_root=smoothstep(271.86,273.51,p.x)*(1.-smoothstep(279.93,282.14,p.x));
  float early_edge=smoothstep(1.36,2.02,arc_gap)*(1.-smoothstep(2.56,3.35,arc_gap));
  early_edge*=(1.-smoothstep(.176,.318,t))*smoothstep(.20,.56,result.r);
  near_root*=smoothstep(-.61,.13,arc_gap)*max(early_edge,1.-smoothstep(1.57,2.42,arc_gap));
  float still_covered=.86*(1.-smoothstep(.138,.56,t));
  vec2 bank_uv=(vec2(273.74+.06*(p.x-274.),155.12+.184*(p.x-274.))-cg_sheet.xy)/cg_sheet.zw;
  vec3 hair_bank=textureLod(plate,bank_uv,0.).rgb;
  result=mix(result,hair_bank,near_root*still_covered);
 }
 return lf_follow(plate,(p-cg_sheet.xy)/cg_sheet.zw,chart.zw/(max(.00001,dot(chart.zw,chart.zw))*metric.xy*cg_sheet.zw),vec2(-chart.w,chart.z)/(max(.00001,dot(chart.zw,chart.zw))*metric.xy*cg_sheet.zw),mix(source,result,fill.a*soft),i,u,y,center,painted,radius,w,shut);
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
// The original bangs and their cast shadows remain in picture space.
// Only extend those tips that the open lashes hid in the source drawing.
vec3 detail_plate(sampler2D art,vec2 q) {
 return textureLod(art,(q-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
}
float detail_span(float x,float a,float b,float margin) {
 return smoothstep(a-margin,a+margin,x)*(1.-smoothstep(b-margin,b+margin,x));
}
float detail_lock(vec2 p,float left,float right,float tip,float edge) {
 return detail_span(p.x,left,right,edge)*(1.-smoothstep(tip-.46,tip+.48,p.y));
}
vec3 warm_lock(sampler2D art,vec3 result,vec2 p,vec2 stem,float row,vec2 tip,float onset) {
 float t=clamp((p.y-row)/max(.001,tip.y-row),0.,1.);
 float left=mix(stem.x,tip.x,t)-.56*t*(1.-t);
 float right=mix(stem.y,tip.x,t)+.62*t*(1.-t);
 float u=clamp((p.x-left)/max(.1,right-left),.0,1.);
 float fade=smoothstep(row-.36,row+1.53,p.y)*detail_lock(p,left,right,tip.y,.63);
 vec3 lock=detail_plate(art,vec2(mix(stem.x+.38,stem.y-.47,u),row));
 return mix(result,lock,fade*onset);
}
// Coordinates are for the NAR16 chart, including the original 3/4 tilt.
// Axes of the upper and temporal strands have independent directions.
vec3 arc683(sampler2D art,vec3 result,vec2 spot,vec4 section,vec4 head,float clear) {
 float along=spot.y;
 float t=clamp((along-section.z)/(section.w-section.z),0.,1.);
 float inset=4.*t*(1.-t);
 float left=mix(section.x,head.x,t)+head.y*inset;
 float right=mix(section.y,head.x,t)+head.z*inset;
 if(spot.x>=left-head.w && spot.x<=right+head.w && along>=section.z-.65 && along<section.w+1.18) {
  float u=clamp((spot.x-left)/max(.19,right-left),0.,1.);
  float row=section.z-.58+.72*t;
  vec2 sample_at=vec2(mix(section.x+.63,section.y-.63,u),row);
  sample_at+=(sample_at.y-section.z)*vec2(.17,0.);
  if(section.z>400.) {
   sample_at=sample_at.yx;
  }
  vec2 q=(sample_at-vec2(239.218643,-.5))/vec2(1.80070343,1.8);
  vec3 tone=detail_plate(art,q);
  float tip_end=1.-smoothstep(section.w-.93,section.w+.34,along);
  float side=detail_span(spot.x,left,right,head.w);
  float softness=smoothstep(section.z-.58,section.z+2.23,along);
  float shadow=1.-.11*smoothstep(.38,1.,t)-.08*smoothstep(.6,.97,abs(u-.5)*2.);
  result=mix(result,tone*shadow,clear*tip_end*side*softness);
 }
 return result;
}
// Piecewise affine transfer between measured positions on two horizontal
// sections of the same strand. Skin gaps are sampled independently, so
// they cannot leave horizontal fragments of the resting crease in front.
float transverse683(float x,float a,float b,float u,float v) {
 return mix(u,v,clamp((x-a)/(b-a),0.,1.));
}
vec3 cap683(sampler2D art,vec2 pos) {
 float t=clamp((pos.y-267.8)/17.64,0.,1.);
 float a=mix(678.77,680.13,t);
 float b=mix(686.54,695.62,t*t*.67+t*.33);
 float c=mix(697.35,700.1,t);
 float d=mix(703.1,709.11,t*t*.3+t*.7);
 float e=mix(712.67,714.23,t);
 float f=mix(718.94,725.2,t*t*.63+t*.37);
 float g=mix(732.12,732.54,t);
 float x=pos.x;
 float source_x;
 if(x<a) {source_x=x-a+678.77;}
 else if(x<b) {source_x=transverse683(x,a,b,678.77,686.54);}
 else if(x<c) {source_x=transverse683(x,b,c,686.54,697.35);}
 else if(x<d) {source_x=transverse683(x,c,d,697.35,703.1);}
 else if(x<e) {source_x=transverse683(x,d,e,703.1,712.67);}
 else if(x<f) {source_x=transverse683(x,e,f,712.67,718.94);}
 else if(x<g) {source_x=transverse683(x,f,g,718.94,732.12);}
 else {source_x=x-g+732.12;}
 vec2 bank=vec2(source_x,267.65+.42*t);
 vec3 paint=detail_plate(art,(bank-vec2(239.218643,-.5))/vec2(1.80070343,1.8));
 float lamp=smoothstep(.517,.863,paint.r);
 paint=mix(paint,paint*vec3(.924,.91,.927),t*.86*(1.-lamp));
 paint+=vec3(.0,.034,.035)*lamp*t;
 return min(vec3(1.),paint);
}
vec3 restore_tips(sampler2D art,vec3 result,vec2 p,int i,float shut,float showable) {
 if(iris_slot==683 && i==0 && p.x>155.1 && p.x<201.7 && p.y>195.3 && p.y<221.4) {
  float touch=smoothstep(.086,.315,shut);
  if(p.x>158.1 && p.x<183.5 && p.y<215.6) {
   // The porcelain highlight above the lashes continues softly into the
   // warm lower surface. The edge of the old eraser is not a colour stop.
   vec2 local=(p-vec2(136.49,138.61))*vec2(1.8007,1.8);
   float dx=local.x-78.;
   float level=local.y-(108.27+.01672*dx*dx);
   float band=detail_span(level,-4.2,6.8,6.2);
   float span=detail_span(local.x,44.1,78.2,3.9);
   float skin=smoothstep(.762,.966,result.r);
   vec3 above=detail_plate(art,vec2(169.04,198.58));
   vec3 below=mix(vec3(.991,.864,.775),vec3(.993,.907,.822),smoothstep(46.,73.,local.x));
   vec3 ramp=mix(above,below,smoothstep(-7.4,13.91,level));
   result=mix(result,ramp,band*span*skin*smoothstep(.18,.427,shut));
   vec2 mark=local-vec2(74.31,108.31);
   mark.x-=.39*mark.y;
   float spot=1.-smoothstep(.43,1.04,length(mark/vec2(3.16,3.21)));
   result=mix(result,ramp,spot*smoothstep(.113,.317,shut));
  }
  if(p.x>175.7 && p.y<205.7) {
   float y=p.y-196.;
   float u=clamp((p.x-177.5-.94*y)/max(.5,6.44-.65*y),0.,1.);
   vec3 strand=detail_plate(art,vec2(178.13+3.67*u,194.48));
   vec3 peach=detail_plate(art,vec2(186.45,195.92));
   vec3 side=mix(detail_plate(art,vec2(169.6,198.11)),peach,smoothstep(178.,185.,p.x));
   // The root crosses under the eyebrow at y=191. Stop below it.
   float start=smoothstep(194.77,196.89,p.y);
   float cone=detail_lock(p,177.48+.98*y,183.92+.27*y,204.56,.72);
   float cover=detail_span(p.x,176.87+.39*y,187.76+.54*y,.64);
   float feather=smoothstep(196.31,198.73,p.y)*(1.-smoothstep(201.72,204.77,p.y));
   float clear=feather*smoothstep(.11,.31,shut)*cover;
   result=mix(result,side,clear);
   result=mix(result,strand,cone*start*touch);
   // The next tuft is separated by an illuminated channel and is
   // always above the lash. Its real source colour must be used here.
   vec3 flank=detail_plate(art,p);
   float cut=189.35+.63*y;
   float edge=detail_span(p.x,cut,cut+6.8,.63)*(1.-smoothstep(201.97,205.66,p.y));
   result=mix(result,flank,edge*smoothstep(.018,.119,shut));
  }
  if(p.x<172.4 && p.y>205.21) {
   vec2 pos=p*vec2(1.80070343,1.8)+vec2(239.218643,-.5);
   float a=pos.x;
   float b=pos.y;
   // Sample the longitudinal section before the two diagonal locks cross
   // the source lash. Keep their illumination and dark inner margins.
   float advance=mix(smoothstep(.013,.079,shut),smoothstep(.082,.263,shut)*showable,smoothstep(526.72,535.28,a));
   float rim=detail_span(b,376.1+.41*(a-528.),390.49+.38*(a-528.),2.37)*detail_span(a,527.21,545.,1.56);
   vec3 low=detail_plate(art,vec2(160.17,206.42));
   vec3 clear=mix(low,vec3(.995,.877,.778),smoothstep(527.26,541.92,a));
   float notch=1.-smoothstep(.64,1.41,length((pos-vec2(531.36,377.92))/vec2(2.8,2.05)));
   rim=max(rim,notch);
   result=mix(result,clear,rim*advance);
   result=arc683(art,result,pos.yx,vec4(373.33,387.68,522.93,544.67),vec4(396.62,.68,.84,1.2),advance);
   float arrival=mix(smoothstep(.024,.177,shut),smoothstep(.095,.347,shut)*showable,smoothstep(525.21,531.83,a));
   result=arc683(art,result,pos.yx,vec4(394.78,406.57,521.49,536.17),vec4(411.97,-.84,.8,1.19),arrival);
  }
 }
 if(iris_slot==683 && i==1 && p.x>222.4 && p.x<278.7 && p.y>147.8 && p.y<180.9) {
  vec2 loc=p*vec2(1.80070343,1.8)+vec2(239.218643,-.5);
  // Rows intersecting the lash contain a mixture of hair and ink. Carry
  // the colour profile just above that intersection down each lock along
  // its own axis. Hair gaps retain the lighting on the original plate.
  float reach=smoothstep(.037,.238,shut)*showable;
  float permanent=smoothstep(.0,.117,shut);
  float a=loc.x;
  float b=loc.y;
  if(a>641. && a<665. && b>289.) {
   // The long inner lock is a pair, with different ends and highlights.
   float y=b-298.;
   float boundary=656.09-.486*max(y,0.)+.0052*y*y;
   float stem=(1.-smoothstep(boundary-.6,boundary+.81,a))*(1.-smoothstep(322.3,324.27,b));
   vec3 ink=detail_plate(art,p);
   result=mix(result,ink,stem*permanent);
   float side=mix(permanent,reach,smoothstep(297.4,301.85,b));
   result=arc683(art,result,loc,vec4(648.28,656.47,298.31,316.39),vec4(658.79,-.92,.68,1.44),side);
  }
  if(a>654. && a<688. && b>271.) {
   float start=mix(permanent,reach,smoothstep(283.67,291.29,b));
   result=arc683(art,result,loc,vec4(658.63,665.96,277.63,298.84),vec4(665.34,-.27,.61,1.19),start);
   start=mix(permanent,reach,smoothstep(281.58,286.19,b));
   result=arc683(art,result,loc,vec4(666.21,680.18,276.51,308.05),vec4(675.81,-.63,1.02,1.46),start);
  }
  float touch=mix(permanent,reach,smoothstep(276.,281.,b));
  if(a>684.) {
   result=arc683(art,result,loc,vec4(687.6,698.84,271.32,293.91),vec4(700.44,-.96,.43,1.24),touch);
   result=arc683(art,result,loc,vec4(704.78,713.79,274.65,290.83),vec4(714.23,-.69,.7,1.1),touch);
   result=arc683(art,result,loc,vec4(720.08,732.74,274.31,297.71),vec4(732.59,-.91,.55,1.22),mix(permanent,reach,smoothstep(277.69,286.25,b)));
  }
  if(a>672. && a<737. && b>267. && b<290.) {
   float weave=smoothstep(268.03,273.14,b)*(1.-smoothstep(280.68,286.06,b));
   weave*=detail_span(a,675.36,732.43,3.17);
   vec3 at=cap683(art,loc);
   float skin=smoothstep(.52,.827,at.r);
   float phase=smoothstep(.017,.138,shut);
   float beyond=mix(phase,reach,smoothstep(278.11,282.76,b));
   float safe=mix(phase,beyond,skin);
   result=mix(result,at,weave*safe);
  }
 }
 if(iris_slot==1111 && i==0 && p.x>488.8 && p.x<562.7 && p.y>151.73 && p.y<185.2) {
  if(p.x>537.21 && p.y>159.55) {
   vec2 local=(p-vec2(463.59,86.39))*vec2(1.8007,1.8);
   float xx=local.x-149.;
   float ridge=145.39+.737*xx+.0122*xx*xx;
   float distance_y=local.y-ridge;
   float zone=detail_span(distance_y,-4.2,5.8,4.24);
   zone*=detail_span(local.x,143.29,167.16,4.83);
   float surface=smoothstep(.626,.83,result.r);
   vec3 above=detail_plate(art,vec2(551.15,163.66));
   vec3 below=vec3(.996,.894,.8);
   vec3 lamp=mix(above,below,smoothstep(-5.1,11.4,distance_y));
   result=mix(result,lamp,zone*surface*smoothstep(.208,.458,shut));
  }
  // The hair is visible from its true root through the crease. Repeat
  // neither the open eyelash contour nor the original thin crease.
  float before=smoothstep(.011,.116,shut);
  float after=smoothstep(.123,.41,shut);
  float exposed=smoothstep(.096,.301,result.r);
  float show=mix(before,after,smoothstep(158.56,167.21,p.y))*exposed;
  result=warm_lock(art,result,p,vec2(498.53,501.98),154.18,vec2(493.61,167.98),show);
  result=warm_lock(art,result,p,vec2(506.86,512.11),154.12,vec2(502.61,167.69),show);
  result=warm_lock(art,result,p,vec2(517.29,530.39),154.42,vec2(512.24,170.51),show);
  result=warm_lock(art,result,p,vec2(533.79,544.33),154.27,vec2(523.32,172.22),show);
 }
 if(iris_slot==1111 && i==1 && p.x>637.2 && p.x<661.4 && p.y>231.2 && p.y<296.7) {
  // Keep only warm-red strands actually present at this same point.
  // Original dark iris, eyelashes and specular highlights are excluded.
  vec3 original=detail_plate(art,p);
  float warm=smoothstep(.004,.019,original.b-original.g)*smoothstep(.174,.302,original.r);
  warm*=1.-smoothstep(.469,.674,original.r);
  float edge=645.75+.266*(p.y-239.);
  edge=min(edge,657.14-.327*(p.y-264.));
  float near_side=smoothstep(edge-5.87,edge-.28,p.x);
  float anchor=smoothstep(233.68,239.12,p.y)*(1.-smoothstep(287.26,294.72,p.y));
  result=mix(result,original,warm*near_side*anchor*smoothstep(.016,.183,shut));
  // Follow the two curving sides of the temple, then recover their
  // native lock colours. Only the actually revealed skin can be replaced.
  if(p.x>638.42 && p.x<659.85 && p.y>236.41 && p.y<279.15) {
   float touch=smoothstep(.176,.537,shut)*showable;
   float u=p.x-640.7;
   float top=258.21-1.34*u-.0104*u*u;
   float bottom=258.21-.016*u*u;
   float cap=detail_span(p.y,top,bottom,.73)*smoothstep(-.31,1.95,u)*(1.-smoothstep(14.26,18.54,u));
   float v=clamp((p.y-top)/max(.28,bottom-top),0.,1.);
   vec3 paint=detail_plate(art,vec2(655.68,237.21+18.04*v));
   result=mix(result,paint,touch*cap);
   u=p.x-647.68;
   top=277.4-1.044*u-.022*u*u;
   bottom=277.4-.153*u+.017*u*u;
   touch*=smoothstep(.531,.818,shut);
   cap=detail_span(p.y,top,bottom,.72)*smoothstep(-.36,1.95,u)*(1.-smoothstep(11.22,14.4,u));
   v=clamp((p.y-top)/max(.28,bottom-top),0.,1.);
   paint=detail_plate(art,vec2(657.46,266.14+11.01*v));
   result=mix(result,paint,touch*cap);
  }
 }
 return result;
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
	vec4 texel = textureLod(TEXTURE,UV,0.);
	vec2 p = cg_sheet.xy+UV*cg_sheet.zw;
	for(int i=0; i<cg_eye_count; i++) {
		float shut = cg_gesture[int(texelFetch(cg_lookup,ivec2(i,6),0).w)].w;
		if(shut>.0001) {
            float fr_reveal=1.;
            texel.rgb = finish_eye(TEXTURE,texel.rgb,p,i,shut,fr_reveal);
 if(iris_slot==658 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.0000000,414.7813570,228.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;

  if(fpos.x>106. && fpos.x<154. && fpos.y>119. && fpos.y<170.) {
   float y=fpos.y-128.;
   float edge=113.20+.941*y-.00635*y*y;
   float original=smoothstep(edge-3.17,edge-1.16,fpos.x);
   texel.rgb=mix(texel.rgb,textureLod(TEXTURE,UV,0.).rgb,original);
  }
  if(fpos.x>44.4 && fpos.x<90. && fpos.y>116.1 && fpos.y<156.) {
   float ridge=122.51+.0113*(fpos.x-92.)*(fpos.x-92.);
   float d=fpos.y-ridge;
   float gate=fr_interval(d,-1.57,3.4,3.9)*fr_interval(fpos.x,49.5,82.1,5.4);
   gate*=smoothstep(.74,.925,texel.r)*smoothstep(.63,.793,texel.g);
   vec3 warm=mix(vec3(.996,.957,.853),vec3(.991,.912,.819),smoothstep(-5.,7.5,d));
   texel.rgb=mix(texel.rgb,warm,gate*smoothstep(.145,.39,shut));
  }

  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_reveal),vec3(74.1,87.13,114.0),vec4(102.55,142.23,-0.2,0.99));
 }
 if(iris_slot==658 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.0000000,560.7813570,108.5000000);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_reveal),vec3(37.15,60.13,120.7),vec4(76.7,169.34,2.31,0.97));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_reveal),vec3(70.27,82.88,113.78),vec4(95.41,147.7,1.32,0.93));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_reveal),vec3(94.39,115.93,115.6),vec4(130.79,153.87,1.78,0.88));
 }
            texel.rgb = restore_tips(TEXTURE,texel.rgb,p,i,shut,fr_reveal);
 if(iris_slot==1111 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_reveal)*smoothstep(.073,.294,shut),vec3(1153.67,1161.47,272.83),vec4(1144.04,301.36,-0.24,0.938));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_reveal)*smoothstep(.073,.294,shut),vec3(1175.15,1199.54,272.88),vec4(1163.13,305.63,-0.33,0.919));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_reveal)*smoothstep(.073,.294,shut),vec3(1204.53,1221.36,272.56),vec4(1183.46,309.17,-0.08,0.964));
  
  if(fpos.y>271.160000 && fpos.y<298.130000) {
   float t=clamp((fpos.y-271.160000)/26.970000,0.,1.);
   vec2 q=mix(vec2(1141.100000,1144.800000),vec2(1129.820000),t)+4.*t*(1.-t)*vec2(0.175015,2.313775);
   float a=fr_interval(fpos.x,q.x,q.y,1.210000)*smoothstep(.0,.172,t)*(1.-smoothstep(.983,1.,t));
   if(a>.0003) {
    float m=clamp((fpos.x-q.x)/max(.14,q.y-q.x),.0,1.);
    float x=mix(1141.630000,1144.270000,m);
    vec3 shade=fr_art(TEXTURE,fref,vec2(x,271.160000));
    float rim=(1.-smoothstep(.01,1.92,min(q.y-fpos.x,fpos.x-q.x)))*smoothstep(.22,.47,t);
    shade*=1.-rim*.156;
    float use_it=smoothstep(.021,.187,shut)*max(min(fr_reveal,1.),smoothstep(.201,.457,shut));
    texel.rgb=mix(texel.rgb,shade,0.992000*a*use_it);
   }
  }
  
  if(fpos.y>270.680000 && fpos.y<302.410000) {
   float t=clamp((fpos.y-270.680000)/31.730000,0.,1.);
   vec2 q=mix(vec2(1155.360000,1162.620000),vec2(1142.230000),t)+4.*t*(1.-t)*vec2(0.723475,3.671045);
   float a=fr_interval(fpos.x,q.x,q.y,1.210000)*smoothstep(.0,.172,t)*(1.-smoothstep(.983,1.,t));
   if(a>.0003) {
    float m=clamp((fpos.x-q.x)/max(.14,q.y-q.x),.0,1.);
    float x=mix(1155.890000,1162.090000,m);
    vec3 shade=fr_art(TEXTURE,fref,vec2(x,270.680000));
    float rim=(1.-smoothstep(.01,1.92,min(q.y-fpos.x,fpos.x-q.x)))*smoothstep(.22,.47,t);
    shade*=1.-rim*.156;
    float use_it=smoothstep(.021,.187,shut)*max(min(fr_reveal,1.),smoothstep(.201,.457,shut));
    texel.rgb=mix(texel.rgb,shade,0.992000*a*use_it);
   }
  }
  
  if(fpos.y>271.830000 && fpos.y<306.800000) {
   float t=clamp((fpos.y-271.830000)/34.970000,0.,1.);
   vec2 q=mix(vec2(1174.860000,1200.890000),vec2(1161.730000),t)+4.*t*(1.-t)*vec2(-2.860518,5.774519);
   float a=fr_interval(fpos.x,q.x,q.y,1.210000)*smoothstep(.0,.172,t)*(1.-smoothstep(.983,1.,t));
   if(a>.0003) {
    float m=clamp((fpos.x-q.x)/max(.14,q.y-q.x),.0,1.);
    float x=mix(1175.390000,1200.360000,m);
    vec3 shade=fr_art(TEXTURE,fref,vec2(x,271.830000));
    float rim=(1.-smoothstep(.01,1.92,min(q.y-fpos.x,fpos.x-q.x)))*smoothstep(.22,.47,t);
    shade*=1.-rim*.156;
    float use_it=smoothstep(.021,.187,shut)*max(min(fr_reveal,1.),smoothstep(.201,.457,shut));
    texel.rgb=mix(texel.rgb,shade,0.992000*a*use_it);
   }
  }
  
  if(fpos.y>271.630000 && fpos.y<310.590000) {
   float t=clamp((fpos.y-271.630000)/38.960000,0.,1.);
   vec2 q=mix(vec2(1204.890000,1223.470000),vec2(1181.620000),t)+4.*t*(1.-t)*vec2(0.974846,7.124283);
   float a=fr_interval(fpos.x,q.x,q.y,1.210000)*smoothstep(.0,.172,t)*(1.-smoothstep(.983,1.,t));
   if(a>.0003) {
    float m=clamp((fpos.x-q.x)/max(.14,q.y-q.x),.0,1.);
    float x=mix(1205.420000,1222.940000,m);
    vec3 shade=fr_art(TEXTURE,fref,vec2(x,271.630000));
    float rim=(1.-smoothstep(.01,1.92,min(q.y-fpos.x,fpos.x-q.x)))*smoothstep(.22,.47,t);
    shade*=1.-rim*.156;
    float use_it=smoothstep(.021,.187,shut)*max(min(fr_reveal,1.),smoothstep(.201,.457,shut));
    texel.rgb=mix(texel.rgb,shade,0.992000*a*use_it);
   }
  }
 }
 if(iris_slot==1111 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_reveal)*smoothstep(.093,.372,shut),vec3(1352.37,1368.77,408.31),vec4(1331.51,428.37,-0.19,0.97));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_reveal)*smoothstep(.093,.372,shut),vec3(1373.87,1393.62,406.37),vec4(1356.92,431.3,0.21,0.91));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_reveal)*smoothstep(.093,.372,shut),vec3(1402.03,1420.62,410.1),vec4(1380.65,442.21,0.36,0.968));
  
  if(fpos.x>1384. && fpos.x<1444. && fpos.y>415. && fpos.y<537.) {
   vec3 orig=textureLod(TEXTURE,UV,0.).rgb;
   float fg=smoothstep(.004,.013,orig.b-orig.g)*smoothstep(.129,.29,orig.r);
   fg*=1.-smoothstep(.445,.66,orig.r);
   float stable=smoothstep(1408.76,1415.38,fpos.x);
   texel.rgb=mix(texel.rgb,orig,stable*fg*smoothstep(.016,.114,shut));
   float u=466.7-fpos.y;
   if(u>0. && u<44.1) {
    float left=1389.62+.631*u+.00218*u*u;
    float right=1389.62+9.77*sqrt(u);
    float hair=fr_interval(fpos.x,left,right,1.45);
    float sample_x=clamp(fpos.x+.77*(fpos.y-439.72),1408.07,1436.13);
    vec3 from=fr_art(TEXTURE,fref,vec2(sample_x,439.72));
    float revealed=smoothstep(.234,.542,texel.r);
    float w=hair*revealed*smoothstep(.11,.302,shut)*smoothstep(.0,2.27,u);
    w*=smoothstep(422.64,431.67,fpos.y);
    texel.rgb=mix(texel.rgb,from,w);
   }
   u=505.42-fpos.y;
   if(u>0. && u<35.6) {
    float left=1400.16+.816*u+.0034*u*u;
    float right=1400.16+10.83*sqrt(u);
    float hair=fr_interval(fpos.x,left,right,1.46);
    vec3 from=fr_art(TEXTURE,fref,vec2(clamp(1423.+.6*(fpos.x-left),1423.,1437.),486.71));
    float exposed=smoothstep(.375,.72,texel.r);
    float w=hair*exposed*smoothstep(.17,.529,shut)*smoothstep(.0,2.66,u);
    w*=smoothstep(470.,481.,fpos.y);
    texel.rgb=mix(texel.rgb,from,w);
   }
   if(fpos.y>500. && fpos.y<535.) {
    float face_edge=1411.54-.52*(fpos.y-505.);
    float side=smoothstep(face_edge-.65,face_edge+1.68,fpos.x);
    float band=fr_interval(fpos.y,505.3,531.2,3.33);
    float glow=smoothstep(.208,.533,texel.r)*smoothstep(.146,.367,orig.r);
    texel.rgb=mix(texel.rgb,orig,glow*side*band*smoothstep(.321,.741,shut));
   }
  }
  
  if(fpos.y>404.620000 && fpos.y<429.570000) {
   float t=clamp((fpos.y-404.620000)/24.950000,0.,1.);
   vec2 q=mix(vec2(1353.790000,1374.240000),vec2(1330.150000),t)+4.*t*(1.-t)*vec2(-2.624424,2.732488);
   float a=fr_interval(fpos.x,q.x,q.y,1.210000)*smoothstep(.0,.172,t)*(1.-smoothstep(.983,1.,t));
   if(a>.0003) {
    float m=clamp((fpos.x-q.x)/max(.14,q.y-q.x),.0,1.);
    float x=mix(1354.320000,1373.710000,m);
    vec3 shade=fr_art(TEXTURE,fref,vec2(x,404.620000));
    float rim=(1.-smoothstep(.01,1.92,min(q.y-fpos.x,fpos.x-q.x)))*smoothstep(.22,.47,t);
    shade*=1.-rim*.156;
    float use_it=smoothstep(.021,.187,shut)*max(min(fr_reveal,1.),smoothstep(.201,.457,shut));
    texel.rgb=mix(texel.rgb,shade,0.992000*a*use_it);
   }
  }
  
  if(fpos.y>403.820000 && fpos.y<430.720000) {
   float t=clamp((fpos.y-403.820000)/26.900000,0.,1.);
   vec2 q=mix(vec2(1376.420000,1397.910000),vec2(1356.140000),t)+4.*t*(1.-t)*vec2(-0.585696,0.565133);
   float a=fr_interval(fpos.x,q.x,q.y,1.210000)*smoothstep(.0,.172,t)*(1.-smoothstep(.983,1.,t));
   if(a>.0003) {
    float m=clamp((fpos.x-q.x)/max(.14,q.y-q.x),.0,1.);
    float x=mix(1376.950000,1397.380000,m);
    vec3 shade=fr_art(TEXTURE,fref,vec2(x,403.820000));
    float rim=(1.-smoothstep(.01,1.92,min(q.y-fpos.x,fpos.x-q.x)))*smoothstep(.22,.47,t);
    shade*=1.-rim*.156;
    float use_it=smoothstep(.021,.187,shut)*max(min(fr_reveal,1.),smoothstep(.201,.457,shut));
    texel.rgb=mix(texel.rgb,shade,0.992000*a*use_it);
   }
  }
  
  if(fpos.y>403.870000 && fpos.y<443.160000) {
   float t=clamp((fpos.y-403.870000)/39.290000,0.,1.);
   vec2 q=mix(vec2(1407.340000,1426.510000),vec2(1380.470000),t)+4.*t*(1.-t)*vec2(-5.102640,-0.707937);
   float a=fr_interval(fpos.x,q.x,q.y,1.210000)*smoothstep(.0,.172,t)*(1.-smoothstep(.983,1.,t));
   if(a>.0003) {
    float m=clamp((fpos.x-q.x)/max(.14,q.y-q.x),.0,1.);
    float x=mix(1407.870000,1425.980000,m);
    vec3 shade=fr_art(TEXTURE,fref,vec2(x,403.870000));
    float rim=(1.-smoothstep(.01,1.92,min(q.y-fpos.x,fpos.x-q.x)))*smoothstep(.22,.47,t);
    shade*=1.-rim*.156;
    float use_it=smoothstep(.021,.187,shut)*max(min(fr_reveal,1.),smoothstep(.201,.457,shut));
    texel.rgb=mix(texel.rgb,shade,0.992000*a*use_it);
   }
  }
  
 if(fpos.x>1383. && fpos.x<1442. && fpos.y>408. && fpos.y<512.) {
  float u=fpos.x-1418.;
  float upper=464.16-.645*u-.01164*u*u;
  float lower=477.89-1.076*u+.00452*u*u;
  // Use the warm, original underlight in the narrow gap. The outside
  // edge of the taper is independently sampled from the red/brown lock.
  float transfer=smoothstep(1405.22,1421.6,fpos.x);
  float strip=fr_interval(fpos.y,upper-2.7,lower+2.8,3.08);
  float source_x=1423.73+.284*u;
  float rr=source_x-1418.;
  float floor_y=464.16-.645*rr-.01164*rr*rr;
  float roof_y=477.89-1.076*rr+.00452*rr*rr;
  float off=clamp((fpos.y-upper)/max(.65,lower-upper),-.58,1.36);
  vec3 cut=fr_art(TEXTURE,fref,vec2(source_x,mix(floor_y,roof_y,off)));
  float top=smoothstep(.011,.196,shut);
  float side=transfer*strip*(1.-smoothstep(1425.,1431.,fpos.x));
  texel.rgb=mix(texel.rgb,cut,side*top);
  // Remove the vertical transition between the forehead point and the
  // leg of the lock below it, including in the first half of a blink.
  float w=fr_interval(fpos.x,1397.7,1418.17,3.13);
  float edge=1407.4-.817*(fpos.y-435.);
  float band=fr_interval(fpos.y,426.15,457.52,4.03)*smoothstep(edge-1.,edge+1.,fpos.x);
  vec3 light=fr_art(TEXTURE,fref,vec2(1411.21+.43*(fpos.x-edge),435.44));
  float hand=fr_reveal*top;
  texel.rgb=mix(texel.rgb,light,band*w*hand);
 }

  
 if(fpos.x>1323. && fpos.x<1349. && fpos.y>404. && fpos.y<430.) {
  float d=fpos.y-415.;
  float centre=1334.7-.834*d+.022*d*d;
  float under=1342.95-.97*d;
  float span=1.-smoothstep(3.87,6.64,abs(fpos.x-centre));
  float safe=1.-smoothstep(under-1.54,under-.19,fpos.x);
  float film=span*safe*fr_interval(fpos.y,409.76,423.58,1.97);
  vec3 shade=fr_art(TEXTURE,fref,vec2(1330.52,411.28));
  vec3 tint=fr_art(TEXTURE,fref,vec2(1320.21,421.16));
  vec3 shell=mix(shade,tint,smoothstep(411.,420.4,fpos.y));
  texel.rgb=mix(texel.rgb,shell,film*smoothstep(.022,.151,shut));
 }
 if(fpos.x>1337. && fpos.x<1370. && fpos.y>520. && fpos.y<548.) {
  float u=fpos.x-1355.14;
  float v=fpos.y-538.22-.60*u;
  float mark=1.-smoothstep(.73,1.46,length(vec2(u/6.01,v/2.76)));
  vec3 skin=fr_art(TEXTURE,fref,vec2(1358.34+.23*u,544.12+.35*v));
  texel.rgb=mix(texel.rgb,skin,mark*smoothstep(.224,.468,shut));
 }
 if(fpos.x>1390. && fpos.x<1429. && fpos.y>486. && fpos.y<510.) {
  float d=fpos.y-496.;
  float left=1408.52-.913*d-.0132*d*d;
  float right=1425.71-.782*d-.0331*d*d;
  float wing=fr_interval(fpos.x,left,right,1.08)*fr_interval(fpos.y,489.24,504.36,2.91);
  float t=clamp((fpos.x-left)/max(.1,right-left),0.,1.);
  vec3 tip=fr_art(TEXTURE,fref,vec2(1422.42+8.77*t,486.03));
  tip*=.76+.24*smoothstep(.03,.21,t);
  float reveal=smoothstep(.29,.68,shut);
  texel.rgb=mix(texel.rgb,tip,wing*reveal);
 }

 }
 if(iris_slot==658 && i==0) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  
  if(fpos.x>695. && fpos.x<742. && fpos.y>341. && fpos.y<392.) {
   float x=fpos.x-753.;
   float off=fpos.y-(346.41+.00909*x*x-.000034*x*x*x);
   float span=fr_interval(fpos.x,700.6,733.5,3.02)*fr_interval(off,-2.82,3.1,2.91);
   vec3 skin=fr_art(TEXTURE,fref,vec2(716.47+.17*(fpos.x-713.),348.87+off*.15));
   skin=mix(skin,vec3(1.,.919,.829),smoothstep(-5.1,6.85,off));
   span*=smoothstep(.707,.912,texel.r)*smoothstep(.629,.817,texel.g);
   texel.rgb=mix(texel.rgb,skin,span*smoothstep(.069,.24,shut));
  }
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_reveal)*smoothstep(.153,.474,shut),vec3(662.88,675.05,374.11),vec4(716.18,404.22,0.41,0.96));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_reveal)*smoothstep(.153,.474,shut),vec3(667.33,679.29,398.26),vec4(708.16,428.37,-0.17,0.923));
 }
 if(iris_slot==658 && i==1) {
  vec4 fref=vec4(1440.5627441,1080.,-239.218643,.5);
  vec2 fpos=UV*fref.xy-fref.zw;
  texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,vec4(902.37,231.57,0.00649,-1.2e-05),vec4(843.76,922.08,1.52,2.23),vec4(4.41,0.76,0.38,0.94));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_reveal)*smoothstep(.085,.318,shut),vec3(820.71,830.47,238.06),vec4(850.96,286.24,0.93,0.989));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_reveal)*smoothstep(.085,.318,shut),vec3(878.29,890.26,233.84),vec4(896.67,257.8,0.12,0.943));
  texel.rgb=fr_tip(TEXTURE,fref,fpos,texel.rgb,min(shut,fr_reveal)*smoothstep(.085,.318,shut),vec3(906.31,919.69,236.64),vec4(932.55,262.29,0.32,0.94));
  texel.rgb=fr_clean(TEXTURE,fref,fpos,texel.rgb,shut,vec4(846.89,291.34,4.99,4.92),vec4(855.18,311.77,0.306,0.54));
  
 if(fpos.x>938. && fpos.x<962. && fpos.y>234. && fpos.y<281.) {
  float v=fpos.y-237.;
  float edge=940.31+.558*v-.00381*v*v;
  float p0=smoothstep(edge-.92,edge+.78,fpos.x);
  vec3 native=textureLod(TEXTURE,UV,0.).rgb;
  float lock=1.-smoothstep(.422,.587,native.r);
  texel.rgb=mix(texel.rgb,native,p0*lock*smoothstep(.027,.174,shut));
 }
 }
                if(iris_slot==716 && i==1) {
                    vec4 region=vec4(1440.56274,1080.,985.78136,276.5);
                    vec4 side=vec4(177.32,218.96,151.08,253.96);
                    vec4 fibre=vec4(0.56,13.33,12.67,0.997);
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
                if(iris_slot==481 && i==1) {
                    vec4 origin_scale=vec4(1440.56274,1080.,470.78136,199.5);
                    vec2 p_screen=UV*origin_scale.xy-origin_scale.zw;
                    vec3 natural=textureLod(TEXTURE,UV,0.).rgb;
                    {
                        vec4 route=vec4(45.39,15.72,94.34,118.51);
                        vec3 paint=vec3(0.86,4.39,0.605);
                        float v=clamp((p_screen.y-route.z)/(route.w-route.z),0.,1.);
                        float h=mix(route.x,route.y,v)+4.*v*(1.-v)*paint.x;
                        float w=paint.y;
                        float bridge=smoothstep(.0,.231,v)*(1.-smoothstep(.8,1.,v));
                        bridge*=1.-smoothstep(w*.54,w,abs(p_screen.x-h));
                        bridge*=1.-smoothstep(paint.z-.137,paint.z+.11,natural.r);
                        texel.rgb=mix(texel.rgb,natural,bridge*smoothstep(.001,.088,shut));
                    }
                }
                if(iris_slot==950 && i==1) {
                    vec4 frame=vec4(1440.56274,1080.,466.78136,157.5);
                    vec2 loc=UV*frame.xy-frame.zw;
                    float d=loc.x-77.;
                    float v=loc.y-(103.17+.409*d-.003*d*d);
                    float gate=smoothstep(50.,55.,loc.x)*(1.-smoothstep(107.5,115.,loc.x));
                    float edge=1.-smoothstep(.5,1.98,abs(v));
                    vec3 written=textureLod(TEXTURE,UV,0.).rgb;
                    texel.rgb=mix(texel.rgb,written,gate*edge);
                }
                if(iris_slot==950 && i==0) {
                    vec4 frame=vec4(1440.56274,1080.,373.78136,115.5);
                    vec2 loc=UV*frame.xy-frame.zw;
                    float d=loc.x-74.;
                    float v=loc.y-(81.48+.849*d+.009*d*d-.00038*d*d*d);
                    float gate=smoothstep(69.,74.,loc.x)*(1.-smoothstep(104.,108.,loc.x));
                    float edge=1.-smoothstep(.74,2.27,abs(v));
                    vec3 written=textureLod(TEXTURE,UV,0.).rgb;
                    texel.rgb=mix(texel.rgb,written,gate*edge);
                }
                if(iris_slot==716 && i==0) {
                    vec4 atom=vec4(1440.56274,1080.,764.78136,212.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(174.16,166.27);
                        slip.y-=slip.x*-1.05;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(12.82,9.36))));
                        gate*=smoothstep(0.075,0.296,shut)*0.997;
                        vec2 sample_uv=(vec2(192.,136.)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                    {
                        vec2 slip=coord-vec2(179.32,155.15);
                        slip.y-=slip.x*1.16;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(8.48,6.48))));
                        gate*=smoothstep(0.01,0.158,shut)*0.978;
                        vec2 sample_uv=(vec2(193.15,137.26)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                    {
                        vec2 slip=coord-vec2(41.51,169.84);
                        slip.y-=slip.x*0.12;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(3.71,5.44))));
                        gate*=smoothstep(0.251,0.522,shut)*0.979;
                        vec2 sample_uv=(vec2(43.48,192.)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                    {
                        vec2 slip=coord-vec2(181.83,148.03);
                        slip.y-=slip.x*0.476;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(10.28,6.74))));
                        gate*=smoothstep(0.008,0.183,shut)*0.979;
                        vec2 sample_uv=(vec2(183.,142.)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                    {
                        vec2 slip=coord-vec2(187.21,151.91);
                        slip.y-=slip.x*0.611;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(4.54,4.64))));
                        gate*=smoothstep(0.011,0.165,shut)*0.983;
                        vec2 sample_uv=(vec2(192.,136.)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==716 && i==1) {
                    vec4 atom=vec4(1440.56274,1080.,985.78136,276.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(167.79,211.35);
                        slip.y-=slip.x*0.921;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(4.42,13.09))));
                        gate*=smoothstep(0.245,0.583,shut)*0.886;
                        vec2 sample_uv=(vec2(179.49,204.6)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                    {
                        vec2 slip=coord-vec2(166.85,211.99);
                        slip.y-=slip.x*0.44;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(3.96,15.33))));
                        gate*=smoothstep(0.36,0.632,shut)*0.931;
                        vec2 sample_uv=(vec2(179.2,204.3)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==480 && i==0) {
                    vec4 atom=vec4(1440.56274,1080.,276.78136,282.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(33.46,168.96);
                        slip.y-=slip.x*-1.59;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(7.05,10.19))));
                        gate*=smoothstep(0.022,0.21,shut)*0.99;
                        vec2 sample_uv=(vec2(29.7,165.67)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                    {
                        vec2 slip=coord-vec2(43.23,168.69);
                        slip.y-=slip.x*-1.02;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(5.07,8.73))));
                        gate*=smoothstep(0.08,0.26,shut)*0.99;
                        vec2 sample_uv=(vec2(31.3,165.4)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                    {
                        vec2 slip=coord-vec2(49.23,137.77);
                        slip.y-=slip.x*-0.65;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(5.1,4.27))));
                        gate*=smoothstep(0.042,0.19,shut)*0.97;
                        vec2 sample_uv=(vec2(49.09,130.73)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==481 && i==0) {
                    vec4 atom=vec4(1440.56274,1080.,279.78136,312.5);
                    vec2 coord=UV*atom.xy-atom.zw;
                    {
                        vec2 slip=coord-vec2(41.22,144.93);
                        slip.y-=slip.x*-1.09;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(13.78,8.73))));
                        gate*=smoothstep(0.014,0.19,shut)*0.99;
                        vec2 sample_uv=(vec2(41.,153.)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                    {
                        vec2 slip=coord-vec2(34.76,156.04);
                        slip.y-=slip.x*0.51;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(5.79,6.03))));
                        gate*=smoothstep(0.02,0.23,shut)*0.99;
                        vec2 sample_uv=(vec2(41.,153.)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                    {
                        vec2 slip=coord-vec2(45.11,151.17);
                        slip.y-=slip.x*-1.18;
                        float gate=(1.-smoothstep(.36,1.,length(slip/vec2(7.37,11.86))));
                        gate*=smoothstep(0.115,0.35,shut)*0.94;
                        vec2 sample_uv=(vec2(41.,151.9)+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }
                }
                if(iris_slot==974 && i==0) {
                    vec4 arc_ref=vec4(720.28131,1080.,73.64069,391.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(36.,85.,44.91,112.21),vec4(0.,-1.,1.03,-8.26));
                }
                if(iris_slot==619 && i==0) {
                    vec4 arc_ref=vec4(1440.56274,1080.,497.78136,68.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(154.8,140.,183.89,194.),vec4(157.54,145.1,0.59,10.8));
                }
                if(iris_slot==187 && i==0) {
                    vec4 arc_ref=vec4(1440.56274,1080.,292.78136,204.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(20.7,202.7,73.6,251.),vec4(0.,-1.,-0.72,-10.28));
                }
                if(iris_slot==187 && i==1) {
                    vec4 arc_ref=vec4(1440.56274,1080.,475.78136,140.5);
                    vec2 arc_p=UV*arc_ref.xy-arc_ref.zw;
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(108.12,118.,123.84,190.),vec4(122.87,177.,-0.53,14.6));
                    texel.rgb=lf_bound(TEXTURE,texel.rgb,arc_ref,arc_p,shut,vec4(119.75,158.,124.91,192.),vec4(0.,-1.,-0.04,12.));
                }
                if(iris_slot==951 && i==1) {
                    vec4 lf_ref=vec4(1440.56274,1080.,477.78136,237.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(58.1,66.,22.35),vec4(55.36,35.02,-0.3,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(77.,83.,31.2),vec4(71.1,44.5,-0.16,0.95));
                }
                if(iris_slot==1142 && i==2) {
                    vec4 lf_ref=vec4(1440.56274,1080.,410.78136,339.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(23.4,37.26,23.),vec4(37.31,43.22,0.26,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut*smoothstep(.137,.441,shut),vec3(44.3,65.8,21.8),vec4(62.44,40.9,-0.41,0.95));
                }
                if(iris_slot==1134 && i==1) {
                    vec4 lf_ref=vec4(1440.56274,1080.,779.78136,238.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(32.,39.,30.),vec4(55.6,46.1,0.78,0.84));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(48.3,63.,27.),vec4(71.9,39.41,0.65,0.92));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(74.,84.3,20.),vec4(91.2,34.65,0.11,0.96));
                }
                if(iris_slot==1134 && i==0) {
                    vec4 lf_ref=vec4(1440.56274,1080.,650.78136,321.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_side(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec4(21.,64.5,43.9,90.56),vec4(18.2,59.,-0.49,-13.6));
                }
                if(iris_slot==1076 && i==1) {
                    vec4 lf_ref=vec4(1440.56274,1079.62769,227.78136,104.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(24.1,29.8,21.),vec4(21.,33.3,0.02,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(34.64,37.31,18.),vec4(30.5,30.,0.05,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(44.18,47.1,18.),vec4(39.22,29.,0.21,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(50.,53.14,18.),vec4(46.74,27.2,0.09,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(60.6,63.1,18.),vec4(58.48,27.3,0.16,0.95));
                }
                if(iris_slot==1076 && i==0) {
                    vec4 lf_ref=vec4(1440.56274,1079.62769,824.78136,235.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(26.,30.,18.),vec4(27.,33.,-0.06,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(34.,38.3,18.),vec4(32.3,30.,-0.12,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(40.,42.35,18.),vec4(37.1,28.,-0.12,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(45.3,49.3,18.),vec4(41.63,30.5,-0.24,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(51.3,54.,16.),vec4(48.9,30.,-0.15,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(59.5,62.,16.),vec4(53.,27.3,0.16,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(67.,71.,19.),vec4(62.14,31.47,0.11,0.95));
                }
                if(iris_slot==974 && i==0) {
                    vec4 lf_ref=vec4(720.28131,1080.,89.64069,443.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_side(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec4(17.1,33.5,27.51,50.7),vec4(13.95,30.5,-0.12,-5.4));
                }
                if(iris_slot==951 && i==0) {
                    vec4 lf_ref=vec4(1440.56274,1080.,380.78136,183.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(24.,33.8,24.),vec4(21.8,42.7,-0.53,0.95));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(81.,89.,27.),vec4(80.5,41.7,-0.19,0.89));
                    texel.rgb=lf_tip(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec3(92.,99.,29.),vec4(88.15,46.27,0.14,0.95));
                }
                if(iris_slot==187 && i==2) {
                    vec4 lf_ref=vec4(1440.56274,1080.,1170.78136,76.5);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    texel.rgb=lf_side(TEXTURE,texel.rgb,lf_ref,lf_at,shut,vec4(136.8,34.,151.92,81.6),vec4(152.,82.4,0.94,10.4));
                }
            if(iris_slot==911 && i==0) {
                vec2 scale=vec2(1440.563,1080.);
                vec2 origin=vec2(268.781,386.5);
                vec2 side=UV*scale-origin;
                float fade=smoothstep(73.5,78.,side.y)*(1.-smoothstep(89.2,93.25,side.y));
                fade*=smoothstep(28.,31.,side.x)*(1.-smoothstep(34.9,37.,side.x));
                vec3 skin=textureLod(TEXTURE,(origin+vec2(26.,77.))/scale,0.).rgb;
                texel.rgb=mix(texel.rgb,skin,fade*smoothstep(.545,.795,shut));
            }
        }
	}
    if(iris_slot==683) {
        // The edge is charted on the unwarped 800 x 600 plate. All numbers
        // below are distances in the same reference space as the crease.
        // After every other layer, return the exact original foreground UV.
        vec2 loc=UV*vec2(1440.5627441,1080.)-vec2(245.781357,249.5);
        if(loc.x<111. && loc.y>111. && loc.y<210.) {
            float row=loc.y;
            // The side lock runs through the jaw highlight. Keep both the
            // dark outline and its antialiased warm edge, including the
            // thin skin gap on the outer side of the open eyelash.
            float tail=max(0.,row-176.);
            float edge=38.39+.863*(row-170.)+.036*tail*tail;
            // Two separate diagonal locks overlap the outward turn of the
            // open lash. Limit each at its original contour before the lash.
            float upper=min(44.19+.912*(row-130.),44.19-.487*(row-131.));
            float lower=min(39.56+.883*(row-148.),39.18-.076*max(0.,row-156.));
            lower-=max(0.,row-157.)*.338;
            edge=max(edge,max(upper,lower));
            float foreground=1.-smoothstep(edge,edge+1.12,loc.x);
            texel.rgb=mix(texel.rgb,textureLod(TEXTURE,UV,0.).rgb,foreground);
            // The original folded ink crossed two dark strands before
            // meeting the eye. Inside each cross-section recover strand
            // colour from just upstream; never carry skin over its edge.
            float shut=cg_gesture[int(texelFetch(cg_lookup,ivec2(0,6),0).w)].w;
            if(shut>.0001 && loc.x>30. && loc.x<51. && loc.y>121. && loc.y<162.) {
                vec2 q=loc+vec2(485.,249.);
                float d=q.x-518.;
                float a=369.35+1.028*d;
                float b=384.51+.671*d-.00665*d*d;
                float d2=q.x-514.;
                float a2=389.1+.863*d2+.0061*d2*d2;
                float b2=402.15+.693*d2-.0116*d2*d2;
                float u=clamp((q.y-a)/max(.38,b-a),0.,1.);
                float v=clamp((q.y-a2)/max(.38,b2-a2),0.,1.);
                float w1=detail_span(q.y,a+.17,b-.39,1.32);
                float w2=detail_span(q.y,a2+.18,b2-.39,1.37);
                float at=smoothstep(518.58,522.74,q.x)*(1.-smoothstep(526.88,532.29,q.x));
                vec2 column=w1>w2 ? vec2(518.39,mix(369.54,382.49,u)) : vec2(515.1,mix(391.24,401.07,v));
                vec3 ink=textureLod(TEXTURE,(column-vec2(239.218643,-.5))/vec2(1440.5627441,1080.),0.).rgb;
                float depth=smoothstep(.0,.146,shut);
                float hair=1.-smoothstep(.4,.68,texel.r);
                float strength=max(w1,w2)*at*hair*depth;
                texel.rgb=mix(texel.rgb,min(ink,vec3(.441,.358,.41)),strength);
            }
        }
        // Opposite temple, separate from the crown of the upper lashes.
        if(loc.x>238. && loc.y>9. && loc.y<119.) {
            vec2 corner=loc-vec2(126.,-81.);
            float edge=132.65+.267*(corner.y-136.);
            float foreground=smoothstep(edge-1.27,edge,corner.x);
            texel.rgb=mix(texel.rgb,textureLod(TEXTURE,UV,0.).rgb,foreground);
        }
    }
	COLOR = texel;
}
