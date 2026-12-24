/* The pictures between two drawn pictures.
 *
 * Blender writes for every pixel how far its surface moves to the next and from the previous picture. With that a picture at
 * any moment between A and B is not guessed but computed: every surface stands where it really is at that moment, and its
 * colours come from A and B. gcc -O3 -march=native -shared -fPIC -o between.so between.c -lm
 */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define FAR 1e9f

/* The edge of a figure is a mix of figure and background: it takes the movement of the nearest surface around it. */
void nearest(int w, int h, const float *v, const float *z, float limit, float *vo, float *zo)
{
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            int best = y * w + x;
            for (int j = y > 0 ? y - 1 : 0; j <= (y < h - 1 ? y + 1 : y); j++)
                for (int i = x > 0 ? x - 1 : 0; i <= (x < w - 1 ? x + 1 : x); i++)
                    if (z[j * w + i] < z[best] * 0.985f) best = j * w + i;
            int p = y * w + x;
            float a = v[2 * best], b = v[2 * best + 1];
            if (!(fabsf(a) < limit && fabsf(b) < limit)) a = b = 0;     /* it appeared from nowhere: no movement, it fades in */
            vo[2 * p] = a; vo[2 * p + 1] = b; zo[p] = z[best];
        }
}

static void splat(int w, int h, const float *v, const float *z, float s, float sign, float *F, float *Z)
{
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            int p = y * w + x;
            float vx = v[2 * p], vy = v[2 * p + 1], tx = x + s * vx, ty = y + s * vy, d = z[p];
            int ix = (int)floorf(tx + 1e-3f), iy = (int)floorf(ty + 1e-3f);
            int nx = tx - ix > 2e-3f ? 1 : 0, ny = ty - iy > 2e-3f ? 1 : 0;
            for (int j = 0; j <= ny; j++)
                for (int i = 0; i <= nx; i++) {
                    int a = ix + i, b = iy + j;
                    if (a < 0 || b < 0 || a >= w || b >= h) continue;
                    int q = b * w + a;
                    if (d < Z[q] * 0.995f) { Z[q] = d; F[2 * q] = sign * vx; F[2 * q + 1] = sign * vy; }
                }
        }
}

static inline float cub(float a, float b, float c, float d, float t)
{
    return b + 0.5f * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)));
}

static void look(int w, int h, const uint8_t *im, float x, float y, float *out)
{
    x = x < 0 ? 0 : x > w - 1 ? w - 1 : x;
    y = y < 0 ? 0 : y > h - 1 ? h - 1 : y;
    int ix = (int)x, iy = (int)y;
    float fx = x - ix, fy = y - iy;
    if (fx < 0.02f && fy < 0.02f) {
        for (int c = 0; c < 3; c++) out[c] = im[3 * (iy * w + ix) + c];
        return;
    }
    int xs[4], ys[4];
    for (int k = 0; k < 4; k++) {
        int a = ix + k - 1, b = iy + k - 1;
        xs[k] = a < 0 ? 0 : a > w - 1 ? w - 1 : a;
        ys[k] = b < 0 ? 0 : b > h - 1 ? h - 1 : b;
    }
    for (int c = 0; c < 3; c++) {
        float r[4];
        for (int k = 0; k < 4; k++) {
            const uint8_t *row = im + 3 * (size_t)ys[k] * w + c;
            r[k] = cub(row[3 * xs[0]], row[3 * xs[1]], row[3 * xs[2]], row[3 * xs[3]], fx);
        }
        out[c] = cub(r[0], r[1], r[2], r[3], fy);
    }
}

static int same(int w, int h, const float *v, float sign, float x, float y, float vx, float vy)
{
    int ix = (int)(x + 0.5f), iy = (int)(y + 0.5f);
    if (ix < 0 || iy < 0 || ix >= w || iy >= h) return 0;
    const float *q = v + 2 * ((size_t)iy * w + ix);
    float dx = sign * q[0] - vx, dy = sign * q[1] - vy;
    return dx * dx + dy * dy < 1.5f + 0.03f * (vx * vx + vy * vy);
}

/* A, B: colours; va: movement A -> B at the pixels of A; vb: movement B -> A at the pixels of B (both from nearest()); 0 < s < 1 */
int between(int w, int h, const uint8_t *A, const uint8_t *B, const float *va, const float *vb, const float *za, const float *zb, float s, uint8_t *out)
{
    size_t n = (size_t)w * h;
    float *F = calloc(2 * n, sizeof(float)), *Z = malloc(n * sizeof(float));
    if (!F || !Z) { free(F); free(Z); return 1; }
    for (size_t k = 0; k < n; k++) Z[k] = FAR * 10;
    splat(w, h, va, za, s, 1.0f, F, Z);
    splat(w, h, vb, zb, 1.0f - s, -1.0f, F, Z);
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            size_t p = (size_t)y * w + x;
            if (Z[p] >= FAR * 10) {                 /* seen in neither picture: the ground behind it goes on */
                float best = -1;
                for (int r = 1; r <= 12 && best < 0; r++)
                    for (int k = 0; k < 8; k++) {
                        static const int dx[8] = {1, -1, 0, 0, 1, 1, -1, -1}, dy[8] = {0, 0, 1, -1, 1, -1, 1, -1};
                        int a = x + dx[k] * r, b = y + dy[k] * r;
                        if (a < 0 || b < 0 || a >= w || b >= h) continue;
                        size_t q = (size_t)b * w + a;
                        if (Z[q] < FAR * 10 && Z[q] > best) { best = Z[q]; F[2 * p] = F[2 * q]; F[2 * p + 1] = F[2 * q + 1]; }
                    }
            }
            float vx = F[2 * p], vy = F[2 * p + 1], ca[3] = {0, 0, 0}, cb[3] = {0, 0, 0};
            float ax = x - s * vx, ay = y - s * vy, bx = x + (1 - s) * vx, by = y + (1 - s) * vy;
            int ia = same(w, h, va, 1.0f, ax, ay, vx, vy), ib = same(w, h, vb, -1.0f, bx, by, vx, vy);
            float k = ia == ib ? s : ia ? 0.0f : 1.0f;
            if (k < 1) look(w, h, A, ax, ay, ca);
            if (k > 0) look(w, h, B, bx, by, cb);
            for (int c = 0; c < 3; c++) {
                float u = k <= 0 ? ca[c] : k >= 1 ? cb[c] : ca[c] * (1 - k) + cb[c] * k;
                out[3 * p + c] = u < 0 ? 0 : u > 255 ? 255 : (uint8_t)(u + 0.5f);
            }
        }
    free(F); free(Z);
    return 0;
}
