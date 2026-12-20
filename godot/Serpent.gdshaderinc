// Shared deformation for SCP-3000: jaw hinge, swimming wave, turning and the spine path.
// Used by Skin.gdshader (head and body) and Mouth.gdshader (throat, palate, tongue, teeth)
// so that the inside of the mouth always stays glued to the head.
uniform float clock = 0.0;
uniform float bend;
uniform bool follow_path = false;
uniform vec3 spine[40];
uniform float gape = 0.0;
uniform float joint_angle = 0.0;
uniform float sprint = 0.0;
uniform float breath = 0.5;
uniform float swallow = 0.0;      // 0..1: a gulp travelling from the mouth back down the neck
uniform float throat_open = 0.0;  // 0..1: gullet widening before a strike or a call
uniform float gill = 0.0;         // 0..1: gill flaps lifting

float jaw_angle(){ return follow_path ? joint_angle : (-0.58 + gape*0.66); }

// Muscle ring of a swallow: 1 at the contraction, travelling with the phase.
float gulp(float x){
    if(swallow <= 0.0 || swallow >= 1.0) return 0.0;
    float x0 = mix(-0.44, 0.95, swallow);
    return exp(-pow((x - x0)/0.075, 2.0)) * smoothstep(0.0, 0.08, swallow) * (1.0 - smoothstep(0.9, 1.0, swallow));
}

vec3 serpent(vec3 q, float jaw_w, inout vec3 n, inout vec3 t, inout vec3 b){
    vec3 p = q;
    float a = jaw_w * jaw_angle();
    mat2 rot = mat2(vec2(cos(a), sin(a)), vec2(-sin(a), cos(a)));
    p.xy = rot*(p.xy + vec2(0.32, 0.0)) - vec2(0.32, 0.0);
    n.xy = rot*n.xy;
    float u = max(0.0, p.x + 0.62);
    float wave = clock*1.9 - u*2.4;
    float amp = 0.032 + 0.10*u;
    p.z += amp*sin(wave)*(1.0 + 0.32*sprint);
    p.y += 0.035*u*sin(wave*0.6);
    n.x -= n.z*(0.10*sin(wave) - 2.4*amp*cos(wave))*(1.0 + 0.32*sprint);
    float trailing = max(0.0, u - 0.58);
    float turn = trailing*0.28*bend;
    p.z += turn*trailing/(1.0 + trailing*0.55);
    n.x -= n.z*turn*(2.0 + 0.55*trailing)/pow(1.0 + trailing*0.55, 2.0);
    p.z *= 1.0 + 0.035*sin(clock*2.4)*smoothstep(0.28, 0.7, u)*(1.0 - smoothstep(0.75, 1.4, u));
    n = normalize(n);
    if(follow_path){
        float track = clamp((p.x + 0.8)*8.0, 0.0, 37.99);
        int k = int(track);
        vec3 center = mix(spine[k], spine[k+1], fract(track));
        vec3 tangent = spine[min(k+2, 39)] - spine[max(k-1, 0)];
        tangent.y = 0.0;
        vec3 axis = length(tangent) > 0.001 ? normalize(tangent) : vec3(1.0, 0.0, 0.0);
        mat3 frame = mat3(axis, vec3(0.0, 1.0, 0.0), cross(axis, vec3(0.0, 1.0, 0.0)));
        float offset = q.z + min(amp*0.46, 0.083)*sin(wave)*(1.0 + 0.32*sprint);
        p = center + frame*vec3(0.0, p.y, offset);
        n = frame*n;
        t = frame*t;
        b = frame*b;
    }
    return p;
}

// Hinge weight of the lower jaw for the head mesh (rest pose coordinates).
float jaw_mask(vec3 q){
    return (1.0 - smoothstep(-0.375, -0.26, q.x))*(1.0 - smoothstep(-0.048, 0.007, q.y));
}

// Rest pose -> closed-mouth frame (lower jaw rotated shut), used to test what faces the mouth cavity.
vec3 closed_frame(vec3 q, float w){
    float a = -0.58*w;
    mat2 rot = mat2(vec2(cos(a), sin(a)), vec2(-sin(a), cos(a)));
    q.xy = rot*(q.xy + vec2(0.32, 0.0)) - vec2(0.32, 0.0);
    return q;
}
