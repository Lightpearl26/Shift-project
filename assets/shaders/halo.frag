#version 460
// The halo of a body that shines: soft, a little alive, added over the picture.
#include "pyvkgame.glsl"

layout(location = 0) in vec2 v_uv;
layout(location = 0) out vec4 out_color;
layout(push_constant) uniform Push {
    uint source;         // filled in by PyVkGame, not read
    uint sampler_index;  // filled in by PyVkGame
    vec2 resolution;     // filled in by PyVkGame: px of the picture
    vec2 middle;         // px of the picture
    float reach;         // px of the picture
    float zoom;
    float clock;         // s
    vec4 color;          // linear
} pc;

void main() {
    vec2 away = floor((v_uv * pc.resolution - pc.middle) / pc.zoom) + 0.5;      // in px of the level
    float turn = atan(away.y, away.x);
    float edge = 1.0 + 0.05 * sin(turn * 3.0 + pc.clock * 1.3) + 0.04 * sin(turn * 5.0 - pc.clock * 1.9);
    float left = 1.0 - length(away) * pc.zoom / (pc.reach * edge);
    if (left <= 0.0)
        discard;
    out_color = vec4(pc.color.rgb * left * left, 1.0);
}
