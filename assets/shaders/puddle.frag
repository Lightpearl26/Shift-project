#version 460
// A puddle seen from the side: it shows, upside down, what is above it. The drops that fall in it
// send rings, seen flat as the water is.
#include "pyvkgame.glsl"

layout(location = 0) in vec2 v_uv;
layout(location = 0) out vec4 out_color;
layout(push_constant) uniform Push {
    uint source;         // filled in by PyVkGame: the picture without the water
    uint sampler_index;  // filled in by PyVkGame
    vec2 source_size;    // filled in by PyVkGame
    vec4 rect;           // px of the picture: left, top, width, height
    float zoom;
    float clock;         // s
    vec4 drops;          // px of the level from the left: where they fall; then the age of the last three, s
} pc;

const vec3 DEEP = vec3(0.004, 0.012, 0.022), SHINE = vec3(0.16, 0.30, 0.34);
const float PIXEL = 2.0, FLAT = 5.0, HIGH = 2.0;        // px; how flat it is seen; px shown by one px of water
const float SPEED = 70.0, LIFE = 2.4;                   // px / s, s

float ring(vec2 away, float age) {
    if (age < 0.0 || age > LIFE)
        return 0.0;
    float left = 1.0 - age / LIFE, wave = (length(away) - age * SPEED) / 9.0;
    return sin(wave * 3.0) * exp(-wave * wave) * left * left;
}

void main() {
    vec2 size = pc.rect.zw / pc.zoom;
    vec2 here = floor((v_uv * pc.source_size - pc.rect.xy) / pc.zoom / PIXEL) * PIXEL;
    if (here.x < 0.0 || here.y < 0.0 || here.x >= size.x || here.y >= size.y)
        discard;
    float side = abs(here.x + 0.5 * PIXEL - size.x * 0.5) / (size.x * 0.5);
    if (here.y >= size.y * sqrt(1.0 - pow(side, 6.0)))  // the bottom goes up at both ends
        discard;
    vec2 away = vec2(here.x - pc.drops.x, (here.y - size.y * 0.4) * FLAT);
    float rings = ring(away, pc.drops.y) + ring(away, pc.drops.z) + ring(away, pc.drops.w);
    float deep = here.y / size.y;
    float calm = sin(here.y * 0.9 - pc.clock * 1.7 + here.x * 0.02) * (0.4 + 1.8 * deep);
    vec2 shown = pc.rect.xy + vec2(here.x + calm + rings * 9.0, -(here.y + 1.0) * HIGH + rings * 6.0) * pc.zoom;
    vec3 color = mix(DEEP, pvk_sample(pc.source, pc.sampler_index, shown / pc.source_size).rgb, 0.9 - 0.4 * deep);
    color += SHINE * max(rings, 0.0) * 0.55;
    if (here.y < PIXEL)                                 // the edge of the water
        color += SHINE * 0.4;
    out_color = vec4(color, 1.0);
}
