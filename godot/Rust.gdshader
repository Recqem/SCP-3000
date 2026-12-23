shader_type spatial;
// Exterior steel: worn paint, rust streaks, marine growth and settled silt.
uniform sampler2D rust_map : source_color, repeat_enable, filter_linear_mipmap;
uniform sampler2D paint_map : source_color, repeat_enable, filter_linear_mipmap;
uniform vec3 tint : source_color = vec3(.21,.32,.35);
uniform float wear = .55;
uniform float growth = 1.0;
uniform float scale = .26;
varying vec3 wp;
varying vec3 wn;
void vertex(){
    wp=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
    wn=normalize(MODEL_NORMAL_MATRIX*NORMAL);
}
vec3 tri(sampler2D t, vec3 p, vec3 w){
    return texture(t,p.yz).rgb*w.x+texture(t,p.xz).rgb*w.y+texture(t,p.xy).rgb*w.z;
}
void fragment(){
    vec3 w=pow(abs(wn),vec3(4.));
    w/=max(dot(w,vec3(1.)),.001);
    vec3 q=wp*scale;
    vec3 rust=tri(rust_map,q,w);
    vec3 coat=tri(paint_map,q*1.7,w);
    // Vertical streaks run down from edges and bolts.
    float streak=texture(rust_map,vec2(wp.x*.73+wp.z*.61,wp.y*.035)).r;
    float rusty=smoothstep(.36,.62,rust.r-rust.b*.6+.35*streak*(1.-w.y)+wear-.55);
    vec3 paint=tint*(.62+.62*coat.g);
    vec3 oxide=mix(vec3(.23,.085,.035),vec3(.47,.2,.08),rust.r)*(.7+.5*streak);
    vec3 col=mix(paint,oxide,rusty);
    float up=smoothstep(.35,.92,wn.y+rust.g*.3);
    vec3 algae=mix(vec3(.05,.11,.06),vec3(.16,.21,.12),coat.g);
    float crust=smoothstep(.45,.75,coat.r+up*.5)*growth;
    col=mix(col,algae,crust*.62);
    col=mix(col,vec3(.31,.33,.28)*(.8+.4*rust.g),up*.55*growth);
    ALBEDO=col;
    METALLIC=mix(.62,.08,max(rusty,crust));
    ROUGHNESS=mix(.42,.93,max(rusty,up*.8));
    float bump=rust.g*.05+streak*.012+crust*.03;
    vec3 dx=dFdx(VERTEX),dy=dFdy(VERTEX);
    vec3 a=cross(dy,NORMAL),b=cross(NORMAL,dx);
    float det=dot(dx,a);
    NORMAL=normalize(NORMAL-sign(det)*(a*dFdx(bump)+b*dFdy(bump))/max(abs(det),.000001));
}
