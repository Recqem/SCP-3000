shader_type spatial;
uniform sampler2D basalt : source_color,repeat_enable,filter_linear_mipmap;
uniform sampler2D silt : source_color,repeat_enable,filter_linear_mipmap;
uniform float glow = 0.0;
varying vec3 wp;
varying vec3 wn;
void vertex(){
    float f=sin(VERTEX.x*6.+VERTEX.y*3.)*cos(VERTEX.z*5.+float(INSTANCE_ID));
    VERTEX*=.92+.075*f;
    wp=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
    wn=normalize(MODEL_NORMAL_MATRIX*NORMAL);
}
void fragment(){
    vec3 w=pow(abs(wn),vec3(4.));
    w/=max(dot(w,vec3(1.)),.001);
    vec3 q=wp*.34;
    vec3 stone=texture(basalt,q.yz).rgb*w.x+texture(basalt,q.xz).rgb*w.y+texture(basalt,q.xy).rgb*w.z;
    vec3 detail=texture(silt,wp.xz*1.48+wp.y*.6).rgb;
    float top=smoothstep(.12,.94,wn.y+detail.g*.4);
    float strata=sin(wp.y*13.+wp.x*1.5+stone.g*8.+detail.r*2.);
    ALBEDO=stone*vec3(.63,.81,.89)*(.73+.16*strata)+detail*top*.51;
    // Encrusting sponges and coralline patches on the sheltered sides.
    float patchy=smoothstep(.55,.7,stone.r+detail.b*.5)*(1.-top);
    ALBEDO=mix(ALBEDO,vec3(.27,.12,.1)*(.7+.6*detail.g),patchy*.55);
    ROUGHNESS=.66+.28*top;
    SPECULAR=.3+.25*(1.-top);
    // Small round colonies of glowing bacteria in the sheltered rock.
    vec3 cell=floor(wp*7.);
    float pick=step(.86,fract(sin(dot(cell,vec3(12.9,78.2,37.7)))*43758.5));
    float dotm=1.-smoothstep(.12,.3,length(fract(wp*7.)-.5));
    EMISSION=vec3(.04,.55,.45)*pick*dotm*glow*(1.-top)*.7;
    float bump=stone.g*.032+detail.g*.014+.001*strata;
    vec3 dx=dFdx(VERTEX),dy=dFdy(VERTEX);
    vec3 a=cross(dy,NORMAL),b=cross(NORMAL,dx);
    float det=dot(dx,a);
    NORMAL=normalize(NORMAL-sign(det)*(a*dFdx(bump)+b*dFdy(bump))/max(abs(det),.000001));
}
