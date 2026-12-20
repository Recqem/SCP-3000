shader_type spatial;
render_mode unshaded;
uniform sampler2D capture_map : source_color,filter_linear_mipmap;
void fragment(){
    vec2 center=UV-.5;
    vec2 uv=UV+center*dot(center,center)*.041;
    vec3 film=texture(capture_map,clamp(uv,vec2(.0),vec2(1.))).rgb;
    float band=fract(uv.y-TIME*.11);
    float scan=.95+.05*cos(uv.y*900.);
    ALBEDO=(film*1.38+.017)*scan*(1.-.63*dot(center,center))+vec3(.0,.045,.041)*exp(-band*44.);
}
