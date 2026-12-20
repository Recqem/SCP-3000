shader_type spatial;
render_mode cull_disabled;
// Thin membrane with bony rays, torn trailing edge and light passing through.
uniform float alert = 0.0;
varying vec2 fan;
void vertex(){ fan=UV; }
void fragment(){
    float rays=1.-smoothstep(.0,.18,abs(fract(fan.x*11.)-.5));
    float tear=fract(sin(floor(fan.x*23.)*91.7)*4375.)*.18;
    if(fan.y>.96-tear)discard;
    vec3 membrane=mix(vec3(.05,.13,.11),vec3(.13,.24,.2),fan.y);
    ALBEDO=membrane*(1.+.6*rays)*(.8+.2*sin(fan.y*40.));
    ROUGHNESS=.38;
    SPECULAR=.5;
    BACKLIGHT=vec3(.12,.3,.22)*(1.-rays*.6);
    float edge=smoothstep(.7,.92,fan.y);
    EMISSION=vec3(.01,.25,.2)*edge*alert*.5;
    if(!FRONT_FACING){NORMAL=-NORMAL;}
}
