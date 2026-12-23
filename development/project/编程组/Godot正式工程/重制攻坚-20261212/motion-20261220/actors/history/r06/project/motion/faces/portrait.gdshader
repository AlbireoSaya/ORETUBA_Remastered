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
uniform vec4 motion_cheek;
uniform vec2 motion_mole;
uniform float motion_socket;
uniform vec3 motion_temple;
uniform vec2 motion_limit;
uniform float motion_spectacles;
uniform vec2 motion_detail;
uniform sampler2D motion_cover : source_color, filter_linear, repeat_disable;
uniform vec2 motion_cover_size;
uniform vec3 motion_cover_map;
uniform vec4 motion_tear0;
uniform vec4 motion_tear1;
uniform sampler2D motion_joins : filter_linear, repeat_disable;

uniform bool motion_k_frame;

// Bind the native cheek landmark below the lash without copying or
// tinting its pixels. Pairs are in original portrait coordinates.
vec2 cheek_register(vec2 at, float last_ink, float amount, float height, vec4 mark) {
	if (mark.w<=0.0 || at.y<=last_ink || mark.y<=last_ink+amount+0.09*height) { return vec2(0.0); }
	float reach=1.0-smoothstep(0.148*height,0.417*height,abs(at.x-0.5*(mark.x+mark.z)));
	float unit=clamp((at.y-last_ink)/max(0.01,mark.w-last_ink),0.0,1.0);
	return (mark.xy-mark.zw-vec2(0.0,amount))*(reach*unit);
}

// Both HIY reference lenses are measured in their original 744px frame.
// Re-map only the aperture and reuse the same native frame, glint and bridge.
vec3 lens_blink(sampler2D source,vec2 p,vec3 original,vec3 moved,vec4 box,float row) {
	if (!motion_glasses || box.z<=0.0) { return moved; }
	vec2 q=(p-box.xy)/box.zw;
	if (q.x<=-0.174 || q.x>=1.174 || q.y<=-0.302 || q.y>=1.272) { return moved; }
	vec2 uv=(p*motion_closed_map.x+motion_closed_map.yz)/motion_closed_size;
	if (min(uv.x,uv.y)<0.0 || max(uv.x,uv.y)>1.0) { return moved; }
	vec4 whole=texture(motion_closed,uv);
	if (whole.a<0.995) { return moved; }
	float scale=motion_closed_map.x;
	vec2 shift=(scale<0.98 || scale>1.12) ? vec2(-623.017,-88.983) : vec2(0.0);
	vec2 c=p*scale+shift;
	bool left=row<0.5;
	float x=clamp(q.x,0.0,1.0);
	vec4 profile=texture(motion_lids,vec2((x*127.0+0.5)/128.0,row));
	float w=box.z*scale;
	float h=box.w*scale;
	float ink_x=left ? c.x-360.6 : c.x-478.9;
	float center=left ? 253.64+0.01142*ink_x*ink_x : 222.31+0.00790*ink_x*ink_x;
	if (motion_k_frame) { center+=left ? -1.07 : 0.072*(c.x-467.0); }
	float initial=profile.r*scale+shift.y;
	float lower=profile.g*scale+shift.y;
	// These three eyebrow-up glasses drawings share the same lower
	// stroke in lens coordinates, at two different native scales.
	if (motion_spectacles==1.0) {
		float sx=c.x-(left ? 347.25 : 457.90);
		if (left) {
			lower=284.44-0.342*max(0.0,sx-2.0)-0.0093*pow(max(0.0,-sx),2.0);
		} else {
			lower=255.69-0.183*(sx+1.90)-0.00117*(sx-11.1)*(sx-11.1);
		}
	}
	if (!left && motion_spectacles>=2.0) {
		float native_base=(motion_spectacles==3.0 || scale>1.03 && scale<1.118) ? 250.35 : 251.76;
		float low_ink=native_base-0.18*(c.x-471.0);
		lower=mix(lower,low_ink,1.0-smoothstep(16.0,21.8,abs(c.x-470.0)));
	}
	float edge_left=left ? 315.2 : 427.5;
	float edge_right=left ? 381.9 : 510.5;
	float end=min(c.x-edge_left,edge_right-c.x);
	float inside=smoothstep(-5.8,0.38,end);
	float lens_bottom=left ? 288.75-0.21*(c.x-345.0)-0.0051*(c.x-345.0)*(c.x-345.0) : 260.0-0.20*(c.x-472.0)-0.0051*(c.x-472.0)*(c.x-472.0);
	float ceiling=initial-0.134*h;
	if (motion_spectacles>=2.0) {
		float off=motion_spectacles==3.0 ? 0.068 : 0.0;
		ceiling=max(ceiling,box.y*scale+shift.y+h*(left ? 0.061+0.022*x : 0.456+off-0.602*x));
	}
	float base=min(lens_bottom,lower+0.142*h);
	float b=smoothstep(0.010,0.796,motion_blink);
	// Last ink on the original lower side of HA and HK through the lens.
	// Both registrations share the frame. Lashes differ at the inner tip.
	float trailing=0.0;
	if (left) {
		float tip=(c.x-332.05)*0.202;
		trailing=(motion_k_frame ? 4.12 : 3.48)+0.7*smoothstep(357.0,367.0,c.x);
		trailing+=(motion_k_frame ? 4.0 : 3.0)*exp(-tip*tip);
		trailing-=1.9*smoothstep(371.0,379.0,c.x);
	} else {
		float inner_tip=(c.x-(motion_k_frame ? 443.0 : 447.0))*0.134;
		trailing=(motion_k_frame ? 3.47 : 2.78)+(motion_k_frame ? 4.93 : 2.88)*exp(-inner_tip*inner_tip);
		trailing+=(motion_k_frame ? 2.05 : 1.78)*smoothstep(473.0,492.0,c.x);
		trailing-=2.1*smoothstep(494.0,503.0,c.x);
	}
	float cut=clamp(center+2.12,ceiling+0.09*h,max(ceiling+0.095*h,base-0.64));
	// The lens rim, hair and glint stay at their registered coordinates.
	// Measure to the lower edge of the same-pose shut pen, not its middle.
	float tip_y=left ? 257.56+0.0114*ink_x*ink_x : 225.42+0.0079*ink_x*ink_x;
	if (motion_k_frame) { tip_y+=left ? -0.53 : 0.079*(c.x-458.0); }
	tip_y+=left ? 4.25*exp(-pow(abs(c.x-331.2)*0.148,2.0)) : 2.4*exp(-pow(abs(c.x-448.0)*0.161,2.0));
	float arc_band=left ? 9.56 : 8.74;
	cut=clamp(tip_y-0.49,ceiling+0.20*h,max(ceiling+0.212*h,base-0.63));
	float open=(1.0-b)*smoothstep(-0.3,8.2,end);
	float top=mix(cut,initial+min(arc_band-0.84,0.139*h),open);
	float foot=mix(cut,max(initial+0.163*h,lower-0.18),open);
	// Both corners of the lower eyelid follow the lower lid's arc,
	// independently of the near-straight ink in the fully open pose.
	float axis_eye=left ? 357.6 : 473.4;
	float tail_span=left ? 16.75 : 21.4;
	if (motion_spectacles==1.0) {
		axis_eye=left ? 358.8 : 469.2;
		tail_span=left ? 14.36 : 14.16;
	}
	float h_axis=abs((c.x-axis_eye)/tail_span);
	float curvature=min(1.35,h_axis*h_axis);
	float interior=4.0*b*(1.0-b);
	foot-=min(max(foot-top-0.11,0.0)*0.64,curvature*interior*(left ? 2.28 : 4.30));
	// For the high open and pressed-brow poses, the lash sweeps over
	// a fixed iris. Follow its spherical contour before the tips meet.
	float level=smoothstep(0.045,0.155,open)*(1.0-smoothstep(0.55,0.974,open));
	if (!left && motion_spectacles>=1.0) {
		float axis_x=motion_spectacles==1.0 ? 468.9 : 468.5;
		float limb_x=(c.x-axis_x)/(motion_spectacles==1.0 ? 15.8 : 18.2);
		float closed_y=motion_k_frame ? 226.12 : 225.40;
		float open_y=motion_spectacles==1.0 ? 253.5 : 252.1;
		float foot_arc=mix(closed_y,open_y,open)+0.72-4.07*limb_x*limb_x-1.83*limb_x;
		// One curve occludes both sclera and iris and meets the upper lid
		// at two corners. Do not reopen the sclera outside those corners.
		foot=mix(foot,max(top,foot_arc),level);
	}
	float aperture=smoothstep(top-0.65,top+0.72,c.y)*(1.0-smoothstep(foot-0.72,foot+0.68,c.y));
	aperture*=smoothstep(0.17,1.41,foot-top);
	bool high=c.y<(top+foot)*0.5;
	// Only the short, real upper lash travels. A fixed margin above it
	// retains the closed drawing's own bangs and the original glasses.
	float sweep=high ? smoothstep(top-arc_band-1.50,top-arc_band+1.50,c.y) : 0.0;
	float qy=high ? cut-top : 0.0;
	if (!high) {
		float last_contact=tip_y+1.07;
		if (!left && motion_spectacles>=1.0) {
			float nose=1.0-smoothstep(446.0,455.0,c.x);
			last_contact=max(last_contact,240.28-0.39*max(0.0,c.x-443.0))*nose+last_contact*(1.0-nose);
		}
		float extra_ink=max(0.0,last_contact-foot);
		qy=extra_ink*smoothstep(0.011,0.17,open)*(1.0-clamp((c.y-foot)/(extra_ink+6.24),0.0,1.0));
	}
	float equal=1.0-smoothstep(0.039,0.151,length(whole.rgb-original));
	vec2 native_uv=vec2(0.0,qy);
	if (!left) {
		native_uv+=cheek_register(c,center+4.38,qy,h,vec4(492.0,245.5,490.0,260.95));
	}
	vec3 paper=texture(motion_closed,uv+native_uv/motion_closed_size).rgb;
	if (high) { paper=mix(whole.rgb,paper,sweep); }
	// Carry only the small, original lower pen stroke. The pupil stays in
	// the original coordinates. Keep the frame and glass registration.
	// Extend the real lower stroke to meet the outer white before the
	// corner closes. No horizontal deformation of the pupil or lens.
	float pen_factor=1.0;
	if (!left && motion_spectacles>=1.0) {
		pen_factor=1.0-level*(motion_spectacles==1.0 ? 0.226 : 0.117);
	}
	float support=1.0-smoothstep(0.80,1.123,h_axis*pen_factor);
	float width_ink=left ? 3.05 : 2.71;
	if (motion_spectacles==1.0) { width_ink=left ? 3.52 : 4.23; }
	float crown=smoothstep(foot-width_ink-0.58,foot-width_ink+0.28,c.y);
	float end_ink=1.0-smoothstep(foot+0.45,foot+1.62,c.y);
	float lifted=smoothstep(0.059,0.190,open)*support*crown*end_ink;
	lifted*=smoothstep(0.37,3.32,foot-top);
	float point_dx=(c.x-axis_eye)*(pen_factor-1.0);
	float point_dy=lower-foot-0.18*point_dx;
	vec2 at_ink=(p+vec2(point_dx,point_dy)/scale)/motion_size;
	vec4 native_ink=story_read(source,at_ink);
	vec3 eye=mix(paper,original,aperture);
	if (native_ink.a>0.995) { eye=mix(eye,native_ink.rgb,lifted); }
	float mask=inside*smoothstep(ceiling,ceiling+1.57,c.y)*(1.0-smoothstep(base-1.33,base+0.96,c.y));
	mask*=1.0-equal*max(1.0-smoothstep(0.0,6.1,end),smoothstep(0.898,1.0,q.y));
	if (!left) {
		// The far end of the closed drawing has a one-sided temple lock.
		float split=230.1-0.372*min(c.x-500.0,4.0);
		mask*=1.0-smoothstep(496.1,500.4,c.x)*smoothstep(split-0.28,split+1.21,c.y);
	}
	return mix(moved,eye,mask*smoothstep(0.0,0.183,motion_blink));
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
vec3 drawn_blink(sampler2D source, vec2 pixel, vec3 opened, vec4 box, float row) {
	if (box.z <= 0.0 || motion_blink <= 0.0 || motion_keep_open) { return opened; }
	vec2 q=(pixel-box.xy)/box.zw;
	float edge=min(q.x,1.0-q.x);
	bool lock=motion_lock.x>0.0 && row<0.5 && motion_lock.y>=0.0;
	float outer=(motion_socket==5.0 && row<0.5 && q.x<0.0) ? -0.548 : -0.365;
	if ((edge < outer && (!lock || q.x< -0.86 || q.x>1.56)) || q.y < -0.38 || q.y > 1.91) { return opened; }
	float b=motion_blink+0.062*(row-0.5)*motion_blink*(1.0-motion_blink);
	float h=box.w;
	float x=clamp(q.x*2.0-1.0,-1.0,1.0);
	float u=clamp(q.x,0.0,1.0);
	vec4 profile=texture(motion_lids,vec2((u*127.0+0.5)/128.0,row));
	float slope=row < 0.5 ? -0.15 : 0.055;
	float start=box.y+h*(0.095 + 0.39*x*x+slope*x);
	float target=box.y+h*(0.815-0.22*x*x+slope*0.48*x);
	float travel=mix(start,target,b);

	float col=(clamp((q.x+0.12)/1.24,0.0,1.0)*48.0+0.5)/49.0;
	vec4 guide=texture(motion_joins,vec2(col,row*0.5));
	vec4 tear=row<0.5 ? motion_tear0 : motion_tear1;
	vec3 shut;
	vec3 fixed_shut=opened;
	float native_y=0.0;
	float lower_edge=0.071;
	float brush_axis=q.x*2.0-1.0;
	float width=mix(1.0,0.58,smoothstep(1.02,1.37,box.z/h));
	float span=smoothstep(-0.364*width,-0.263*width,edge);
	if (motion_socket==1.0 && row<0.5) {
		// This foreshortened eye has a long white outer triangle.
		span=smoothstep(-0.364,-0.282,q.x)*(1.0-smoothstep(1.135,1.207,q.x));
	}
	if (motion_socket==5.0 && row<0.5) {
		span=smoothstep(-0.541,-0.414,q.x)*(1.0-smoothstep(1.15,1.215,q.x));
	}
	if (lock) {
		float tail=motion_socket==9.0 ? 1.421 : 1.19;
		span=smoothstep(-0.84,-0.69,q.x)*(1.0-smoothstep(tail,tail+0.116,q.x));
	}
	float heel=clamp(0.29*max(box.z/h,1.0),0.265,0.79);
	float floor_y=box.y+(1.0+heel)*h;
	float ceiling=max(box.y-0.04*h,min(profile.r,start)-0.10*h);
	if (motion_asuka.x>0.0) {
		vec2 p=(pixel-motion_asuka.yz)/motion_asuka.x-vec2(300.0,144.0);
		float meet=row < 0.5 ? 88.0+0.46*max(0.0,83.0-p.x) : 80.5+0.20*max(0.0,p.x-218.0);
		vec3 locks=texture(motion_fringe,(p-vec2(46))/vec2(220,64)).rgb;
		shut=mix(locks,texture(motion_shut,p/vec2(280,216)).rgb,smoothstep(meet-1.7,meet+1.7,p.y));
		fixed_shut=shut;
		float py=(row<0.5 ? 264.9-1.58*x-1.62*x*x : 257.5-0.90*x-2.27*x*x);
		target=py*motion_asuka.x+motion_asuka.z;
		native_y=target;
		float rim=row < 0.5 ? 74.0+0.25*max(0.0,86.0-p.x) : 65.5+0.14*abs(p.x-205.0);
		if (motion_frown < 0.0 && row>0.5) {
			rim+=3.7*motion_frown*smoothstep(173.0,187.0,p.x)*(1.0-smoothstep(227.0,241.0,p.x));
		}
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
		lower_edge=edges.z;
		brush_axis=edges.w;
		float stop=guide.w+down;
		float floor_frac=clamp(max(edges.y,stop+max(0.129,lower_edge+0.043)),0.64,1.79);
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
		vec2 pad=cheek_register(pixel,box.y+(stop+lower_edge+0.009)*h,slide*h,h,motion_cheek);
		uv+=pad*motion_closed_map.x/motion_closed_size;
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
		ceiling=box.y+h*guide.x;
		fixed_shut=fixed_paint;
		native_y=box.y+h*guide.w;
		target=native_y+down*h;
		vec4 gle=texture(motion_joins,vec2(col-0.079,row*0.5));
		vec4 gri=texture(motion_joins,vec2(col+0.079,row*0.5));
		vec4 arch=(gle+guide*2.0+gri)*0.25;
		// Follow the upper edge of the actual open eye, while keeping the
		// vertical strand of a lock out of the path of the eyelid.
		start=box.y+h*mix(arch.y,(profile.r-box.y)/h+0.053,0.20);
		start=max(ceiling+0.025*h,start);
		if (motion_lock.y>0.0) {
			float local_x=pixel.x-(motion_lock.x-1.0);
			if (lock) {
				ceiling=max(ceiling,220.5+0.864*(local_x-411.0));
				if (motion_socket==10.0) { ceiling=min(ceiling,214.1+0.65*(local_x-405.0)); }
			}
			else { ceiling=max(ceiling,264.0-0.335*max(0.0,local_x-483.0)); }
		}
	}
	if (motion_socket==6.0 && row>0.5) {
		floor_y=min(floor_y,box.y+1.006*h);
	}
	if (row>0.5 && motion_detail.x>=1.0 && motion_detail.x<=2.0) {
		span*=smoothstep(-0.081,0.067,u)*(1.0-smoothstep(0.893,1.049,q.x));
		ceiling-=0.067*h;
	}
	// This is an inverse map of the registered open and closed drawings.
	// The donor's upper lashes arrive at the moving upper margin, while
	// the lower lid retains its own curve and original painted detail.
	float left=texture(motion_lids,vec2(clamp(u-0.074,0.0,1.0),row)).g;
	float right=texture(motion_lids,vec2(clamp(u+0.074,0.0,1.0),row)).g;
	float old_bottom=mix(profile.g,0.5*(left+right),0.41);
	if (lock) {
		float dx=pixel.x-(motion_lock.x-1.0)-414.0;
		float bias=motion_socket==11.0 ? 8.0 : (motion_socket==10.0 ? 3.0 : (motion_socket>=8.0 ? 5.0 : 0.0));
		start=222.0+0.594*dx+0.011*dx*dx+bias;
		old_bottom=259.1+0.04*dx-0.0137*dx*dx;
	}
	// Move the opening between the two halves of one continuous painting.
	// Its two cut edges map to exactly the same point of the native lash.
	// The iris in the opening has its original scale and is never mixed
	// through a second eyelid. The real lower rim is stable at full closure.
	// Fit the exposed contour independently of the little scallops and
	// highlight breaks in a lash. They belong to the texture, not the iris.
	float close=mix(smoothstep(0.0,0.792,b),clamp(b/0.775,0.0,1.0),0.46);
	float rad=abs(2.0*q.x-1.0);
	// Where the canthus is shorter in the closed drawing, the lid
	// reaches the outer corner first. Only its aperture is narrowed.
	float taper=smoothstep(0.084,0.366,b);
	float arc=max(rad*0.986,abs(brush_axis));
	float side=1.0-smoothstep(0.679,1.018,mix(rad,arc,taper));
	float native_cut=clamp(target+lower_edge*h,ceiling+0.10*h,floor_y-0.021*h);
	float upper_y=start+0.055*h;
	float bottom_y=old_bottom-0.031*h;
	float natural_y=native_y;
	if (!lock && motion_asuka.x<=0.0) {
		vec4 gl=texture(motion_joins,vec2(0.246,row*0.5));
		vec4 gm=texture(motion_joins,vec2(0.50,row*0.5));
		vec4 gr=texture(motion_joins,vec2(0.754,row*0.5));
		float bend=clamp((gl.y+gr.y)*0.5-gm.y,0.060,0.162);
		float size_curve=clamp(0.5*(gr.y-gl.y),-0.171,0.171);
		float t=x/0.647;
		upper_y=box.y+h*(gm.y+0.089+t*(size_curve+bend*t));
		float middle=texture(motion_lids,vec2(0.50,row)).g;
		float inside_l=texture(motion_lids,vec2(0.292,row)).g;
		float inside_r=texture(motion_lids,vec2(0.708,row)).g;
		float basal=clamp((max(middle,max(inside_l,inside_r))-box.y)/h,0.71,1.012);
		float slope_low=clamp((inside_r-inside_l)*0.77/h,-0.135,0.135);
		bottom_y=box.y+h*(basal-0.087+slope_low*x-0.174*x*x);
		float native_bend=clamp((gl.w+gr.w)*0.5-gm.w,-0.119,0.103);
		float native_pitch=clamp(0.5*(gr.w-gl.w),-0.122,0.122);
		natural_y=box.y+h*(gm.w+0.028+t*(native_pitch+native_bend*t));
	}
	// Transport the painted lash as a curved ribbon. Translate the
	// reference arc rather than pulling each tip to a different line.
	// The free edge keeps the exact calligraphic contours of its source.
	bool short_turn=(motion_limit.x>=4.0 && motion_limit.x<=5.0 && motion_cover_map.x>0.0);
	bool wide_start=short_turn && motion_limit.x==5.0;
	// This comparison uses the original eye-box origin. The closed map
	// also contains its texture crop and cannot be used as a pose offset.
	bool shifted_pose=motion_limit.x==4.0 && abs(box.x-(row<0.5 ? 200.5 : 319.5))<0.1;
	float pen_x=pixel.x-(shifted_pose ? 12.0 : 0.0);
	float eye_edge=row<0.5 ? (1.0-smoothstep(197.0,232.0,pen_x)) : smoothstep(337.0,378.0,pen_x);
	float tip_dx=short_turn ? eye_edge*(1.0-close)*(row<0.5 ? 13.65 : -13.27) : 0.0;
	if (short_turn) {
		// The shut pen has a shorter outer tail. Trace that same pen
		// in local socket coordinates while it is moving over the iris.
		float xx=pen_x-(row<0.5 ? 222.0 : 340.0);
		float pen_a=row<0.5 ? 254.27+0.0183*xx*xx-0.097*xx : 248.87+0.0103*xx*xx+0.042*xx;
		if (wide_start) {
			pen_a=row<0.5 ? 241.22+0.0343*xx*xx-0.114*xx : 235.26+0.0198*xx*xx+0.063*xx;
		}
		upper_y=mix(upper_y,pen_a,wide_start ? 1.0 : eye_edge);
		arc=mix(arc,rad,max(eye_edge,wide_start ? 1.0 : 0.0)*(1.0-smoothstep(0.10,0.634,b)));
	}
	float support=short_turn ? 1.0-smoothstep(0.993,1.655,arc) : 1.0-smoothstep(0.718,1.206,arc);
	float drift=(1.0-close)*support;
	float tilt_tip=clamp(brush_axis,-1.0,1.0);
	float crown=1.0-(short_turn ? 0.155 : 0.235)*tilt_tip*tilt_tip;
	if (short_turn) { crown=mix(crown,1.0,wide_start ? 1.0 : eye_edge); }
	float home=mix(natural_y+0.086*h,native_cut,0.18);
	if (short_turn) { home=mix(home,native_cut,wide_start ? 1.0 : eye_edge); }
	float rise=max(0.0,home-upper_y);
	float travel_y=min(max(0.0,native_cut-ceiling-0.073*h),rise*drift*crown);
	float stroke_margin=min(0.023*h+0.54,max(0.42,lower_edge*h*0.54));
	float top=native_cut-travel_y-stroke_margin;
	// The lower pen is the lower line of the original open eye, not a
	// duplicate of the upper brush. Move it toward the closed placement
	// through the whole gesture, leaving the iris at its original scale.
	float lower_origin=mix(old_bottom,profile.g,0.62);
	float forward=smoothstep(0.012,0.742,b);
	float canthus=1.0-smoothstep(0.834,1.106,arc);
	// In the side view a narrow triangular lock crosses the temporal
	// corner. The real closed tail continues below the main stroke.
	// Slide the entire tail with it, not just the darkest central stroke.
	float tip_after=0.0;
	float tip_window=1.0;
	if (motion_limit.x==3.0 && row<0.5) {
		float local_tip=274.24-1.08*max(0.0,pixel.x-331.0);
		tip_after=max(0.0,local_tip-native_cut)*smoothstep(319.7,324.0,pixel.x)*(1.0-smoothstep(336.0,344.0,pixel.x));
		tip_window=smoothstep(324.1,335.1,pixel.x);
	}
	if (motion_limit.x==3.0 && row>0.5) {
		float inner_tip_y=241.25-0.78*max(0.0,pixel.x-444.0);
		tip_after=max(0.0,inner_tip_y-native_cut)*smoothstep(423.0,431.0,pixel.x)*(1.0-smoothstep(446.0,456.0,pixel.x));
		tip_window=smoothstep(434.5,447.1,pixel.x);
	}
	if (motion_limit.x==1.0 && row<0.5) {
		float outward=318.42-1.18*max(0.0,pixel.x-289.0);
		tip_after=max(0.0,outward-native_cut)*smoothstep(279.1,282.4,pixel.x)*(1.0-smoothstep(292.1,302.0,pixel.x));
		tip_window=smoothstep(283.6,292.1,pixel.x);
	}
	canthus*=mix(1.0,tip_window,smoothstep(0.053,0.314,b));
	float lower_at_centre=texture(motion_lids,vec2(0.5,row)).g;
	vec4 join_centre=texture(motion_joins,vec2(0.5,row*0.5));
	vec4 below_centre=texture(motion_joins,vec2(0.5,row*0.5+0.5));
	float centre_destination=box.y+(join_centre.w+below_centre.x+below_centre.z)*h;
	// Use both flanks on a tilted eye if a light iris crosses the centre trace.
	float side_rise=0.0;
	for (int n=-1; n<=1; n+=2) {
		float at_x=0.5+float(n)*0.219;
		float at_join=0.5+float(n)*0.173;
		float lower_guide=texture(motion_lids,vec2(at_x,row)).g;
		vec4 upper_track=texture(motion_joins,vec2(at_join,row*0.5));
		vec4 rim_track=texture(motion_joins,vec2(at_join,row*0.5+0.5));
		float registered_y=box.y+(upper_track.w+rim_track.x+rim_track.z)*h;
		side_rise+=0.5*clamp(lower_guide-registered_y,-0.42*h,0.6*h);
	}
	float observed=max(lower_at_centre-centre_destination,side_rise);
	float overall=(motion_asuka.x>0.0 || lock) ? 0.0 : clamp(observed,0.0,0.605*h);
	// A low, downcurved closed stroke can lie below both ends of the
	// painted opening. Let its remaining travel settle after the lid
	// has met the lower rim. Do not lower or rescale the iris.
	float below_lid=min(centre_destination-lower_at_centre,-side_rise);
	float settling=(motion_asuka.x>0.0 || lock) ? 0.0 : smoothstep(0.114,0.192,below_lid/h);
	float fall=min(0.316*h,max(0.0,below_lid))*settling;
	float delayed=max(0.0,close-smoothstep(0.413,0.954,b));
	travel_y=min(max(0.0,native_cut-ceiling-0.073*h),travel_y+fall*delayed*(1.0-smoothstep(0.583,1.139,arc)));
	top=native_cut-travel_y-stroke_margin;
	float elevated=smoothstep(0.098,0.184,overall/h);
	float real_height=overall*elevated;
	float change=real_height*forward*(1.0-0.157*x*x);
	float rim_depth=clamp(0.064*h,1.18,5.12);
	float lower_y=lower_origin-change;
	float inner_lower=lower_y-rim_depth;
	float show_margin=1.0-smoothstep(0.544,0.713,b);
	float bridge=smoothstep(0.08,1.42,lower_y-top);
	float under=1.0-smoothstep(inner_lower-0.55,inner_lower+0.57,pixel.y);
	float part=smoothstep(top-0.48,top+0.62,pixel.y)*canthus*bridge*show_margin;
	// On straight or low-drawn closures the donor stroke lies below
	// the open eye. Do not reveal any part of it underneath that eye.
	// This is a registration difference, not a time threshold.
	float base_margin=min(old_bottom+max(1.9,0.024*h),box.y+1.083*h);
	float contact=smoothstep(0.548,0.732,b);
	float eyelid_end=mix(native_cut,base_margin,smoothstep(0.0,0.86,side)*(1.0-contact));
	eyelid_end=mix(eyelid_end,min(eyelid_end,base_margin),settling);
	float bottom=max(top,eyelid_end);
	float bound=1.0-smoothstep(0.865,1.025,arc);
	float show=smoothstep(0.29,1.85,bottom-top)*bound;
	float keep=1.0-smoothstep(0.532,0.688,b);
	float lower_support=1.0-smoothstep(bottom-0.48,bottom+0.80,pixel.y);
	float still=smoothstep(top-0.48,top+0.66,pixel.y)*show*mix(lower_support,1.0,keep);
	still*=1.0-smoothstep(0.650,0.733,b);
	still*=1.0-settling*smoothstep(0.607,0.674,b);
	float iris_open=mix(still,part*under,elevated);
	// Land on the same untouched closed image outside the aperture.
	float above=top-ceiling;
	float sleeve=max(0.13*h,0.33*above);
	float shift=travel_y*smoothstep(ceiling,ceiling+max(0.01,above-sleeve),pixel.y);
	// Continue along the donor's lash in one direction, then return to
	// registered cheek coordinates. The inverse map must never fold back.
	float underneath=1.0-clamp((pixel.y-top-stroke_margin-tip_after)/max(1.0,travel_y+0.094*h),0.0,1.0);
	// For KOB04 the upper fold is completely separate from the lower lash
	// in the drawing. Translate the fold with the lash instead of squeezing
	// the ink between the forehead and the rim.
	if (short_turn) { shift=travel_y; }
	float mapped=pixel.y+shift*underneath;
	
	vec3 sheet=shut;
	if (abs(mapped-pixel.y)>0.004 && iris_open<1.0) {
		if (motion_asuka.x>0.0) {
			vec2 a=(vec2(pixel.x,mapped)-motion_asuka.yz)/motion_asuka.x-vec2(300.0,144.0);
			vec3 surface=texture(motion_shut,a/vec2(280,216)).rgb;
			float seam=row < 0.5 ? 88.0+0.46*max(0.0,83.0-a.x) : 80.5+0.20*max(0.0,a.x-218.0);
			sheet=mix(texture(motion_fringe,(a-vec2(46))/vec2(220,64)).rgb,surface,smoothstep(seam-1.7,seam+1.7,a.y));
		} else {
			float fy=(mapped-box.y)/h;
			float drop=(target-native_y)/h;
			float extent=max(0.028,guide.w-0.128-guide.x);
			float safe=motion_cover_map.x>0.0 ? 0.0 : min(guide.z,0.52*extent);
			float path=clamp((guide.w+drop-0.128-fy)/(extent+drop),0.0,1.0);
			float cap=1.0-smoothstep(guide.w+drop+0.118,max(1.27,guide.w+drop+0.325),fy);
			float phase=mix(-drop*cap,safe,path);
			if (motion_arch==1.0) { phase=guide.z*path; }
			if (motion_arch==2.0 && row>0.5) { phase=0.27*(1.0-smoothstep(0.0,0.50,fy))*(1.0-smoothstep(0.43,0.77,u)); }
			if (drop<0.00001 && safe>0.0 && motion_arch!=1.0) { phase*=smoothstep(guide.x-0.055,guide.x+0.068,fy); }
			vec2 at=vec2(pixel.x,mapped);
			if (short_turn) {
				float pen_zone=smoothstep(top-0.37*h,top-0.21*h,pixel.y)*(1.0-smoothstep(top+1.25,top+6.65,pixel.y));
				at.x+=tip_dx*pen_zone;
			}
			vec2 pad=cheek_register(at,target+(lower_edge+0.009)*h,phase*h,h,motion_cheek);
			vec2 coord=((at+vec2(0.0,phase*h)+pad)*motion_closed_map.x+motion_closed_map.yz)/motion_closed_size;
			vec4 sample_lid=texture(motion_closed,coord);
			if (sample_lid.a>0.995 && min(coord.x,coord.y)>=0.0 && max(coord.x,coord.y)<=1.0) { sheet=sample_lid.rgb; }
			float join_at=short_turn ? min(guide.z,(top-box.y)/h-0.305) : guide.z;
			float local_y=short_turn ? q.y : fy;
			if (motion_cover_map.x>0.0 && local_y<join_at+0.045) {
				vec2 loc=(vec2(pixel.x,short_turn ? pixel.y : mapped)*motion_cover_map.x+motion_cover_map.yz)/motion_cover_size;
				vec4 head=texture(motion_cover,loc);
				if (head.a>0.995 && min(loc.x,loc.y)>=0.0 && max(loc.x,loc.y)<=1.0) {
					sheet=mix(head.rgb,sheet,smoothstep(join_at-0.038,join_at+0.045,local_y));
				}
			}
		}
	}
	// The same expression owns its cheek, even if the blink drawing has
	// different blush. Join the two outlines just outside their last ink.
	// Map the original lower contour into the gap without crossing either
	// lash or reusing a single sample across the cheek. dy/dy' stays > 0.
	float cheek_range=0.096;
	if (motion_limit.y>0.0 || motion_limit.x==1.0) {
		float edge_guard=max(0.024*h,0.92);
		float anchor=max(old_bottom+edge_guard,floor_y);
		float join_y=max(native_cut+edge_guard,anchor-0.162*h);
		float return_y=anchor+0.215*h;
		cheek_range=max(cheek_range,(return_y-floor_y)/h);
		if (pixel.y>join_y && pixel.y<return_y) {
			float track=clamp((pixel.y-join_y)/max(0.018*h,return_y-join_y),0.0,1.0);
			float src_y=mix(max(anchor,join_y),return_y,track);
			vec4 surface_a=story_read(source,vec2(pixel.x,src_y)/motion_size);
			float match=smoothstep(0.0,0.108*h,pixel.y-join_y);
			match*=1.0-smoothstep(0.744,1.028,rad);
			// A sloping strand gets wider below the eyelid. The destination
			// might still be skin while the source coordinate is already hair.
			if (row<0.5 && abs(motion_temple.z)>0.1) {
				float sampled_edge=motion_temple.x+(src_y-motion_temple.y)*motion_temple.z;
				float gap=(pixel.x-sampled_edge)*sign(motion_temple.z);
				match*=smoothstep(1.7,5.65,gap);
			}
			if (surface_a.a>=0.995) { sheet=mix(sheet,surface_a.rgb,match); }
		}
	}
	// Preserve the original illustrated underside, including its taper and
	// the roughness of real pen strokes. Neither the iris nor cheek is a
	// source for an invented horizontal contour.
	if (elevated>0.0 && part>0.0 && under<1.0) {
		float stroke_y=pixel.y+change;
		float margin=1.0-smoothstep(lower_origin+max(0.71,0.019*h),lower_origin+max(1.66,0.056*h),stroke_y);
		vec3 lower_ink=story_read(source,vec2(pixel.x,stroke_y)/motion_size).rgb;
		sheet=mix(sheet,lower_ink,part*margin*elevated);
	}
	vec3 move=mix(sheet,opened,iris_open);
	float mask=span*smoothstep(ceiling,ceiling+0.038*h,pixel.y)*(1.0-smoothstep(floor_y,floor_y+cheek_range*h,pixel.y));
	// A coincident fringe segment is a separate foreground layer. Only
	// classify it when the source and donor agree as a neighbourhood.
	if (motion_asuka.x==0.0) {
		float same=length(fixed_shut-opened);
		vec2 dir=vec2(0.011*box.z,0.053*h);
		for (int i=-1;i<=1;i+=2) {
			vec2 over=pixel+dir*float(i);
			vec2 reference=(over*motion_closed_map.x+motion_closed_map.yz)/motion_closed_size;
			same+=length(story_read(source,over/motion_size).rgb-texture(motion_closed,reference).rgb);
		}
		float fixed_edge=1.0-smoothstep(0.091,0.361,same);
		float natural=max(smoothstep(0.32,0.776,rad),max(1.0-smoothstep(0.061,0.292,q.y),smoothstep(0.77,1.046,q.y)));
		float dark=1.0-smoothstep(0.468,0.783,opened.r);
		float region=natural*fixed_edge*dark;
		move=mix(move,opened,region);
	}
	if (short_turn) {
		// Expose the original cheek below both the moving tip and the
		// bottom of the original lateral stroke. Never stretch the tip.
		float active_edge=row<0.5 ? 1.0-smoothstep(211.0,216.5,pen_x) : smoothstep(363.6,368.8,pen_x);
		float source_tip=row<0.5 ? 275.4 : 272.52;
		float follow=max(source_tip,top+2.15);
		mask*=1.0-active_edge*smoothstep(follow-0.65,follow+1.03,pixel.y);
		if (motion_limit.x==4.0 && row>0.5) {
			float nasal=1.0-smoothstep(316.72,319.72,pen_x);
			float at_nose=max(259.68,top+1.92);
			mask*=1.0-nasal*smoothstep(at_nose-0.46,at_nose+1.09,pixel.y);
		}
	}
	if (row<0.5 && abs(motion_temple.z)>0.1) {
		float occluder=motion_temple.x+(pixel.y-motion_temple.y)*motion_temple.z;
		float within_hair=(pixel.x-occluder)*sign(motion_temple.z);
		mask*=smoothstep(-0.74,1.83,within_hair);
	}
	if (motion_limit.y==3.0 && row>0.5 && abs(motion_temple.x-971.6)<0.04) {
		// B15X closes beyond the open iris. The real cheek already begins
		// above that lower lash. Clip against the registered end of the
		// donor ink and keep the untouched underlying blush at its own UV.
		float exposed=max(old_bottom+0.031*h,native_cut-0.28);
		float contact_zone=smoothstep(1304.0,1326.0,pixel.x)*(1.0-smoothstep(1445.0,1466.0,pixel.x));
		mask*=1.0-contact_zone*smoothstep(exposed-0.73,exposed+1.32,pixel.y);
	}
	if (row>0.5 && abs(motion_temple.x-971.6)<0.04) {
		float side_face=1498.2-0.063*(pixel.y-428.0)-0.00098*(pixel.y-428.0)*(pixel.y-428.0);
		mask*=1.0-smoothstep(side_face-1.7,side_face-0.03,pixel.x);
	}
	if (motion_asuka.x>0.0 && row<0.5) {
		vec2 coord=(pixel-motion_asuka.yz)/motion_asuka.x;
		float temple=352.7+0.43*(coord.y-246.0);
		mask*=smoothstep(temple-0.52,temple+1.72,coord.x);
	}
	if (lock) {
		// The narrow highlighted lock in front of the left eye remains in
		// front of the moving eyelid, including during partial closure.
		float hair_x=(motion_lock.x-1.0)+413.15-0.394*(pixel.y-239.0);
		mask*=smoothstep(1.55,3.12,abs(pixel.x-hair_x));
	}
	if (motion_socket==5.0 && row<0.5) {
		move=mix(move,shut,(1.0-smoothstep(-0.01,0.14,q.x))*smoothstep(0.10,0.345,b));
	}
	if (motion_socket==6.0 && row>0.5) {
		// Keep the original short vertical stress marks below the eye.
		mask*=1.0-smoothstep(1.002,1.032,q.y)*smoothstep(0.194,0.291,u);
	}
	if (motion_lock.y<0.0 && row<0.5) {
		float hair_x=motion_lock.x+motion_lock.y*(pixel.y-239.0);
		mask*=smoothstep(1.17,2.65,abs(pixel.x-hair_x));
	}
	if (row>0.5 && motion_mole.x>0.0) {
		mask*=smoothstep(2.41,3.78,length(pixel-motion_mole));
	}
	if (tear.z>0.0) {
		vec2 rel=(pixel-tear.xy)/tear.zw;
		float zone=1.0-smoothstep(0.82,1.19,length(rel));
		float bright=smoothstep(0.69,0.88,min(opened.r,opened.g))*smoothstep(0.68,0.87,opened.b);
		float blush=smoothstep(0.84,0.98,opened.r)*smoothstep(0.56,0.76,opened.g);
		float rim=max(bright,blush*smoothstep(-0.59,0.16,rel.y));
		if (motion_detail.y==1.0 && row>0.5) {
			float border=smoothstep(0.32,0.80,opened.r)*smoothstep(0.19,0.59,opened.g);
			rim=max(rim,border*smoothstep(-1.031,-0.44,rel.y));
		}
		mask*=1.0-zone*rim;
	}
	return mix(opened,move,mask*smoothstep(0.0,0.089,b));
}

void fragment() {
	vec4 original = story_read(TEXTURE,UV);
	vec4 base = motion_eyes(TEXTURE,UV,original);
	if (motion_painted && motion_blink > 0.0 && base.a > 0.995) {
		base.rgb = drawn_blink(TEXTURE,UV*motion_size,base.rgb,motion_eye0,0.25);
		base.rgb = drawn_blink(TEXTURE,UV*motion_size,base.rgb,motion_eye1,0.75);
	} else if (motion_asuka.x > 0.0 && motion_blink > 0.86) {
		base.rgb = asuka_lashes(UV*motion_size,base.rgb);
	} else if (motion_closed_map.x > 0.0 && motion_blink > 0.0 && base.a > 0.995) {
		base.rgb = lens_blink(TEXTURE,UV*motion_size,original.rgb,base.rgb,motion_eye0,0.25);
		base.rgb = lens_blink(TEXTURE,UV*motion_size,original.rgb,base.rgb,motion_eye1,0.75);
	}
	if ((motion_opening > 0.0 || speech_weight > 0.0) && speech_axis.y > 0.0 && base.a > 0.995) {
		base.rgb = speech_pixel(TEXTURE,UV*motion_size,base.rgb);
	}
	COLOR = base;
}
