#ifndef WINGS_NATIVE_PORTRAIT
vec4 story_read(sampler2D data_source,vec2 at) { return texture(data_source,at); }
#endif
// A row of paired upper/lower samples per visible eye. Coordinates are
// original texture pixels, independently registered for each illustration.
uniform sampler2D motion_lids : filter_linear, repeat_disable;
uniform vec2 motion_size;
uniform bool motion_painted;
uniform float motion_blink;
uniform vec2 motion_gaze;
uniform vec4 motion_eye0;
uniform vec4 motion_eye1;
uniform vec4 motion_iris0;
uniform vec4 motion_iris1;
uniform vec4 motion_flags0;
uniform vec4 motion_flags1;

float motion_flesh(vec3 c) {
	// Reject dark fringe, lashes, cool iris highlights and shadow outlines.
	return smoothstep(0.71,0.91,c.r)*smoothstep(-0.04,0.035,c.r-c.b);
}

vec3 motion_eye(sampler2D src, vec2 p, vec3 original, vec4 box, vec4 iris, vec4 flags, float row) {
	float u = (p.x - box.x)/box.z;
	if (u <= 0.0 || u >= 1.0 || abs(p.y-box.y-box.w*0.5) > box.w) {
		return original;
	}
	vec4 profile = texture(motion_lids, vec2((u*127.0+0.5)/128.0,row));
	float hi = profile.r;
	float lo = profile.g;
	float h = box.w;
	float vertical = lo-hi;
	float softness = max(0.68,h*0.021);
	if (p.y < hi-3.5*softness || p.y > max(lo+0.14*h,profile.b+h*0.10)+2.0*softness || vertical <= 0.5) {
		return original;
	}
	float x = u*2.0-1.0;
	float taper = 1.0-smoothstep(0.90,1.0,abs(x));
	float closing = motion_blink*flags.x;
	float b = closing+0.062*(row-0.5)*closing*(1.0-closing);
	vec3 eye = original;

	// Only move the iris and its highlights. Keep the white corners, original
	// upper brush, lower lash, eyebrows and the rest of the face fixed.
	if (flags.y > 0.0 && dot(motion_gaze,motion_gaze) > 0.000001 && b < 0.90) {
		vec2 q = p-iris.xy;
		vec2 lens = vec2(dot(q,flags.zw),dot(q,vec2(-flags.w,flags.z)))/iris.zw;
		float moving = 1.0-smoothstep(0.63,1.28,length(lens));
		moving *= smoothstep(0.07,0.22,(p.y-hi)/h)*smoothstep(0.04,0.16,(lo-p.y)/h);
		vec2 shift = motion_gaze*min(iris.zw*vec2(0.15,0.09),box.zw*vec2(0.040,0.036));
		shift = flags.z*shift+flags.w*vec2(-shift.y,shift.x);
		eye = story_read(src,(p-shift*moving*taper*(1.0-b))/motion_size).rgb;
	}
	if (b <= 0.0 || motion_painted) { return eye; }

	// The upper lid covers the iris; the lower rim follows more slowly.
	// Three fixed cheek samples keep hair and lashes out of the skin field.
	// A per-column copy would leave vertical stripes below every strand.
	vec3 skin_left = story_read(src,(box.xy+box.zw*vec2(0.29,1.125))/motion_size).rgb;
	vec3 skin_right = story_read(src,(box.xy+box.zw*vec2(0.74,1.125))/motion_size).rgb;
	vec3 cheek = story_read(src,(box.xy+box.zw*vec2(0.53,1.125))/motion_size).rgb;
	vec3 local = max(min(skin_left,skin_right),min(max(skin_left,skin_right),cheek));
	cheek = mix(cheek,local,smoothstep(0.12,0.31,length(cheek-local)));
	skin_left = mix(skin_left,local,smoothstep(0.12,0.31,length(skin_left-local)));
	skin_right = mix(skin_right,local,smoothstep(0.12,0.31,length(skin_right-local)));
	float rest = profile.b;
	float top = mix(hi,rest,b);
	float bottom = mix(lo,rest,b*(0.32+0.68*smoothstep(0.28,0.98,b)));
	float dy = p.y-top;
	vec3 skin = mix(mix(skin_left,skin_right,smoothstep(0.18,0.85,u)),cheek,0.55*(1.0-x*x));
	float crease = 1.0-smoothstep(0.0,0.047,abs(dy/h+0.175));
	skin *= 1.0-vec3(0.018,0.068,0.071)*crease*smoothstep(0.25,0.72,b)*(1.0-x*x);
	skin *= 1.0-vec3(0.002,0.020,0.024)*(1.0-smoothstep(-0.35,0.03,dy/h));
	vec3 first = story_read(src,(box.xy+box.zw*vec2(0.48,0.145))/motion_size).rgb;
	vec3 second = story_read(src,(box.xy+box.zw*vec2(0.60,0.175))/motion_size).rgb;
	vec3 ink = mix(min(min(first,second),vec3(0.32,0.185,0.172)),vec3(0.135,0.066,0.055),0.56);
	float radius = max(0.68,h*(0.025+0.030*(1.0-x*x)))*mix(0.19,1.0,smoothstep(0.0,0.21,min(u,1.0-u)));
	float brush = 1.0-smoothstep(radius-softness*0.72,radius+softness*0.93,abs(dy-radius*0.10));
	float cover = max(1.0-smoothstep(-softness,softness,dy),
		smoothstep(bottom-softness,bottom+softness,p.y));
	cover = mix(cover,1.0,smoothstep(0.81,0.97,b));
	vec3 moved = mix(eye,skin,cover);
	float catchup = smoothstep(0.12,0.32,b)*(1.0-smoothstep(0.66,0.87,b));
	float lash = 1.0-smoothstep(0.25*softness,1.6*softness,abs(p.y-bottom));
	moved = mix(moved,ink,lash*catchup*(1.0-smoothstep(0.40,0.82,abs(x)))*0.78);
	// Clear the thin original lash tips beyond the measured rim. At an outer
	// corner where the cheek runs into hair, taper to the foreground strand.
	float width = max(iris.z,box.z*0.23);
	float lens_area = 1.0-smoothstep(0.84,1.65,abs(p.x-iris.x)/width);
	float bottom_pad = (0.035+0.068*lens_area)*h;
	float close_hair = motion_flesh(story_read(src,vec2(p.x,box.y+1.10*h)/motion_size).rgb);
	float side = smoothstep(0.46,0.94,abs(x))*(1.0-close_hair);
	float guard = smoothstep(hi+0.05*h,hi+0.20*h,p.y)*side;
	float mask = smoothstep(hi-3.0*softness,hi-0.55*softness,p.y);
	mask *= 1.0-smoothstep(lo+0.48*bottom_pad,lo+bottom_pad+1.70*softness,p.y);
	mask *= smoothstep(0.0,0.055,min(u,1.0-u))*(1.0-guard);
	float transition = smoothstep(0.0,0.125,b);
	vec3 result = mix(eye,moved,mask*transition);
	float glint = smoothstep(0.55,0.91,b)*(1.0-smoothstep(0.10,0.50,abs(dy)/softness));
	glint *= 1.0-smoothstep(0.004,0.018,min(abs(u-0.45),abs(u-0.63)));
	ink = mix(ink,vec3(0.98,0.93,0.86),glint*0.79);
	return mix(result,ink,brush*max(mask,motion_flesh(original))*transition);
}

vec4 motion_eyes(sampler2D src, vec2 uv, vec4 base) {
	if (base.a < 0.995 || (motion_blink <= 0.0 && dot(motion_gaze,motion_gaze) < 0.000001)) {
		return base;
	}
	vec2 p = uv*motion_size;
	if (motion_eye0.z > 0.0 && abs(p.x-motion_eye0.x-motion_eye0.z*0.5) < motion_eye0.z*0.5) {
		base.rgb = motion_eye(src,p,base.rgb,motion_eye0,motion_iris0,motion_flags0,0.25);
	}
	if (motion_eye1.z > 0.0 && abs(p.x-motion_eye1.x-motion_eye1.z*0.5) < motion_eye1.z*0.5) {
		base.rgb = motion_eye(src,p,base.rgb,motion_eye1,motion_iris1,motion_flags1,0.75);
	}
	return base;
}
