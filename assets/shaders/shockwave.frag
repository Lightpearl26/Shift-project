#version 460
// The impulse of Sora: a wave that runs from its centre bends what is behind it, parts the colours
// and leaves a little light. Away from the wave, the picture is untouched.
#include "pyvkgame.glsl"

layout(location = 0) in vec2 v_uv;
layout(location = 0) out vec4 out_color;
layout(push_constant) uniform Push {
    uint source;         // filled in by PyVkGame
    uint sampler_index;  // filled in by PyVkGame
    vec2 source_size;    // filled in by PyVkGame
    vec2 center;         // px of the picture
    float radius;        // px: where the wave is now
    float width;         // px: how thick it is
    float bend;          // px: how far it moves the picture, at most
    float light;         // of its crest, from 0 to 1
} pc;

const vec3 LIGHT = vec3(0.03, 0.22, 0.18);

vec3 taken(vec2 place) {
    return pvk_sample(pc.source, pc.sampler_index, place / pc.source_size).rgb;
}

void main() {
    vec2 here = v_uv * pc.source_size, away = here - pc.center;
    float far = length(away), wave = (far - pc.radius) / max(pc.width, 1.0);
    float crest = exp(-wave * wave * 4.0);
    if (crest < 0.004 || far < 0.5) {
        out_color = vec4(taken(here), 1.0);
        return;
    }
    vec2 push = away / far * crest * pc.bend;
    vec3 color = vec3(taken(here - push * 1.25).r, taken(here - push).g, taken(here - push * 0.75).b);
    out_color = vec4(color + LIGHT * crest * crest * pc.light, 1.0);
}
