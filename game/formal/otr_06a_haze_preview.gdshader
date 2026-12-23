shader_type canvas_item;
render_mode unshaded;
// The source op60 clock is also exposed by both hosts for inspection.
uniform float source_phase_index = 0.0;
uniform float source_strength_word : hint_range(0.0, 512.0) = 0.0;
uniform vec2 native_canvas = vec2(800.0, 600.0);
uniform sampler2D shifts : filter_nearest, repeat_disable;
varying vec4 vertex_tint;

void vertex() {
    vertex_tint = COLOR;
}

void fragment() {
    // ORETUBAR 497C7C/497D71 reads the same signed offset on both axes.
    // Edge columns retain the last valid sample when the source skips a write.
    vec2 source_uv = UV;
    if (source_phase_index >= 0.0 && source_strength_word > 0.0) {
        ivec2 pixel = clamp(ivec2(floor(UV * native_canvas)), ivec2(0), ivec2(799, 599));
        int band = pixel.x < 10 ? pixel.x : (pixel.x >= 790 ? pixel.x - 779 : 10);
        float offset = round(texelFetch(shifts, ivec2(band, pixel.y), 0).r * 255.0) - 16.0;
        source_uv += vec2(offset) / native_canvas;
    }
    COLOR = texture(TEXTURE, source_uv) * vertex_tint;
}
