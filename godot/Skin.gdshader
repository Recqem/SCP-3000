shader_type spatial;
render_mode cull_disabled;
#include "res://Serpent.gdshaderinc"
uniform sampler2D hide_map : source_color, filter_linear_mipmap;
uniform sampler2D bumps : hint_normal, filter_linear_mipmap;
uniform sampler2D rough_map : filter_linear_mipmap;
uniform float alert;
uniform float lid = 0.0;
uniform vec2 gaze = vec2(0.0);
// Y-909 deposits: xyz in rest-pose model space, w = what is left (0..1). reveal: scanned.
uniform vec4 ore[5];
uniform float reveal = 0.0;
uniform float drill_spot = -1.0;
uniform float wound = 0.0;
varying vec3 local;
varying vec3 local_n;

void vertex(){
    vec3 q = VERTEX;
    local = q;
    local_n = NORMAL;
    float mask = jaw_mask(q);
    // Throat pouch: slow breathing, swells wide before a strike.
    float throat = smoothstep(-0.36, -0.27, q.x)*(1.0 - smoothstep(-0.2, -0.1, q.x));
    q.z *= 1.0 + (0.045*breath + 0.07*throat_open)*throat;
    q.y -= (0.012*breath + 0.03*throat_open)*throat*step(q.y, 0.0);
    // A swallowed mouthful travels down the underside of the neck.
    float g = gulp(q.x)*smoothstep(0.05, -0.12, q.y);
    q.y -= 0.028*g;
    q.z *= 1.0 + 0.09*gulp(q.x);
    // Gill flaps behind the jaw lift with each breath.
    float gx = q.x + 0.28*(q.y - 0.04);
    float gill_zone = smoothstep(0.0, 0.05, q.x)*(1.0 - smoothstep(0.27, 0.33, q.x))*smoothstep(-0.1, -0.04, q.y)*(1.0 - smoothstep(0.15, 0.21, q.y))*smoothstep(0.11, 0.15, abs(q.z));
    float flap = smoothstep(0.35, 0.95, fract(gx*17.0));
    q.z += sign(q.z)*0.012*gill*flap*gill_zone;
    VERTEX = serpent(q, mask, NORMAL, TANGENT, BINORMAL);
}

float segment(vec2 p, vec2 a, vec2 b){
    vec2 pa = p - a, ba = b - a;
    float h = clamp(dot(pa, ba)/dot(ba, ba), 0.0, 1.0);
    return length(pa - ba*h);
}

void fragment(){
    // Back wall of the mouth pocket is opened into the gullet (Mouth.gd builds the throat behind it).
    if(local.x > -0.37 && local.x < 0.37 && length(vec2(local.z, local.y - 0.035)) < 0.064) discard;
    vec3 skin = texture(hide_map, UV).rgb;
    float rough = texture(rough_map, UV).g;
    vec2 q = (local.xy - vec2(-0.460, 0.151))/vec2(0.024, 0.031);
    float side_mask = smoothstep(0.094, 0.128, abs(local.z));
    float r = length(q);
    float theta = atan(q.y, q.x + 0.00001);
    float wrinkle = r + 0.036*sin(theta*7.0 + r) + 0.024*sin(theta*13.0);
    float rim = 0.64 + 0.26*cos(wrinkle*15.5) + 0.1*sin(theta*21.0 + wrinkle*3.0);
    float disc = (1.0 - smoothstep(0.55, 0.86, wrinkle))*side_mask;
    float pool = exp(-0.33*r*r)*side_mask;
    vec2 qs = q - gaze*vec2(0.28, 0.22);
    float rs = length(qs);
    float spark = exp(-4.0*rs*rs)*smoothstep(0.045, 0.15, rs)*side_mask;
    // Eyelids close from above and below; a fold marks the lid edge.
    float open = (1.0 - lid)*1.02;
    float socket = (1.0 - smoothstep(0.95, 1.25, r))*side_mask;
    float covered = smoothstep(open - 0.06, open + 0.03, abs(q.y))*socket*smoothstep(0.0, 0.08, lid);
    float fold = (1.0 - smoothstep(0.0, 0.07, abs(abs(q.y) - open)))*socket*step(0.02, lid);
    float beat = 0.94 + 0.06*sin(clock*1.7);
    float awake = smoothstep(0.17, 0.95, alert);
    float ridge = 1.0 - smoothstep(0.001, 0.003, abs(local.y - 0.123 + 0.48*(local.x + 0.43) + 0.002*sin(143.0*local.x)));
    float scar = ridge*smoothstep(-0.437, -0.413, local.x)*(1.0 - smoothstep(-0.36, -0.31, local.x))*side_mask;
    disc *= 1.0 - covered;
    pool *= 1.0 - 0.9*covered;
    spark *= 1.0 - covered;
    // Old scars along the body: pale raised gashes (position along the body, angle around it).
    vec2 sp = vec2(local.x, atan(local.y - 0.03, local.z)*0.09);
    float gash = 1e3;
    gash = min(gash, segment(sp, vec2(0.62, 0.05), vec2(0.86, 0.09)));
    gash = min(gash, segment(sp, vec2(0.70, 0.02), vec2(0.93, 0.06)));
    gash = min(gash, segment(sp, vec2(1.55, -0.20), vec2(1.92, -0.15)));
    gash = min(gash, segment(sp, vec2(2.35, 0.17), vec2(2.62, 0.21)));
    gash = min(gash, segment(sp, vec2(-0.12, -0.18), vec2(0.15, -0.21)));
    gash = min(gash, segment(sp, vec2(1.05, 0.25), vec2(1.20, 0.19)));
    float scars = (1.0 - smoothstep(0.002, 0.006, gash))*step(-0.2, local.x);
    float scar_edge = (1.0 - smoothstep(0.006, 0.011, gash))*(1.0 - scars)*step(-0.2, local.x);
    // Gill slits.
    float gx = local.x + 0.28*(local.y - 0.04);
    float gill_zone = smoothstep(0.0, 0.05, local.x)*(1.0 - smoothstep(0.27, 0.33, local.x))*smoothstep(-0.1, -0.04, local.y)*(1.0 - smoothstep(0.15, 0.21, local.y))*smoothstep(0.11, 0.15, abs(local.z));
    float slit = (1.0 - smoothstep(0.03 + 0.05*gill, 0.06 + 0.07*gill, abs(fract(gx*17.0) - 0.5)))*gill_zone;
    // Inside of the mouth: surfaces of the head mesh that face the mouth cavity become wet mucosa.
    float w = jaw_mask(local);
    vec3 c = closed_frame(local, w);
    vec3 cn = closed_frame(local_n + local, w) - c;
    vec3 toward = normalize(vec3(0.0, 0.02 - c.y, -c.z) + vec3(0.0001));
    float cavity = smoothstep(0.15, 0.4, dot(normalize(cn), toward))*(1.0 - smoothstep(-0.29, -0.24, c.x))*step(-0.2, c.y)*step(c.y, 0.2);
    float gumband = smoothstep(0.075, 0.09, c.y) + 1.0 - smoothstep(-0.075, -0.06, c.y) + smoothstep(-0.47, -0.43, c.x);
    cavity *= clamp(gumband, 0.0, 1.0);
    // The pocket at the back of the mouth lies wholly inside the head: always mucosa.
    cavity = max(cavity, step(-0.47, c.x)*step(c.x, -0.24)*step(abs(c.z), 0.118)*step(-0.12, c.y)*step(c.y, 0.125));
    // Teeth of the head mesh: pale texels in the tooth band along the jaw edges become ivory.
    float lum = dot(skin, vec3(0.3, 0.5, 0.2));
    float band = step(c.x, -0.39)*(step(-0.07, c.y)*step(c.y, 0.085));
    float ivory = smoothstep(0.42, 0.62, lum)*band;
    vec3 mucosa = mix(vec3(0.24, 0.045, 0.05), vec3(0.42, 0.12, 0.11), skin.r);
    // Y-909 deposits: crusted amber veins that glow once scanned.
    float ore_glow = 0.0;
    for(int i = 0; i < 5; i++){
        if(ore[i].w <= 0.001) continue;
        float d = length(local - ore[i].xyz);
        float vein = 0.5 + 0.5*sin(atan(local.y - ore[i].y, local.z - ore[i].z)*9.0 + d*240.0);
        float body = (1.0 - smoothstep(0.012, 0.03*ore[i].w + 0.012, d));
        float halo = (1.0 - smoothstep(0.03, 0.07, d))*vein*0.35;
        float k = (body + halo)*ore[i].w;
        if(float(i) == drill_spot) k *= 1.6 + 0.6*sin(clock*31.0);
        ore_glow = max(ore_glow, k);
    }
    vec3 base = skin*vec3(0.43, 0.71, 0.59) + scar*vec3(0.19, 0.17, 0.13);
    base = mix(base, vec3(0.34, 0.33, 0.29), scars*0.8);
    base *= 1.0 - 0.45*scar_edge;
    base = mix(base, vec3(0.12, 0.015, 0.02), slit*0.9);
    base = mix(base, mucosa, cavity);
    base = mix(base, vec3(0.74, 0.7, 0.58)*(0.75 + 0.35*lum), ivory);
    base = mix(base, vec3(0.55, 0.38, 0.12), ore_glow*0.6);
    ALBEDO = base*(1.0 - disc);
    ALBEDO *= 1.0 - 0.55*fold;
    float folds = exp(-0.09*r*r)*side_mask*(0.5 + 0.5*cos(wrinkle*11.0 + sin(theta*5.0)*0.66));
    ALBEDO *= 1.0 - 0.29*folds;
    float wet = pow(1.0 - clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0), 3.0);
    EMISSION = vec3(0.005, 0.061, 0.052)*wet;
    RIM = 0.38*wet;
    RIM_TINT = 0.74;
    EMISSION += (0.46 + 0.82*alert)*beat*(vec3(0.01, 0.83, 0.59)*awake*pool*rim*(0.72 + skin.g) + mix(vec3(0.38, 0.49, 0.51), vec3(0.035, 0.82, 0.57), awake)*disc + vec3(1.0)*spark);
    // Lateral line: a travelling ripple of faint photophores along both flanks.
    float lateral = (1.0 - smoothstep(0.004, 0.011, abs(local.y - 0.035 + 0.018*local.x)))*smoothstep(-0.25, 0.35, local.x)*smoothstep(0.06, 0.1, abs(local.z));
    float dots = smoothstep(0.55, 0.8, fract(local.x*26.0));
    EMISSION += vec3(0.02, 0.55, 0.42)*lateral*dots*(0.12 + 0.7*alert)*(0.55 + 0.45*sin(clock*3.0 - local.x*22.0));
    EMISSION += vec3(1.0, 0.62, 0.16)*ore_glow*(0.08 + 1.6*reveal);
    EMISSION += vec3(0.25, 0.02, 0.0)*wound*ore_glow;
    SPECULAR = mix(0.62, 0.9, cavity);
    BACKLIGHT = vec3(0.05, 0.12, 0.09)*(1.0 - disc) + vec3(0.2, 0.03, 0.02)*cavity;
    ROUGHNESS = mix(mix(clamp(rough*0.7, 0.27, 0.74), 0.12, disc), 0.16, max(cavity, scars*0.4));
    NORMAL_MAP = texture(bumps, UV).rgb;
    NORMAL_MAP_DEPTH = (1.27 - disc + 0.3*folds + 1.6*scar_edge)*(1.0 - 0.7*cavity);
}
