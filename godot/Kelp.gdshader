shader_type spatial;
render_mode cull_disabled;
uniform sampler2D tissue : source_color,repeat_enable,filter_linear_mipmap;
uniform float clock;
uniform vec3 vessel;
uniform vec3 beast = vec3(0.,-100.,0.);
uniform vec2 current = vec2(.48,.18);
varying float shade;
void vertex(){
    vec3 base=MODEL_MATRIX[3].xyz;
    float phase=dot(base.xz,vec2(.59,.23))+float(INSTANCE_ID)*.18;
    float tip=UV.y*UV.y;
    vec3 delta=base-vessel;
    float wake=1.-smoothstep(1.,7.,length(delta));
    vec3 pass=base-beast;
    float surge=1.-smoothstep(3.,14.,length(pass.xz));
    // Steady current plus travelling gusts; vessel and creature push blades aside.
    float gust=.36*sin(phase+clock*1.2+UV.y*3.)+.14*sin(clock*.37+base.x*.08);
    vec3 offset=vec3(current.x+gust,0.,current.y+.18*cos(phase+clock*.8));
    offset.xz+=delta.xz*wake*.39+normalize(pass.xz+vec2(.001))*surge*1.6;
    VERTEX+=transpose(mat3(MODEL_MATRIX))*offset*tip/vec3(.0484,dot(MODEL_MATRIX[1].xyz,MODEL_MATRIX[1].xyz),.0484);
    shade=.62+.25*sin(phase)+.13*cos(phase*3.);
}
void fragment(){
    float vein=abs(UV.x-.5);
    float fibers=sin(UV.x*75.+sin(UV.y*27.));
    float ribs=sin(UV.y*115.-vein*7.);
    vec3 mottling=texture(tissue,UV*vec2(.35,2.)).rgb;
    vec3 blade=mix(vec3(.012,.057,.039),vec3(.17,.39,.165),UV.y);
    ALBEDO=blade*(shade+.08*fibers+.07*ribs)+mottling*.29+vec3(.11,.16,.049)*(1.-smoothstep(.01,.054,vein));
    ROUGHNESS=.47;
    SPECULAR=.35;
    // Thin blades let light through: cheap translucency.
    BACKLIGHT=vec3(.10,.22,.09)*(.4+.6*UV.y);
    if(!FRONT_FACING){NORMAL=-NORMAL;}
}
