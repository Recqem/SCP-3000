shader_type spatial;
uniform sampler2D sediment : source_color,repeat_enable,filter_linear_mipmap;
uniform sampler2D beds : filter_linear,repeat_disable;
varying vec3 p;
float hash(vec2 a){return fract(sin(dot(mod(a,256.0),vec2(13.71,45.17)))*4375.53);}
float noise(vec2 a){
 vec2 i=floor(a),f=fract(a);f=f*f*(3.0-2.0*f);
 return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.0),f.x),f.y);
}
void vertex(){p=VERTEX;}
void fragment(){
 float l=noise(p.xz*0.65)*0.35+noise(p.xz*5.0)*0.38+noise(p.xz*60.0)*0.27;
 float ripple=sin(p.x*7.0+2.0*sin(p.z*1.9)+l*3.0);
 ALBEDO=mix(vec3(0.027,0.054,0.048),vec3(0.23,0.25,0.19),l*l)+ripple*0.011;
 ALBEDO=mix(ALBEDO,texture(sediment,p.xz*.17).rgb,.63);
 float shade=texture(beds,(p.xz+vec2(80.,94.))/160.).r;
 ALBEDO*=shade;
 AO=shade;
 NORMAL=normalize(NORMAL+vec3(.075*ripple,.0,.064*sin(p.z*8.+l*5.)));
 ROUGHNESS=0.89;
}
