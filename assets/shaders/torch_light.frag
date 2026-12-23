#version 460
// The light of a torch, on a small map of the level: from each place, rays run to the flame. A wall
// stops them little by little, so that its face is lit; a body leaves a shadow behind it.
#include "pyvkgame.glsl"

layout(location = 0) in vec2 v_uv;
layout(location = 0) out vec4 out_color;
layout(push_constant) uniform Push {
    uint source;         // filled in by PyVkGame: red where a wall is, green where a body is, blue where one shines
    uint sampler_index;  // filled in by PyVkGame
    vec2 source_size;    // filled in by PyVkGame
    vec2 flame;          // cells of the map
    float reach;         // cells
    float cell;          // px of the level
    vec4 color;          // linear; a: how dark the shadow of a body is
    vec4 veil;           // what the light becomes behind a body that shines; a: how much
} pc;

const int RAYS = 6;
const float WALL = 15.0, BODY = 18.0, FLAME = 9.0;      // px: what stops a ray, and the size of the flame

vec3 at(vec2 place) {
    return pvk_sample(pc.source, pc.sampler_index, (floor(place) + 0.5) / pc.source_size).rgb;
}

vec2 ray(vec2 here, vec2 flame) {
    vec2 way = flame - here;
    int steps = int(ceil(length(way)));
    way /= float(max(steps, 1));
    float wall = 0.0, body = 0.0, shine = 0.0;
    bool own = at(here).g > 0.5;                        // a body does not shade itself
    for (int i = 0; i < steps; i++) {
        vec3 met = at(here + way * float(i));
        wall += met.r;
        own = own && met.g > 0.5;
        body += own ? 0.0 : met.g;
        shine += met.b;
    }
    wall *= pc.cell / WALL;
    float left = exp(-wall * wall) * (1.0 - pc.color.a * smoothstep(0.0, BODY / pc.cell, body));
    return left * vec2(1.0, pc.veil.a * smoothstep(0.0, BODY / pc.cell, shine));
}

void main() {
    vec2 here = floor(v_uv * pc.source_size) + 0.5;
    float far = length(here - pc.flame) / pc.reach;
    out_color = vec4(0.0, 0.0, 0.0, 1.0);
    if (far >= 1.0)
        return;
    vec2 seen = vec2(0.0);                              // all of it, and what went through a body that shines
    for (int i = 0; i < RAYS; i++) {
        float turn = 6.2832 * (float(i) + 0.5) / float(RAYS);
        seen += ray(here, pc.flame + vec2(cos(turn), sin(turn)) * FLAME / pc.cell);
    }
    float left = 1.0 - far * far;
    float grain = fract(sin(dot(here, vec2(12.9898, 78.233))) * 43758.5453) - 0.5;      // no bands where it is faint
    vec3 color = (pc.color.rgb * (seen.x - seen.y) + pc.veil.rgb * seen.y) / float(RAYS);
    out_color.rgb = color * left * left / (1.0 + 7.0 * far * far) + grain / 255.0;
}
