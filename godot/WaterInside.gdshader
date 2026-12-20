shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, specular_schlick_ggx;
// Flood water inside the cabin: dark, slightly turbid, with moving ripples.
uniform float clock = 0.0;
uniform float agitation = 0.3;
void vertex(){
    VERTEX.y+=.012*agitation*sin(VERTEX.x*7.+clock*3.)*sin(VERTEX.y*5.-clock*2.3);
}
void fragment(){
    vec2 p=UV*vec2(4.2,7.6);
    float r=sin(p.x*9.+clock*2.1+sin(p.y*6.+clock))*.5+sin(p.y*11.-clock*2.7)*.5;
    NORMAL_MAP=normalize(vec3(.5+.12*r*agitation,.5+.1*cos(p.x*13.-clock*3.)*agitation,1.));
    float fres=pow(1.-clamp(dot(NORMAL,VIEW),0.,1.),3.);
    ALBEDO=mix(vec3(.02,.075,.07),vec3(.06,.16,.15),fres);
    ROUGHNESS=.08;
    METALLIC=.0;
    SPECULAR=.8;
    ALPHA=.72+.2*fres;
}
