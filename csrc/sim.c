/* sahaba-sim: replay per-app invocation minutes under a keep-alive policy.
 *
 *   sahaba-sim APPS.bin OUT.csv fixed K
 *   sahaba-sim APPS.bin OUT.csv hybrid HEAD TAIL CV MIN_SAMPLES [FALLBACK]
 *   sahaba-sim APPS.bin OUT.csv tuned LAMBDA
 *
 * APPS.bin: int64 n, int64 total, int64 offsets[n+1], int32 minutes[total], int32 counts[total],
 * float64 memory_mb[n]. Minutes run over 14 days; the first EVAL_FROM minutes warm the policy up
 * and only later minutes are scored.
 *
 * A loaded app wastes memory in every minute it is loaded and has no invocation. An invocation
 * minute that finds the app unloaded is one cold start.
 *
 * fixed K: after each invocation minute t the app stays loaded through t+K.
 * hybrid: the policy of Shahrad et al. (ATC 2020). Each app keeps a histogram of its idle times
 *   in one-minute bins up to 240. After an invocation, if the histogram has MIN_SAMPLES idle
 *   times and the coefficient of variation of its bin counts is at least CV, the app is unloaded,
 *   loaded again HEAD percentile minus 10% later, and kept until the TAIL percentile plus 10%.
 *   If most idle times are longer than 240 minutes, the next idle time is forecast as the mean
 *   of the last four long ones, and the app is loaded from 85% to 115% of it. Otherwise it is
 *   kept loaded for FALLBACK minutes, by default the histogram's range, 240.
 * tuned: for each app, every candidate below is replayed over the first week, and the one with
 *   the lowest share of cold invocations plus LAMBDA times its average wasted GB is used in the
 *   second.
 */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define DAY 1440
#define EVAL_FROM (7 * DAY)
#define END (14 * DAY)
#define BINS 240

typedef struct {
    int kind;      /* 0 fixed, 1 hybrid */
    int keep;      /* fixed */
    double head, tail, cv;
    int min_samples;
    int fallback; /* hybrid: minutes kept while the histogram is not trusted */
} Policy;

typedef struct {
    int64_t cold, invocations, inv_minutes;
    int64_t waste; /* minutes loaded without an invocation */
} Score;

typedef struct {
    int32_t tree[BINS + 1]; /* Fenwick tree over bins 1..BINS */
    int32_t bins[BINS + 1];
    int64_t n, oob;
    int32_t last_oob[4];
    int noob;
    double cv;     /* coefficient of variation, recomputed as the histogram grows by an eighth */
    int64_t cv_n;
} Hist;

static void hist_add(Hist *h, int it) {
    if (it > BINS) {
        h->oob++;
        h->last_oob[h->noob++ % 4] = it;
    } else {
        h->bins[it]++;
        for (int i = it; i <= BINS; i += i & -i) h->tree[i]++;
    }
    h->n++;
}

/* smallest bin b with at least k idle times in bins 1..b (k >= 1) */
static int hist_rank(const Hist *h, int64_t k) {
    int pos = 0;
    for (int step = 128; step; step >>= 1)
        if (pos + step <= BINS && h->tree[pos + step] < k) {
            pos += step;
            k -= h->tree[pos];
        }
    return pos + 1;
}

static double hist_cv(const Hist *h) {
    double s = 0, s2 = 0;
    for (int i = 1; i <= BINS; i++) {
        s += h->bins[i];
        s2 += (double)h->bins[i] * h->bins[i];
    }
    double mean = s / BINS;
    if (mean <= 0) return 0;
    double var = s2 / BINS - mean * mean;
    return sqrt(var > 0 ? var : 0) / mean;
}

/* the window [from, to] in which the app is loaded after an invocation at minute t */
static void window(const Policy *p, Hist *h, int t, int *from, int *to) {
    if (p->kind == 0) {
        *from = t + 1;
        *to = t + p->keep;
        return;
    }
    int64_t inb = h->n - h->oob;
    if (h->n >= p->min_samples && h->oob * 2 > h->n) {
        int k = h->noob < 4 ? h->noob : 4;
        double mean = 0;
        for (int i = 0; i < k; i++) mean += h->last_oob[i];
        mean /= k;
        *from = t + (int)floor(0.85 * mean);
        *to = t + (int)ceil(1.15 * mean);
        return;
    }
    if (h->n >= p->min_samples && (h->cv_n == 0 || h->n - h->cv_n >= (h->cv_n / 8 > 16 ? h->cv_n / 8 : 16))) {
        h->cv = hist_cv(h);
        h->cv_n = h->n;
    }
    if (h->n >= p->min_samples && inb > 0 && h->cv >= p->cv) {
        int head = hist_rank(h, (int64_t)ceil(p->head / 100.0 * inb > 1 ? p->head / 100.0 * inb : 1));
        int tail = hist_rank(h, (int64_t)ceil(p->tail / 100.0 * inb));
        int pre = (int)floor(head * 0.9);
        *from = t + (pre > 1 ? pre : 1);
        *to = t + (int)ceil(tail * 1.1);
        return;
    }
    *from = t + 1;
    *to = t + p->fallback;
}

/* Replay one app between minutes [lo, hi), scoring only minutes >= score_from. */
static Score replay(const Policy *p, const int32_t *m, const int32_t *c, int64_t len, int lo, int hi,
                    int score_from) {
    Score s = {0};
    Hist *h = calloc(1, sizeof(Hist));
    int from = -1, to = -2; /* the app is loaded in [from, to] */
    int prev = -1;
    for (int64_t i = 0; i < len; i++) {
        int t = m[i];
        if (t < lo) continue;
        if (t >= hi) break;
        int warm = t >= from && t <= to;
        if (t >= score_from) {
            s.invocations += c[i];
            s.inv_minutes++;
            if (!warm) s.cold++;
            /* waste: loaded minutes strictly between the previous invocation and this one */
            if (prev >= 0) {
                int a = from > prev + 1 ? from : prev + 1, b = to < t - 1 ? to : t - 1;
                if (a < score_from) a = score_from;
                if (b >= a) s.waste += b - a + 1;
            }
        }
        if (prev >= 0) hist_add(h, t - prev);
        window(p, h, t, &from, &to);
        prev = t;
    }
    if (prev >= 0) { /* loaded minutes after the last invocation, up to the end */
        int a = from > prev + 1 ? from : prev + 1, b = to < hi - 1 ? to : hi - 1;
        if (a < score_from) a = score_from;
        if (b >= a) s.waste += b - a + 1;
    }
    free(h);
    return s;
}

static const Policy CANDIDATES[] = {
    {0, 1, 0, 0, 0, 0, 0},     {0, 5, 0, 0, 0, 0, 0},       {0, 10, 0, 0, 0, 0, 0},      {0, 20, 0, 0, 0, 0, 0},
    {0, 60, 0, 0, 0, 0, 0},    {0, 120, 0, 0, 0, 0, 0},     {0, 240, 0, 0, 0, 0, 0},     {1, 0, 5, 99, 2, 10, BINS},
    {1, 0, 1, 99, 2, 10, BINS},   {1, 0, 5, 95, 2, 10, BINS},     {1, 0, 10, 90, 2, 10, BINS},    {1, 0, 25, 75, 2, 10, BINS},
    {1, 0, 5, 99.9, 2, 10, BINS}, {1, 0, 0, 99, 0, 10, BINS},
};
#define NCAND (int)(sizeof CANDIDATES / sizeof CANDIDATES[0])
#define DEFAULT_CHOICE 7 /* hybrid 5 99 */
#define MIN_TUNE 20

static void *must(void *p) {
    if (!p) {
        fprintf(stderr, "sahaba-sim: out of memory\n");
        exit(2);
    }
    return p;
}

static void readn(void *dst, size_t size, size_t n, FILE *f) {
    if (fread(dst, size, n, f) != n) {
        fprintf(stderr, "sahaba-sim: truncated input\n");
        exit(2);
    }
}

int main(int argc, char **argv) {
    if (argc < 5) {
        fprintf(stderr, "usage: sahaba-sim APPS.bin OUT.csv fixed K | hybrid HEAD TAIL CV MIN | tuned LAMBDA\n");
        return 2;
    }
    Policy p = {0};
    double lambda = 0;
    int tuned = 0;
    if (!strcmp(argv[3], "fixed") && argc == 5) {
        p.kind = 0;
        p.keep = atoi(argv[4]);
        if (p.keep < 0 || p.keep > END) return fprintf(stderr, "sahaba-sim: bad K\n"), 2;
    } else if (!strcmp(argv[3], "hybrid") && (argc == 8 || argc == 9)) {
        p.kind = 1;
        p.head = atof(argv[4]);
        p.tail = atof(argv[5]);
        p.cv = atof(argv[6]);
        p.min_samples = atoi(argv[7]);
        p.fallback = argc == 9 ? atoi(argv[8]) : BINS;
        if (p.fallback < 0 || p.fallback > BINS) return fprintf(stderr, "sahaba-sim: bad fallback\n"), 2;
        if (!(p.head >= 0 && p.head <= p.tail && p.tail <= 100)) return fprintf(stderr, "sahaba-sim: bad percentiles\n"), 2;
    } else if (!strcmp(argv[3], "tuned") && argc == 5) {
        tuned = 1;
        lambda = atof(argv[4]);
        if (!(lambda >= 0)) return fprintf(stderr, "sahaba-sim: bad lambda\n"), 2;
    } else {
        fprintf(stderr, "sahaba-sim: unknown policy\n");
        return 2;
    }
    FILE *f = fopen(argv[1], "rb");
    if (!f) return perror(argv[1]), 2;
    int64_t n, total;
    readn(&n, 8, 1, f);
    readn(&total, 8, 1, f);
    if (n <= 0 || n > 10000000 || total <= 0 || total > 2000000000) return fprintf(stderr, "sahaba-sim: bad header\n"), 2;
    int64_t *off = must(malloc((n + 1) * 8));
    int32_t *min = must(malloc(total * 4)), *cnt = must(malloc(total * 4));
    double *mem = must(malloc(n * 8));
    readn(off, 8, n + 1, f);
    readn(min, 4, total, f);
    readn(cnt, 4, total, f);
    readn(mem, 8, n, f);
    fclose(f);
    if (off[0] != 0 || off[n] != total) return fprintf(stderr, "sahaba-sim: bad offsets\n"), 2;
    FILE *out = fopen(argv[2], "w");
    if (!out) return perror(argv[2]), 2;
    fprintf(out, "app,invocations,inv_minutes,cold,waste_minutes,choice\n");
    for (int64_t a = 0; a < n; a++) {
        if (off[a + 1] < off[a]) return fprintf(stderr, "sahaba-sim: bad offsets\n"), 2;
        const int32_t *m = min + off[a], *c = cnt + off[a];
        int64_t len = off[a + 1] - off[a];
        int choice = -1;
        Policy use = p;
        if (tuned) {
            double gb = (isnan(mem[a]) ? 150.0 : mem[a]) / 1024.0, best = INFINITY;
            /* The hybrid policy is the default; another candidate must do strictly better over a
             * first week with enough invocation minutes to judge by. */
            choice = DEFAULT_CHOICE;
            for (int k = 0; k < NCAND; k++) {
                Score s = replay(&CANDIDATES[k], m, c, len, 0, EVAL_FROM, 0);
                if (s.inv_minutes < MIN_TUNE) break;
                double cost = (double)s.cold / s.invocations + lambda * s.waste * gb / (7.0 * DAY);
                if (k == DEFAULT_CHOICE) cost -= 1e-9;
                if (cost < best) best = cost, choice = k;
            }
            use = CANDIDATES[choice];
        }
        Score s = replay(&use, m, c, len, 0, END, EVAL_FROM);
        fprintf(out, "%lld,%lld,%lld,%lld,%lld,%d\n", (long long)a, (long long)s.invocations,
                (long long)s.inv_minutes, (long long)s.cold, (long long)s.waste, choice);
    }
    fclose(out);
    free(off), free(min), free(cnt), free(mem);
    return 0;
}
