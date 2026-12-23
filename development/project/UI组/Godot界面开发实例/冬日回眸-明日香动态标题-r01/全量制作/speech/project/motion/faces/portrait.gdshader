shader_type canvas_item;
render_mode unshaded;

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
uniform vec4 motion_cheek_floor;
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
uniform sampler2D motion_open_pen : filter_linear, repeat_disable;
uniform vec2 motion_pen_window = vec2(0.0);
uniform sampler2D motion_joins : filter_linear, repeat_disable;

uniform bool motion_k_frame;

// Bind the native cheek landmark below the lash without copying or
// tinting its pixels. Pairs are in original portrait coordinates.
vec2 cheek_register(vec2 at, float last_ink, float amount, float height, vec4 mark) {
	if (mark.w<=0.0 || at.y<=last_ink || mark.y<=last_ink+amount+0.09*height) { return vec2(0.0); }
	float reach=1.0-smoothstep(0.148*height,0.417*height,abs(at.x-0.5*(mark.x+mark.z)));
	// The lock just outside this native cheek must not move inward.
	if (abs(mark.x-1453.4)<0.08 && abs(mark.y-392.0)<0.08) {
		reach=1.0-smoothstep(4.25,21.80,abs(at.x-0.5*(mark.x+mark.z)));
	}
	if (abs(mark.x-1451.65)<0.035 && abs(mark.y-391.83)<0.035) {
		// The entire cheek glint is inside the constant core. Its field
		// must end before the first stationary pin strand at x=1476.
		reach=1.0-smoothstep(13.7,24.45,abs(at.x-0.5*(mark.x+mark.z)));
	}
	if (abs(mark.x-1329.35)<0.05 && abs(mark.z-1325.66)<0.035) {
		float shoulder=13.26;
		reach=1.0-smoothstep(0.214*shoulder,shoulder,abs(at.x-0.5*(mark.x+mark.z)));
	}
	float unit=clamp((at.y-last_ink)/max(0.01,mark.w-last_ink),0.0,1.0);
	// The translated painting has one cheek light. Keep the position
	// constant throughout its centre. The transverse coordinate stays
	// constant along this displacement, avoiding folds on the way to
	// the unshifted edge of the strip.
	bool narrow_pin=motion_socket==4.0 && abs(mark.x-510.12)<0.04 && abs(mark.y-381.81)<0.04;
	bool paired_pin=(motion_socket==33.0 || motion_socket==34.0) && mark.x>350.0;
	bool ink_strip=paired_pin || motion_socket==35.0 || motion_socket==38.0 || motion_socket==29.0 || motion_socket==30.0;
	ink_strip=ink_strip || motion_socket==36.0 || (motion_socket==37.0 && mark.x<220.0);
	if (ink_strip || narrow_pin) {
		float along=at.y-mark.w;
		float axis=at.x-mark.z+along*(mark.x-mark.z)/max(0.01,mark.w-mark.y+amount);
		float core=narrow_pin ? 3.0 : 0.067*height+0.7;
		float head=mark.y-0.095*height;
		reach=1.0-smoothstep(core,core+(narrow_pin ? 1.84 : 0.074*height),abs(axis));
		unit=clamp((at.y-head)/(mark.w-0.038*height-head),0.0,1.0);
		unit*=1.0-smoothstep(narrow_pin ? 1.68 : 0.042*height,narrow_pin ? 3.42 : 0.127*height,along);
	}
	if (abs(mark.x-246.30)<0.025 && abs(mark.y-122.90)<0.025 && abs(mark.z-245.10)<0.025) {
		float lateral=at.x-mark.z+(at.y-mark.w)*(mark.x-mark.z)/max(0.01,mark.w-mark.y+amount);
		reach=1.0-smoothstep(1.68,2.36,abs(lateral));
		unit=clamp((at.y-118.0)/10.15,0.0,1.0)*(1.0-smoothstep(130.8,133.2,at.y));
	}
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
	// These registered spectacled poses share a shallow lower pen at the
	// lens centre. Its inner end stops before the bridge, unlike the white.
	// The aperture and the sampled nib refer to two different ordinates.
	// The photographed D/L right or F left stroke remains the source for
	// the moving lid. The painted speculars and bridge stay in lens space.
	bool dl_pen=!left && motion_spectacles==-2.0;
	bool f_pen=left && motion_spectacles==4.0;
	float contact_lens=(dl_pen || f_pen) ? smoothstep(0.19,0.384,b)*(1.0-smoothstep(0.818,0.922,b)) : 0.0;
	if (dl_pen) {
		float r=(c.x-468.9)/19.6;
		float trace=mix(motion_k_frame ? 226.7 : 225.8,248.9,open)+0.97-2.95*r*r-1.83*r;
		foot=mix(foot,max(top,trace),contact_lens);
	}
	if (f_pen) {
		float r=(c.x-358.2)/15.9;
		float trace=mix(257.1,276.4,open)+0.86-1.88*r*r-1.52*r;
		foot=mix(foot,max(top,trace),contact_lens);
	}
	float pen_contact=0.0;
	if (!left && motion_spectacles==-1.0) {
		pen_contact=smoothstep(0.24,0.39,b)*(1.0-smoothstep(0.62,0.751,b));
		float nasal_tip=(1.0-smoothstep(435.0,457.0,c.x))*pen_contact;
		foot=mix(foot,top,nasal_tip);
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
		if (!left && (motion_spectacles>=1.0 || (dl_pen && contact_lens>0.0))) {
			float nose=1.0-smoothstep(446.0,455.0,c.x);
			last_contact=max(last_contact,240.28-0.39*max(0.0,c.x-443.0))*nose+last_contact*(1.0-nose);
		}
		if (pen_contact>0.0) {
			float bound_tip=241.7-1.10*max(0.0,c.x-445.0);
			last_contact=mix(last_contact,max(last_contact,bound_tip),pen_contact*(1.0-smoothstep(445.0,456.0,c.x)));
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
	if (dl_pen || f_pen) {
		width_ink=mix(width_ink,dl_pen ? 3.52 : 3.83,contact_lens);
	}
	float crown=smoothstep(foot-width_ink-0.58,foot-width_ink+0.28,c.y);
	float end_ink=1.0-smoothstep(foot+0.45,foot+1.62,c.y);
	float lifted=smoothstep(0.059,0.190,open)*support*crown*end_ink;
	lifted*=smoothstep(0.37,3.32,foot-top);
	float point_dx=(c.x-axis_eye)*(pen_factor-1.0);
	float stroke_sample=lower;
	if (pen_contact>0.0) {
		float ink_y=248.20-0.110*(c.x-470.0)+0.210*max(0.0,467.0-c.x);
		float ink_end=smoothstep(449.0,455.0,c.x)*(1.0-smoothstep(482.0,489.0,c.x));
		stroke_sample=mix(lower,ink_y,ink_end*pen_contact);
	}
	if (dl_pen) {
		float u=c.x-470.0;
		float native_y=248.41-0.200*u+0.0025*u*u;
		stroke_sample=mix(lower,native_y,smoothstep(449.0,454.0,c.x)*(1.0-smoothstep(483.0,488.6,c.x))*contact_lens);
	}
	if (f_pen) {
		float native_y=276.55-0.239*(c.x-356.0);
		stroke_sample=mix(lower,native_y,smoothstep(343.0,347.0,c.x)*(1.0-smoothstep(371.0,376.0,c.x))*contact_lens);
	}
	float point_dy=stroke_sample-foot-0.18*point_dx;
	vec2 at_ink=(p+vec2(point_dx,point_dy)/scale)/motion_size;
	vec4 native_ink=texture(source,at_ink);
	vec3 eye=mix(paper,original,aperture);
	eye=mix(eye,native_ink.rgb,lifted*smoothstep(249.0/255.0,1.0,native_ink.a));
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
	vec4 active_glint=motion_cheek;
	if (motion_socket==36.0 && row>0.5) { active_glint=vec4(325.79,232.93,323.70,240.10); }
	if (motion_socket==37.0 && row<0.5) { active_glint=vec4(188.12,242.88,192.12,248.27); }
	if (motion_socket==35.0 && row>0.5) { active_glint=vec4(362.30,258.90,359.96,266.86); }
	if (motion_socket==33.0 && row>0.5) { active_glint=vec4(362.30,258.90,358.00,266.70); }
	if (motion_socket==34.0 && row>0.5) { active_glint=vec4(364.30,258.90,360.00,266.70); }
	// The two alternate crops have independent glints on both cheeks.
	if (motion_socket==31.0 && row<0.5) { active_glint=vec4(187.62,242.38,189.43,250.14); }
	if (motion_socket==32.0 && row<0.5) { active_glint=vec4(187.62,242.38,188.50,247.00); }
	bool gallery_fan=(motion_socket==29.0 || motion_socket==30.0);
	bool fixed_small=motion_socket==38.0 && abs(motion_cheek.x-443.19)<0.025 && abs(motion_cheek.y-221.02)<0.025;
	bool fixed_short=motion_socket==38.0 && abs(motion_cheek.x-1316.00)<0.025 && abs(motion_cheek.y-394.59)<0.025 && abs(motion_cheek.z-1313.73)<0.025;
	bool fixed_long=motion_socket==38.0 && abs(motion_cheek.x-1329.52)<0.025 && abs(motion_cheek.y-396.44)<0.025;
	bool short_corner=row>0.5 && abs(motion_cheek_floor.x-167.75)<0.025 && abs(motion_cheek_floor.y-143.25)<0.025 &&
		abs(motion_cheek_floor.z-246.99)<0.025 && abs(motion_cheek_floor.w-122.67)<0.025;
	if (short_corner) { active_glint=vec4(246.30,122.90,245.10,129.30); }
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
		vec2 pad=cheek_register(pixel,box.y+(stop+lower_edge+0.009)*h,slide*h,h,active_glint);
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
	float taper=smoothstep(0.316,0.695,b);
	float arc_full=max(rad*0.986,abs(brush_axis));
	float arc=mix(rad,arc_full,taper);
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
	// The two matched close-up profiles have distinct open canthi.
	// Keep both boxes in the registration to exclude nearby expressions.
	bool steep_l=abs(motion_temple.x-1019.2)<0.06 &&
		abs(motion_eye0.y-366.74)<0.06 && abs(motion_eye0.z-121.0)<0.06 &&
		abs(motion_eye1.x-1210.5)<0.06 && abs(motion_eye1.w-101.48)<0.06;
	bool swept_l=abs(motion_temple.x-1087.5)<0.06 && motion_cover_map.x>0.0 &&
		abs(motion_eye0.y-405.36)<0.06 && abs(motion_eye0.z-117.0)<0.06 &&
		abs(motion_eye1.y-364.41)<0.06 && abs(motion_eye1.z-149.0)<0.06;
	float pen_entry=1.0-smoothstep(0.352,0.445,b);
	bool sweep_x=motion_socket==16.0;
	swept_l=swept_l || sweep_x || motion_socket==17.0;
	bool round_eye=motion_socket==14.0;
	bool side_eye=motion_socket==15.0;
	float real_span=rad;
	float corner_t=0.0;
	if (round_eye || side_eye) {
		// The top stroke, sclera and lower pen share the actual canthi.
		// In profile the bottom of the pupil ends above the second line.
		float corner_mid=side_eye ? 434.35 : (row<0.5 ? 377.60 : 481.60);
		float half_width=side_eye ? 22.7 : (row<0.5 ? 24.7 : 26.8);
		corner_t=(pixel.x-corner_mid)/half_width;
		real_span=abs(corner_t);
		float rim_x=pixel.x-(side_eye ? 428.0 : (row<0.5 ? 376.0 : 475.0));
		lower_origin=side_eye ? 284.7+0.161*rim_x : (row<0.5 ?
			210.86-0.034*rim_x-0.0052*rim_x*rim_x : 209.82+0.073*rim_x-0.0058*rim_x*rim_x);
		canthus=1.0-smoothstep(0.953,1.019,real_span);
	}
	// The folded lid can finish well away from the centre of the open
	// eye. These three poses have measured corner spans in native space.
	bool high_right=motion_pen_window.x==299.0 && motion_pen_window.y==189.0 && row>0.5 && abs(box.x-418.5)<0.05;
	bool tipped_pair=motion_pen_window.x==265.0 && motion_pen_window.y==211.0 && abs(motion_eye0.y-213.85)<0.05;
	bool raised_pair=motion_pen_window.y==198.0 && abs(motion_eye0.y-215.3)<0.05;
	bool high_left=motion_pen_window.x==299.0 && motion_pen_window.y==189.0 && row<0.5 && abs(box.x-294.5)<0.05;
	bool native_corners=high_right || high_left || tipped_pair || raised_pair;
	float support_gate=1.0;
	if (native_corners) {
		float native_sx=pixel.x;
		if (raised_pair) { native_sx-=motion_eye0.x-173.5; }
		float live_span=high_right ? abs((native_sx-450.0)/29.15) :
			(tipped_pair ? (row<0.5 ? abs((native_sx-302.6)/29.0) : abs((native_sx-433.65)/32.8)) :
				(row<0.5 ? abs((native_sx-216.7)/33.4) : abs((native_sx-340.1)/32.1)));
		float tip_time=smoothstep(0.055,0.181,b)*(1.0-smoothstep(0.545,0.669,b));
		float open_base=lower_origin;
		if (high_left) {
			live_span=abs((native_sx-333.5)/28.1);
			float medial_dx=native_sx-337.0;
			open_base=320.22-0.097*medial_dx-0.0041*medial_dx*medial_dx;
			support_gate=smoothstep(325.1,330.0,native_sx)*(1.0-smoothstep(351.0,354.9,native_sx));
		} else if (high_right) {
			float bottom_dx1=native_sx-446.8;
			open_base=311.10-0.0038*bottom_dx1*bottom_dx1;
			support_gate=smoothstep(430.0,434.0,native_sx)*(1.0-smoothstep(461.0,465.4,native_sx));
		} else if (tipped_pair) {
			if (row<0.5 && native_sx<302.6) { live_span=(302.6-native_sx)/36.34; }
			float bottom_dx2=native_sx-(row<0.5 ? 304.4 : 432.2);
			open_base=row<0.5 ? 274.2-0.131*bottom_dx2-0.0048*bottom_dx2*bottom_dx2 :
				259.31-0.0018*bottom_dx2*bottom_dx2;
			support_gate=row<0.5 ? smoothstep(292.0,297.0,native_sx)*(1.0-smoothstep(326.0,331.0,native_sx)) :
				smoothstep(416.0,421.0,native_sx)*(1.0-smoothstep(454.3,459.35,native_sx));
		} else {
			float bottom_dx3=native_sx-(row<0.5 ? 220.6 : 337.9);
			open_base=(row<0.5 ? 273.12 : 265.28)-0.0051*bottom_dx3*bottom_dx3;
			support_gate=row<0.5 ? smoothstep(201.0,208.0,native_sx)*(1.0-smoothstep(237.5,241.35,native_sx)) :
				smoothstep(321.6,325.05,native_sx)*(1.0-smoothstep(351.0,356.6,native_sx));
		}
		real_span=mix(real_span,live_span,tip_time);
		lower_origin=mix(lower_origin,open_base,tip_time);
		canthus=mix(canthus,1.0-smoothstep(0.924,1.013,live_span),tip_time);
		support_gate=mix(1.0,support_gate,tip_time);
	}
	float tip_after=0.0;
	if ((steep_l || motion_socket==24.0) && row>0.5) {
		// Transport the last fine stroke as one pen, before any stretch.
		float lateral_pen=smoothstep(1336.0,1343.0,pixel.x)*(1.0-smoothstep(1347.0,1353.0,pixel.x));
		tip_after=max(0.0,388.4-native_cut)*lateral_pen*pen_entry;
	}
	if ((motion_socket==25.0 || motion_socket==27.0) && row>0.5) {
		float pen_xl=smoothstep(1465.0,1474.0,pixel.x)*(1.0-smoothstep(1480.0,1486.0,pixel.x));
		tip_after=max(0.0,380.0-native_cut)*pen_xl*pen_entry;
	}
	if (motion_socket==26.0 && row>0.5) {
		float pen_xs=smoothstep(1320.0,1325.0,pixel.x)*(1.0-smoothstep(1329.0,1333.0,pixel.x));
		tip_after=max(0.0,385.0-native_cut)*pen_xs*pen_entry;
	}
	// For the three-quarter close-up, the short lashes at the two
	// canthi are carried rigidly through the stroke. The edge of the
	// stationary lock limits the range at the temporal corner.
	bool hiy_long=motion_socket==25.0;
	bool hiy_mid=steep_l || motion_socket==24.0;
	bool hiy_small=motion_socket==26.0;
	bool front_c05=hiy_long && abs(motion_eye0.w-141.52)<0.08;
	bool front_c08=hiy_long && abs(motion_eye0.w-130.52)<0.08;
	bool front_c11=motion_socket==24.0 && abs(motion_eye0.w-81.18)<0.08;
	bool temple_trace=row<0.5 && (front_c05 || front_c08 || front_c11 || steep_l);
	if (hiy_long || hiy_mid || hiy_small) {
		float hook_end=0.0;
		float brush_zone=0.0;
		if (row<0.5) {
			if (hiy_long) {
				hook_end=min(471.0,434.0+3.20*max(0.0,pixel.x-996.0));
				brush_zone=smoothstep(988.0,997.0,pixel.x)*(1.0-smoothstep(1020.0,1041.0,pixel.x));
			} else if (hiy_mid) {
				hook_end=min(446.0,423.0+1.63*max(0.0,pixel.x-1034.0));
				brush_zone=smoothstep(1027.0,1036.0,pixel.x)*(1.0-smoothstep(1053.0,1064.0,pixel.x));
			} else {
				hook_end=min(429.0,411.0+1.22*max(0.0,pixel.x-1109.0));
				brush_zone=smoothstep(1103.0,1111.0,pixel.x)*(1.0-smoothstep(1124.0,1131.0,pixel.x));
			}
			if (motion_temple.z>0.1) {
				hook_end=min(hook_end,motion_temple.y+(pixel.x-motion_temple.x)/motion_temple.z-0.05*h);
			}
		} else {
			if (hiy_long) {
				hook_end=min(385.0,360.0+1.65*max(0.0,pixel.x-1283.0));
				brush_zone=smoothstep(1277.0,1286.0,pixel.x)*(1.0-smoothstep(1307.0,1325.0,pixel.x));
			} else if (hiy_mid) {
				hook_end=min(389.0,378.0+0.86*max(0.0,pixel.x-1220.0));
				brush_zone=smoothstep(1214.0,1220.0,pixel.x)*(1.0-smoothstep(1236.0,1247.0,pixel.x));
			} else {
				hook_end=min(390.0,380.0+0.73*max(0.0,pixel.x-1241.0));
				brush_zone=smoothstep(1238.0,1243.0,pixel.x)*(1.0-smoothstep(1257.0,1265.0,pixel.x));
			}
		}
		float hook_phase=smoothstep(0.068,0.168,b)*(1.0-smoothstep(0.529,0.702,b));
		tip_after=max(tip_after,max(0.0,hook_end-native_cut)*brush_zone*hook_phase);
	}
	// The small upper strand is a foreground feature shared by both
	// C drawings. The open corner meets the original, unextended lash.
	if (hiy_long && row<0.5) {
		float meets_hair=1.0-smoothstep(1017.0,1028.0,pixel.x);
		tip_after*=1.0-meets_hair*smoothstep(0.426,0.526,b);
	}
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
	// Measured open-lash trajectory. The opening and the supplied closed
	// stroke use the same front during the hand-off, including at the corners.
	// Trace the dark upper stroke, not the overlying brow or iris highlight.
	// Registration is in the unscaled source rectangle, common to both outfits.
	float rail=profile.r;
	if (row<0.5 && motion_mole.x>0.0) {
		float dx_har=pixel.x-391.6;
		float actual=motion_mole.y-48.0+0.01155*dx_har*dx_har;
		rail=mix(rail,actual,smoothstep(366.0,382.0,pixel.x)*(1.0-smoothstep(409.0,419.0,pixel.x)));
	}
	if (row>0.5 && motion_socket==12.0) {
		float dx_asu=pixel.x-1407.0;
		float turned=max(0.0,1388.0-pixel.x)+max(0.0,pixel.x-1465.0);
		float actual=376.9+0.00223*dx_asu*dx_asu+0.040*dx_asu+0.0081*turned*turned;
		rail=mix(rail,actual,smoothstep(1328.0,1351.0,pixel.x)*(1.0-smoothstep(1505.0,1536.0,pixel.x)));
	}
	if (row<0.5 && motion_socket==13.0) {
		float dx_kin=pixel.x-368.5;
		float actual=303.4+0.0050*dx_kin*dx_kin;
		rail=mix(rail,actual,smoothstep(322.0,334.0,pixel.x)*(1.0-smoothstep(345.0,364.0,pixel.x)));
	}
	if (row<0.5 && motion_socket==12.0) {
		float dx_left=pixel.x-1114.0;
		float flare=max(0.0,1066.0-pixel.x);
		rail=379.43+0.00315*dx_left*dx_left+0.0068*flare*flare;
	}
	// Only the stroke inside the photographed corners can move. A wider
	// eyelid donor must not drag its fringe tips across the empty end.
	if (round_eye) {
		float brow_x=pixel.x-(row<0.5 ? 371.25 : 485.25);
		rail=row<0.5 ? 164.15+0.0107*brow_x*brow_x : 161.09+0.0124*brow_x*brow_x;
	}
	float arc_u=real_span;
	if (motion_socket==12.0) {
		arc_u=(row>0.5) ? abs((pixel.x-1429.0)/82.5) : abs((pixel.x-1107.5)/81.5);
	}
	if (motion_socket==13.0 && row<0.5) { arc_u=abs((pixel.x-356.46)/30.2); }
	// Follow the first dark eyelid above the iris shine. The two wide
	// variations share one pose and differ by a measured vertical offset.
	float guided_pen=0.0;
	if (wide_start) {
		float from_pupil=pen_x-(row<0.5 ? 223.0 : 337.5);
		float opening_y=row<0.5 ? 233.6+0.023*from_pupil*from_pupil-0.072*from_pupil :
			225.0+0.017*from_pupil*from_pupil+0.066*from_pupil;
		bool raised_eye=motion_eye0.y<237.0;
		if (!raised_eye) { opening_y+=row<0.5 ? 4.8 : 4.65; }
		float start_rad=abs(from_pupil)/(row<0.5 ? 27.4 : 33.5);
		guided_pen=(1.0-smoothstep(0.69,1.018,start_rad))*pen_entry;
		rail=mix(rail,opening_y,guided_pen);
	}
	if (swept_l) {
		// The upper contour turns under a stationary strand. A crest in
		// the precomputed upper row here belongs to the hair.
		float sx=sweep_x ? pixel.x*(7.0/11.0)+(row<0.5 ? 468.88 : 468.75) : pixel.x;
		float dx_turn=sx-(row<0.5 ? 1168.0 : 1337.0);
		float open_curve=row<0.5 ? 405.7+0.00684*dx_turn*dx_turn+0.057*dx_turn :
			389.5+0.0063*dx_turn*dx_turn+0.024*dx_turn;
		if (sweep_x) { open_curve=(open_curve-(row<0.5 ? 147.45 : 147.11))*(11.0/7.0); }
		float on_curve=row<0.5 ? smoothstep(1097.0,1107.0,sx)*(1.0-smoothstep(1197.0,1207.0,sx)) :
			smoothstep(1297.0,1312.0,sx)*(1.0-smoothstep(1410.0,1424.0,sx));
		guided_pen=on_curve*pen_entry;
		rail=mix(rail,open_curve,guided_pen);
	}
	// Register the dark contour on the open drawing. The same stroke can
	// serve several outfits, but a different pose needs its own fit.
	float pen_band=0.0;
	float pen_span=0.0;
	float ink_curve=rail;
	if (motion_socket==18.0) {
		float distance_c=pixel.x-(row<0.5 ? 1086.0 : 1362.0);
		float end_left=max(0.0,1010.0-pixel.x);
		ink_curve=row<0.5 ? 377.9+0.00512*distance_c*distance_c+0.018*end_left*end_left :
			342.8+0.00317*distance_c*distance_c+0.018*distance_c;
		pen_span=row<0.5 ? smoothstep(979.0,998.0,pixel.x)*(1.0-smoothstep(1123.0,1138.0,pixel.x)) :
			smoothstep(1293.0,1312.0,pixel.x)*(1.0-smoothstep(1472.0,1493.0,pixel.x));
		pen_band=row<0.5 ? 15.2 : 14.7;
	}
	if (motion_socket==19.0 && row>0.5) {
		bool large_pose=box.z>190.0;
		float rx=pixel.x-(large_pose ? 1420.0 : 1370.0);
		float side_x=max(0.0,rx);
		ink_curve=large_pose ? 347.2+0.00539*rx*rx+0.0015*side_x*side_x :
			374.8+0.0090*rx*rx+0.0013*side_x*side_x;
		pen_span=large_pose ? smoothstep(1341.0,1367.0,pixel.x)*(1.0-smoothstep(1512.0,1534.0,pixel.x)) :
			smoothstep(1311.0,1328.0,pixel.x)*(1.0-smoothstep(1427.0,1440.0,pixel.x));
		pen_band=large_pose ? 15.8 : 10.3;
	}
	if (motion_socket==20.0 && row<0.5) {
		float dk=pixel.x-358.0;
		ink_curve=237.1+0.0104*dk*dk;
		pen_span=smoothstep(316.0,323.0,pixel.x)*(1.0-smoothstep(341.0,355.0,pixel.x));
		pen_band=5.6;
	}
	if (motion_socket==21.0 && row<0.5) {
		float dm=pixel.x-365.0;
		float inward=max(0.0,338.0-pixel.x);
		ink_curve=302.45+0.00621*dm*dm+0.0301*inward*inward;
		pen_span=smoothstep(320.0,326.0,pixel.x)*(1.0-smoothstep(345.0,359.0,pixel.x));
		pen_band=5.2;
	}
	if (motion_socket==22.0) {
		float dk=pixel.x-(row<0.5 ? 312.0 : 432.0);
		ink_curve=row<0.5 ? 216.1+0.0143*dk*dk : 207.1+0.0087*dk*dk;
		pen_span=1.0-smoothstep(0.74,0.955,rad);
		pen_band=6.5;
	}
	pen_span*=pen_entry;
	rail=mix(rail,ink_curve,pen_span);
	float mobile=1.0-smoothstep(0.48,0.963,arc_u);
	float open_height=max(0.0,profile.g-rail);
	float leading_roof=max(rail-0.046*h,ceiling+0.019*h);
	float leading_depth=min(0.135*h,0.196*open_height)+max(0.0,rail-leading_roof);
	float first_edge=leading_roof+leading_depth;
	if (pen_span>0.0) {
		leading_roof=mix(leading_roof,max(leading_roof,rail-0.19),pen_span);
		first_edge=mix(first_edge,max(leading_roof+0.65,rail+pen_band),pen_span);
		leading_depth=first_edge-leading_roof;
	}
	if (guided_pen>0.0) {
		leading_roof=mix(leading_roof,max(leading_roof,rail-0.32),guided_pen);
		float ink_end=max(leading_roof+0.65,rail+(wide_start ? 5.65 : (sweep_x ? 15.01 : 9.55)));
		first_edge=mix(first_edge,ink_end,guided_pen);
		leading_depth=first_edge-leading_roof;
	}
	// C12X/D12X share the painted leading arc. At the three overlaps the
	// bangs continue into the black upper stroke. Start at its real edge
	// so that the three static hair tips cannot be picked up by the lid.
	if (row<0.5 && motion_socket==12.0) {
		float from_apex=abs(pixel.x-1114.0);
		float rail_start=rail-1.54*smoothstep(11.6,52.0,from_apex)+0.49;
		float local=smoothstep(1037.0,1052.0,pixel.x)*(1.0-smoothstep(1162.0,1180.0,pixel.x));
		leading_roof=mix(leading_roof,clamp(rail_start,leading_roof,first_edge-0.42),local);
		leading_depth=first_edge-leading_roof;
	}
	if (round_eye) {
		leading_roof=max(rail-0.68,ceiling+0.34);
		first_edge=max(rail+3.55,leading_roof+0.50);
		leading_depth=first_edge-leading_roof;
	}
	// The precomputed strip is native-coordinate geometry. It never
	// contains scene colours. A transparent column has no influence.
	float registered_hold=0.0;
	float registered_b=0.0;
	if (motion_pen_window.y>0.0 && b<0.445 &&
		pixel.x>=motion_pen_window.x && pixel.x<motion_pen_window.x+motion_pen_window.y) {
		float source_u=(pixel.x-motion_pen_window.x)/motion_pen_window.y;
		vec4 range_pen=texture(motion_open_pen,vec2(source_u,row));
		if (range_pen.b>0.001) {
			float influence=range_pen.b*pen_entry;
			// Premultiplying the coordinates on upload prevents an empty
			// neighbouring column from pulling the brush towards y = 0.
			vec3 measured=range_pen.rga/range_pen.b;
			leading_roof=mix(leading_roof,measured.x,influence);
			first_edge=mix(first_edge,measured.y,influence);
			leading_depth=max(0.34,first_edge-leading_roof);
			open_height=mix(open_height,max(0.0,profile.g-measured.x),influence);
			ceiling=mix(ceiling,min(ceiling,leading_roof-0.049*h),influence);
			registered_hold=measured.z;
			// The original upper eyelash and a lower closed crease can
			// intersect. The third drawing has no lock over either arc.
			if (motion_pen_window.x==994.0 && motion_pen_window.y==505.0 && row>0.5) {
				float bare_first=smoothstep(1334.1,1337.5,pixel.x)*(1.0-smoothstep(1357.5,1360.4,pixel.x));
				float bare_next=smoothstep(1418.0,1421.6,pixel.x)*(1.0-smoothstep(1437.6,1441.1,pixel.x));
				registered_hold=mix(registered_hold,min(registered_hold,measured.x-1.33),max(bare_first,bare_next));
				float approach=smoothstep(1332.0,1337.1,pixel.x)*(1.0-smoothstep(1341.5,1347.0,pixel.x))*influence;
				leading_roof-=2.3*approach;
				leading_depth=first_edge-leading_roof;
			} else if (motion_pen_window.x==994.0 && motion_pen_window.y==505.0 && row<0.5) {
				float first_strand=smoothstep(1053.0,1060.0,pixel.x)*(1.0-smoothstep(1066.0,1075.0,pixel.x));
				float next_strand=smoothstep(1080.0,1088.0,pixel.x)*(1.0-smoothstep(1090.5,1098.0,pixel.x));
				registered_hold=mix(registered_hold,min(registered_hold,measured.x-1.6),max(first_strand,next_strand));
				float lash_join=first_strand*influence*smoothstep(0.113,0.294,b);
				float correct_start=404.4+0.34*(pixel.x-1061.0);
				leading_roof=mix(leading_roof,correct_start,lash_join);
				first_edge=mix(first_edge,correct_start+13.8,lash_join);
				float ridge_x=pixel.x-1072.0;
				float ridge_blend=smoothstep(1030.0,1049.0,pixel.x)*(1.0-smoothstep(1101.0,1121.0,pixel.x))*influence;
				float ridge_y=394.65-0.111*ridge_x+0.00391*ridge_x*ridge_x;
				float ridge_start=mix(leading_roof,ridge_y,ridge_blend);
				first_edge=mix(first_edge,ridge_start+14.25,ridge_blend);
				leading_roof=ridge_start;
				leading_depth=first_edge-leading_roof;
			}
			registered_b=influence;
		}
	}
	// Fold and lash meet in the closed drawing. The corresponding
	// foreground layer identifies the stationary lock between them.
	bool crease_d=row>0.5 && motion_pen_window.x==508.0 && motion_pen_window.y==36.0;
	bool crease_b=row>0.5 && motion_pen_window.x==1389.0 && motion_pen_window.y==101.0;
	bool low_side=motion_socket==5.0 && row<0.5 && abs(h-26.60)<0.06;
	if (crease_d || crease_b) {
		float real_front=crease_d ? 213.90+0.0112*(pixel.x-505.0)*(pixel.x-505.0) :
			356.98+0.00426*(pixel.x-1377.0)*(pixel.x-1377.0);
		float limit_front=crease_d ? smoothstep(474.0,486.0,pixel.x)*(1.0-smoothstep(529.0,537.5,pixel.x)) :
			smoothstep(1297.0,1338.0,pixel.x)*(1.0-smoothstep(1443.0,1460.0,pixel.x));
		float verified_front=mix(profile.r,real_front,0.48);
		float new_weight=limit_front*pen_entry;
		float leading_tip=verified_front+(crease_d ? 7.86 : 19.92);
		leading_roof=mix(leading_roof,verified_front,new_weight);
		first_edge=mix(first_edge,leading_tip,new_weight);
		leading_depth=first_edge-leading_roof;
		ceiling=mix(ceiling,min(ceiling,verified_front-0.025*h),new_weight);
		open_height=mix(open_height,profile.g-verified_front,new_weight);
		registered_hold=mix(registered_hold,min(registered_hold,verified_front-0.36),new_weight);
	}
	if (row<0.5 && (steep_l || (motion_socket==24.0 && abs(h-81.18)<0.08))) {
		float strand_phase=smoothstep(1038.0,1052.0,pixel.x)*(1.0-smoothstep(steep_l ? 1056.0 : 1106.0,steep_l ? 1066.0 : 1119.0,pixel.x))*pen_entry;
		leading_roof=mix(leading_roof,profile.r-0.26,strand_phase);
		first_edge=mix(first_edge,profile.r+10.23,strand_phase);
		leading_depth=first_edge-leading_roof;
	}
	if (low_side) {
		float end_t=pixel.x-box.x+10.5;
		float lap_end=(1.0-smoothstep(19.0,30.0,end_t))*pen_entry;
		float lash_corner=292.86-1.133*end_t+0.0106*end_t*end_t;
		leading_roof=mix(leading_roof,lash_corner-0.31,lap_end);
		first_edge=mix(first_edge,lash_corner+3.2,lap_end);
		leading_depth=first_edge-leading_roof;
	}
	if (tipped_pair && b<0.445) {
		if (row<0.5) {
			float kturn=smoothstep(321.0,325.0,pixel.x)*(1.0-smoothstep(331.5,333.2,pixel.x))*pen_entry;
			float kx=pixel.x-325.5;
			float inner_bend=max(0.0,pixel.x-329.5);
			float knose=221.25+1.628*kx+0.125*kx*kx+0.57*inner_bend*inner_bend;
			ceiling=mix(ceiling,knose-0.039*h,kturn*smoothstep(0.032,0.142,b));
			leading_roof=mix(leading_roof,knose,kturn);
			first_edge=mix(first_edge,knose+7.1,kturn);
		} else {
			float kedge=smoothstep(467.42,468.62,pixel.x)*(1.0-smoothstep(475.0,477.5,pixel.x))*pen_entry;
			// The short upper stroke precedes the fringe by one column.
			float kbound=smoothstep(458.5,463.2,pixel.x)*(1.0-smoothstep(467.46,468.48,pixel.x))*pen_entry;
			float kstart=206.45+0.91*(pixel.x-464.5);
			leading_roof=mix(leading_roof,kstart,kbound);
			first_edge=mix(first_edge,216.2+2.36*(pixel.x-464.5),kbound);
			float kcap=223.93-2.08*(pixel.x-468.5);
			leading_roof=mix(leading_roof,max(kcap,216.1+1.82*max(0.0,pixel.x-471.5)),kedge);
			first_edge=mix(first_edge,232.68,kedge);
		}
		leading_depth=max(0.34,first_edge-leading_roof);
	}
	if (temple_trace) {
		// On the turned face the brow and fringe sit over an oblique
		// eye. Trace the top ink independently of those shared strands.
		float sx_eye=hiy_long ? pixel.x : 1075.0+(pixel.x-1089.0)/0.63636;
		float dx_eye=sx_eye-(front_c08 ? 1071.5 : 1083.0);
		float cap_y=front_c08 ? 340.80+0.00492*dx_eye*dx_eye : 359.95+0.00413*dx_eye*dx_eye;
		if (!hiy_long) {
			cap_y=147.0+0.63636*cap_y;
			if (front_c11) { cap_y-=3.55; }
		}
		float curve_support=smoothstep(985.2,1001.6,sx_eye)*(1.0-smoothstep(1112.1,1127.8,sx_eye))*pen_entry;
		float thickness0=hiy_long ? (front_c08 ? 17.72 : 20.50) : 11.35;
		float temple_keep=smoothstep(0.048,0.140,b);
		ceiling=mix(ceiling,cap_y-0.035*h,curve_support*temple_keep);
		leading_roof=mix(leading_roof,cap_y,curve_support);
		first_edge=mix(first_edge,cap_y+thickness0,curve_support);
		leading_depth=max(0.34,first_edge-leading_roof);
	}
	if (front_c05 && row>0.5) {
		// The near lash has a deep triangular root in this expression.
		// Its pigment reaches the native edge well below profile.r.
		float pen_base=smoothstep(1287.5,1294.5,pixel.x)*(1.0-smoothstep(1304.5,1317.0,pixel.x))*pen_entry;
		float root_y=348.55-1.55*max(0.0,pixel.x-1302.5);
		leading_roof=mix(leading_roof,max(profile.r,307.38-1.15*(pixel.x-1300.0)),pen_base);
		first_edge=mix(first_edge,root_y,pen_base);
		leading_depth=max(0.34,first_edge-leading_roof);
	}
	// The long temporal brush crosses three stationary strands.
	// Its measured head and tail follow two nested, continuous arcs.
	if (motion_socket==30.0 && row<0.5) {
		float pre_dx=pixel.x-1082.1;
		float pre_tip=max(0.0,1024.0-pixel.x);
		float pre_roof=368.11+0.00729*pre_dx*pre_dx+0.010*pre_tip*pre_tip;
		float pre_edge=382.95+0.00966*pre_dx*pre_dx+0.017*pre_tip*pre_tip;
		float pre_live=smoothstep(1001.1,1015.6,pixel.x)*(1.0-smoothstep(1127.0,1141.0,pixel.x))*pen_entry;
		leading_roof=mix(leading_roof,pre_roof,pre_live);
		first_edge=mix(first_edge,pre_edge,pre_live);
		leading_depth=max(0.34,first_edge-leading_roof);
		open_height=mix(open_height,max(0.0,profile.g-pre_roof),pre_live);
		ceiling=mix(ceiling,min(ceiling,pre_roof-0.036*h),pre_live);
	}
	if (motion_socket==30.0 && row<0.5) {
		float last_stroke=smoothstep(1122.7,1129.6,pixel.x)*(1.0-smoothstep(1134.3,1138.1,pixel.x));
		last_stroke*=smoothstep(0.26,0.334,b)*(1.0-smoothstep(0.364,0.447,b));
		float head_dx=pixel.x-1082.1;
		float top_at=368.11+0.00729*head_dx*head_dx;
		float tip_at=382.95+0.00966*head_dx*head_dx;
		leading_roof=mix(leading_roof,top_at,last_stroke);
		first_edge=mix(first_edge,tip_at,last_stroke);
		leading_depth=max(0.34,first_edge-leading_roof);
	}
	float tip_taper=1.0-smoothstep(0.651,1.036,real_span);
	float launch_distance=min(0.815*h,0.821*open_height)*tip_taper;
	float first_y=first_edge+launch_distance*b;
	float outgoing=smoothstep(0.302,0.665,b);
	if (b<0.665) {
		float gate_top=mix(first_edge,native_cut-stroke_margin,close);
		// Keep the curvature of the open arch during the first sweep.
		float near_bow=(texture(motion_lids,vec2(0.14,row)).r+texture(motion_lids,vec2(0.86,row)).r)*0.5;
		float opening_bow=clamp(near_bow-texture(motion_lids,vec2(0.50,row)).r,0.0,0.244*h);
		float unroll=smoothstep(0.143,0.335,b)*(1.0-smoothstep(0.365,0.546,b));
		gate_top-=opening_bow*0.437*unroll*(1.0-x*x);
		float guided_y=mix(first_y,gate_top,smoothstep(0.100,0.346,b));
		// Hold the actual corners through the launch and close towards the
		// registered resting stroke only after its arc has approached the eye.
		float wing=mix(mobile,1.0,smoothstep(0.300,0.552,b));
		guided_y=mix(first_edge,guided_y,wing);
		top=mix(guided_y,top,outgoing);
		travel_y=max(0.0,native_cut-stroke_margin-top);
	}
	if (motion_socket==30.0 && row<0.5) {
		// In this pose the iris and the lower lash are separate. The
		// stroke at 518..530 is the one that reaches the closed lid.
		overall=53.3;
		float bow_x=pixel.x-1082.1;
		float tip_x=pixel.x-1098.0;
		float before_lid=382.95+0.00966*bow_x*bow_x;
		float seated_lid=468.85+0.00502*tip_x*tip_x;
		float arc_shape=smoothstep(1018.0,1034.0,pixel.x)*(1.0-smoothstep(1127.0,1142.0,pixel.x));
		arc_shape*=smoothstep(0.085,0.304,b)*(1.0-smoothstep(0.366,0.538,b));
		top=mix(top,mix(before_lid,seated_lid,close),arc_shape);
		travel_y=max(0.0,native_cut-stroke_margin-top);
	}
	if (motion_socket==30.0 && row<0.5) {
		float pen_end=smoothstep(1122.7,1129.6,pixel.x)*(1.0-smoothstep(1134.3,1138.1,pixel.x));
		pen_end*=smoothstep(0.26,0.334,b)*(1.0-smoothstep(0.364,0.447,b));
		float head_dx=pixel.x-1082.1;
		float outer_dx=pixel.x-1098.0;
		float front_tip=mix(382.95+0.00966*head_dx*head_dx,468.85+0.00502*outer_dx*outer_dx,close);
		top=mix(top,front_tip,pen_end);
		travel_y=max(0.0,native_cut-stroke_margin-top);
	}
	bool gallery_left=motion_socket==38.0 && row<0.5 && abs(motion_cheek.x-1384.79)<0.025 && abs(motion_cheek.z-1367.31)<0.025;
	float gallery_lift=0.0;
	float gallery_axis=0.0;
	if (gallery_left) {
		gallery_lift=smoothstep(0.094,0.32,b)*(1.0-smoothstep(0.606,0.670,b));
		gallery_axis=(pixel.x-469.55)*1.57142857;
		float brush_span=smoothstep(1016.2,1033.5,gallery_axis)*(1.0-smoothstep(1127.0,1142.0,gallery_axis));
		float tilt=gallery_axis-1082.1;
		float arch=gallery_axis-1098.0;
		float tip_motion=1.0-smoothstep(0.366,0.538,b);
		float fitted_tip=mix(382.95+0.00966*tilt*tilt,468.85+0.00502*arch*arch,close);
		top=mix(top,147.50+0.63636364*fitted_tip,gallery_lift*brush_span*tip_motion);
		travel_y=max(0.0,native_cut-stroke_margin-top);
		overall=33.91818;
	}
	float elevated=smoothstep(0.098,0.184,overall/h);
	bool angled_eye=lock && (motion_socket==8.0 || motion_socket==11.0);
	float along=pixel.x-(motion_lock.x-1.0)-414.0;
	float flank_target=238.12+0.744*along+0.0094*along*along;
	if (angled_eye) {
		// The tilted eye is visible on both sides of one foreground strand.
		// Its outer and nasal halves end on the same continuous lower arc.
		float trace=motion_socket==11.0 ? 234.0+0.475*along+0.0068*along*along :
			226.5+0.514*along+0.0105*along*along;
		float start_angle=mix(first_y,trace+1.41,smoothstep(0.135,0.290,b));
		float local_front=mix(start_angle,flank_target-1.02,smoothstep(0.049,0.703,b));
		top=mix(local_front,top,smoothstep(0.536,0.724,b));
		travel_y=max(0.0,native_cut-stroke_margin-top);
		lower_origin=motion_socket==11.0 ? 255.84+0.243*along-0.0055*along*along :
			259.1+0.195*along-0.0087*along*along;
		canthus=smoothstep(-21.7,-17.85,along)*(1.0-smoothstep(17.4,23.8,along));
		elevated=1.0;
	}
	float real_height=overall*elevated;
	if (side_eye) {
		real_height=clamp(lower_origin-native_cut,2.0,0.6*h);
	}
	float change=real_height*forward*(1.0-0.157*x*x);
	if (angled_eye) { change=max(0.0,lower_origin-flank_target)*smoothstep(0.062,0.721,b); }
	float rim_depth=clamp(0.064*h,1.18,5.12);
	// Trace the underside of the original narrow line. The fitted
	// lower edge here would otherwise cross the pupil near its ends.
	bool hiy_slope=row<0.5 && (
		(hiy_long && (abs(h-130.52)<0.08 || abs(h-141.52)<0.08)) ||
		(hiy_mid && (abs(h-83.18)<0.08 || abs(h-89.84)<0.08)));
	bool kaz_slope=row>0.5 && (motion_socket==8.0 || motion_socket==11.0);
	if (hiy_slope) {
		float horizontal=pixel.x-(hiy_long ? 1075.0 : 1090.0);
		float line_y=(hiy_long ? 496.10 : 458.45)-(hiy_long ? 0.32 : 0.29)*horizontal;
		float climb=max(0.0,-horizontal);
		line_y-=(hiy_long ? 0.071 : 0.118)*climb*climb;
		float mid_zone=smoothstep(hiy_long ? -32.0 : -20.0,hiy_long ? -15.0 : -8.0,horizontal);
		mid_zone*=1.0-smoothstep(hiy_long ? 54.0 : 30.0,hiy_long ? 69.0 : 41.0,horizontal);
		// The temporal scleral boundary continues beneath the iris. A
		// sample on the curved brown side of the iris is not the rim.
		// Match both scales to the white edge and its native ink tail.
		float edge_x=hiy_long ? pixel.x : (pixel.x-1089.0)/0.63636+1075.0;
		float edge_dx=edge_x-1055.0;
		float white_edge=486.5+0.24*edge_dx-0.0050*edge_dx*edge_dx;
		float edge_y=hiy_long ? white_edge : 147.0+0.63636*white_edge;
		float lower_join=smoothstep(hiy_long ? 1014.8 : 1002.0,1024.0,edge_x)*(1.0-smoothstep(1054.0,1072.0,edge_x));
		line_y=mix(line_y,edge_y,1.0-smoothstep(1054.0,1072.0,edge_x));
		mid_zone=max(mid_zone,lower_join);
		float rim_time=smoothstep(0.094,0.29,b)*(1.0-smoothstep(0.567,0.671,b));
		if (front_c08) {
			// The lower pen lies below the light ridge of the iris.
			// Use the measured underside from the start of the lift.
			float white8_dx=max(0.0,1060.0-pixel.x);
			float native_white8=479.28-0.01365*white8_dx*white8_dx;
			float edge8=smoothstep(1004.2,1014.1,pixel.x)*(1.0-smoothstep(1058.0,1063.7,pixel.x));
			line_y=mix(line_y,native_white8,edge8);
			float nose_timing=1.0-smoothstep(0.143,0.284,b);
			float support8=smoothstep(1055.7,1064.4,pixel.x)*(1.0-mix(smoothstep(1133.2,1141.7,pixel.x),smoothstep(1141.7,1145.6,pixel.x),nose_timing));
			line_y=mix(line_y,493.65-0.309*(pixel.x-1078.5),support8);
			float whole8=max(edge8,support8);
			mid_zone=max(mid_zone,whole8);
			rim_time=max(rim_time,whole8*smoothstep(0.020,0.043,b)*(1.0-smoothstep(0.567,0.671,b)));
		}
		lower_origin=mix(lower_origin,line_y,mid_zone*rim_time);
		rim_depth=mix(rim_depth,hiy_long ? 10.4 : 6.9,mid_zone*rim_time);
		real_span=abs((pixel.x-(hiy_long ? 1072.0 : 1086.0))/(hiy_long ? 87.25 : 53.5));
		canthus=1.0-smoothstep(0.943,1.010,real_span);
	} else if (kaz_slope) {
		float u_kaz=pixel.x-(motion_socket==8.0 ? 577.0 : 503.0);
		real_span=abs(u_kaz/25.50);
		lower_origin=292.10+0.285*u_kaz-0.014*u_kaz*u_kaz;
		canthus=1.0-smoothstep(0.937,1.027,real_span);
	}
	// As the two contours meet, carry the original lower contour to the
	// actual position of the upper one. The opening then goes to zero in
	// geometry without leaving a diluted image of the iris over the cheek.
	if (front_c08 && row>0.5) {
		float arc8=pixel.x-1390.5;
		float rim8=410.09-0.159*arc8+0.00174*arc8*arc8;
		float support8=smoothstep(1351.0,1369.3,pixel.x)*(1.0-smoothstep(1419.8,1432.5,pixel.x));
		support8*=smoothstep(0.256,0.41,b)*(1.0-smoothstep(0.544,0.659,b));
		lower_origin=mix(lower_origin,rim8,support8);
		rim_depth=mix(rim_depth,9.52,support8);
	}
	// G08X has two distinct strokes. The upper dark one belongs to
	// the iris, while the real lower rim spans x=1335..1425.
	if (motion_socket==30.0) {
		bool pre_right=row>0.5;
		float pre_x=pixel.x-(pre_right ? 1396.0 : 1093.0);
		float pre_from=pre_right ? 512.86-0.00148*pre_x*pre_x-0.068*pow(max(0.0,pre_x-14.0),2.0) :
			529.88-0.00194*pre_x*pre_x;
		float pre_arc=pre_right ? smoothstep(1324.0,1343.5,pixel.x)*(1.0-smoothstep(1423.0,1443.0,pixel.x)) :
			smoothstep(1045.0,1073.5,pixel.x)*(1.0-smoothstep(1127.0,1141.0,pixel.x));
		float pre_weight=pre_arc*smoothstep(0.018,0.107,b)*(1.0-smoothstep(0.629,0.671,b));
		lower_origin=mix(lower_origin,pre_from,pre_weight);
		rim_depth=mix(rim_depth,pre_right ? 12.20 : 12.36,pre_weight);
		float centre_dx=pixel.x-(pre_right ? 1384.5 : 1093.0);
		float rim_lift=pre_right ? 63.2+0.00278*centre_dx*centre_dx :
			53.3+0.00232*centre_dx*centre_dx;
		change=mix(change,rim_lift*forward,pre_weight);
	}
	bool gallery_small=motion_socket==38.0 && row>0.5 && abs(motion_cheek.x-1384.79)<0.025 && abs(motion_cheek.z-1367.31)<0.025;
	if (gallery_small) {
		float local_x=(pixel.x-470.0)*1.57142857;
		float brush_dx=local_x-1396.0;
		float outer_dx=max(0.0,brush_dx-14.0);
		float original_rim=147.45+0.63636364*(512.86-0.00148*brush_dx*brush_dx-0.068*outer_dx*outer_dx);
		float iris_axis=local_x-1384.5;
		float actual_lift=0.63636364*(63.2+0.00278*iris_axis*iris_axis);
		float edge_area=smoothstep(1324.0,1343.5,local_x)*(1.0-smoothstep(1423.0,1443.0,local_x));
		float scaled_weight=edge_area*smoothstep(0.018,0.107,b)*(1.0-smoothstep(0.629,0.671,b));
		lower_origin=mix(lower_origin,original_rim,scaled_weight);
		rim_depth=mix(rim_depth,7.76,scaled_weight);
		change=mix(change,actual_lift*forward,scaled_weight);
	}
	if (gallery_left) {
		float rim_x=gallery_axis-1093.0;
		float arc_weight=smoothstep(1045.0,1073.5,gallery_axis)*(1.0-smoothstep(1127.0,1141.0,gallery_axis));
		float line_start=147.50+0.63636364*(529.88-0.00194*rim_x*rim_x);
		float line_lift=0.63636364*(53.3+0.00232*rim_x*rim_x);
		lower_origin=mix(lower_origin,line_start,arc_weight);
		rim_depth=mix(rim_depth,7.86545,arc_weight);
		change=mix(change,line_lift*forward,arc_weight);
	}
	float seating=smoothstep(0.471,0.671,b);
	float hinge=smoothstep(0.585,0.868,arc_full)*smoothstep(0.176,0.363,b);
	if (angled_eye) {
		hinge=smoothstep(8.6,19.7,along)*smoothstep(0.13,0.567,b);
	}
	if (round_eye || side_eye || hiy_slope || kaz_slope) {
		float side_cap=clamp(real_span,0.0,1.0);
		float turn_in=side_cap*side_cap*side_cap*side_cap;
		hinge=turn_in*smoothstep(0.030,0.188,b);
		if (side_eye) { rim_depth=5.15; }
	}
	if (native_corners) {
		float taper_to_corner=clamp(real_span,0.0,1.0);
		float roll_in=taper_to_corner*taper_to_corner;
		float arrival=smoothstep(0.052,0.182,b)*(1.0-smoothstep(0.545,0.669,b));
		hinge=mix(hinge,roll_in*roll_in,arrival);
		rim_depth=mix(rim_depth,tipped_pair ? 7.92 : 5.26,arrival);
	}
	if (hiy_slope && hiy_long) {
		float side_join=(1.0-smoothstep(1016.0,1027.0,pixel.x))*smoothstep(0.41,0.516,b);
		hinge=mix(hinge,smoothstep(0.585,0.868,arc_full),side_join);
		canthus=mix(canthus,1.0-smoothstep(0.834,1.106,arc),side_join);
	}
	if (motion_socket==22.0) {
		float edge_t=row<0.5 ? abs((pixel.x-308.2)/33.8) : abs((pixel.x-439.2)/31.3);
		float close_edge=smoothstep(0.351,0.448,b)*(1.0-smoothstep(0.500,0.638,b));
		float rim_offset=pixel.x-(row<0.5 ? 300.0 : 440.0);
		float eye_end=(row<0.5 ? 273.4-0.136*rim_offset : 261.13)-0.0036*rim_offset*rim_offset;
		lower_origin=mix(lower_origin,eye_end,close_edge);
		rim_depth=mix(rim_depth,7.32,close_edge);
		hinge=mix(hinge,clamp(edge_t*edge_t*edge_t*edge_t,0.0,1.0),close_edge);
		canthus=mix(canthus,1.0-smoothstep(0.949,1.036,edge_t),close_edge);
	}
	if (row<0.5 && (hiy_long || hiy_mid)) {
		float end_span=hiy_long ? pixel.x : 1075.0+(pixel.x-1089.0)/0.63636;
		float sweep_tip=mix(988.3,1020.3,smoothstep(0.122,0.517,b));
		float hold_tail=1.0-smoothstep(sweep_tip,sweep_tip+18.0,end_span);
		hinge=max(hinge,hold_tail*smoothstep(0.056,0.177,b));
		support_gate*=mix(1.0,smoothstep(1005.2,1024.0,end_span),smoothstep(0.176,0.329,b));
	}
	if (tipped_pair) {
		float end_weight=smoothstep(0.070,0.234,b)*(1.0-smoothstep(0.57,0.669,b));
		float iris_arc=row<0.5 ? abs((pixel.x-303.2)/(pixel.x<303.2 ? 36.51 : 27.7)) : abs((pixel.x-434.4)/30.5);
		float roll_iris=clamp(iris_arc,0.0,1.0);
		hinge=mix(hinge,roll_iris*roll_iris*(0.39+0.61*roll_iris),end_weight);
		canthus=mix(canthus,1.0-smoothstep(0.979,1.02,iris_arc),end_weight);
	}
	if (front_c11 && row>0.5) {
		float seated_pin=smoothstep(1324.0,1336.4,pixel.x)*smoothstep(0.352,0.443,b)*(1.0-smoothstep(0.588,0.666,b));
		hinge=max(hinge,seated_pin);
		canthus*=1.0-seated_pin;
	}
	if (motion_socket==30.0) {
		float pre_span=row>0.5 ? (pixel.x-1385.0)/78.8 : (pixel.x-1092.0)/65.0;
		float centre_support=1.0-smoothstep(0.739,1.035,abs(pre_span));
		float turn_at_tip=clamp(abs(pre_span),0.0,1.0);
		float at_margin=smoothstep(0.030,0.188,b)*(1.0-smoothstep(0.523,0.671,b));
		hinge=mix(hinge,turn_at_tip*turn_at_tip*turn_at_tip*turn_at_tip,at_margin*centre_support);
	}
	if (gallery_left) {
		float basis=abs((gallery_axis-1092.0)/65.0);
		float local_fan=clamp(basis,0.0,1.0);
		float local_arc=gallery_lift*(1.0-smoothstep(0.739,1.035,basis));
		hinge=mix(hinge,local_fan*local_fan*local_fan*local_fan,local_arc);
	}
	seating=mix(seating,1.0,hinge);
	change+=max(0.0,lower_origin-change-top)*seating*elevated;
	float lower_y=lower_origin-change;
	// Beyond the last real lower stroke the white corner meets the
	// upper pen without a rim sample. Follow the measured sclera arc
	// instead of lifting a column of skin across the diagonal.
	if (motion_socket==30.0 || gallery_small) {
		float corner_stride=smoothstep(0.258,0.333,b)*(1.0-smoothstep(0.365,0.447,b));
		if (row<0.5) {
			float local_dx=pixel.x-1019.0;
			float rise_tip=445.15+1.203*local_dx-0.0048*local_dx*local_dx;
			float local_amount=smoothstep(1011.3,1019.2,pixel.x)*(1.0-smoothstep(1061.2,1074.5,pixel.x))*corner_stride;
			float final_stroke=smoothstep(1060.8,1072.1,pixel.x);
			support_gate*=mix(1.0,final_stroke,local_amount);
			canthus=mix(canthus,smoothstep(1015.5,1021.5,pixel.x),local_amount);
			rim_depth=mix(rim_depth,mix(0.91,12.36,final_stroke),local_amount);
			lower_y=mix(lower_y,min(rise_tip+rim_depth,493.0+7.8*final_stroke),local_amount);
		} else {
			float local_x=gallery_small ? (pixel.x-470.0)*1.57142857 : pixel.x;
			float local_dx=local_x-1417.0;
			float fall_tip=472.60-0.690*local_dx-0.018*local_dx*local_dx;
			if (gallery_small) { fall_tip=147.45+0.63636364*fall_tip; }
			float local_amount=smoothstep(1413.4,1424.7,local_x)*(1.0-smoothstep(1455.7,1464.1,local_x))*corner_stride;
			float final_stroke=1.0-smoothstep(1415.3,1426.4,local_x);
			support_gate*=mix(1.0,final_stroke,local_amount);
			canthus=mix(canthus,1.0-smoothstep(1453.0,1459.0,local_x),local_amount);
			rim_depth=mix(rim_depth,mix(0.91,gallery_small ? 7.76 : 12.20,final_stroke),local_amount);
			lower_y=mix(lower_y,fall_tip+rim_depth,local_amount);
		}
	}
	float inner_lower=lower_y-rim_depth;
	// Seat the raised lower rim before the last slit reaches zero width.
	// Leave the fixed lower edge on the shallow expressions untouched.
	float show_margin=1.0-smoothstep(0.652,0.671,b);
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
	float end_support=0.0;
	if (motion_socket==28.0 && row>0.5) {
		// The eyelash turns upward before the last white wedge. Use the
		// outer contour of the eye itself to close this last short span.
		float dx_sclera=pixel.x-1463.0;
		float true_bottom=481.6-0.0125*dx_sclera*dx_sclera;
		float end_cap=smoothstep(1443.0,1467.0,pixel.x);
		end_cap*=smoothstep(0.345,0.447,b);
		float tip_to=smoothstep(1460.0,1505.0,pixel.x);
		end_support=smoothstep(1464.0,1477.0,pixel.x)*end_cap;
		bottom=mix(bottom,mix(true_bottom,top-0.52,tip_to),end_cap);
		bound=mix(bound,1.0-smoothstep(1502.0,1506.0,pixel.x),end_cap);
	}
	float show=smoothstep(0.29,1.85,bottom-top)*bound;
	float keep=1.0-smoothstep(0.532,0.688,b);
	float lower_support=1.0-smoothstep(bottom-0.48,bottom+0.80,pixel.y);
	float still=smoothstep(top-0.48,top+0.66,pixel.y)*show*mix(lower_support,1.0,keep*(1.0-end_support));
	still*=1.0-smoothstep(0.650,0.733,b);
	still*=1.0-settling*smoothstep(0.607,0.674,b);
	// Both the opening and the white of the eye finish on the same
	// contour. The short fans in B15X and C15X stay outside it.
	if (row<0.5 && (motion_socket==18.0 || motion_socket==28.0)) {
		// B15X/C15X have shorter curved tails than their open canthi.
		// Close the aperture from the actual temporal corner instead of
		// scaling a partially visible column of iris and cheek together.
		bool b_fan=motion_socket==18.0;
		float fan_time=smoothstep(0.343,0.443,b)*(1.0-smoothstep(0.580,0.666,b));
		float fan_end=mix(b_fan ? 983.6 : 1011.6,b_fan ? 1043.0 : 1046.0,
			b_fan ? smoothstep(0.346,0.491,b) : smoothstep(0.350,0.548,b));
		float fan_x=pixel.x-fan_end;
		float fan_curve=clamp(fan_x/(b_fan ? 46.0 : 36.0),0.0,1.0);
		float fan_floor=b_fan ? min(513.2,475.5+0.527*(pixel.x-991.0)) :
			min(491.6,472.3+0.433*(pixel.x-1020.0));
		float fan_exit=mix(top-0.74,fan_floor,fan_curve*(2.0-fan_curve));
		float fan_gate=smoothstep(top-0.48,top+0.66,pixel.y)*smoothstep(0.03,1.24,fan_exit-top);
		fan_gate*=1.0-smoothstep(fan_exit-0.47,fan_exit+0.76,pixel.y);
		still=mix(still,fan_gate,(1.0-smoothstep(1057.0,1079.0,pixel.x))*fan_time);
	}
	// A single moving lower contour owns both the pupil and the rim.
	// Keep elevation as geometry, not as a second translucent aperture.
	bool lifted_pair=elevated>=0.5 && !angled_eye;
	float drawn_rim=lifted_pair ? 1.0 : elevated;
	if ((motion_socket==18.0 || motion_socket==28.0) && b>0.575) {
		// Cut the remaining slit with one lower contour. There is no
		// translucent iris after that contour reaches the upper edge.
		float shut_x=smoothstep(0.575,0.665,b);
		// The earlier open aperture already includes the entire lower ink.
		// Start beyond its final support, not at the shorter donor rim.
		float slit_exit=mix(max(bottom,floor_y+0.247*h),top-0.86,shut_x);
		float aperture_end=1.0-smoothstep(slit_exit-0.58,slit_exit+0.62,pixel.y);
		still*=aperture_end*smoothstep(0.0,1.02,slit_exit-top);
	}
	float iris_open=mix(still,part*under,drawn_rim);
	// Land on the same untouched closed image outside the aperture.
	// The registered hair above the moving ink is stationary. Limit
	// the travelling texture to the lash and eyelid fold below that line.
	float above=top-ceiling;
	float sleeve=max(0.13*h,0.33*above);
	float shift=travel_y*smoothstep(ceiling,ceiling+max(0.01,above-sleeve),pixel.y);
	// Continue along the donor's lash in one direction, then return to
	// registered cheek coordinates. The inverse map must never fold back.
	float post_ink=clamp(0.092*h,1.36,12.2)*smoothstep(0.115,0.260,travel_y/h);
	float retained_depth=tip_after;
	if (gallery_fan) {
		// Retain the full length of the two outside tapered tips. Both
		// tip and sleeve translate by the same distance before release.
		float pre_fan=row<0.5 ? smoothstep(1005.3,1015.6,pixel.x)*(1.0-smoothstep(1041.0,1053.2,pixel.x)) :
			smoothstep(1444.8,1458.3,pixel.x)*(1.0-smoothstep(1472.5,1485.9,pixel.x));
		retained_depth=max(retained_depth,pre_fan*max(0.0,(row<0.5 ? 501.0 : 472.5)-native_cut));
	}
	if (tipped_pair && row<0.5) {
		// KAN01E: the taper below the closure runs nine pixels beyond
		// the fitted row. Carry its entire endpoint before returning to
		// the native cheek, so a fragment cannot reappear under the iris.
		float reach_k=smoothstep(275.6,280.0,pixel.x)*(1.0-smoothstep(294.0,299.0,pixel.x));
		float duration_k=270.8-1.71*max(0.0,pixel.x-289.0);
		retained_depth=max(retained_depth,max(0.0,duration_k-native_cut)*reach_k);
	}
	// For KOB04 the upper fold is completely separate from the lower lash
	// in the drawing. Translate the fold with the lash instead of squeezing
	// the ink between the forehead and the rim.
	if (short_turn) { shift=travel_y; }
	// The closed pen ends before the common side lock; keep that lock at
	// its original coordinates throughout the half blink.
	if (motion_socket==23.0 && row>0.5) {
		shift*=1.0-smoothstep(1404.0,1412.0,pixel.x);
	}
	// The X drawings share the same lateral locks in the open,
	// auxiliary and closed plates. They stay in original coordinates.
	if (row<0.5 && abs(motion_temple.x-971.6)<0.04 &&
			(motion_socket==18.0 || motion_pen_window.x==1389.0 || motion_pen_window.x==994.0)) {
		float ink_reach=smoothstep(1019.0,1034.0,pixel.x);
		shift*=ink_reach;
	}
	if (row<0.5 && (motion_pen_window==vec2(508.0,36.0) || motion_pen_window==vec2(356.0,193.0))) {
		// The shared gap between locks ends later on D than K.
		float lateral_start=motion_pen_window.x>500.0 ? 362.3 : 357.45;
		shift*=smoothstep(lateral_start,lateral_start+2.71,pixel.x);
	}
	if (row<0.5 && motion_socket==28.0) {
		shift*=smoothstep(1028.0,1045.0,pixel.x);
	}
	if (row>0.5 && abs(motion_temple.x-996.8)<0.055 && (motion_socket==28.0 || motion_cheek_floor.w>0.0)) {
		// C15/D15 finish with several thin radial strokes. They
		// translate as a group before the clear cheek is sampled.
		float end_fan=smoothstep(1454.0,1475.0,pixel.x)*(1.0-smoothstep(1511.0,1531.0,pixel.x));
		float last_fan_y=470.6-0.64*max(0.0,pixel.x-1480.0)-1.36*max(0.0,pixel.x-1493.0);
		retained_depth=max(retained_depth,end_fan*max(0.0,last_fan_y-native_cut));
		float fringe_tip=410.7+0.51*(pixel.x-1495.0);
		float slow_turn=smoothstep(1488.0,1506.0,pixel.x)*(1.0-smoothstep(fringe_tip,fringe_tip+21.0,pixel.y));
		shift*=1.0-slow_turn;
	}
	if ((hiy_long || hiy_mid) && row<0.5) {
		// The upper diagonal strand continues to the outermost tip.
		// Follow the drawn tail without sampling the hair below it.
		float end_x=hiy_long ? pixel.x : 1075.0+(pixel.x-1089.0)/0.63636;
		float last_y=hiy_long ? 425.0 : 417.0;
		float sweep_front=smoothstep(1005.0,1027.0,end_x);
		if (front_c11) { sweep_front=smoothstep(1036.55,1047.22,pixel.x); }
		float tip_y=last_y+min(36.0,max(0.0,end_x-1007.0)*1.63)*(hiy_long ? 1.0 : 0.63636);
		float tip_weight=1.0-smoothstep(1025.0,1042.0,end_x);
		shift*=mix(1.0,sweep_front,tip_weight);
		retained_depth=max(retained_depth,tip_weight*max(0.0,tip_y-native_cut));
	}
	if (hiy_mid && row>0.5) {
		float hairpin=smoothstep(1334.4,1339.0,pixel.x)*(1.0-smoothstep(1347.0,1351.5,pixel.x));
		float pin_phase=smoothstep(0.252,0.544,b);
		shift*=1.0-hairpin*pin_phase;
	}
	// The A/G eyes have the same two dark strands in all three
	// paintings. Sample those strands in place, outside the actual lash.
	if (gallery_fan) {
		float pre_end=motion_socket==29.0 ? 1494.8 : 1485.9;
		float pre_enter=row<0.5 ? smoothstep(1004.6,1023.0,pixel.x) :
			1.0-smoothstep(1470.7,pre_end-1.9,pixel.x);
		shift*=pre_enter;
	}
	// The retained part depends on x and blink only. Shift is
	// nondecreasing down each column, never larger than travel_y.
	// The return run exceeds travel_y, so d(mapped)/dy stays positive.
	float underneath=1.0-clamp((pixel.y-top-stroke_margin-retained_depth-post_ink)/max(1.0,travel_y+0.094*h),0.0,1.0);
	float mapped=pixel.y+shift*underneath;
	if ((front_c08 || front_c11) && row<0.5) {
		// Sample the donor eyelash on this side of its real diagonal
		// fringe. The backward map remains increasing on both sides.
		float strand_border=motion_temple.y+(pixel.x-motion_temple.x)/motion_temple.z;
		float gap_margin=max(0.0,strand_border-1.27-pixel.y);
		mapped=min(mapped,pixel.y+0.83*gap_margin);
	}
	
	vec3 sheet=shut;
	if (abs(mapped-pixel.y)>0.004 && (iris_open<1.0 || (b<0.445 && pixel.y<top+1.35))) {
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
			vec2 pad=cheek_register(at,target+(lower_edge+0.009)*h,phase*h,h,active_glint);
			vec2 coord=((at+vec2(0.0,phase*h)+pad)*motion_closed_map.x+motion_closed_map.yz)/motion_closed_size;
			vec4 sample_lid=texture(motion_closed,coord);
			if (min(coord.x,coord.y)>=0.0 && max(coord.x,coord.y)<=1.0) {
				// Palette antialiasing creates near-opaque 250..255 coverage.
				// Moving through that range cannot toggle a whole texel.
				float valid_lid=smoothstep(249.0/255.0,1.0,sample_lid.a);
				sheet=mix(sheet,sample_lid.rgb,valid_lid);
			}
			float join_at=short_turn ? min(guide.z,(top-box.y)/h-0.305) : guide.z;
			float local_y=short_turn ? q.y : fy;
			if (motion_cover_map.x>0.0 && local_y<join_at+0.045) {
				vec2 loc=(vec2(pixel.x,short_turn ? pixel.y : mapped)*motion_cover_map.x+motion_cover_map.yz)/motion_cover_size;
				vec4 head=texture(motion_cover,loc);
				if (min(loc.x,loc.y)>=0.0 && max(loc.x,loc.y)<=1.0) {
					float valid_lock=smoothstep(249.0/255.0,1.0,head.a);
					sheet=mix(sheet,head.rgb,valid_lock*(1.0-smoothstep(join_at-0.038,join_at+0.045,local_y)));
				}
			}
		}
	}
	// The same expression owns its cheek, even if the blink drawing has
	// different blush. Join the two outlines just outside their last ink.
	// Map the original lower contour into the gap without crossing either
	// lash or reusing a single sample across the cheek. dy/dy' stays > 0.
	if (motion_asuka.x<=0.0 && !lock && !short_turn && travel_y>0.001) {
		float cap_height=max(0.121*h,lower_edge*h+0.052*h);
		float over_lash=smoothstep(top-cap_height-0.097*h,top-cap_height,pixel.y);
		sheet=mix(shut,sheet,over_lash);
	}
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
			// A registered reflection is already seated at the original
			// cheek. Do not also displace it with the blush transition.
			if (row>0.5 && ((abs(motion_cheek.x-1329.35)<0.035 && abs(motion_cheek.z-1325.66)<0.035) || abs(motion_cheek.x-1453.40)<0.035)) {
				float glint_reach=1.0-smoothstep(8.0,21.4,abs(pixel.x-motion_cheek.z));
				src_y=mix(src_y,pixel.y,glint_reach);
			}
			if (row>0.5 && (fixed_small || fixed_short || fixed_long)) {
				float centre_keep=1.0-smoothstep(0.092*h,0.145*h,abs(pixel.x-motion_cheek.z));
				// The open lash still occupies the original donor highlight row.
				// Start on the skin below that ink. Use an increasing map to
				// the native cheek and keep unit slope around its bright point.
				float ink_row=motion_cheek.y-0.55;
				float clear_row=fixed_small ? 224.84 : (fixed_short ? 398.83 : 401.68);
				float point_row=motion_cheek.w-(fixed_small ? 2.82 : 4.40);
				float on_cheek=pixel.y<ink_row ? clear_row+0.080*(pixel.y-ink_row) :
					mix(clear_row,point_row,clamp((pixel.y-ink_row)/(point_row-ink_row),0.0,1.0));
				src_y=mix(src_y,max(pixel.y,on_cheek),centre_keep);
			}
			if (row<0.5 && (fixed_small || fixed_short)) {
				float side_keep=fixed_small ? smoothstep(294.0,302.5,pixel.x) : smoothstep(1127.5,1138.0,pixel.x);
				src_y=mix(src_y,pixel.y,side_keep);
			}
			vec4 surface_a=texture(source,vec2(pixel.x,src_y)/motion_size);
			float match=smoothstep(0.0,0.108*h,pixel.y-join_y);
			match*=1.0-smoothstep(0.744,1.028,rad);
			// A sloping strand gets wider below the eyelid. The destination
			// might still be skin while the source coordinate is already hair.
			if (row<0.5 && abs(motion_temple.z)>0.1) {
				float sampled_edge=motion_temple.x+(src_y-motion_temple.y)*motion_temple.z;
				float gap=(pixel.x-sampled_edge)*sign(motion_temple.z);
				match*=smoothstep(1.7,5.65,gap);
			}
			if (row<0.5 && (fixed_small || fixed_short)) {
				float keep_side=fixed_small ? smoothstep(294.0,302.5,pixel.x) : smoothstep(1127.5,1138.0,pixel.x);
				float ink_tail=fixed_small ? 251.20-0.31*max(0.0,pixel.x-310.0) :
					435.20-0.305*max(0.0,pixel.x-1140.0);
				match*=mix(1.0,smoothstep(ink_tail,ink_tail+1.80,pixel.y),keep_side);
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
		vec3 lower_ink=texture(source,vec2(pixel.x,stroke_y)/motion_size).rgb;
		sheet=mix(sheet,lower_ink,part*margin*drawn_rim*support_gate*smoothstep(0.0,0.27,1.0-under));
	}
	// The narrow strip of reflected light along the bottom of this
	// expression runs above a second stroke. Move both as a single
	// unit while the iris stays anchored above them.
	vec3 held_open=opened;
	if (motion_socket==20.0 && row>0.5 && b>0.0 && b<0.545) {
		float cheek_axis=(pixel.x-475.0)/24.0;
		float rim_lift=(1.12+4.72*min(1.0,cheek_axis*cheek_axis))*smoothstep(0.070,0.351,b)*(1.0-smoothstep(0.365,0.545,b));
		rim_lift*=smoothstep(447.0,455.0,pixel.x)*(1.0-smoothstep(492.0,500.0,pixel.x));
		float strip_y=251.22-0.016*(pixel.x-475.0);
		float source_y=pixel.y+rim_lift;
		if (rim_lift>0.0 && source_y>strip_y-0.64 && pixel.y<267.0) {
			float sheet_y=pixel.y+rim_lift*(1.0-smoothstep(260.0,267.0,pixel.y));
			held_open=mix(opened,texture(source,vec2(pixel.x,sheet_y)/motion_size).rgb,smoothstep(strip_y-0.64,strip_y+0.38,source_y));
		}
	}
	vec3 move=mix(sheet,held_open,iris_open);
	// Register both lash bands on the same moving curve. The lash takes
	// colour only from that band, never from the stationary fringe.
	if (b<0.445) {
		vec3 single_front=move;
		float progress=smoothstep(0.325,0.435,b);
		float depth=mix(leading_depth,max(0.68,lower_edge*h),progress);
		float head_y=top-depth;
		float ink_coord=first_edge+(pixel.y-top)*leading_depth/max(depth,0.34);
		vec2 ink_position=vec2(pixel.x,ink_coord);
		vec3 original_ink=texture(source,ink_position/motion_size).rgb;
		// At zero displacement this is the same point as the unblinked
		// view. Follow the original gaze only inside its iris aperture.
		if (ink_coord>profile.r+0.07*h && ink_coord<profile.g-0.04*h && edge>0.0) {
			vec4 ink_flags=row<0.5 ? motion_flags0 : motion_flags1;
			vec4 ink_iris=row<0.5 ? motion_iris0 : motion_iris1;
			original_ink=motion_eye(source,ink_position,original_ink,box,ink_iris,ink_flags,row);
		}
		float exposed_top=smoothstep(leading_roof-0.036*h-0.32,leading_roof+0.37,pixel.y);
		vec3 resting_forehead=shut;
		if (temple_trace) {
			float entry=hiy_long ? smoothstep(980.5,1003.0,pixel.x) : smoothstep(1025.0,1040.0,pixel.x);
			resting_forehead=mix(shut,fixed_shut,entry*(1.0-smoothstep(0.346,0.445,b)));
		}
		vec3 forehead=mix(opened,resting_forehead,exposed_top*smoothstep(0.0,0.023,b));
		float lash_lower=smoothstep(top-0.54,top+0.83,pixel.y);
		float lash_upper=smoothstep(head_y-0.76,head_y+0.49,pixel.y);
		vec3 common_ink=mix(original_ink,sheet,progress);
		vec3 incoming=mix(forehead,common_ink,lash_upper);
		float landing=smoothstep(0.341,0.445,b);
		incoming=mix(incoming,sheet,landing);
		// The untrimmed closed texture has no surface role beside a host canthus.
		// Keep the host there until the brush sweeps the corner from above.
		float follow_line=smoothstep(0.348,0.440,b);
		float live_iris=smoothstep(0.121,0.287,b)*(1.0-smoothstep(0.764,0.971,rad))*elevated;
		if (front_c08 && row<0.5) {
			float seated8=smoothstep(1008.7,1019.2,pixel.x)*(1.0-mix(smoothstep(1142.78,1148.11,pixel.x),smoothstep(1133.2,1141.7,pixel.x),smoothstep(0.143,0.284,b)));
			live_iris=max(live_iris,seated8*smoothstep(0.016,0.041,b));
		}
		// At the foreshortened inner corner the bright iris reaches the
		// last native column. The shorter lash alone must not clip it.
		float inner_hinge=0.0;
		if (tipped_pair) {
			float kspan=row<0.5 ? smoothstep(316.0,326.5,pixel.x) : smoothstep(451.0,464.0,pixel.x);
			if (row<0.5) { kspan=max(kspan,1.0-smoothstep(277.2,286.4,pixel.x)); }
			live_iris=max(live_iris,kspan*smoothstep(0.021,0.122,b));
			if (row<0.5) {
				// Lift the lower ink as a single stroke right through
				// the short nose-side tip before it clears its old row.
				live_iris=max(live_iris,smoothstep(315.6,322.45,pixel.x)*smoothstep(0.014,0.066,b));
			}
		}
		if ((steep_l || swept_l) && row<0.5) {
			float inner_x=pixel.x-box.x-box.z;
			inner_hinge=smoothstep(-29.0,-15.0,inner_x)*(1.0-smoothstep(1.2,6.8,inner_x));
			inner_hinge*=smoothstep(0.069,0.298,b);
			live_iris=max(live_iris,inner_hinge);
		}
		// Capture the original rim while still at its registered y, before
		// it lifts clear of its own thickness. The fringe is handled below.
		float inner_rim=0.0;
		if (lifted_pair) {
			inner_rim=smoothstep(0.033,0.119,b)*(1.0-smoothstep(1.025,1.143,real_span));
			live_iris=max(live_iris,inner_rim);
		}
		float oblique_span=motion_socket==11.0 && row<0.5 ? smoothstep(426.0,433.0,pixel.x)*(1.0-smoothstep(439.0,446.0,pixel.x))*smoothstep(0.087,0.273,b) : 0.0;
		live_iris=max(live_iris,oblique_span);
		vec3 below=mix(held_open,move,max(live_iris,follow_line));
		move=mix(incoming,below,lash_lower);
		float pen_area=1.0-smoothstep(0.784,0.985,arc_u);
		float extent=mix(pen_area,1.0,smoothstep(0.348,0.445,b));
		if (tipped_pair) {
			float kedge=row<0.5 ? smoothstep(322.0,327.0,pixel.x)*(1.0-smoothstep(333.0,336.0,pixel.x)) :
				smoothstep(450.0,462.0,pixel.x)*(1.0-smoothstep(474.5,478.0,pixel.x));
			if (row<0.5) {
				kedge=max(kedge,smoothstep(265.3,268.15,pixel.x)*(1.0-smoothstep(277.1,288.6,pixel.x)));
			}
			extent=max(extent,kedge*smoothstep(0.02,0.120,b));
			if (row<0.5) {
				float near_k=smoothstep(315.6,322.45,pixel.x)*(1.0-smoothstep(333.0,335.8,pixel.x));
				extent=max(extent,near_k*smoothstep(0.014,0.066,b));
			}
		}
		extent=max(extent,max(inner_rim*lash_lower,oblique_span));
		if (low_side) {
			float temple_reach=smoothstep(-0.268,-0.176,q.x)*(1.0-smoothstep(0.166,0.277,q.x));
			extent=max(extent,temple_reach);
		}
		if (round_eye || side_eye || kaz_slope) {
			extent=max(extent,(1.0-smoothstep(1.004,1.123,real_span))*smoothstep(0.046,0.147,b));
		}
		move=mix(opened,move,max(extent,inner_hinge));
		// Once the photographed closed contour reaches this edge the
		// source and destination share exactly one aperture coverage.
		move=mix(move,single_front,smoothstep(0.399,0.445,b));
	}
	float mask=span*smoothstep(ceiling,ceiling+0.038*h,pixel.y)*(1.0-smoothstep(floor_y,floor_y+cheek_range*h,pixel.y));
	// The diagonal fringe and the free eyelash meet at a measured
	// corner. The host is preserved beyond the inked profile.
	if ((steep_l || front_c11) && b<0.678) {
		float lock_gate=smoothstep(0.052,0.162,b)*(1.0-smoothstep(0.370,0.541,b));
		if (row<0.5) {
			float inner_end=front_c11 ? 1.0 : smoothstep(1030.0,1037.3,pixel.x);
			float common_edge=1.0-smoothstep(1038.0,1047.2,pixel.x);
			if (front_c11) { lock_gate=smoothstep(0.015,0.067,b)*(1.0-smoothstep(0.447,0.571,b)); }
			mask*=mix(1.0,inner_end,lock_gate);
			move=mix(move,fixed_shut,lock_gate*common_edge);
		} else {
			float pin_support=smoothstep(1333.0,1339.8,pixel.x)*(1.0-smoothstep(1347.5,1354.0,pixel.x));
			float native_pin=smoothstep(0.052,0.162,b)*(1.0-smoothstep(0.466,0.678,b));
			float fixed_tip=steep_l ? 366.3-1.42*clamp(pixel.x-1341.5,-1.0,7.0) :
				343.82+1.77*clamp(pixel.x-1341.0,-1.0,7.0);
			float pin_below=1.0-smoothstep(fixed_tip-0.71,fixed_tip+1.35,pixel.y);
			float stationary_tail=smoothstep(front_c11 ? 1332.25 : 1341.3,front_c11 ? 1336.7 : 1344.5,pixel.x)*(1.0-smoothstep(1346.7,1349.0,pixel.x));
			// The real forelock ends near y343 at column 1341. Just
			// below is sclera, not a continuation of the foreground.
			if (front_c11) {
				stationary_tail*=1.0-smoothstep(0.352,0.443,b);
				pin_below=max(pin_below,smoothstep(1345.45,1347.16,pixel.x)*(1.0-smoothstep(362.3,365.2,pixel.y)));
			}
			pin_below=max(pin_below,stationary_tail*smoothstep(fixed_tip-0.8,fixed_tip+1.3,pixel.y));
			mask*=1.0-native_pin*pin_support*pin_below;
			float nascent=1.0-smoothstep(1224.7,1238.0,pixel.x);
			float below_fold=smoothstep(339.0,347.0,pixel.y);
			move=mix(move,fixed_shut,lock_gate*nascent*below_fold);
		}
	}
	// The C08X closed corner meets the hair on the same slope as the
	// original. Outside the aperture, keep the registered static fringe.
	if (front_c08 && row<0.5) {
		// Column 1011: the open lash ends at y394, and the closed
		// diagonal starts at y413. It must not be swept into that gap.
		float hair_zone=1.0-smoothstep(1014.7,1022.9,pixel.x);
		float tip_phase=smoothstep(0.016,0.044,b)*(1.0-smoothstep(0.360,0.455,b));
		float base_corner=389.2+1.16*clamp(pixel.x-985.0,-10.0,19.8);
		float junction=smoothstep(1004.6,1010.0,pixel.x);
		base_corner=mix(base_corner,396.2-1.51*(pixel.x-1011.0),junction);
		// Move the ink boundary itself, starting at the end of the
		// host's long temporal stroke. A whole-column transition leaves
		// a grey triangle in the brief interval before the line lifts.
		float host_dx=max(pixel.x-998.7,0.0);
		float born_end=447.3+0.029*host_dx*host_dx;
		born_end=min(born_end,455.6);
		float along_taper=smoothstep(0.018,0.090,b);
		float tip_at=mix(born_end,base_corner,along_taper);
		float diagonal_zone=hair_zone*smoothstep(tip_at-1.21,tip_at+0.96,pixel.y);
		float abutment=387.8+1.16*clamp(pixel.x-985.0,-10.0,21.5);
		float later_hair=(1.0-smoothstep(995.3,1007.1,pixel.x))*smoothstep(abutment-4.3,abutment+1.9,pixel.y);
		float closed_return=smoothstep(0.360,0.455,b)*(1.0-smoothstep(0.444,0.585,b));
		move=mix(move,fixed_shut,diagonal_zone*tip_phase+later_hair*closed_return);
		// The arched upper pen continues behind a diagonal lock. The
		// middle section has its own source limits and meets the main
		// eyelid tangentially. Keep the lock at the original address.
		float bridge_x=smoothstep(991.2,1002.5,pixel.x)*(1.0-smoothstep(1021.6,1034.8,pixel.x));
		float bridge_t=smoothstep(0.158,0.303,b)*(1.0-smoothstep(0.363,0.447,b));
		if (bridge_x*bridge_t>0.0) {
			float bend_x=pixel.x-1015.5;
			float ink_outer=359.95-0.712*bend_x+0.0177*bend_x*bend_x;
			float ink_depth=clamp(27.85-0.756*bend_x,17.95,39.37);
			float raised_y=378.22-0.172*bend_x-0.0036*bend_x*bend_x;
			raised_y-=9.18*(1.0-smoothstep(0.155,0.359,b));
			float stroke_width=17.12-0.076*bend_x;
			float under_tip=raised_y+stroke_width;
			float at_y=(pixel.y-raised_y)/stroke_width;
			float src_outer=ink_outer+clamp(at_y,0.0,1.0)*ink_depth;
			float from_host=smoothstep(ink_outer-1.27,ink_outer+0.81,pixel.y);
			float over_tip=1.0-smoothstep(under_tip-0.34,under_tip+1.15,pixel.y);
			float bridge_cover=from_host*over_tip*bridge_x*bridge_t;
			if (bridge_cover>0.0) {
				vec3 outer_stroke=texture(source,vec2(pixel.x,src_outer)/motion_size).rgb;
				vec3 pen_colour=mix(fixed_shut,outer_stroke,smoothstep(raised_y-0.63,raised_y+0.52,pixel.y));
				move=mix(move,pen_colour,bridge_cover);
			}
		}
		// The open eye extends beyond the folded brush. Trace that
		// curved end from the native lash until it reaches the diagonal,
		// without exposing the two closed-eye tips on the lower cheek.
		// Keep the oblique side lock at its registered native coordinate.
		float lateral_start=smoothstep(0.016,0.032,b)*(1.0-smoothstep(0.065,0.092,b));
		float arc_area=smoothstep(972.5,984.8,pixel.x)*(1.0-smoothstep(1018.5,1030.5,pixel.x));
		arc_area*=smoothstep(381.3,400.5,pixel.y)*(1.0-smoothstep(473.5,487.5,pixel.y));
		// Below the lock, the registered closed brush continues past
		// x1020. Show its complete taper at contact. While the open
		// corner is still raised, continue the native arc right up to
		// the diagonal and release from its far end across the column.
		float short_tail=smoothstep(0.065,0.092,b)*(1.0-smoothstep(0.196,0.337,b));
		short_tail*=smoothstep(994.0,999.1,pixel.x)*(1.0-smoothstep(1021.8,1029.0,pixel.x));
		if ((lateral_start+short_tail)*arc_area>0.0) {
			float host_turn=clamp(pixel.x-992.5,0.0,23.5);
			float host_stop=445.5+0.0247*host_turn*host_turn;
			float shared_stop=clamp(413.7+1.116*(pixel.x-1000.5),394.0,428.5);
			float sweep_dist=(host_stop-shared_stop)*smoothstep(0.029,0.093,b);
			float core_lift=sweep_dist*smoothstep(382.0,407.0,pixel.y);
			float near_hair=425.0+(pixel.x-971.3)/0.528;
			// The return segment is strictly increasing, with slope
			// at least 0.19, and cannot pass through the static fringe.
			float gap_lift=0.81*max(0.0,near_hair-1.32-pixel.y);
			float arc_src=pixel.y+min(core_lift,gap_lift);
			vec3 native_end=texture(source,vec2(pixel.x,arc_src)/motion_size).rgb;
			float strand_tail=shared_stop+0.91+max(0.0,pixel.x-1016.0)*0.51;
			float side_transfer=short_tail*smoothstep(strand_tail-0.65,strand_tail+1.02,pixel.y);
			move=mix(move,native_end,(lateral_start+side_transfer)*arc_area);
		}
	}
	if (front_c05 && row>0.5) {
		float fore_corner=smoothstep(0.084,0.235,b)*(1.0-smoothstep(0.397,0.554,b));
		// The open tip runs continuously through columns 1465..1480.
		// Leave the crease above the temple and its native taper in
		// place until the closed stroke overtakes the corner.
		float cap_pin=smoothstep(1458.5,1464.1,pixel.x)*(1.0-smoothstep(1479.6,1485.2,pixel.x));
		// Follow the real tip through x1464..1469. The lower edge of
		// this pen rises above a white sliver at the old eye opening.
		// Keep the brown tip and let the rest follow the live aperture.
		float cap_tail=318.28+1.44*(pixel.x-1460.5);
		cap_tail+=2.11*max(0.0,pixel.x-1464.45)+2.79*max(0.0,pixel.x-1467.12);
		float tail_cap=1.0-smoothstep(cap_tail-0.79,cap_tail+0.64,pixel.y);
		float dome_start=295.3+0.753*(pixel.x-1460.0);
		dome_start+=11.5*(1.0-smoothstep(1458.0,1469.8,pixel.x))*smoothstep(0.084,0.331,b);
		float tail_on=smoothstep(dome_start-0.6,dome_start+0.84,pixel.y);
		float free_fringe=smoothstep(1468.5,1470.05,pixel.x);
		cap_pin*=mix(tail_cap*tail_on,1.0,free_fringe);
		mask*=1.0-fore_corner*cap_pin;
	}
	if ((front_c05 || front_c08) && row>0.5) {
		// The long nasal barbs exist on the *closed* brush. The skin
		// underneath the open tip remains on the host until contact.
		float near_root=front_c05 ? 1307.5 : 1279.5;
		float nose_guard=1.0-smoothstep(near_root-0.2,near_root+6.3,pixel.x);
		float end_host=front_c05 ? 350.75+0.48*max(0.0,1299.0-pixel.x) : 344.5;
		float near_phase=smoothstep(0.059,0.202,b)*(1.0-smoothstep(0.359,0.538,b));
		mask*=1.0-near_phase*nose_guard*smoothstep(end_host-1.16,end_host+1.29,pixel.y);
	}
	// The temporal tip of C05X stops just before the common diagonal
	// hair. Its contour cannot continue down through the cheek.
	if (hiy_long && row<0.5 && abs(h-141.52)<0.08) {
		float fringe_corner=smoothstep(983.65,989.54,pixel.x);
		float shared_brow_y=391.92-0.4812*(pixel.x-968.0);
		float brow_edge=smoothstep(shared_brow_y+0.33,shared_brow_y+2.58,pixel.y);
		float spatial_gate=fringe_corner*mix(brow_edge,1.0,smoothstep(1016.0,1035.0,pixel.x));
		float corner_phase=smoothstep(0.026,0.132,b)*(1.0-smoothstep(0.384,0.521,b));
		mask*=mix(1.0,spatial_gate,corner_phase);
	}
	// Foreground strokes that really occupy both originals stay fixed.
	if (registered_hold>0.0 && pixel.y<registered_hold+0.8) {
		mask*=mix(1.0,smoothstep(registered_hold-0.48,registered_hold+0.80,pixel.y),registered_b);
	}
	// A coincident fringe segment is a separate foreground layer. Only
	// classify it when the source and donor agree as a neighbourhood.
	if (motion_asuka.x==0.0) {
		float same=length(fixed_shut-opened);
		vec2 dir=vec2(0.011*box.z,0.053*h);
		for (int i=-1;i<=1;i+=2) {
			vec2 over=pixel+dir*float(i);
			vec2 reference=(over*motion_closed_map.x+motion_closed_map.yz)/motion_closed_size;
			same+=length(texture(source,over/motion_size).rgb-texture(motion_closed,reference).rgb);
		}
		float fixed_edge=1.0-smoothstep(0.091,0.361,same);
		float natural=max(smoothstep(0.32,0.776,rad),max(1.0-smoothstep(0.061,0.292,q.y),smoothstep(0.77,1.046,q.y)));
		float dark=1.0-smoothstep(0.468,0.783,opened.r);
		float region=natural*fixed_edge*dark;
		if (tipped_pair && row<0.5) {
			// Two crossing lash contours coincide for a few pixels on the
			// nasal bend. Their shared colour is not a foreground strand.
			float crossing=smoothstep(324.6,327.4,pixel.x)*(1.0-smoothstep(332.0,334.1,pixel.x));
			crossing*=smoothstep(235.2,239.1,pixel.y)*(1.0-smoothstep(247.8,250.8,pixel.y));
			region*=1.0-crossing;
		}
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
	if (tipped_pair && row>0.5) {
		// The lower strand is stationary in both originals. Constrain
		// displacement above it without cutting off the true moving tip.
		float shared_lower=258.8-1.64*(pixel.x-468.5);
		float lash_space=smoothstep(459.0,466.6,pixel.x);
		float gap_top=max(234.7,shared_lower-10.4);
		float steady=smoothstep(gap_top-1.53,gap_top+0.47,pixel.y);
		steady*=1.0-smoothstep(0.391,0.668,b);
		mask*=1.0-lash_space*steady;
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
		float small_close=low_side ? smoothstep(0.352,0.546,b) : smoothstep(0.10,0.345,b);
		move=mix(move,shut,(1.0-smoothstep(-0.01,0.14,q.x))*small_close);
	}
	if (motion_socket==6.0 && row>0.5) {
		// Keep the original short vertical stress marks below the eye.
		mask*=1.0-smoothstep(1.002,1.032,q.y)*smoothstep(0.194,0.291,u);
	}
	if (motion_lock.y<0.0 && row<0.5) {
		float hair_x=motion_lock.x+motion_lock.y*(pixel.y-239.0);
		mask*=smoothstep(1.17,2.65,abs(pixel.x-hair_x));
	}
	// A closed drawing can carry the same glint higher than the open
	// cheek. Finish the lid at the last registered stroke, before either
	// glint, and use the moving face itself below that contour.
	if (row<0.5 && (fixed_small || fixed_short)) {
		float cheek_start=fixed_small ? 251.20-0.31*max(0.0,pixel.x-310.0) :
			435.20-0.305*max(0.0,pixel.x-1140.0);
		float cheek_side=fixed_small ? smoothstep(294.0,302.5,pixel.x) : smoothstep(1127.5,1138.0,pixel.x);
		mask*=1.0-cheek_side*smoothstep(cheek_start,cheek_start+0.090*h,pixel.y);
	}
	vec2 glint_stop=row<0.5 ? motion_cheek_floor.xy : motion_cheek_floor.zw;
	bool prelude_left=row<0.5 && motion_socket==38.0 && abs(motion_cheek.y-175.83)<0.025 && abs(motion_cheek.w-179.83)<0.025 &&
		(abs(motion_cheek.x-165.17)<0.025 || abs(motion_cheek.x-160.17)<0.025);
	if (prelude_left) { glint_stop=vec2(motion_cheek.x>162.0 ? 85.0 : 80.0,180.50); }
	if (glint_stop.y>0.0) {
		float end_ink=max(native_cut+0.19,old_bottom+0.13);
		// The registered donor places its highlight at the native cheek.
		// Keep the complete open pen covered during that registration.
		if (row>0.5 && motion_cheek.w>0.0 && abs(motion_cheek.y-glint_stop.y)<3.0) {
			end_ink=max(end_ink,min(motion_cheek.w-4.75,motion_cheek.y+0.062*h));
			glint_stop.y=motion_cheek.w;
		}
		if (row<0.5 && motion_socket==18.0 && glint_stop.y>530.0) {
			float end_dx=pixel.x-1066.0;
			end_ink=max(end_ink,521.1-0.03*end_dx*end_dx);
		}
		if (row<0.5 && motion_socket==28.0) {
			float end_dx=max(0.0,abs(pixel.x-1089.0)-9.0);
			end_ink=max(end_ink,527.7-0.004*end_dx*end_dx);
		}
		if (row>0.5 && motion_pen_window.x==1389.0 && motion_pen_window.y==101.0) {
			float end_dx=pixel.x-1420.0;
			end_ink=max(end_ink,519.9-0.006*end_dx*end_dx);
		}
		if (short_corner) {
			float old_tip=124.20-0.53*clamp(pixel.x-243.55,0.0,5.1);
			end_ink=max(end_ink,old_tip);
			glint_stop.y=129.30;
		}
		float end_crease=clamp(glint_stop.y-max(1.3,0.046*h),end_ink+0.84,end_ink+max(1.08,0.090*h));
		float side_reach=1.0-smoothstep(max(5.3,h*0.136),max(12.0,h*0.316),abs(pixel.x-glint_stop.x));
		if (prelude_left) {
			side_reach=1.0-smoothstep(2.05,4.05,abs(pixel.x-glint_stop.x));
		}
		mask*=1.0-side_reach*smoothstep(end_ink,end_crease,pixel.y);
	}
	if (row<0.5 && motion_socket==18.0 && motion_limit.y==3.0) {
		float nasal_x=smoothstep(1110.0,1130.0,pixel.x)*(1.0-smoothstep(1162.0,1170.0,pixel.x));
		float ink_exit=max(507.2-0.39*(pixel.x-1110.0),native_cut-travel_y+1.05);
		mask*=1.0-nasal_x*smoothstep(ink_exit-0.42,ink_exit+2.38,pixel.y);
	}
	if (high_left) {
		float upper_tip=smoothstep(302.0,306.2,pixel.x)*(1.0-smoothstep(309.0,313.0,pixel.x));
		float common_tip=smoothstep(280.7,283.4,pixel.y)*(1.0-smoothstep(292.0,295.1,pixel.y));
		mask*=1.0-upper_tip*common_tip;
	}
	if (gallery_fan) {
		// Both sides of these gaps are stationary hair, not an eyelash.
		float pre_limit=motion_socket==29.0 ? 1494.8 : 1485.9;
		float pre_gate=row<0.5 ? smoothstep(985.6,991.1,pixel.x) :
			1.0-smoothstep(pre_limit-0.64,pre_limit+1.09,pixel.x);
		mask*=pre_gate;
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
	return mix(opened,move,mask);
}

void fragment() {
	vec4 original = texture(TEXTURE,UV);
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
