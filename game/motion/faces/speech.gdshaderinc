// Three rows of values are local to the authorized drawing or the same actor's
// painted oral cavity. No common teeth sprite or skin replacement.
uniform vec4 speech_axis;
uniform vec4 speech_native;
uniform vec4 speech_turn;
uniform vec4 speech_guard;
uniform vec2 speech_shadow;
uniform float speech_weight;
uniform float speech_trim;
uniform float motion_opening;
uniform sampler2D speech_path : filter_linear, repeat_disable;
uniform sampler2D speech_interior : source_color, filter_linear, repeat_disable;

float speech_keep(vec2 p) {
	if (speech_guard.z <= 0.0) { return 1.0; }
	vec2 e = max(speech_guard.xy-p,p-speech_guard.xy-speech_guard.zw);
	return smoothstep(0.5,2.5,max(e.x,e.y));
}

vec3 speech_sample(sampler2D src, vec2 point, vec3 original) {
	vec2 p = point;
	bool angled = speech_turn.z > 0.0;
	vec2 normal = vec2(-speech_turn.w,speech_turn.z);
	if (angled) {
		vec2 rel = point-speech_turn.xy;
		p = speech_turn.xy+vec2(dot(rel,speech_turn.zw),dot(rel,normal));
	}
	float u = (p.x-speech_axis.x)/max(1.0,speech_axis.y);
	if (u <= 0.0 || u >= 1.0) { return original; }
	float col = (127.0*u+0.5)/128.0;
	vec4 lips = texture(speech_path,vec2(col,1.0/6.0));
	if (p.y <= lips.z || p.y >= lips.w) { return original; }
	vec4 motion = texture(speech_path,vec2(col,0.5));
	float lock = speech_keep(point);
	if (motion.z <= 0.0 || lock <= 0.0) { return original; }
	float q = motion_opening;
	float h = lips.y-lips.x;
	float w = speech_axis.y;
	float brush = speech_axis.w;
	float amount = q*(1.18-0.18*q);
	float du = motion.x*amount;
	float dd = motion.y*amount;
	bool native = speech_axis.z > 2.5;
	if (native) {
		// Compress the actual aperture around a stable upper edge in a pause.
		// At an accented vowel the unaltered source painting is the endpoint.
		float voiced = smoothstep(0.0,0.95,q);
		float closure = h*(1.0-speech_native.x)*(1.0-voiced)*speech_weight*motion.z;
		float shallow = 1.0-smoothstep(0.19,0.33,speech_native.z/w);
		float widen = shallow*smoothstep(0.28,0.96,q);
		du = motion.x*widen-closure*speech_native.y;
		dd = motion.y*widen-closure*(1.0-speech_native.y);
	}
	float trim = speech_trim*amount*motion.z;
	if (abs(du)+abs(dd)+h*trim < 0.001) { return original; }

	// Split a visible tooth between upper and lower lips. The existing enamel
	// stays at the edges as the painted inner mouth appears between them.
	float seam = motion.w;
	float top = (native ? lips.x : mix(seam,lips.x,trim))-du;
	float bottom = (native ? lips.y : mix(seam,lips.y,trim))+dd;
	float aperture = max(0.001,bottom-top);
	float t = clamp((p.y-top)/aperture,0.0,1.0);
	float y;
	if (p.y <= top) {
		// In a narrow grin the lips progressively cover both outer rows of
		// enamel. Keep the split in perspective and leave both tips fixed.
		float edge = speech_trim > 0.0 ? lips.x-du : top;
		y = p.y > edge ? lips.x+(p.y-edge)/(1.0-trim) : p.y+du*smoothstep(lips.z,edge,p.y);
	} else if (p.y >= bottom) {
		float edge = speech_trim > 0.0 ? lips.y+dd : bottom;
		if (speech_native.w > 0.0 && dd < 0.0) {
			// Keep the measured highlight immediately under a shouting lip
			// at its painted thickness. Stretch only the bare skin beyond it.
			float band = min(speech_native.w,max(0.0,lips.w-lips.y-1.0));
			float margin = max(0.001,lips.w-lips.y-band);
			float k = clamp((p.y-edge-band)/(margin-dd),0.0,1.0);
			// Limit the derivative even if the available skin is very short.
			float ease = min(1.0,1.8*margin/max(0.001,-dd));
			y = p.y-dd*(1.0-mix(k,smoothstep(0.0,1.0,k),ease));
		} else {
			y = p.y < edge ? lips.y+(p.y-edge)/(1.0-trim) : p.y-dd*(1.0-smoothstep(edge,lips.w,p.y));
		}
	} else if (native) {
		y = mix(lips.x,lips.y,t);
	} else {
		y = seam;
	}
	vec2 source = vec2(p.x,y);
	if (angled) {
		// Recover the actual texel along the normal, without rotating the
		// drawing. A locked lower edge advances by exactly zero pixels.
		source = point+(y-p.y)*normal;
		if (any(lessThan(source,vec2(0.5))) || any(greaterThan(source,motion_size-0.5))) {
			return original;
		}
		vec4 ink = story_read(src,source/motion_size);
		if (ink.a <= 0.995) { return original; }
		return mix(original,ink.rgb,lock*speech_keep(source));
	}
	vec3 surface = story_read(src,source/motion_size).rgb;
	if (native) {
		return mix(original,surface,lock*speech_keep(source));
	}
	float inside = min(p.y-top,bottom-p.y);
	if (inside <= 0.0) {
		return mix(original,surface,lock*speech_keep(source));
	}
	vec3 lining = story_read(src,vec2(p.x,lips.x)/motion_size).rgb;
	vec4 uv = texture(speech_path,vec2(col,5.0/6.0));
	float arc = pow(max(0.0,4.0*u*(1.0-u)),0.78);
	vec3 colour;
	vec3 shade = min(lining,story_read(src,vec2(p.x,lips.y)/motion_size).rgb);
	if (uv.a > 0.5) {
		colour = texture(speech_interior,vec2(uv.x,mix(uv.y,uv.z,t))).rgb;
		if (speech_shadow.x > 0.0) {
			// Sample the same actor's deep side recess. The tongue rises
			// from one side of the painted mouth instead of filling it flat.
			vec3 deep = texture(speech_interior,speech_shadow).rgb;
			float side = 1.0-smoothstep(0.075,0.315,u)*smoothstep(0.06,0.255,1.0-u);
			float height = 0.21+0.20*(1.0-amount)+0.24*side+0.085*(1.0-u);
			float tongue = smoothstep(height-0.10,height+0.15,t);
			float wet = 0.125+0.875*tongue*(1.0-side*0.89);
			colour = mix(deep,colour,wet);
		}
	} else {
		// No compatible painting. Use this stroke's hue for the interior.
		vec3 cheek = story_read(src,vec2(p.x,max(lips.z,lips.x-2.4*brush))/motion_size).rgb;
		float lit = max(0.22,cheek.r);
		vec3 shadow = min(shade,vec3(lit*0.47,lit*0.20,lit*0.22));
		vec3 tongue = mix(shadow,cheek*vec3(1.0,0.53,0.61),0.82);
		colour = mix(shadow,tongue,smoothstep(0.35,0.73,t-0.18*(1.0-arc)));
	}
	float corner = (1.0-arc)*0.55;
	float roof = (1.0-smoothstep(0.0,0.44,t))*0.42;
	colour *= 1.0-min(0.67,corner+roof)*vec3(0.62,1.0,0.92);
	float soft = min(brush*0.87,aperture*0.34);
	float cover = smoothstep(0.0,max(0.45,soft),inside)*smoothstep(0.0,1.45,aperture);
	return mix(original,mix(surface,colour,cover),lock);
}

vec3 speech_pixel(sampler2D src, vec2 p, vec3 original) {
	vec3 center = speech_sample(src,p,original);
	if (speech_axis.z != 2.0 || motion_opening <= 0.0 ||
			p.x <= speech_axis.x || p.x >= speech_axis.x+speech_axis.y) { return center; }
	float col = ((p.x-speech_axis.x)/speech_axis.y*127.0+0.5)/128.0;
	vec4 lips = texture(speech_path,vec2(col,1.0/6.0));
	vec4 delta = texture(speech_path,vec2(col,0.5));
	float band = max(max(lips.x-delta.x-p.y,p.y-lips.y-delta.y),0.0);
	float amount = (1.0-smoothstep(0.0,2.3,band))*smoothstep(0.0,0.19,motion_opening);
	amount *= speech_keep(p)*smoothstep(0.0,0.45,delta.z);
	if (amount <= 0.0 || p.y <= lips.z+1.0 || p.y >= lips.w-1.0) { return center; }
	// Sub-pixel integration only across the narrow tooth/lip boundary. The
	// gallery reduces this canvas again; the face and pose remain untouched.
	vec2 a = vec2(-0.26,0.85);
	vec2 b = vec2(0.43,0.37);
	vec3 sum = speech_sample(src,p+a,story_read(src,(p+a)/motion_size).rgb);
	sum += speech_sample(src,p-a,story_read(src,(p-a)/motion_size).rgb);
	sum += speech_sample(src,p+b,story_read(src,(p+b)/motion_size).rgb);
	sum += speech_sample(src,p-b,story_read(src,(p-b)/motion_size).rgb);
	return mix(center,(center*1.6+sum)/5.6,amount);
}

