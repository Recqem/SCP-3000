// Программный растеризатор для превью моделей (без GPU).
// Сборка: gcc -O3 -march=native -ffast-math -o render render.c -lm
// Запуск: ./render scene.bin out.ppm
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { float x, y, z; } v3;
static v3 V(float x, float y, float z) { v3 r = {x, y, z}; return r; }
static v3 add(v3 a, v3 b) { return V(a.x + b.x, a.y + b.y, a.z + b.z); }
static v3 sub(v3 a, v3 b) { return V(a.x - b.x, a.y - b.y, a.z - b.z); }
static v3 mul(v3 a, float s) { return V(a.x * s, a.y * s, a.z * s); }
static float dot(v3 a, v3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static v3 cross(v3 a, v3 b) { return V(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
static v3 norm(v3 a) { float l = sqrtf(dot(a, a)); return l > 1e-20f ? mul(a, 1.0f / l) : a; }
static float clampf(float x, float a, float b) { return x < a ? a : (x > b ? b : x); }
static float srgb2lin(float c) { return c <= 0.04045f ? c / 12.92f : powf((c + 0.055f) / 1.055f, 2.4f); }
static float lin2srgb(float c) { c = clampf(c, 0, 1); return c <= 0.0031308f ? c * 12.92f : 1.055f * powf(c, 1 / 2.4f) - 0.055f; }

typedef struct {
  int nv, nt, tw, th;
  float base[3], spec, power, emis[3];
  float *pos, *nrm, *uv;
  int32_t *idx;
  uint8_t *tex;
} Mesh;

static void rd(void *p, size_t n, FILE *f) {
  if (fread(p, 1, n, f) != n) { fprintf(stderr, "read error\n"); exit(1); }
}

int main(int argc, char **argv) {
  if (argc < 3) { fprintf(stderr, "usage: render scene.bin out.ppm\n"); return 1; }
  FILE *f = fopen(argv[1], "rb");
  if (!f) { perror("scene"); return 1; }
  int32_t W, H;
  rd(&W, 4, f); rd(&H, 4, f);
  float cam[3], tgt[3], up[3], fov, bgt[3], bgb[3], fs, fe, fc[3], amb, hl_i, hl_r, kd[3], kc[3];
  rd(cam, 12, f); rd(tgt, 12, f); rd(up, 12, f); rd(&fov, 4, f);
  rd(bgt, 12, f); rd(bgb, 12, f); rd(&fs, 4, f); rd(&fe, 4, f); rd(fc, 12, f);
  rd(&amb, 4, f); rd(&hl_i, 4, f); rd(&hl_r, 4, f); rd(kd, 12, f); rd(kc, 12, f);
  int32_t nm; rd(&nm, 4, f);
  Mesh *ms = calloc(nm, sizeof(Mesh));
  for (int m = 0; m < nm; m++) {
    Mesh *M = &ms[m];
    int32_t h4[4]; rd(h4, 16, f);
    M->nv = h4[0]; M->nt = h4[1]; M->tw = h4[2]; M->th = h4[3];
    rd(M->base, 12, f); rd(&M->spec, 4, f); rd(&M->power, 4, f); rd(M->emis, 12, f);
    M->pos = malloc(M->nv * 12); rd(M->pos, M->nv * 12, f);
    M->nrm = malloc(M->nv * 12); rd(M->nrm, M->nv * 12, f);
    M->uv = malloc(M->nv * 8); rd(M->uv, M->nv * 8, f);
    M->idx = malloc(M->nt * 12); rd(M->idx, M->nt * 12, f);
    if (M->tw > 0) { M->tex = malloc((size_t)M->tw * M->th * 3); rd(M->tex, (size_t)M->tw * M->th * 3, f); }
  }
  fclose(f);

  const int SS = 2;
  int w = W * SS, h = H * SS;
  float *zb = malloc(sizeof(float) * w * h);
  float *cb = malloc(sizeof(float) * w * h * 3);
  for (int y = 0; y < h; y++) {
    float t = (float)y / (h - 1);
    for (int x = 0; x < w; x++) {
      zb[y * w + x] = 1e30f;
      for (int c = 0; c < 3; c++) cb[(y * w + x) * 3 + c] = bgt[c] * (1 - t) + bgb[c] * t;
    }
  }
  v3 C = V(cam[0], cam[1], cam[2]);
  v3 Fw = norm(sub(V(tgt[0], tgt[1], tgt[2]), C));
  v3 Rt = norm(cross(Fw, V(up[0], up[1], up[2])));
  v3 Up = cross(Rt, Fw);
  float foc = (h * 0.5f) / tanf(fov * 0.5f * 3.14159265f / 180.0f);
  v3 KD = norm(V(kd[0], kd[1], kd[2]));

  for (int m = 0; m < nm; m++) {
    Mesh *M = &ms[m];
    float *sx = malloc(sizeof(float) * M->nv), *sy = malloc(sizeof(float) * M->nv), *sz = malloc(sizeof(float) * M->nv);
    for (int i = 0; i < M->nv; i++) {
      v3 p = sub(V(M->pos[i * 3], M->pos[i * 3 + 1], M->pos[i * 3 + 2]), C);
      float cx = dot(p, Rt), cy = dot(p, Up), cz = dot(p, Fw);
      sz[i] = cz;
      sx[i] = w * 0.5f + cx / cz * foc;
      sy[i] = h * 0.5f - cy / cz * foc;
    }
    for (int t = 0; t < M->nt; t++) {
      int i0 = M->idx[t * 3], i1 = M->idx[t * 3 + 1], i2 = M->idx[t * 3 + 2];
      if (sz[i0] < 0.05f || sz[i1] < 0.05f || sz[i2] < 0.05f) continue;
      float x0 = sx[i0], y0 = sy[i0], x1 = sx[i1], y1 = sy[i1], x2 = sx[i2], y2 = sy[i2];
      float area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0);
      if (fabsf(area) < 1e-9f) continue;
      int bx0 = (int)floorf(fminf(x0, fminf(x1, x2))), bx1 = (int)ceilf(fmaxf(x0, fmaxf(x1, x2)));
      int by0 = (int)floorf(fminf(y0, fminf(y1, y2))), by1 = (int)ceilf(fmaxf(y0, fmaxf(y1, y2)));
      if (bx0 < 0) bx0 = 0; if (by0 < 0) by0 = 0; if (bx1 > w - 1) bx1 = w - 1; if (by1 > h - 1) by1 = h - 1;
      float iz0 = 1 / sz[i0], iz1 = 1 / sz[i1], iz2 = 1 / sz[i2];
      for (int py = by0; py <= by1; py++) {
        for (int px = bx0; px <= bx1; px++) {
          float qx = px + 0.5f, qy = py + 0.5f;
          float w0 = ((x1 - qx) * (y2 - qy) - (x2 - qx) * (y1 - qy)) / area;
          float w1 = ((x2 - qx) * (y0 - qy) - (x0 - qx) * (y2 - qy)) / area;
          float w2 = 1 - w0 - w1;
          if (w0 < 0 || w1 < 0 || w2 < 0) continue;
          float iz = w0 * iz0 + w1 * iz1 + w2 * iz2;
          float z = 1 / iz;
          int o = py * w + px;
          if (z >= zb[o]) continue;
          zb[o] = z;
          float a0 = w0 * iz0 * z, a1 = w1 * iz1 * z, a2 = w2 * iz2 * z;
          v3 P = V(M->pos[i0 * 3] * a0 + M->pos[i1 * 3] * a1 + M->pos[i2 * 3] * a2,
                   M->pos[i0 * 3 + 1] * a0 + M->pos[i1 * 3 + 1] * a1 + M->pos[i2 * 3 + 1] * a2,
                   M->pos[i0 * 3 + 2] * a0 + M->pos[i1 * 3 + 2] * a1 + M->pos[i2 * 3 + 2] * a2);
          v3 N = norm(V(M->nrm[i0 * 3] * a0 + M->nrm[i1 * 3] * a1 + M->nrm[i2 * 3] * a2,
                        M->nrm[i0 * 3 + 1] * a0 + M->nrm[i1 * 3 + 1] * a1 + M->nrm[i2 * 3 + 1] * a2,
                        M->nrm[i0 * 3 + 2] * a0 + M->nrm[i1 * 3 + 2] * a1 + M->nrm[i2 * 3 + 2] * a2));
          v3 Vd = norm(sub(C, P));
          if (dot(N, Vd) < 0) N = mul(N, -1);
          float alb[3] = {M->base[0], M->base[1], M->base[2]};
          if (M->tex) {
            float u = M->uv[i0 * 2] * a0 + M->uv[i1 * 2] * a1 + M->uv[i2 * 2] * a2;
            float v = M->uv[i0 * 2 + 1] * a0 + M->uv[i1 * 2 + 1] * a1 + M->uv[i2 * 2 + 1] * a2;
            u -= floorf(u); v -= floorf(v);
            float fx = u * M->tw - 0.5f, fy = v * M->th - 0.5f;
            int tx = (int)floorf(fx), ty = (int)floorf(fy);
            float ax = fx - tx, ay = fy - ty;
            for (int c = 0; c < 3; c++) {
              float s = 0;
              for (int k = 0; k < 4; k++) {
                int xx = tx + (k & 1), yy = ty + (k >> 1);
                xx = (xx % M->tw + M->tw) % M->tw; yy = (yy % M->th + M->th) % M->th;
                float wgt = ((k & 1) ? ax : 1 - ax) * ((k >> 1) ? ay : 1 - ay);
                s += wgt * srgb2lin(M->tex[((size_t)yy * M->tw + xx) * 3 + c] / 255.0f);
              }
              alb[c] *= s;
            }
          }
          float d = sqrtf(dot(sub(C, P), sub(C, P)));
          float att = hl_i / (1.0f + (d / hl_r) * (d / hl_r));
          float ndv = fmaxf(dot(N, Vd), 0);
          float spec1 = powf(ndv, M->power) * M->spec * att;
          float ndk = fmaxf(dot(N, KD), 0);
          v3 Hk = norm(add(KD, Vd));
          float spec2 = powf(fmaxf(dot(N, Hk), 0), M->power) * M->spec;
          float rim = powf(1 - ndv, 3.0f) * 0.25f;
          float fogt = clampf((z - fs) / (fe - fs), 0, 1);
          for (int c = 0; c < 3; c++) {
            float col = alb[c] * (amb + ndv * att + ndk * kc[c] + rim * kc[c]) + spec1 + spec2 * kc[c] + M->emis[c];
            col = col / (1 + col * 0.15f);
            cb[o * 3 + c] = col * (1 - fogt) + fc[c] * fogt;
          }
        }
      }
    }
    free(sx); free(sy); free(sz);
  }
  FILE *out = fopen(argv[2], "wb");
  fprintf(out, "P6\n%d %d\n255\n", W, H);
  uint8_t *row = malloc(W * 3);
  for (int y = 0; y < H; y++) {
    for (int x = 0; x < W; x++) {
      for (int c = 0; c < 3; c++) {
        float s = 0;
        for (int yy = 0; yy < SS; yy++)
          for (int xx = 0; xx < SS; xx++) s += cb[((y * SS + yy) * w + (x * SS + xx)) * 3 + c];
        s /= SS * SS;
        row[x * 3 + c] = (uint8_t)(lin2srgb(s) * 255.0f + 0.5f);
      }
    }
    fwrite(row, 1, W * 3, out);
  }
  fclose(out);
  return 0;
}
