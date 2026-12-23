shader_type canvas_item;
render_mode unshaded;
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
// cg_pulse encodes the approved interior centre, inverse squared
// radius and signed lift in sheet units. The one-ring mesh footprint
// has been subtracted from every approved region. No adjacent actors
// can contribute to the same triangle. The eye passes use unchanged UV.
void vertex() {
    vec2 p = cg_sheet.xy + UV * cg_sheet.zw;
    vec2 motion = vec2(0.0);
    for (int i=0; i<cg_cast_size; i++) {
        vec4 core = cg_pulse[i];
        vec2 q = p - core.xy;
        float falloff = 1.0 - dot(q,q)*core.z;
        if (core.z>0.0 && falloff>0.0) {
            vec2 axis = cg_gesture[i].xy / cg_sheet.zw;
            vec2 projected = (CANVAS_MATRIX * (MODEL_MATRIX * vec4(axis,0.0,0.0))).xy;
            float limit = min(1.0, 2.2 / max(length(projected),0.001));
            motion = axis * (core.w * limit * falloff * falloff * falloff);
            break;
        }
    }
    VERTEX += motion;
    cg_affected = min(1.0,length(motion*cg_sheet.zw)*10.0);
}

void fragment() { COLOR = texture(TEXTURE,UV); }
