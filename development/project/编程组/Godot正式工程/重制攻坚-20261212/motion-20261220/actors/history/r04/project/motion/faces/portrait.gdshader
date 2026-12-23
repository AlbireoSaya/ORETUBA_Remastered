shader_type canvas_item;
render_mode unshaded;

#define WINGS_NATIVE_PORTRAIT
// Trial annotations are expressed on the complete image, even for a cropped
// or enlarged source. Convert once for all samples made by the facial pass.
uniform vec4 story_map = vec4(1.0,1.0,0.0,0.0);
uniform bool story_premultiplied = false;

vec4 story_read(sampler2D image_source, vec2 coord) {
	vec4 p = texture(image_source,coord*story_map.xy+story_map.zw);
	if (story_premultiplied && p.a>0.0) {
		p.rgb = min(vec3(1.0),p.rgb/p.a);
	}
	return p;
}

void vertex() {
	UV = (UV-story_map.zw)/story_map.xy;
}
#include "res://motion/faces/eyes.gdshaderinc"

#include "res://motion/faces/speech.gdshaderinc"

uniform sampler2D motion_shut : source_color, filter_linear, repeat_disable;
uniform sampler2D motion_fringe : source_color, filter_linear, repeat_disable;
uniform vec3 motion_asuka;
uniform sampler2D motion_closed : source_color, filter_linear, repeat_disable;
uniform vec2 motion_closed_size;
uniform vec3 motion_closed_map;
uniform vec2 motion_closed_arch;
uniform bool motion_glasses;
uniform float motion_frown;
uniform bool motion_keep_open;
uniform vec2 motion_lock;
uniform float motion_arch;
uniform sampler2D motion_cover : source_color, filter_linear, repeat_disable;
uniform vec2 motion_cover_size;
uniform vec3 motion_cover_map;
uniform vec4 motion_tear0;
uniform vec4 motion_tear1;
uniform sampler2D motion_joins : filter_linear, repeat_disable;

vec3 native_lid(vec2 p, vec3 original, vec3 moved, vec4 box, float row) {
	if (box.z <= 0.0) { return moved; }
	vec2 q = (p-box.xy)/box.zw;
	if (q.x <= -0.16 || q.x >= 1.16 || q.y <= -0.16 || q.y >= 1.25) {
		return moved;
	}
	vec4 profile = texture(motion_lids,vec2((clamp(q.x,0.0,1.0)*127.0+0.5)/128.0,row));
	vec2 uv = (p*motion_closed_map.x+motion_closed_map.yz)/motion_closed_size;
	vec3 shut = texture(motion_closed,uv).rgb;
	float h = box.w;
	float border = max(box.y-0.14*h,profile.r-0.15*h);
	float mask = smoothstep(border,border+0.078*h,p.y);
	mask *= smoothstep(-0.16,-0.065,min(q.x,1.0-q.x))*(1.0-smoothstep(1.12,1.25,q.y));
	float b = motion_blink;
	// Stable strands and cheek colours should remain fixed while the upper
	// brush travels. At full closure, the real painting supplies the lashes.
	float stable = (1.0-smoothstep(0.045,0.22,length(original-shut)))*(1.0-motion_flesh(original));
	stable *= max(smoothstep(0.22,0.42,abs(q.x-0.5)),1.0-smoothstep(0.08,0.36,q.y));
	// A frowning donor can have a lower eyebrow than the current expression.
	// Reject dark strokes there unless the same strand crosses both drawings.
	float arch = row < 0.5 ? motion_closed_arch.x : motion_closed_arch.y;
	float roof = clamp(arch-0.30,-0.05,0.234);
	float high = 1.0-smoothstep(roof-0.055,roof+0.092,q.y);
	float strand = max(profile.a,stable*smoothstep(0.20,0.43,abs(q.x-0.5)));
	if (motion_glasses) {
		// The rim, lens and overlaid bangs occur in both original paintings.
		// Preserve the shared lens pixels throughout a blink.
		strand = 1.0;
		stable = max(stable,1.0-smoothstep(0.018,0.114,length(original-shut)));
	}
	shut = mix(shut,moved,high*(1.0-strand));
	float crest = mix(profile.r,profile.b,b);
	float above = 1.0-smoothstep(crest-h*0.175,crest-h*0.070,p.y);
	float cover = max(stable,above*motion_flesh(shut))*smoothstep(0.03,0.20,b);
	cover = max(cover,profile.a*above*smoothstep(0.08,0.34,b));
	if (motion_glasses) {
		cover = max(cover,above*smoothstep(0.045,0.20,b));
	}
	float contact = smoothstep(0.76,0.962,b);
	return mix(moved,shut,mask*mix(cover,1.0,contact));
}

vec3 asuka_lashes(vec2 pt, vec3 base) {
	vec2 p = (pt-motion_asuka.yz)/motion_asuka.x-vec2(300.0,144.0);
	if (p.y < 62.0 || p.y > 145.0 || p.x < 43.0 || p.x > 263.0) { return base; }
	bool left = p.x < 142.0;
	float mask = left ? smoothstep(43.0,51.0,p.x)*(1.0-smoothstep(128.0,136.0,p.x))
		: smoothstep(157.0,166.0,p.x)*(1.0-smoothstep(254.0,263.0,p.x));
	float border = left ? 74.0+0.25*max(0.0,86.0-p.x) : 65.5+0.14*abs(p.x-205.0);
	mask *= smoothstep(border,border+5.0,p.y)*(1.0-smoothstep(135.0,144.0,p.y));
	float meet = left ? 88.0+0.46*max(0.0,83.0-p.x) : 80.5+0.20*max(0.0,p.x-218.0);
	vec3 fringe = texture(motion_fringe,(p-vec2(46))/vec2(220,64)).rgb;
	vec3 shut = texture(motion_shut,p/vec2(280,216)).rgb;
	vec3 paint = mix(fringe,shut,smoothstep(meet-1.7,meet+1.7,p.y));
	return mix(base,paint,mask*smoothstep(0.86,0.985,motion_blink));
}


// Use the registered closing artwork behind the travelling lid. Keep the
// original lower rim still until the upper lash gets close to it.
vec3 drawn_blink(vec2 pixel, vec3 opened, vec4 box, float row) {
	if (box.z <= 0.0 || motion_blink <= 0.0 || motion_keep_open) { return opened; }
	vec2 q=(pixel-box.xy)/box.zw;
	float edge=min(q.x,1.0-q.x);
	bool lock=motion_lock.x>0.0 && row<0.5;
	if ((edge < -0.365 && (!lock || q.x< -0.86 || q.x>1.36)) || q.y < -0.38 || q.y > 1.91) { return opened; }
	float b=motion_blink+0.062*(row-0.5)*motion_blink*(1.0-motion_blink);
	float h=box.w;
	float x=clamp(q.x*2.0-1.0,-1.0,1.0);
	float u=clamp(q.x,0.0,1.0);
	vec4 profile=texture(motion_lids,vec2((u*127.0+0.5)/128.0,row));
	float slope=row < 0.5 ? -0.15 : 0.055;
	float start=box.y+h*(0.095 + 0.39*x*x+slope*x);
	float target=box.y+h*(0.815-0.22*x*x+slope*0.48*x);
	float travel=mix(start,target,b);
	float d=pixel.y-travel;
	float col=(clamp((q.x+0.12)/1.24,0.0,1.0)*48.0+0.5)/49.0;
	vec4 guide=texture(motion_joins,vec2(col,row*0.5));
	vec4 tear=row<0.5 ? motion_tear0 : motion_tear1;
	vec3 shut;
	vec3 ink=vec3(0.095,0.046,0.055);
	float width=mix(1.0,0.58,smoothstep(1.02,1.37,box.z/h));
	float span=smoothstep(-0.364*width,-0.263*width,edge);
	if (lock) { span=smoothstep(-0.84,-0.69,q.x)*(1.0-smoothstep(1.19,1.30,q.x)); }
	float heel=clamp(0.29*max(box.z/h,1.0),0.265,0.79);
	float floor_y=box.y+(1.0+heel)*h;
	float ceiling=max(box.y-0.04*h,min(profile.r,start)-0.10*h);
	if (motion_asuka.x>0.0) {
		vec2 p=(pixel-motion_asuka.yz)/motion_asuka.x-vec2(300.0,144.0);
		float meet=row < 0.5 ? 88.0+0.46*max(0.0,83.0-p.x) : 80.5+0.20*max(0.0,p.x-218.0);
		vec3 locks=texture(motion_fringe,(p-vec2(46))/vec2(220,64)).rgb;
		shut=mix(locks,texture(motion_shut,p/vec2(280,216)).rgb,smoothstep(meet-1.7,meet+1.7,p.y));
		float rim=row < 0.5 ? 74.0+0.25*max(0.0,86.0-p.x) : 65.5+0.14*abs(p.x-205.0);
		if (motion_frown > 0.0) {
			float bias=motion_frown;
			if (row<0.5) {
				rim=max(rim,74.0+4.5*bias+0.24*max(0.0,p.x-93.0));
			} else {
				rim=max(rim,min(78.0,67.0+0.312*(201.0-p.x)));
			}
		}
		ceiling=(rim+144.0)*motion_asuka.x+motion_asuka.z;
		float dist=row<0.5 ? min(p.x-43.0,136.0-p.x) : min(p.x-157.0,263.0-p.x);
		span=smoothstep(0.0,8.0,dist);
	} else {
		vec2 uv=(pixel*motion_closed_map.x+motion_closed_map.yz)/motion_closed_size;
		// The same registered lower stroke is used on both sides of the
		// transition. The cheek and any sweat below the true eye stay still.
		vec4 edges=texture(motion_joins,vec2(col,row*0.5+0.5));
		float down=edges.x;
		float stop=guide.w+down;
		float floor_frac=clamp(max(edges.y,stop+0.129),0.64,1.79);
		floor_y=box.y+floor_frac*h;
		float stretch=motion_closed_map.x*h/motion_closed_size.y;
		float reach=max(0.028,guide.w-0.128-guide.x);
		float skip=motion_cover_map.x>0.0 ? 0.0 : min(guide.z,0.52*reach);
		float untouched=clamp((stop-0.128-q.y)/(reach+down),0.0,1.0);
		float tuck=1.0-smoothstep(stop+0.118,max(1.27,stop+0.325),q.y);
		float slide=mix(-down*tuck,skip,untouched);
		if (motion_arch==1.0) { slide=guide.z*untouched; }
		if (motion_arch==2.0 && row>0.5) { slide=0.27*(1.0-smoothstep(0.0,0.50,q.y))*(1.0-smoothstep(0.43,0.77,u)); }
		if (down<0.00001 && skip>0.0 && motion_arch!=1.0) { slide*=smoothstep(guide.x-0.055,guide.x+0.068,q.y); }
		vec2 base_uv=uv;
		uv.y+=slide*stretch;
		vec4 pigment=texture(motion_closed,uv);
		if (pigment.a<0.995 || min(uv.x,uv.y)<0.0 || max(uv.x,uv.y)>1.0) { return opened; }
		shut=pigment.rgb;
		vec3 fixed_paint=texture(motion_closed,base_uv).rgb;
		float shared=1.0-smoothstep(0.045,0.16,length(fixed_paint-opened));
		shared*=1.0-smoothstep(0.22,0.52,fixed_paint.r);
		shared*=1.0-smoothstep(guide.x+0.046,guide.x+0.127,q.y);
		shut=mix(shut,fixed_paint,shared);
		if (motion_cover_map.x>0.0 && q.y<guide.z+0.045) {
			// Both drawings share the pose and the fringe. Use the higher
			// brow above the seam, then the original relaxed stroke below.
			vec2 top_uv=(pixel*motion_cover_map.x+motion_cover_map.yz)/motion_cover_size;
			vec4 top=texture(motion_cover,top_uv);
			if (top.a>0.995 && min(top_uv.x,top_uv.y)>=0.0 && max(top_uv.x,top_uv.y)<=1.0) {
				shut=mix(top.rgb,shut,smoothstep(guide.z-0.038,guide.z+0.045,q.y));
			}
		}
		vec2 dry_uv=base_uv+vec2(0.0,(guide.w-q.y)*stretch);
		vec3 from_brush=texture(motion_closed,dry_uv).rgb;
		ink=mix(ink,min(from_brush,vec3(0.205,0.117,0.116)),0.64);
		ceiling=box.y+h*guide.x;
		// Cheek reflections belong to the expression, not the borrowed lid.
		// Independent pearl-like highlights are outside the dark lash and iris.
		if (q.y>stop+0.11 && min(shut.b,shut.g)>0.71 && shut.r>0.91) {
			// The source's cheek can be under the original pupil here.
			// Recover the true tone on both sides of the donor's small glint.
			vec2 off=vec2(max(3.5,0.104*box.z*motion_closed_map.x)/motion_closed_size.x,0.0);
			vec3 left=texture(motion_closed,uv-off).rgb;
			vec3 right=texture(motion_closed,uv+off).rgb;
			vec3 tone=(left+right)*0.5;
			float field=smoothstep(0.88,0.95,min(left.r,right.r));
			field*=1.0-smoothstep(0.087,0.198,length(left-right));
			field*=smoothstep(0.052,0.10,tone.r-tone.b);
			float mark=smoothstep(0.005,0.033,shut.b-tone.b);
			float below=smoothstep(stop+0.11,stop+0.164,q.y);
			shut=mix(shut,tone,below*mark*field);
		}
		if (motion_lock.y>0.0) {
			float local_x=pixel.x-(motion_lock.x-1.0);
			if (lock) { ceiling=max(ceiling,220.5+0.864*(local_x-411.0)); }
			else { ceiling=max(ceiling,264.0-0.335*max(0.0,local_x-483.0)); }
		}
		// Sweep a smooth upper pen between the ink contours. Do not trace
		// the small contrast breaks of a fringe or lash highlight.
		vec4 gle=texture(motion_joins,vec2(col-0.133,row*0.5));
		vec4 gri=texture(motion_joins,vec2(col+0.133,row*0.5));
		vec4 arch=(gle+guide*2.0+gri)*0.25;
		float arc=mix(start,box.y+h*arch.y,0.31);
		arc=max(arc,box.y+h*(arch.x+0.061));
		target=box.y+h*(arch.w+down);
		travel=mix(arc,target,b);
		d=pixel.y-travel;
	}
	float mask=span*smoothstep(ceiling,ceiling+0.038*h,pixel.y)*(1.0-smoothstep(floor_y,floor_y+0.096*h,pixel.y));
	float core=1.0-smoothstep(0.71,0.98,abs(x));
	float r=max(0.75,h*mix(0.016,0.059,core));
	float stroke=1.0-smoothstep(r-0.65,r+0.9,abs(d));
	float front=1.0-smoothstep(-0.72,0.95,d);
	float dark=1.0-smoothstep(0.14,0.48,shut.r);
	float near_hair=1.0-smoothstep(0.16,0.36,q.y);
	vec3 move=mix(opened,shut,front);
	move=mix(move,ink,stroke*core*(1.0-near_hair*dark));
	float seal=smoothstep(0.655,0.925,b);
	move=mix(move,shut,seal);
	if (lock) {
		// The narrow highlighted lock in front of the left eye remains in
		// front of the moving eyelid, including during partial closure.
		float hair_x=(motion_lock.x-1.0)+413.15-0.394*(pixel.y-239.0);
		mask*=smoothstep(1.55,3.12,abs(pixel.x-hair_x));
	}
	if (tear.z>0.0) {
		vec2 rel=(pixel-tear.xy)/tear.zw;
		float zone=1.0-smoothstep(0.82,1.19,length(rel));
		float bright=smoothstep(0.69,0.88,min(opened.r,opened.g))*smoothstep(0.68,0.87,opened.b);
		float blush=smoothstep(0.84,0.98,opened.r)*smoothstep(0.56,0.76,opened.g);
		float rim=max(bright,blush*smoothstep(-0.59,0.16,rel.y));
		mask*=1.0-zone*rim;
	}
	return mix(opened,move,mask*smoothstep(0.0,0.15,b));
}

void fragment() {
	vec4 original = story_read(TEXTURE,UV);
	vec4 base = motion_eyes(TEXTURE,UV,original);
	if (motion_painted && motion_blink > 0.0 && base.a > 0.995) {
		base.rgb = drawn_blink(UV*motion_size,base.rgb,motion_eye0,0.25);
		base.rgb = drawn_blink(UV*motion_size,base.rgb,motion_eye1,0.75);
	} else if (motion_asuka.x > 0.0 && motion_blink > 0.86) {
		base.rgb = asuka_lashes(UV*motion_size,base.rgb);
	} else if (motion_closed_map.x > 0.0 && motion_blink > 0.0 && base.a > 0.995) {
		base.rgb = native_lid(UV*motion_size,original.rgb,base.rgb,motion_eye0,0.25);
		base.rgb = native_lid(UV*motion_size,original.rgb,base.rgb,motion_eye1,0.75);
	}
	if ((motion_opening > 0.0 || speech_weight > 0.0) && speech_axis.y > 0.0 && base.a > 0.995) {
		base.rgb = speech_pixel(TEXTURE,UV*motion_size,base.rgb);
	}
	COLOR = base;
}
