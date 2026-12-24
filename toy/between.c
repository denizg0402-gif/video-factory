/* The pictures between two drawn pictures.
 *
 * Blender writes for every pixel how far its surface moves to the next and from the previous picture. With that a picture at
 * any moment between A and B is not guessed but computed: every surface stands where it really is at that moment, and its
 * colours come from A and B. gcc -O3 -march=native -ffast-math -shared -fPIC -o between.so between.c -lm
 *
 * A movement field has 5 numbers per pixel: way to the other picture (x, y), bend of the way (x, y; surfaces speed up and slow
 * down), depth, how clean the place is (ground beside a figure keeps a trace of the figure's colour).
 */
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define FAR 1e9f
#define N 6
#define PART 0.45f      /* less of the figure than this in an edge pixel: it stays with the ground */

static inline int calm(int w, int h, const float *a, const float *b, int x, int y)
{
    if (x < 1 || y < 1 || x >= w - 1 || y >= h - 1) return 1;
    size_t p = (size_t)y * w + x;
    float ax = a[2 * p], ay = a[2 * p + 1], bx = b[2 * p], by = b[2 * p + 1];
    float t = 0.7f + 0.035f * (fabsf(ax) + fabsf(ay) + fabsf(bx) + fabsf(by));
    for (int j = -1; j <= 1; j++)
        for (int i = -1; i <= 1; i++) {
            size_t q = p + j * w + i;
            if (fabsf(a[2 * q] - ax) + fabsf(a[2 * q + 1] - ay) > t || fabsf(b[2 * q] - bx) + fabsf(b[2 * q + 1] - by) > t) return 0;
        }
    return 1;
}

/* to: way to the picture in question, away: way to the one on the other side (its place seen from here), or NULL at a cut.
 * The edge of a figure is a mix of figure and background: it takes the movement of the nearest clean surface around it. */
int field(int w, int h, const uint8_t *rgb, const float *to, const float *away, const float *z, float limit, float *out, uint8_t *plate)
{
    size_t n = (size_t)w * h;
    uint8_t *ok = malloc(n);
    if (!ok) return 1;
    memcpy(plate, rgb, 3 * n);
    const float *aw = away ? away : to;
#pragma omp parallel for schedule(static)
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) ok[(size_t)y * w + x] = calm(w, h, to, aw, x, y);
    int R = w * 5 / 1080 + 1;
    if (R > 9) R = 9;
#pragma omp parallel for schedule(dynamic, 32)
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            size_t p = (size_t)y * w + x, best = p, near = p;
            float clean = 1;
            if (!ok[p]) {
                float bz = FAR * 10, bd = 1e9f, gz = -1, gd = 1e9f;
                size_t back = p;
                for (int j = -R; j <= R; j++)
                    for (int i = -R; i <= R; i++) {
                        int a = x + i, b = y + j;
                        if (a < 0 || b < 0 || a >= w || b >= h) continue;
                        size_t q = (size_t)b * w + a;
                        if (abs(i) <= 1 && abs(j) <= 1 && z[q] < z[near]) near = q;
                        if (!ok[q]) continue;
                        float d = i * i + j * j;
                        if (z[q] < bz * 0.97f || (z[q] < bz * 1.03f && d < bd)) { bz = z[q]; bd = d; best = q; }
                        if (z[q] > gz * 1.03f || (z[q] > gz * 0.97f && d < gd)) { gz = z[q]; gd = d; back = q; }
                    }
                if (bz > FAR || z[near] < bz * 0.97f) best = near;          /* thinner than the grid of clean places */
                if (gz > 0 && z[back] > z[best] * 1.02f) {                  /* how much of the figure is in this pixel? */
                    float fx = to[2 * best] - to[2 * back], fy = to[2 * best + 1] - to[2 * back + 1];
                    float part = ((to[2 * p] - to[2 * back]) * fx + (to[2 * p + 1] - to[2 * back + 1]) * fy) / (fx * fx + fy * fy + 1e-6f);
                    const uint8_t *cf = rgb + 3 * best, *cb = rgb + 3 * back, *cp = rgb + 3 * p;    /* the colours know it better: they are free of noise */
                    float up = 0, down = 0;
                    for (int c = 0; c < 3; c++) { float e = (float)cf[c] - cb[c]; up += (cp[c] - (float)cb[c]) * e; down += e * e; }
                    float byc = up / (down + 1), g = down > 4000 ? 1 : down < 900 ? 0 : (down - 900) / 3100;
                    if (best == near) g = 0;                                /* (thin things have no clean colour) */
                    part = part * (1 - g) + byc * g;
                    if (part < PART) {
                        best = back; clean = 0.02f;
                        if (part > 0.02f) memcpy(plate + 3 * p, cb, 3);
                    }
                }
            }
            float a = to[2 * best], b = to[2 * best + 1], c = away ? away[2 * best] + a : 0, d = away ? away[2 * best + 1] + b : 0;
            if (!(fabsf(a) < limit && fabsf(b) < limit)) a = b = c = d = 0; /* it appeared from nowhere: no movement, it fades in */
            if (!(fabsf(c) < 0.8f * (fabsf(a) + fabsf(b)) + 4 && fabsf(d) < 0.8f * (fabsf(a) + fabsf(b)) + 4)) c = d = 0;   /* a jolt */
            float *o = out + N * p;
            o[0] = a; o[1] = b; o[2] = c; o[3] = d; o[4] = z[best]; o[5] = clean;
        }
    free(ok);
    return 0;
}

/* F: for every pixel of the new picture where to look in A (x, y) and in B (x, y) */
static void splat(int w, int h, const float *f, const float *other, float s, int back, float *F, float *Z)
{
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            const float *o = f + N * ((size_t)y * w + x);
            float vx = o[0], vy = o[1], bx = o[2], by = o[3], d = o[4];
            int ox = (int)lrintf(x + vx), oy = (int)lrintf(y + vy);
            if (ox >= 0 && oy >= 0 && ox < w && oy < h) {                   /* the bend as both pictures see it */
                const float *q = other + N * ((size_t)oy * w + ox);
                if (fabsf(q[0] + vx) + fabsf(q[1] + vy) < 1.5f + 0.05f * (fabsf(vx) + fabsf(vy))) {
                    bx = bx * (1 - s) + q[2] * s;
                    by = by * (1 - s) + q[3] * s;
                }
            }
            float c = -0.5f * s * (1 - s), px = s * vx + c * bx, py = s * vy + c * by, tx = x + px, ty = y + py;
            int ix = (int)floorf(tx + 1e-3f), iy = (int)floorf(ty + 1e-3f);
            int nx = tx - ix > 2e-3f ? 1 : 0, ny = ty - iy > 2e-3f ? 1 : 0;
            for (int j = 0; j <= ny; j++)
                for (int i = 0; i <= nx; i++) {
                    int a = ix + i, b = iy + j;
                    if (a < 0 || b < 0 || a >= w || b >= h) continue;
                    if (i || j || nx || ny) {       /* a step beyond the edge of the surface would bring its old ground along */
                        int rx = (int)lrintf(a - px), ry = (int)lrintf(b - py);
                        if ((rx != x || ry != y) && rx >= 0 && ry >= 0 && rx < w && ry < h) {
                            const float *r = f + N * ((size_t)ry * w + rx);
                            if (fabsf(r[0] - vx) + fabsf(r[1] - vy) > 1.5f + 0.05f * (fabsf(vx) + fabsf(vy))) continue;
                        }
                    }
                    size_t q = (size_t)b * w + a;
                    if (d < Z[q] * 0.995f) {
                        float *t = F + 4 * q;
                        Z[q] = d;
                        t[back ? 2 : 0] = -px; t[back ? 3 : 1] = -py;
                        t[back ? 0 : 2] = vx - px; t[back ? 1 : 3] = vy - py;
                    }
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
        for (int c = 0; c < 3; c++) out[c] = im[3 * ((size_t)iy * w + ix) + c];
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

/* Does this picture show the same surface at that place? 0..1 */
static float seen(int w, int h, const float *f, float x, float y, float vx, float vy)
{
    int ix = (int)floorf(x + 0.5f), iy = (int)floorf(y + 0.5f);
    if (ix < 0 || iy < 0 || ix >= w || iy >= h) return 0;
    const float *q = f + N * ((size_t)iy * w + ix);
    float dx = q[0] - vx, dy = q[1] - vy, e = dx * dx + dy * dy, t = 2.0f + 0.01f * (vx * vx + vy * vy);
    return q[5] * (e < t ? 1 : e > 4 * t ? 0 : 1 - (e - t) / (3 * t));
}

/* Something else stands in front of that place */
static int hidden(int w, int h, const float *f, float x, float y, float z)
{
    int ix = (int)floorf(x + 0.5f), iy = (int)floorf(y + 0.5f);
    return ix < 0 || iy < 0 || ix >= w || iy >= h || f[N * ((size_t)iy * w + ix) + 4] < z * 0.985f;
}

#define G(i) (K[(ptrdiff_t)p + (i)] < 0 ? k : K[(ptrdiff_t)p + (i)])

/* pa, pb: colours of A and B (plates of field()); fa: field of A towards B; fb: field of B towards A; 0 < s < 1 */
int between(int w, int h, const uint8_t *pa, const uint8_t *pb, const float *fa, const float *fb, float s, uint8_t *out)
{
    size_t n = (size_t)w * h;
    float *F = calloc(4 * n, sizeof(float)), *Z = malloc(n * sizeof(float)), *K = malloc(n * sizeof(float));
    uint8_t *hole = calloc(n, 1);
    if (!F || !Z || !K || !hole) { free(F); free(Z); free(K); free(hole); return 1; }
    for (size_t k = 0; k < n; k++) Z[k] = FAR * 10;
    splat(w, h, fa, fb, s, 0, F, Z);
    splat(w, h, fb, fa, 1.0f - s, 1, F, Z);
#pragma omp parallel for schedule(static)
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
                        if (Z[q] < FAR * 10 && Z[q] > best) { best = Z[q]; memcpy(F + 4 * p, F + 4 * q, 16); }
                    }
            }
            const float *t = F + 4 * p;
            float vx = t[2] - t[0], vy = t[3] - t[1];
            float a = seen(w, h, fa, x + t[0], y + t[1], vx, vy) * (1 - s), b = seen(w, h, fb, x + t[2], y + t[3], -vx, -vy) * s;
            K[p] = a + b > 1e-3f ? b / (a + b) : -1;
        }
#pragma omp parallel for schedule(static)
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            size_t p = (size_t)y * w + x;
            const float *t = F + 4 * p;
            float k = K[p], ca[3] = {0, 0, 0}, cb[3] = {0, 0, 0};
            if (k < 0) {                            /* neither picture shows this place: something else stands there in both -> look around it; it changed its shape -> it fades over */
                look(w, h, pa, x + t[0], y + t[1], ca);
                look(w, h, pb, x + t[2], y + t[3], cb);
k = hidden(w, h, fa, x + t[0], y + t[1], Z[p]) && hidden(w, h, fb, x + t[2], y + t[3], Z[p]) ? -1 : s;
                hole[p] = k < 0;
                if (k < 0) k = s;
            }
            if (k > 0.001f && k < 0.999f && x > 0 && y > 0 && x < w - 1 && y < h - 1)        /* (never where only one picture shows it) */
                k = (4 * k + 2 * (G(-1) + G(1) + G(-w) + G(w)) + G(-w - 1) + G(-w + 1) + G(w - 1) + G(w + 1)) / 16;
            if (k < 0.999f) look(w, h, pa, x + t[0], y + t[1], ca);
            if (k > 0.001f) look(w, h, pb, x + t[2], y + t[3], cb);
            for (int c = 0; c < 3; c++) {
                float u = k <= 0.001f ? ca[c] : k >= 0.999f ? cb[c] : ca[c] * (1 - k) + cb[c] * k;
                out[3 * p + c] = u < 0 ? 0 : u > 255 ? 255 : (uint8_t)(u + 0.5f);
            }
        }
#pragma omp parallel for schedule(dynamic, 16)
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            size_t p = (size_t)y * w + x;
            if (!hole[p]) continue;
            static const float dx[16] = {1, .92f, .71f, .38f, 0, -.38f, -.71f, -.92f, -1, -.92f, -.71f, -.38f, 0, .38f, .71f, .92f};
            float sum[3] = {0, 0, 0}, all = 0;
            size_t at[16];
            int dist[16];
            for (int k = 0; k < 16; k++) {
                dist[k] = 0;
                for (int r = 1; r < 90; r++) {
                    int a = x + (int)lrintf(dx[k] * r), b = y + (int)lrintf(dx[(k + 12) & 15] * r);
                    if (a < 0 || b < 0 || a >= w || b >= h) break;
                    size_t q = (size_t)b * w + a;
                    if (hole[q]) continue;
                    if (Z[q] < Z[p] * 0.985f) break;    /* another surface in front */
                    at[k] = q; dist[k] = r;
                    break;
                }
            }
            for (int k = 0; k < 16; k++)
                if (dist[k]) {
                    float g = 1.0f / (dist[k] * dist[k]);
                    all += g;
                    for (int c = 0; c < 3; c++) sum[c] += g * out[3 * at[k] + c];
                }
            if (all > 0) for (int c = 0; c < 3; c++) out[3 * p + c] = (uint8_t)(sum[c] / all + 0.5f);
        }
    /* the seams between things that move differently: single stray points go, the stairs of the edge are softened */
    uint8_t *was = malloc(3 * n);
    if (was) {
        memcpy(was, out, 3 * n);
#pragma omp parallel for schedule(static)
        for (int y = 1; y < h - 1; y++)
            for (int x = 1; x < w - 1; x++) {
                size_t p = (size_t)y * w + x;
                int seam = 0;
                for (int j = -1; j <= 1 && !seam; j++)
                    for (int i = -1; i <= 1; i++) {
                        const float *a = F + 4 * p, *b = F + 4 * (p + (ptrdiff_t)j * w + i);
                        if (fabsf((a[2] - a[0]) - (b[2] - b[0])) + fabsf((a[3] - a[1]) - (b[3] - b[1])) > 1.2f) { seam = 1; break; }
                    }
                if (!seam) continue;
                for (int c = 0; c < 3; c++) {
                    int v[9], k = 0, sum = 0;
                    for (int j = -1; j <= 1; j++)
                        for (int i = -1; i <= 1; i++) {
                            int u = was[3 * (p + (ptrdiff_t)j * w + i) + c], m = k++;
                            sum += u * (i && j ? 1 : i || j ? 2 : 4);
                            while (m > 0 && v[m - 1] > u) { v[m] = v[m - 1]; m--; }
                            v[m] = u;
                        }
                    int mid = v[4], soft = sum / 16;
                    soft = soft < v[2] ? v[2] : soft > v[6] ? v[6] : soft;
                    out[3 * p + c] = (uint8_t)((mid + soft + 1) / 2);
                }
            }
        free(was);
    }
    free(F); free(Z); free(K); free(hole);
    return 0;
}
