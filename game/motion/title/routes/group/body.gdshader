shader_type canvas_item;
render_mode unshaded;

// Shoulder, neck, elbow and weight. Head X/Y, expression and reaction.
// The four sets of controls share one continuous mesh, including contacts.
uniform vec4 breath[4];
uniform vec4 head[4];
uniform float clock_s;
uniform float gust;
uniform float hair_gain;
uniform float cloth_gain;
uniform float wing_glow;
uniform bool wire;
uniform sampler2D painting : source_color, filter_linear, repeat_disable;
varying vec2 paper;
varying vec2 motion;
varying float sheen;

float oval(vec2 p, vec2 centre, vec2 radii, float core) {
    vec2 d = (p - centre) / radii;
    return 1.0 - smoothstep(core, 1.0, length(d));
}

float stroke(vec2 p, vec2 from, vec2 to, vec2 radius) {
    vec2 v = to - from;
    vec2 d = p - from;
    float u = clamp(dot(d, v) / dot(v, v), 0.0, 1.0);
    return 1.0 - smoothstep(radius.x, radius.y, length(d - v * u));
}

float fan(vec2 p, vec2 root, vec2 tip, float width) {
    vec2 axis = tip - root;
    float u = clamp(dot(p - root, axis) / dot(axis, axis), 0.0, 1.0);
    float distance_to_axis = length(p - root - axis * u);
    float reach = smoothstep(0.0, 0.94, u);
    return reach * (1.0 - smoothstep(0.22 * width, width, distance_to_axis));
}

vec2 pose(vec2 p, vec4 b, vec4 h, vec2 anchor, float neck, float shoulder, float sleeve,
          float sign_x, float scale, float width) {
    // The face turns as a rigid unit about the base of the neck. The collar
    // bridges the delayed head lift and the leading shoulder expansion.
    float sway = b.w;
    float angle = 0.0208 * h.x + 0.0053 * h.y - 0.0067 * sway + 0.0019 * b.y;
    vec2 a = p - anchor;
    vec2 rotation = (cos(angle) - 1.0) * a + sin(angle) * vec2(-a.y, a.x);
    vec2 turn = vec2(1.68 * h.x + 0.25 * h.y, 1.72 * h.y + 0.30 * h.x);
    vec2 face = vec2(sign_x * 0.54, -1.91) * b.y + vec2(1.48, 0.58 * sign_x) * sway;
    float reach = clamp(a.x / width, -1.0, 1.0);
    vec2 lift = vec2(0.93 * reach + 0.32 * sign_x, -2.37 + 0.28 * sign_x * reach);
    float delayed = mix(b.x, b.z, sleeve);
    vec2 front = lift * delayed + vec2(1.26, 0.54 * sign_x) * sway;
    // Reduce displacement in the sleeve toward the wrist without moving
    // the rail. The robe settles slightly later than the shoulder.
    front *= 1.0 - 0.34 * sleeve;
    return scale * ((rotation + turn + face) * neck + front * shoulder * (1.0 - neck));
}

vec2 wing(float weight, float side, float lag, vec4 b, float k) {
    float ripple = sin(1.21 * clock_s - lag) + 0.35 * cos(2.01 * clock_s - lag * 1.6);
    float roll = 0.41 * ripple + b.y * 0.46 + gust * (0.88 + 0.13 * ripple);
    vec2 tip = vec2(side * (0.53 * roll + 0.23 * b.z) + 0.76 * gust, -2.30 * roll);
    return tip * (weight * cloth_gain * k);
}

vec2 strand(float weight, float lag, float lift) {
    float travel = sin(1.91 * clock_s - lag) + 0.31 * sin(3.22 * clock_s - 1.87 * lag);
    return vec2(2.53 + 0.89 * travel, lift * (0.65 + 0.54 * travel)) * (weight * hair_gain * gust);
}

// A single warm or cool texel is not a joint. Smooth the support on the
// same four-pixel lattice as the mesh so a strand's internal highlights and
// adjacent feathers never pull neighbouring vertices in opposite directions.
vec2 surface_weights(vec2 uv) {
    vec2 weights = vec2(0.0);
    for (int j = -2; j <= 2; ++j) {
        float wy = 3.0 - abs(float(j));
        for (int i = -2; i <= 2; ++i) {
            float wx = 3.0 - abs(float(i));
            vec2 d = vec2(float(i), float(j)) / vec2(200.0, 150.0);
            vec3 local = textureLod(painting, uv + d, 0.0).rgb;
            float cool = 1.0 - smoothstep(0.008, 0.151, local.r - local.b);
            float light = smoothstep(0.67, 0.92, local.b) * cool;
            float stone = smoothstep(0.071, 0.156, local.r - local.b) * smoothstep(0.33, 0.64, local.r);
            weights += vec2(light, stone) * (wx * wy);
        }
    }
    return weights / 81.0;
}

void vertex() {
    vec2 p = VERTEX;
    paper = p;
    float x = p.x;
    float y = p.y;
    vec2 delta = vec2(0.0);
    sheen = 0.0;
    // The long diagonal, its vertical posts, and the two hands on top of
    // the rail remain at rest. Fade out before the first row of rail ink.
    float rail = smoothstep(5.0, 35.0, 573.0 - 0.427 * x - y);
    float hands = max(stroke(p, vec2(362.0, 411.0), vec2(410.0, 397.0), vec2(19.5, 38.0)),
                      stroke(p, vec2(514.0, 350.0), vec2(548.0, 333.0), vec2(17.0, 37.0)));
    float clasp = oval(p, vec2(439.0, 293.0), vec2(43.0, 35.0), 0.63);
    float pin = rail * (1.0 - max(hands, clasp));
    pin *= smoothstep(0.0, 18.0, min(min(x, 800.0 - x), y));
    if (pin > 0.0) {
        vec2 weights = surface_weights(UV);
        float stone = weights.y;
        float free_wing = 0.32 + 0.68 * weights.x;
        // Upper centre. Tie the two loops of the white bow to the skull.
        if (x > 309.0 && x < 606.0 && y < 325.0) {
            vec4 b = breath[0];
            float face = oval(p, vec2(484.0, 115.5), vec2(77.0, 84.0), 0.72);
            float bow = stroke(p, vec2(409.0, 60.0), vec2(462.0, 51.0), vec2(19.0, 47.0));
            float tail = stroke(p, vec2(431.0, 77.0), vec2(397.0, 157.0), vec2(8.0, 29.0));
            float neck = max(max(bow, tail), face) * (1.0 - smoothstep(140.0, 191.0, y));
            neck = max(neck, oval(p, vec2(483.0, 128.0), vec2(64.0, 52.0), 0.81));
            float coat = oval(p, vec2(472.0, 208.0), vec2(72.0, 106.0), 0.70);
            float arm = stroke(p, vec2(461.0, 190.0), vec2(428.0, 265.0), vec2(16.0, 33.0));
            float sleeve = smoothstep(207.0, 273.0, y);
            float support = max(arm, coat) * (1.0 - smoothstep(241.0, 303.0, y));
            float border = 1.0 - 0.82 * stone * (1.0 - smoothstep(0.48, 0.79, max(neck, support)));
            delta += border * pose(p, b, head[0], vec2(477.0, 161.0), neck, support, sleeve, -1.0, 1.0, 47.0);
            float back = 1.0 - max(neck, support);
            float l = fan(p, vec2(451.0, 158.0), vec2(356.0, 211.0), 65.0);
            float r = fan(p, vec2(511.0, 168.0), vec2(566.0, 217.0), 48.0);
            float fm = free_wing * back * (1.0 - smoothstep(212.0, 248.0, y));
            fm *= smoothstep(309.0, 341.0, x) * (1.0 - smoothstep(568.0, 606.0, x));
            delta += fm * (wing(l, -1.0, 0.64 + 0.012 * y, b, 1.16) + wing(r, 1.0, 1.39 + 0.01 * y, b, 0.94));
            sheen += (l + r) * fm;
            delta += strand(tail * smoothstep(74.0, 167.0, y), 0.029 * y, -0.84);
            float ends = stroke(p, vec2(440.0, 125.0), vec2(431.0, 175.0), vec2(3.5, 18.0));
            ends += stroke(p, vec2(531.0, 114.0), vec2(508.0, 171.0), vec2(4.0, 15.0));
            delta += strand(0.65 * ends * smoothstep(123.0, 174.0, y), 0.044 * y, 0.57);
        }
        // Left, dark hair and blue bow. The hand under her chin travels
        // with the collar. Keep the overlapping white foreground wing free.
        if (x < 323.0 && y < 383.0) {
            vec4 b = breath[1];
            float face = oval(p, vec2(157.0, 170.5), vec2(78.0, 82.0), 0.74);
            float bow = oval(p, vec2(206.0, 140.0), vec2(49.0, 65.0), 0.62);
            float neck = max(face, bow) * (1.0 - smoothstep(198.0, 244.0, y));
            neck = max(neck, 0.47 * oval(p, vec2(166.0, 229.0), vec2(23.0, 37.0), 0.65));
            float chest = oval(p, vec2(166.0, 245.0), vec2(75.0, 83.0), 0.73);
            float shoulder = chest * (1.0 - smoothstep(258.0, 303.0, y));
            float sleeve = smoothstep(239.0, 293.0, y);
            float border = 1.0 - 0.87 * stone * (1.0 - smoothstep(0.41, 0.77, max(neck, shoulder)));
            delta += border * pose(p, b, head[1], vec2(165.0, 211.0), neck, shoulder, sleeve, 1.0, 0.93, 55.0);
            float l = fan(p, vec2(120.0, 213.0), vec2(34.0, 282.0), 73.0);
            float r = fan(p, vec2(216.0, 195.0), vec2(279.0, 239.0), 58.0);
            float fm = (1.0 - max(neck, shoulder)) * free_wing * (1.0 - smoothstep(259.0, 312.0, y + 0.22 * (x - 90.0)));
            delta += fm * (wing(l, -1.0, 2.7 + 0.021 * y, b, 1.22) + wing(r, 1.0, 2.11 + 0.018 * x, b, 0.86));
            sheen += (l + r) * fm;
            float ends = stroke(p, vec2(110.0, 171.0), vec2(128.0, 231.0), vec2(6.0, 26.0));
            ends += stroke(p, vec2(204.0, 147.0), vec2(225.0, 177.0), vec2(3.0, 23.0));
            delta += strand(0.67 * ends * smoothstep(140.0, 217.0, y), 0.032 * y, -1.41);
        }
        // Right. Hold the low sleeve cuff against the iron bar.
        if (x > 508.0 && y < 367.0) {
            vec4 b = breath[2];
            float neck = oval(p, vec2(634.0, 175.0), vec2(81.0, 87.0), 0.69);
            float tail = stroke(p, vec2(591.0, 156.0), vec2(575.0, 234.0), vec2(6.0, 25.0));
            neck = max(neck, 0.83 * tail) * (1.0 - smoothstep(207.0, 256.0, y));
            float chest = oval(p, vec2(623.0, 272.0), vec2(75.0, 88.0), 0.68);
            float arm = stroke(p, vec2(604.0, 265.0), vec2(571.0, 318.0), vec2(14.0, 36.0));
            float shoulder = max(chest, arm);
            float sleeve = smoothstep(239.0, 321.0, y);
            float border = 1.0 - 0.88 * stone * (1.0 - smoothstep(0.41, 0.78, max(neck, shoulder)));
            delta += border * pose(p, b, head[2], vec2(623.0, 220.0), neck, shoulder, sleeve, -1.0, 0.97, 51.0);
            float l = fan(p, vec2(617.0, 237.0), vec2(550.0, 246.0), 44.0);
            float r = fan(p, vec2(657.0, 225.0), vec2(778.0, 205.0), 90.0);
            float fm = (1.0 - max(shoulder, neck)) * free_wing * smoothstep(508.0, 542.0, x);
            delta += fm * (wing(l, -1.0, 5.1 + 0.014 * x, b, 0.70) + wing(r, 1.0, 3.68 + 0.017 * x, b, 1.28));
            sheen += (l + r) * fm;
            float ends = tail + stroke(p, vec2(683.0, 173.0), vec2(677.0, 222.0), vec2(4.0, 22.0));
            delta += strand(ends * smoothstep(161.0, 235.0, y), 1.74 + 0.021 * y, -0.77);
        }
        // Foreground. Widen the near shoulder, then transmit that movement
        // down the bent arm while the actual fingertips stay registered.
        if (x < 479.0 && y > 213.0) {
            vec4 b = breath[3];
            float neck = oval(p, vec2(310.0, 319.0), vec2(94.0, 92.0), 0.74);
            neck *= 1.0 - smoothstep(348.0, 398.0, y);
            float chest = oval(p, vec2(289.0, 396.0), vec2(105.0, 73.0), 0.67);
            float sleeve = smoothstep(370.0, 428.0, y);
            float arm = stroke(p, vec2(350.0, 370.0), vec2(391.0, 401.0), vec2(12.0, 31.0));
            float shoulder = max(chest, arm);
            float border = 1.0 - 0.86 * stone * (1.0 - smoothstep(0.41, 0.75, max(neck, shoulder)));
            delta += border * pose(p, b, head[3], vec2(316.0, 358.0), neck, shoulder, sleeve, 1.0, 1.02, 69.0);
            float l = fan(p, vec2(259.0, 365.0), vec2(96.0, 353.0), 78.0);
            float r = fan(p, vec2(353.0, 345.0), vec2(431.0, 356.0), 68.0);
            float fm = (1.0 - max(neck, shoulder)) * free_wing * smoothstep(267.0, 307.0, y);
            fm *= 1.0 - smoothstep(437.0, 479.0, x);
            delta += fm * (wing(l, -1.0, 2.9 + 0.02 * x, b, 1.39) + wing(r, 1.0, 1.02 + 0.012 * y, b, 0.93));
            sheen += (l + r) * fm;
            float a = stroke(p, vec2(243.0, 293.0), vec2(207.0, 362.0), vec2(13.0, 35.0));
            float c = stroke(p, vec2(208.0, 360.0), vec2(122.0, 405.0), vec2(12.0, 39.0));
            float d = stroke(p, vec2(122.0, 405.0), vec2(76.0, 445.0), vec2(11.0, 34.0));
            float e = stroke(p, vec2(76.0, 445.0), vec2(61.0, 488.0), vec2(9.0, 31.0));
            float hair = max(max(a, d), max(c, e)) * smoothstep(278.0, 427.0, y);
            hair *= 1.0 - smoothstep(470.0, 514.0, y);
            float locks = 1.0 - 0.36 * stone;
            delta += strand(hair * locks * 0.94, 1.14 + 0.025 * y, -1.59);
            float low = stroke(p, vec2(211.0, 406.0), vec2(97.0, 503.0), vec2(13.0, 35.0));
            low *= (1.0 - 0.64 * hair) * smoothstep(379.0, 511.0, y);
            delta += strand(low * locks * 0.91, 3.72 + 0.019 * y, -2.21);
            float side = stroke(p, vec2(365.0, 299.0), vec2(379.0, 368.0), vec2(6.0, 22.0));
            delta += strand(0.69 * side * smoothstep(303.0, 364.0, y), 1.96 + 0.019 * y, -1.64);
        }
    }
    motion = delta * pin;
    sheen *= pin;
    VERTEX += motion;
}

void fragment() {
    vec4 art = texture(TEXTURE, UV);
    float spark = 0.5 + 0.5 * sin(1.07 * clock_s - dot(paper, vec2(0.028, 0.016)));
    art.rgb += vec3(0.032, 0.024, 0.011) * wing_glow * sheen * spark;
    if (wire) {
        vec2 line = abs(fract(paper / 12.0 + 0.5) - 0.5);
        float ink = 1.0 - smoothstep(0.006, 0.037, min(line.x, line.y));
        vec3 tint = mix(vec3(0.97, 0.48, 0.19), vec3(0.0, 0.83, 0.79), smoothstep(0.01, 0.75, length(motion)));
        art.rgb = mix(art.rgb, tint, 0.59 * ink);
    }
    COLOR = art;
}
