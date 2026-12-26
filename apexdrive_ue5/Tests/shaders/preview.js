// Рисует код из Content/Python/apex_hlsl.py в WebGL2: node preview.js <папка>. Нужен playwright с Chromium.
const { execFileSync } = require('child_process');
const path = require('path');
const { chromium } = require('playwright');
const src = JSON.parse(execFileSync('python3', ['-c', 'import json, apex_hlsl as a; print(json.dumps({k: v for k, v in vars(a).items() if k.isupper()}))'], { cwd: path.join(__dirname, '../../Content/Python') }));
const shots = [
  ['cluster_bmw', 'CLUSTER', { Speed: 187, Rpm: 5200, Redline: 7200, Gear: 5, MaxSpeed: 330, Style: 0, Glow: 1 }, 1060, 400],
  ['cluster_audi', 'CLUSTER', { Speed: 64, Rpm: 6700, Redline: 6800, Gear: 2, MaxSpeed: 320, Style: 1, Glow: 1 }, 1060, 400],
  ['cluster_amg', 'CLUSTER', { Speed: 0, Rpm: 800, Redline: 7000, Gear: -1, MaxSpeed: 320, Style: 2, Glow: 1 }, 1060, 400],
  ['screen', 'SCREEN', { T: 1, Glow: 1 }, 960, 400],
  ['drops', 'DROPS', { Wet: 0.8, T: 2 }, 600, 400, 0.6],
  ['dirt', 'DIRT', { Dirt: 0.6 }, 600, 400, 1.5],
];
(async () => {
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader'] });
  const page = await browser.newPage();
  let bad = 0;
  for (const [name, key, values, w, h, scale] of shots) {
    const type = key === 'DIRT' ? 'float' : 'vec3';
    const show = key === 'DIRT' ? 'vec3(r)' : key === 'DROPS' ? 'vec3(r.xy*.5+.5, r.z)' : 'pow(clamp(r,0.,1.), vec3(1./2.2))';
    const frag = `#version 300 es
precision highp float; precision highp int; out vec4 outc; uniform vec2 size;
#define float2 vec2
#define float3 vec3
#define lerp mix
#define frac fract
#define fmod mod
#define atan2 atan
#define saturate(x) clamp(x, 0.0, 1.0)
${Object.keys(values).map(k => `uniform float ${k};`).join('\n')}
${type} run(vec2 UV) { ${src[key]} }
void main() { vec2 uv = vec2(gl_FragCoord.x, size.y - gl_FragCoord.y) / size${scale ? ` * vec2(${scale * 1.5}, ${scale})` : ''}; ${type} r = run(uv); outc = vec4(${show}, 1.0); }`;
    await page.setViewportSize({ width: w, height: h });
    await page.setContent(`<body style="margin:0"><canvas width=${w} height=${h}></canvas>`);
    const error = await page.evaluate(([frag, values, w, h]) => {
      const gl = document.querySelector('canvas').getContext('webgl2', { preserveDrawingBuffer: true });
      const p = gl.createProgram();
      for (const [kind, text] of [[gl.VERTEX_SHADER, '#version 300 es\nin vec2 a; void main(){gl_Position=vec4(a,0,1);}'], [gl.FRAGMENT_SHADER, frag]]) {
        const s = gl.createShader(kind); gl.shaderSource(s, text); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) return gl.getShaderInfoLog(s);
        gl.attachShader(p, s);
      }
      gl.linkProgram(p); gl.useProgram(p);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
      gl.uniform2f(gl.getUniformLocation(p, 'size'), w, h);
      for (const k in values) gl.uniform1f(gl.getUniformLocation(p, k), values[k]);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      return '';
    }, [frag, values, w, h]);
    if (error) { bad++; console.error(name, error); continue; }
    await page.screenshot({ path: path.join(process.argv[2] || '.', name + '.png') });
  }
  await browser.close();
  console.log(bad ? `ошибок: ${bad}` : 'шейдеры: OK');
  process.exit(bad ? 1 : 0);
})();
