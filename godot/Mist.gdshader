shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_mix;
void vertex(){
    MODELVIEW_MATRIX=VIEW_MATRIX*mat4(INV_VIEW_MATRIX[0],INV_VIEW_MATRIX[1],INV_VIEW_MATRIX[2],MODEL_MATRIX[3]);
}
void fragment(){
    vec2 s=UV*2.-1.;
    float swirl=sin(s.y*8.+TIME*7.)*cos(9.*s.x-TIME*5.);
    float mist=1.-smoothstep(.02,.94,dot(s,s)+.075*swirl);
    ALBEDO=mix(vec3(.50,.58,.60),vec3(.86,.93,.91),mist);
    ALPHA=.21*mist;
}
