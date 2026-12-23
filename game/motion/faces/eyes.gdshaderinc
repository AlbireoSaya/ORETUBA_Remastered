#ifndef WINGS_NATIVE_PORTRAIT
vec4 story_read(sampler2D data_source,vec2 at) { return texture(data_source,at); }
#endif
// A row of paired upper/lower samples per visible eye. Coordinates are
// original texture pixels, independently registered for each illustration.
uniform sampler2D motion_lids : filter_linear, repeat_disable;
uniform vec2 motion_size;
uniform float motion_inner_rim;
uniform bool motion_painted;
uniform bool motion_fold_self;
uniform bool motion_fold_dense;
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
	if (!motion_fold_self && (p.y < hi-3.5*softness || p.y > max(lo+0.14*h,profile.b+h*0.10)+2.0*softness || vertical <= 0.5)) {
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

	// The mask has no closed counterpart. Both margins are traced on
	// the same drawing, in its own coordinates, retaining the oblique
	// half hidden eye and the short, downward-facing outer corner.
	if (!motion_fold_self) { return eye; }
	bool left=row<0.5;
	float dy=box.y<200.0 ? 28.0 : 0.0;
	float vx=p.x;
	float top=0.0;
	float end=0.0;
	float free=1.0;
	if (left) {
		if (vx<91.55 || vx>119.0) { return eye; }
		float a=clamp(vx-92.0,0.0,27.0);
		top=220.08+0.184*a+0.090*max(0.0,a-9.0);
		top+=0.091*pow(max(0.0,a-18.3),2.0);
		end=226.4+0.451*min(a,17.7)+3.78*(1.0-exp(-0.61*a));
		end-=0.71*max(0.0,a-19.2);
		end=clamp(end,226.0,237.5);
		free=1.0-smoothstep(101.0,114.0,vx);
		if (motion_fold_dense) { free*=1.0-smoothstep(96.3,105.5,vx); }
	} else {
		if (vx<166.8 || vx>230.4) { return eye; }
		float a=vx-165.0;
		top=222.7-0.756*min(a,8.0)-0.287*clamp(a-8.0,0.0,9.0);
		top-=0.126*clamp(a-17.0,0.0,39.0);
		top-=0.047*max(0.0,a-56.0);
		end=224.1+4.92*smoothstep(0.0,9.8,a)-0.034*max(0.0,a-21.0);
		end-=0.150*max(0.0,a-35.0)+0.061*pow(max(0.0,a-48.1),2.0);
		if (motion_fold_dense) { free=smoothstep(182.1,202.0,vx); }
		free*=1.0-smoothstep(219.5,230.5,vx);
	}
	top-=dy;
	end-=dy;
	float height=end-top;
	if (height<1.02 || p.y<top-5.0 || p.y>end+5.0) { return eye; }
	float t=smoothstep(0.024,0.799,b);
	// Preserve the painted oblique lash, including its tapered end.
	// On the angry mask the brow and the inner lid meet at the bridge.
	float nx=(vx-197.0)*0.032;
	float landing=223.68-dy-2.48*nx-4.72*nx*nx;
	landing=clamp(landing,top+0.02,max(top+0.04,end-0.54));
	float shut=mix(top,left ? top+0.605*height : landing,free);
	// The native brush has a nearly stationary inner corner under the brow.
	float lower_phase=smoothstep(0.019,0.855,b);
	float bottom=mix(end,shut,max(lower_phase,t-0.085));
	float start=mix(top,shut,t);
	float opening_mask=1.0-smoothstep(bottom-0.42,bottom+0.64,p.y);
	float nib=left ? 2.06 : (2.69-0.45*smoothstep(217.0,227.4,vx));
	opening_mask*=smoothstep(start+nib-0.37,start+nib+0.35,p.y);
	opening_mask*=smoothstep(0.18,1.28,bottom-start);
	float y=p.y;
	// Preserve a real, unscaled strip through the upper lid's own stroke.
	if (p.y<0.5*(start+bottom)+1.0 || p.y<start+nib) {
		float ear=left ? 2.86 : 3.19;
		float begin=top-ear;
		float to=start-1.96;
		if (p.y<to) {
			float f=clamp((p.y-begin)/max(0.04,to-begin),0.0,1.0);
			y=min(p.y,mix(begin,top-1.96,f));
		} else { y=p.y-start+top; }
	} else {
		float c=end+3.535;
		float f=clamp((p.y-bottom)/max(0.084,c-bottom),0.0,1.0);
		y=max(p.y,mix(end,c,f));
	}
	vec4 point=story_read(src,vec2(vx,y)/motion_size);
	float mask=smoothstep(0.00,0.041,u)*(1.0-smoothstep(0.949,1.0,u));
	mask*=smoothstep(0.0,0.159,b)*smoothstep(0.986,0.999,point.a);
	return mix(eye,point.rgb,mask*(1.0-opening_mask));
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
