shader_type spatial;
render_mode cull_disabled;
#include "res://Serpent.gdshaderinc"
// Inside of the mouth: wet mucosa, gums, teeth, tongue, a muscular gullet that fades to black.
uniform float wet_light = 1.0;
varying vec3 local;
varying float part;
varying float along;

float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7)))*43758.5453); }
float noise(vec2 p){
    vec2 i = floor(p), f = fract(p);
    vec2 u = f*f*(3.0 - 2.0*f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}

void vertex(){
    vec3 q = VERTEX;
    local = q;
    part = COLOR.g;
    along = COLOR.b;
    float w = COLOR.r;
    if(part > 0.7 && part < 0.9){
        // Peristalsis: a contracting ring follows the swallow; the gullet widens before a strike.
        vec3 radial = CUSTOM0.xyz;
        float r = CUSTOM0.w;
        float squeeze = gulp(q.x);
        float ahead = gulp(q.x - 0.09);
        float front = 1.0 - smoothstep(-0.3, 0.05, q.x);
        q += radial*r*(-0.45*squeeze + 0.25*ahead + 0.32*throat_open*front + 0.05*breath*front);
    } else if(part > 0.55 && part < 0.65){
        // The tongue draws back and arches while swallowing.
        float s = smoothstep(0.0, 0.25, swallow)*(1.0 - smoothstep(0.55, 0.9, swallow));
        q.x += 0.025*s*along;
        q.y += 0.012*s*sin(along*3.1416);
        q.y += 0.003*sin(clock*2.1 + q.x*40.0);
    } else if(part > 0.95){
        // Saliva sags as the jaw opens.
        float open = clamp(gape, 0.0, 1.2);
        q.y -= 0.06*open*sin(along*3.1416);
        q.x += 0.03*open*sin(along*3.1416);
        q.z += 0.006*sin(clock*1.3 + q.x*50.0)*sin(along*3.1416);
    }
    VERTEX = serpent(q, w, NORMAL, TANGENT, BINORMAL);
}

void fragment(){
    vec2 nq = local.xz*vec2(90.0, 120.0) + local.y*40.0;
    float n = noise(nq);
    float n2 = noise(nq*3.7 + 7.0);
    // Depth into the mouth: 0 at the lips, 1 deep in the gullet.
    float depth = smoothstep(-0.62, 0.3, local.x);
    vec3 col;
    float rough = 0.2;
    float spec = 0.8;
    if(part < 0.1){
        col = mix(vec3(0.30, 0.055, 0.06), vec3(0.48, 0.14, 0.13), n);
        col *= 0.85 + 0.3*n2;
        // Fine dark veins in the mucosa.
        col *= 1.0 - 0.35*(1.0 - smoothstep(0.0, 0.06, abs(noise(nq*0.6) - 0.5)));
        rough = 0.14 + 0.12*n2;
    } else if(part < 0.3){
        col = mix(vec3(0.36, 0.06, 0.08), vec3(0.22, 0.03, 0.05), n);
        rough = 0.22;
    } else if(part < 0.5){
        col = mix(vec3(0.62, 0.55, 0.40), vec3(0.86, 0.84, 0.74), along);
        col = mix(col, vec3(0.55, 0.64, 0.6), smoothstep(0.8, 1.0, along)*0.5);
        col *= 0.85 + 0.2*n;
        rough = 0.28 - 0.12*along;
        spec = 0.6;
    } else if(part < 0.7){
        float papillae = smoothstep(0.55, 0.8, noise(local.xz*vec2(420.0, 420.0)));
        col = mix(vec3(0.42, 0.12, 0.12), vec3(0.58, 0.24, 0.2), papillae);
        rough = 0.35 - 0.15*papillae;
    } else if(part < 0.9){
        // Muscular folds: brighter ridges, dark creases, swallowed light.
        float ridge = 0.5 + 0.5*sin(atan(local.y - 0.03, local.z)*8.0 + local.x*6.0);
        col = mix(vec3(0.16, 0.02, 0.03), vec3(0.46, 0.11, 0.1), ridge*(0.7 + 0.3*n));
        rough = 0.12 + 0.1*(1.0 - ridge);
    } else {
        col = vec3(0.16, 0.15, 0.13);
        rough = 0.04;
        spec = 1.0;
    }
    float dark = mix(1.0, 0.015, pow(depth, 1.6));
    if(part > 0.7 && part < 0.9) dark = mix(1.0, 0.0, smoothstep(-0.42, 0.18, local.x));
    ALBEDO = col*dark;
    ROUGHNESS = rough;
    SPECULAR = spec*mix(1.0, 0.25, depth)*wet_light;
    float sheen = pow(1.0 - clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0), 3.0);
    RIM = 0.25*sheen*dark;
    RIM_TINT = 0.6;
    BACKLIGHT = vec3(0.25, 0.04, 0.03)*dark*step(part, 0.7);
    // A faint wet glint so the throat reads in the dark sea.
    EMISSION = vec3(0.012, 0.003, 0.003)*dark;
}
