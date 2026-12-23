#version 460
// What a picture sends back of the light that falls on it: all for the dark stones, little for what
// is already bright, which would be burnt.
#include "pyvkgame.glsl"

layout(location = 0) in vec2 v_uv;
layout(location = 0) out vec4 out_color;
layout(push_constant) uniform Push {
    uint source;         // filled in by PyVkGame
    uint sampler_index;  // filled in by PyVkGame
    float gain;          // how much brighter a dark place in full light is
} pc;

void main() {
    vec3 color = pvk_sample(pc.source, pc.sampler_index, v_uv).rgb;
    float left = 1.0 - clamp(max(color.r, max(color.g, color.b)), 0.0, 1.0);
    out_color = vec4(color * left * left * left * pc.gain, 1.0);
}
