shader_type spatial;
render_mode unshaded,cull_disabled,blend_add,depth_draw_never;
uniform float power=1.0;
void fragment(){
    float h=1.-UV.y;
    float x=UV.x*2.-1.;
    float t=TIME*5.;
    float u=x+.12*h*sin(9.*h-t)+.23*h*sin(t*.8+4.*h);
    float tongue=.14*sin(19.*u+t)+.09*sin(28.*u-2.*t+5.*h)+.11*cos(8.*u-1.1*t);
    float heat=clamp((.82+ tongue-h-abs(u)*.78)*2.3,0.,1.);
    ALBEDO=mix(vec3(1.,.085,.01),vec3(1.,.86,.24),heat*heat);
    ALPHA=power*heat*smoothstep(.0,.09,h);
}
