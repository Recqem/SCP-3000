shader_type spatial;
render_mode unshaded;
// Cabin monitor: sonar sweep, or the live feed of an outside camera when the pilot is seated.
uniform vec2 echo;
uniform float damage;
uniform bool live = false;
uniform sampler2D feed : source_color, filter_linear;
void fragment(){
 vec2 p=(UV-.5)*vec2(2.5,2.);
 float r=length(p);
 float grain=fract(52.98*fract(dot(floor(UV*260.)+floor(TIME*14.),vec2(.06711,.00584))));
 float blip=exp(-46.*length(p-echo));
 if(live){
  vec3 img=texture(feed,UV).rgb;
  float lum=dot(img,vec3(.3,.59,.11));
  vec3 col=mix(img,vec3(lum)*vec3(.75,1.,.92),.35)*1.6;
  col+=(grain-.5)*(.06+.15*damage);
  col*=.88+.12*sin(UV.y*480.+TIME*6.);
  col+=vec3(.2,1.,.85)*blip*.8;
  float cross=(1.-smoothstep(.002,.004,abs(UV.x-.5)))*step(abs(UV.y-.5),.04)+(1.-smoothstep(.002,.004,abs(UV.y-.5)))*step(abs(UV.x-.5),.03);
  col+=vec3(.3,1.,.8)*cross*.5;
  col=mix(col,vec3(1.,.4,.2)*lum,damage*.35*step(.85,fract(TIME*.7+UV.y*3.)));
  ALBEDO=col*(1.-smoothstep(.75,1.45,r));
 } else {
  float grid=1.-smoothstep(.009,.024,abs(fract(r*4.+.5)-.5));
  float sweep=fract(atan(p.y,p.x+.00001)/6.28318-TIME*.21);
  float lum=.04+grain*(.11+.2*damage)+grid*.21+.36*pow(sweep,8.)+blip*2.;
  lum*=.86+.14*sin(UV.y*550.);
  ALBEDO=mix(vec3(.41,.95,.86),vec3(1.,.46,.2),damage)*lum*(1.-smoothstep(.85,1.48,r));
 }
}
