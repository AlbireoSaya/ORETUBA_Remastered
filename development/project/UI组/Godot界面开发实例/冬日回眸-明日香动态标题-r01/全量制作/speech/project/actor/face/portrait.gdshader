shader_type canvas_item;
render_mode unshaded;

uniform sampler2D smiling_face : source_color, filter_linear, repeat_disable;
uniform sampler2D thoughtful_face : source_color, filter_linear, repeat_disable;
uniform sampler2D surprised_face : source_color, filter_linear, repeat_disable;
uniform sampler2D shut_face : source_color, filter_linear, repeat_disable;
uniform sampler2D fringe : source_color, filter_linear, repeat_disable;
uniform sampler2D contours : filter_linear, repeat_disable;
uniform int expression;
uniform int previous;
uniform float progress;
uniform float blink;
uniform vec2 gaze;
uniform float smile;
uniform float mouth;
varying vec2 face_xy;

const vec2 FULL = vec2(946.0,1082.0);
const vec2 REGION = vec2(280.0,216.0);
const vec2 OFFSET = vec2(300.0,144.0);

void vertex() {
	face_xy = VERTEX;
}

vec3 artwork(int index, vec2 point) {
	if (index == 0) { return texture(smiling_face,(point + OFFSET) / FULL).rgb; }
	if (index == 1) { return texture(thoughtful_face,(point + OFFSET) / FULL).rgb; }
	return texture(surprised_face,point / REGION).rgb;
}

vec3 resting(vec2 point) {
	return texture(shut_face, point / REGION).rgb;
}

vec4 lines(int row, float x) {
	return texture(contours, vec2(x / REGION.x, (float(row) + 0.5) / 4.0));
}

float oval(vec2 v, vec2 radii) {
	vec2 q = v / radii;
	return 1.0 - smoothstep(0.22, 1.0, dot(q,q));
}

float between(float x, vec4 window) {
	return smoothstep(window.x,window.y,x) * (1.0-smoothstep(window.z,window.w,x));
}

// The iris and main glint change direction in ASU02J. Register both before
// the expression dissolve so reflected light travels with a single pupil.
vec4 eye_points(int index, bool left) {
	if (index == 0) { return left ? vec4(92,101,95,89) : vec4(213,88,215.5,76.5); }
	if (index == 1) { return left ? vec4(89,102,84.5,93) : vec4(204,94,196,83); }
	return left ? vec4(98,106,102,95) : vec4(214,94,218,82);
}

vec4 lip_bounds(int index) {
	if (index == 0) { return vec4(163.5,168,16.5,5); }
	if (index == 1) { return vec4(155.5,175,6.5,3.5); }
	return vec4(162,176.5,17.5,12.5);
}

vec3 lip_weights(int index) {
	if (index == 0) { return vec3(1,0,0); }
	if (index == 1) { return vec3(0,1,0); }
	return vec3(0,0,1);
}

// Follow one common pair of lips across a change of face. The corners stay
// above the smile, slope the other way in thought, and keep ASU02C's surprised
// contour. All coordinates are in the original, undistorted face region.
vec3 speaking(vec2 p, vec3 idle) {
	vec3 w = mix(lip_weights(previous),lip_weights(expression),progress);
	float radius = dot(w,vec3(15.7,5.35+2.55*mouth,15.8-1.5*mouth));
	float cx = dot(w,vec3(163.5,155.5,162.5));
	float u = (p.x-cx)/radius;
	float x = clamp(u,-1.0,1.0);
	float d = 1.0-x*x;
	float corner = smoothstep(0.25,1.0,abs(x))*smile;
	float line = 170.60-1.58*x-3.56*x*x;
	// A small, tilted oval for ASU02J: neither corner rises into a smile.
	float rounded = (3.5+10.1*mouth)*sqrt(d);
	float top = dot(w,vec3(line-1.65*corner-2.3*mouth*d,
		175.2+1.35*x+2.3*mouth-0.5*rounded,165.7-1.2*mouth));
	float height = dot(w,vec3(14.4*mouth*pow(d,0.82),rounded,21.8+5.9*mouth));
	float v = (p.y-top)/max(0.95,height);

	// Move the old smile's short lip accent below the new lower edge. Restore
	// skin from immediately above the mouth before inserting the aperture.
	vec2 clear = vec2(p.x,161.0);
	vec3 skin = w.x*artwork(0,clear) + w.y*artwork(1,clear) + w.z*artwork(2,clear);
	float accent = p.y-6.1*mouth;
	float mark = between(accent,vec4(178,180,185,187))*between(p.x,vec4(155,158,168,171));
	skin = mix(skin,artwork(0,vec2(p.x,accent)),mark*w.x);

	// Map enamel and tongue separately. The left inner shadow comes from
	// ASU02C, while the two small red-brown corner strokes come from ASU02J.
	float teeth = 0.17+0.09*w.y;
	float depth = clamp((v-teeth)/(1.0-teeth),0.0,1.0);
	float row = mix(167.4+1.9*clamp(v/teeth,0.0,1.0),170.5+16.1*depth,
		smoothstep(teeth-0.035,teeth+0.035,v));
	vec3 inside = artwork(2,vec2(163.6+9.1*x,row));
	vec3 shadow = artwork(2,vec2(150.5,171.5));
	vec3 tip = mix(artwork(1,vec2(151.5,173.5)),artwork(1,vec2(159.5,175.5)),smoothstep(-0.5,0.5,x));
	float flank = smoothstep(0.42,0.99,abs(x));
	float shade = flank*(0.35-0.12*x) + 0.20*between(v,vec4(teeth-0.03,teeth+0.05,0.35,0.69));
	inside = mix(inside,shadow,shade);
	float edge = min(min(p.y-top,top+height-p.y),radius-abs(p.x-cx));
	vec3 color = mix(skin,inside,smoothstep(-0.6,0.65,edge));
	vec3 ink = artwork(0,vec2(163.5+15.6*x,line));
	ink = mix(mix(ink,artwork(2,vec2(153.5,166.5)),0.59),tip,flank);
	float brush = 1.0-smoothstep(0.18,1.18,abs(p.y-top));
	brush *= 1.0-smoothstep(radius-0.32,radius+0.9,abs(p.x-cx));
	color = mix(color,ink,brush);
	float rim = 1.0-smoothstep(0.03,1.18,abs(edge));
	color = mix(color,tip,rim*(0.18+0.72*flank));

	// ASU02C already has an open mouth. Move its lower jaw a few pixels and
	// leave the drawing itself intact, including its original tooth line.
	vec2 source = vec2(162.5+15.8*u,165.7+21.8*v);
	vec3 surprised = artwork(2,clamp(source,vec2(139,160),vec2(187,194)));
	color = mix(color,surprised,w.z);
	float extent = max(radius+1.55,18.7*w.z);
	float region = (1.0-smoothstep(extent,extent+3.0,abs(p.x-cx)))*between(p.y,vec4(157,162,192,196));
	return mix(idle,color,region*smoothstep(0.0,0.20,mouth));
}

vec3 expression_pixel(vec2 p, int index, vec4 source, vec4 target, vec4 eye, vec4 lip, bool left) {
	vec2 q = p;
	float y = p.y;
	if (y > 151.0) {
		vec4 box = lip_bounds(index);
		vec2 rel = p - lip.xy;
		float border = oval(p-vec2(161.0,174.0), vec2(47.0,25.0));
		vec2 inside = clamp(rel/lip.zw, vec2(-1.0), vec2(1.0));
		vec2 transformed = rel + box.xy + (box.zw - lip.zw)*inside;
		float corner = smoothstep(0.25, 1.0, abs(inside.x));
		transformed.y += (index == 0 ? 1.65 : 0.56) * smile * corner;
		return artwork(index,mix(q,transformed,border));
	}
	float span = left ? between(p.x,vec4(53,62,118,125)) : between(p.x,vec4(166,174,241,251));
	float area = span * between(y,vec4(target.x-2.0,target.x+3.0,target.z+5.0,target.z+10.0));
	float relative = smoothstep(target.y,target.z,y);
	float mapped = mix(source.y-target.y,source.z-target.z,relative);
	float brow = 1.0-smoothstep(1.8,6.4,abs(y-target.w));
	brow *= left ? between(p.x,vec4(42,52,121,133)) : between(p.x,vec4(141,150,258,268));
	q.y += mix((source.w-target.w)*brow,mapped,area);
	vec4 native_eye = eye_points(index,left);
	vec2 look = gaze * vec2(2.9,1.62) * (1.0-smoothstep(0.47,0.88,blink));
	float lens = between(y,vec4(target.y,target.y+7.0,target.z-6.0,target.z));
	lens *= 1.0 - smoothstep(left ? 15.0 : 20.0, left ? 25.0 : 32.0, abs(p.x-eye.x));
	float glint = oval(p-eye.zw-look,vec2(10,7.7));
	float reflect_area = oval(p-eye.zw-look,vec2(21.0,14.0));
	vec2 adjustment = mix(native_eye.xy-eye.xy, native_eye.zw-eye.zw, reflect_area);
	adjustment.y -= mapped;
	q += (adjustment-look*(1.0-0.16*glint))*area*lens;
	float cheek = smoothstep(target.z-12.0,target.z-1.0,y);
	q.y += 1.08*cheek*area*smile;
	vec3 color = artwork(index,q);
	color += vec3(0.042,0.035,0.032)*glint*lens*(0.42*smile+length(gaze));
	return color;
}

// In ASU02N a low eyebrow crosses the fringe. ASU02A has the exact same
// bangs with a high eyebrow and a clean strip beneath. Join the untouched
// strands at the same coordinates, before adding any moving lash pixels.
vec3 skin_under_fringe(vec2 p, vec4 shut) {
	float meet = p.x < 142.0 ? 88.0 + 0.46*max(0.0,83.0-p.x) : 80.5 + 0.2*max(0.0,p.x-218.0);
	vec3 locks = texture(fringe,(p-vec2(46.0))/vec2(220.0,64.0)).rgb;
	float near_ink = p.x < 142.0 ? between(p.x,vec4(68,71,127,131)) : between(p.x,vec4(166,170,241,245));
	vec3 above = resting(vec2(p.x,min(p.y,shut.x-16.0)));
	vec3 skin = mix(resting(p),above,near_ink);
	return mix(locks,skin,smoothstep(meet-1.7,meet+1.7,p.y));
}

vec3 lower_ink(vec2 p, float rim_y) {
	vec2 pos = vec2(p.x,rim_y);
	vec3 next = artwork(expression,pos);
	if (previous != expression) {
		float before_y = rim_y+lines(previous,p.x).z-lines(expression,p.x).z;
		next = mix(artwork(previous,vec2(p.x,before_y)),next,progress);
	}
	return next;
}

vec3 blink_over(vec2 p, vec3 opened, vec4 line, vec4 eye, bool left) {
	float x = p.x;
	float y = p.y;
	vec4 shut = lines(3,x);
	float b = blink + (left ? -0.037 : 0.037) * blink * (1.0-blink);
	float flank = left ? between(x,vec4(50,54,127,133)) : between(x,vec4(162,168,250,255));
	float area = flank * between(y,vec4(line.x-2.4,line.x+0.5,max(line.z,shut.x)+5.0,max(line.z,shut.x)+10.0));
	// Move the ASU02N lash and its existing fold to meet the lower rim.
	// The resting copy is never composited with an offset second copy.
	float landing = smoothstep(0.795,0.976,b);
	float travel = b + (1.0-b)*landing;
	float top = mix(line.y,shut.x,travel);
	float lower = mix(line.z,shut.x,travel*(0.31+0.69*smoothstep(0.25,0.95,travel)));
	float outside = smoothstep(0.165,1.03,abs(x-eye.x)/(left ? 30.0 : 35.0));
	lower = mix(lower, min(lower,top+0.5), outside*smoothstep(0.345,0.805,b));
	float dy = y-top;
	float drop = 1.0-smoothstep(2.4,4.2,dy);
	vec3 exposed = opened;

	// Reveal the original strands first. Only the swept brush and its fold
	// translate. Never scale the iris or slide the original eyebrows downward.
	vec3 skin = skin_under_fringe(p,shut);
	float corners = left ? between(x,vec4(67,76,122,129)) : between(x,vec4(171,180,233,244));
	float tip = (1.0-corners)*smoothstep(0.0,0.28,b);
	float cheek_span = left ? between(x,vec4(68,72,125,132)) : between(x,vec4(168,174,240,245));
	vec3 clear = mix(skin,resting(vec2(x,max(y,shut.x+10.0))),cheek_span*smoothstep(shut.x-3.0,shut.x+7.0,y));
	float lash_area = left ? between(x,vec4(67,71,127,132)) : between(x,vec4(171,176,239,245));
	vec3 brush = resting(vec2(x,shut.x+dy));
	// The two tiny highlights belong on the resting eyelid. Keep the
	// corneal glint as the main reflection while the eye is still open.
	float pin = left ? max(oval(vec2(x-95.0,dy),vec2(4.4,3.9)),oval(vec2(x-108.0,dy),vec2(4.4,4.0)))
		: max(oval(vec2(x-198.0,dy),vec2(5.1,3.9)),oval(vec2(x-215.0,dy),vec2(4.1,3.8)));
	brush *= 1.0 - 0.80*pin*(1.0-smoothstep(0.46,0.89,b));
	float close_to_lash = between(dy,vec4(-17.0,-13.0,6.5,9.5))*lash_area;
	float behind_hair = smoothstep(0.30,0.90,skin.r);
	vec3 lid = mix(skin,brush,close_to_lash*behind_hair);

	// On the return stroke the small lower ink arc rises independently.
	float below = y-lower;
	float catch_up = smoothstep(0.065,0.275,b);
	float bottom = smoothstep(-1.4,0.6,below)*catch_up;
	float rim = 1.0-smoothstep(0.83,4.2,abs(below));
	rim *= 1.0-smoothstep(left ? 12.0 : 16.0,left ? 19.0 : 24.0,abs(x-eye.x));
	rim *= (1.0-smoothstep(0.535,0.8,b))*smoothstep(0.4,4.6,lower-top);
	vec3 cheek = resting(vec2(x,max(y,shut.x+8.6)));
	float rim_at = lines(expression,x).z+max(-0.6,below);
	cheek = mix(cheek,lower_ink(p,rim_at),rim);
	vec3 moving = mix(exposed,cheek,bottom);
	moving = mix(moving,clear,tip);
	moving = mix(moving,lid,drop);
	float settled = smoothstep(0.962,0.999,b);
	vec3 rest = mix(skin,resting(p),smoothstep(shut.x-19.0,shut.x-16.0,y));
	moving = mix(moving,rest,settled);
	return mix(opened,moving,area*smoothstep(0.0,0.118,b));
}

void fragment() {
	vec2 p = face_xy;
	bool left = p.x < 142.0;
	vec4 last = lines(previous,p.x);
	vec4 next = lines(expression,p.x);
	vec4 target = mix(last,next,progress);
	vec4 eye = mix(eye_points(previous,left),eye_points(expression,left),progress);
	vec4 lip = mix(lip_bounds(previous),lip_bounds(expression),progress);
	vec3 result = expression_pixel(p,expression,next,target,eye,lip,left);
	if (previous != expression) {
		vec3 start = expression_pixel(p,previous,last,target,eye,lip,left);
		float switch_weight = mix(progress,smoothstep(0.23,0.55,progress),oval(p-eye.xy,vec2(32,29)));
		switch_weight = mix(switch_weight,smoothstep(0.25,0.52,progress),oval(p-lip.xy,vec2(26,17)));
		result = mix(start,result,switch_weight);
		// The hair behind the eyebrows is stationary in all three drawings.
		// Clear their former positions while the registered brush travels.
		float reach = left ? between(p.x,vec4(42,50,122,133)) : between(p.x,vec4(143,151,259,268));
		float brow_band = between(p.y,vec4(min(last.w,next.w)-6.0,min(last.w,next.w)-3.5,max(last.w,next.w)+3.5,max(last.w,next.w)+6.0));
		float headroom = 1.0-smoothstep(min(last.y,next.y)-10.0,min(last.y,next.y)-5.0,p.y);
		float moving = smoothstep(0.0,0.22,min(progress,1.0-progress));
		float new_brow = 1.0-smoothstep(1.6,4.0,abs(p.y-target.w));
		vec3 forehead = max(artwork(previous,p),artwork(expression,p));
		result = mix(result,mix(forehead,min(forehead,result),new_brow),reach*brow_band*headroom*moving);
	}
	if (blink > 0.0 && p.y < 148.0 && p.y > 47.0) {
		result = blink_over(p,result,target,eye,left);
	}
	if (mouth > 0.0 && p.x > 136.0 && p.x < 189.0 && p.y > 157.0 && p.y < 196.0) {
		result = speaking(p,result);
	}
	// Both subviewports share the same opaque feature pixels; only the
	// feathered boundary over unchanging hair and skin sees the pose below.
	float alpha = between(p.x,vec4(30,37,265,272)) * between(p.y,vec4(14,21,194,201));
	COLOR = vec4(result,alpha);
}
