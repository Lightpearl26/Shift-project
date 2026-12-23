#version 460
// Shift post-process: luminosity, contrast, gamma and colorblind simulation.
// Ported from the former OpenGL shader; the maths runs on sRGB values as it did there.
#include "pyvkgame.glsl"

layout(location = 0) in vec2 v_uv;
layout(location = 0) out vec4 out_color;
layout(push_constant) uniform Push {
    uint source;         // filled in by PyVkGame
    uint sampler_index;  // filled in by PyVkGame
    float luminosity;
    float contrast;
    float gamma;
    int colorblind_mode; // 0 none, 1 protanopia, 2 deuteranopia, 3 tritanopia
} pc;

vec3 to_srgb(vec3 c) {
    return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
}

vec3 to_linear(vec3 c) {
    return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(0.04045, c));
}

void main() {
    vec4 texel = pvk_sample(pc.source, pc.sampler_index, v_uv);
    vec3 c = to_srgb(texel.rgb) * pc.luminosity;
    c = (c - 0.5) * pc.contrast + 0.5;
    c = pow(clamp(c, 0.0, 1.0), vec3(1.0 / max(pc.gamma, 0.001)));
    if (pc.colorblind_mode == 1) { c.r *= 0.567; c.g += 0.433 * c.r; }
    else if (pc.colorblind_mode == 2) { c.g *= 0.625; c.b += 0.375 * c.g; }
    else if (pc.colorblind_mode == 3) { c.b *= 0.95; }
    out_color = vec4(to_linear(clamp(c, 0.0, 1.0)), texel.a);
}
