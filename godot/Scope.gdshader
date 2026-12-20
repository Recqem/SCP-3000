shader_type spatial;
render_mode unshaded;
uniform vec2 echo;
uniform float damage;
void fragment(){
 vec2 p=(UV-.5)*vec2(2.5,2.);
 float r=length(p);
 float grain=fract(52.98*fract(dot(floor(UV*260.)+floor(TIME*14.),vec2(.06711,.00584))));
 float grid=1.-smoothstep(.009,.024,abs(fract(r*4.+.5)-.5));
 float sweep=fract(atan(p.y,p.x+.00001)/6.28318-TIME*.21);
 float blip=exp(-46.*length(p-echo));
 float lum=.04+grain*(.11+.2*damage)+grid*.21+.36*pow(sweep,8.)+blip*2.;
 lum*=.86+.14*sin(UV.y*550.);
 ALBEDO=mix(vec3(.41,.95,.86),vec3(1.,.46,.2),damage)*lum*(1.-smoothstep(.85,1.48,r));
}
