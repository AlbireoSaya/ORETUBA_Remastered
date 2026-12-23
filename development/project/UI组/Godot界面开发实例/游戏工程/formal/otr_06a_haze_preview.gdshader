shader_type canvas_item;
render_mode unshaded;
uniform float source_phase_index = 0.0;
uniform float source_strength_word : hint_range(0.0, 512.0) = 0.0;
uniform vec2 native_canvas = vec2(800.0, 600.0);
// Original raw phase/strength clock and 16x16 source work lattice are
// retained; exact x86 raster table absent. Approximate continuous UV wave.
varying vec4 vertex_tint;
void vertex() { vertex_tint = COLOR; }
void fragment() {
    float phase = source_phase_index * 0.125;
    float amount = source_strength_word / 512.0;
    vec2 lattice = UV * 16.0;
    vec2 d = vec2(sin(lattice.y * 1.17 + phase) + 0.40 * cos(lattice.x * 0.37 - phase * 0.77),
                  cos(lattice.x * 1.03 - phase * 0.83) + 0.35 * sin(lattice.y * 0.42 + phase));
    vec2 sample_uv = clamp(UV + d * (8.0 * amount / native_canvas), vec2(0.001), vec2(0.999));
    COLOR = texture(TEXTURE, sample_uv) * vertex_tint;
}
