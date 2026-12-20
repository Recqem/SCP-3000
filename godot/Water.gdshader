shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled, depth_draw_never, depth_test_disabled;
uniform sampler2D frame_tex : hint_screen_texture, repeat_disable, filter_nearest;
uniform sampler2D depth_tex : hint_depth_texture, repeat_disable, filter_nearest;
uniform sampler2D haze : repeat_enable, filter_linear_mipmap;
uniform vec3 source_pos;
uniform vec3 axis;
uniform bool illuminated;
uniform bool economy;
uniform bool chase;
uniform float seconds;
uniform float exposure_gain=1.;

uniform vec3 eye_a;
uniform vec3 eye_b;
uniform float eye_size;
uniform bool shaft=false;
uniform vec3 lamp_origin;
uniform vec3 lamp_axis;
uniform float pulse=1.0;
uniform int beam_steps=9;
uniform float unease=0.0;
uniform vec3 ghost_a;
uniform vec3 ghost_b;
uniform float ghost_pulse=0.0;
float scatter_eye(vec3 delta,vec3 ray,float distance_limit){
    float front=dot(delta,ray);
    vec3 side=delta-ray*front;
    float radius=max(eye_size,0.01);
    float d2=dot(side,side)/(radius*radius);
    float visibility=smoothstep(-radius*0.36,0.15*radius,distance_limit-front);
    return visibility*smoothstep(0.0,1.0,front)*exp(-front*0.037)*(0.58*exp(-d2*1.8)+0.21*exp(-d2*0.29));
}
void vertex(){
    POSITION = vec4(VERTEX.xy,1.0,1.0);
}

void fragment(){
    vec2 uv = SCREEN_UV;
    // GL Compatibility uses -1 to 1 for clip-space depth.
    float z = texture(depth_tex,uv).r;
    vec4 view = INV_PROJECTION_MATRIX * vec4(vec3(uv,z)*2.0-1.0,1.0);
    vec3 v = view.xyz / max(view.w,0.00001);
    float dist = min(length(v),110.0);
    vec3 ray = mat3(INV_VIEW_MATRIX)*normalize(v);
    vec3 origin = INV_VIEW_MATRIX[3].xyz;
    float lift = smoothstep(-6.0,7.0,origin.y);
    float up = smoothstep(-0.54,0.92,ray.y);
    vec3 probe = origin*0.012+ray*0.43;
    vec2 q = probe.xy+probe.z*vec2(0.42,-0.31);
    float mist = texture(haze,q+vec2(seconds*0.003,0.0)).r;
    if(!economy){
        mist = mist*0.65+0.35*texture(haze,q*2.2-vec2(0.0,seconds*0.004)).r;
    }
    vec3 water = mix(vec3(.008,.064,.062),vec3(.017,.35,.36),pow(up,.82));
    water *= (0.62+0.65*lift)*(0.81+0.38*mist);
    water.b+=0.119*smoothstep(0.14,0.72,ray.y);
    water*=0.93+0.18*ray.x;
    if(!economy){
        vec2 veil=vec2(ray.x+.43*ray.y,ray.z+.14*ray.y)+origin.xz*.006;
        float folds=texture(haze,veil*vec2(1.7,.38)+vec2(.0024*seconds,0.)).r;
        float shafts=smoothstep(.37,.8,folds)*smoothstep(-.23,.75,ray.y);
        water+=vec3(.004,.074,.085)*shafts*(.6+.4*lift);
    }
    float density = mix(0.098,0.058,lift)*(0.86+0.28*mist);
    float path = max(dist-(chase?5.0:0.0),0.0);
    vec3 transmission = exp(-density*path*vec3(1.55,1.0,0.96));
    vec3 scene = texture(frame_tex,uv).rgb;
    if(unease>.04){
        // Fraying perception: colour fringes that breathe slowly.
        vec2 fringe=(uv-.5)*(.004+.006*sin(seconds*.7))*unease;
        scene.r=texture(frame_tex,uv+fringe).r;
        scene.b=texture(frame_tex,uv-fringe).b;
    }
    vec3 col = scene*transmission+water*(1.0-transmission);
    if(illuminated){
        // Integrate scattered light only as far as the first visible surface.
        vec3 offset = origin-source_pos;
        float a = max(0.0,-dot(offset,ray));
        float span = clamp(dist-a,0.0,29.0);
        int steps = economy ? min(beam_steps,4) : beam_steps;
        float stride = span/float(steps);
        float beam = 0.0;
        for(int i=0;i<9;i++){
            if(i>=steps){break;}
            vec3 p = offset+ray*(a+(float(i)+0.5)*stride);
            float along = dot(p,axis);
            float cone = smoothstep(0.837,0.998,along*inversesqrt(dot(p,p)+0.02));
            beam += cone*smoothstep(0.0,2.0,along)/(1.0+dot(p,p)*0.023);
        }
        col += vec3(.004,.014,.016)*beam*stride*(0.74+mist*0.52);
    }
    if(shaft){
        vec3 rel=origin-lamp_origin;
        float near_t=max(0.,-dot(rel,ray)-7.);
        float length_t=clamp(dist-near_t,0.,21.);
        float intensity=0.;
        for(int i=0;i<8;i++){
            vec3 v_lamp=rel+ray*(near_t+length_t*(float(i)+.5)/8.);
            float depth_lamp=dot(v_lamp,lamp_axis);
            float radius2=max(.04,depth_lamp*depth_lamp*.31);
            vec3 radial=v_lamp-depth_lamp*lamp_axis;
            intensity+=(1.-smoothstep(.03,1.,dot(radial,radial)/radius2))*smoothstep(0.,.8,depth_lamp)*(1.-smoothstep(2.,14.,depth_lamp));
        }
        col+=vec3(.053,.111,.105)*intensity*length_t*.125*exp(-.082*near_t)*(.65+.55*mist);
    }
    float aura=scatter_eye(eye_a-origin,ray,dist)+scatter_eye(eye_b-origin,ray,dist);
    float fog_glow=aura*pulse*(.58+.81*mist);
    col+=mix(vec3(.005,.71,.74),vec3(.014,.96,.62),smoothstep(.36,.99,pulse))*fog_glow;
    col+=vec3(.021,.092,.081)*fog_glow*fog_glow;
    if(ghost_pulse>.001){
        // Phantom eyes exist only in the haze: no geometry, nothing to touch.
        float phantom=(scatter_eye(ghost_a-origin,ray,200.)+scatter_eye(ghost_b-origin,ray,200.))*ghost_pulse*(.5+.8*mist);
        col+=vec3(.05,.62,.55)*phantom;
    }
    col*=vec3(.87,1.,.97);
    col+=vec3(.0,.007,.005)*(1.-smoothstep(.0,.12,col.g));
    if(!economy){
        float grit=fract(52.982*fract(dot(floor(FRAGCOORD.xy)+floor(seconds*12.0),vec2(.06711,.00584))));
        col+=(grit-.5)*(.014+.037*col.g);
    }
    vec2 edge = uv*2.0-1.0;
    float grey=dot(col,vec3(.3,.59,.11));
    col=mix(col,vec3(grey)*vec3(.8,1.,.96),unease*.45);
    // Lift near-black detail without blowing out the lamps or eyes.
    vec3 dark=max(col,vec3(.0));
    vec3 lifted=pow(dark,vec3(.84))*exposure_gain;
    col=lifted/(vec3(1.)+.24*lifted);
    float breathe=.26+unease*(.22+.08*sin(seconds*1.1));
    col *= 1.0-breathe*smoothstep(0.35-.25*unease,1.95,dot(edge,edge));
    ALBEDO = col;
    ALPHA = 1.0;
}
