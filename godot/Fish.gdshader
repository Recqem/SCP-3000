shader_type spatial;
render_mode cull_disabled;
uniform float clock;
varying vec3 pos;
varying float variant;
void vertex(){
    variant=fract(float(INSTANCE_ID)*.618);
    pos=VERTEX;
    float flex=1.0-smoothstep(-0.39,0.18,pos.x);
    VERTEX.z+=0.105*flex*sin(clock*10.0+float(INSTANCE_ID)*2.7+pos.x*6.0);
}
void fragment(){
    ALBEDO=mix(vec3(.50,.68,.61),vec3(.036,.14,.18),smoothstep(-.06,.055,pos.y));
    vec2 grid=pos.xy*vec2(48.,66.);
    grid.x+=mod(floor(grid.y),2.)*.5;
    float edge=smoothstep(.35,.54,length(fract(grid)-.5));
    float band=1.-smoothstep(.001,.014,abs(pos.y+.012*sin(11.*pos.x)));
    ALBEDO*=mix(vec3(.73,.95,1.),vec3(1.,.86,.55),variant)*(1.-edge*.25);
    ALBEDO+=vec3(.29,.42,.39)*band;
    ALBEDO*=smoothstep(.012,.022,length(pos.xy-vec2(.213,.026)));
    float glint=1.-smoothstep(.001,.005,length(pos.xy-vec2(.217,.03)));
    EMISSION=vec3(.38,.73,.63)*glint;
    ROUGHNESS=.19+edge*.29;
    if(!FRONT_FACING){NORMAL=-NORMAL;}
    METALLIC=.24;
}
