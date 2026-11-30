/* Minute-bar simulators for the exchange bots (grid, infinity grid, DCA "safety order" bot).
 *
 * Fill rules (PLAN.md section 3): a resting buy at p fills only if the bar trades through it (low <= p - tick), a
 * resting sell only if high >= p + tick. Inside a bar the path is open -> low -> high -> close when close >= open,
 * else open -> high -> low -> close; each leg fills the orders it crosses in price order, and an order placed on one
 * leg may fill on a later leg. Fees are charged in USDT value. Build: gcc -O2 -shared -fPIC -o sim.so sim.c -lm
 *
 * Every run covers bars [i0, i1) and writes out[]: 0 value at the last close, 1 fees, 2 fills, 3 bars out of range
 * (grids) or rounds (DCA), 4 max drawdown of the bot's value (close to close), 5..7 bot-specific (see each function).
 */
#include <math.h>

typedef struct {
    const double *o, *h, *l, *c, *tk;
} bars_t;

/* ---------- spot grid: lines lv[0..n], equal base quantity per order, gap model ---------- */
typedef struct {
    const double *lv;
    int n, g;
    double q, cash, coin, fees, fm;
    long fills, roundtrips;
} grid_t;

static void grid_down(grid_t *s, double y, double tick) {
    while (s->g > 0 && s->lv[s->g - 1] >= y + tick) {
        double p = s->lv[s->g - 1];
        s->cash -= s->q * p * (1.0 + s->fm);
        s->fees += s->q * p * s->fm;
        s->coin += s->q;
        s->g -= 1;
        s->fills += 1;
    }
}

static void grid_up(grid_t *s, double z, double tick) {
    while (s->g < s->n && s->lv[s->g + 1] <= z - tick) {
        double p = s->lv[s->g + 1];
        s->cash += s->q * p * (1.0 - s->fm);
        s->fees += s->q * p * s->fm;
        s->coin -= s->q;
        s->g += 1;
        s->fills += 1;
        s->roundtrips += 1; /* every sell closes one grid (a buy below it, or the start's coin) */
    }
}

static void grid_leg(grid_t *s, double from, double to, double tick) {
    if (to < from) grid_down(s, to, tick);
    else if (to > from) grid_up(s, to, tick);
}

/* out[5] = the start's gap index, out[6] = coin held at the end (units), out[7] = sells filled */
int grid_run(const double *o, const double *h, const double *l, const double *c, const double *tk, long i0, long i1,
             const double *lv, int n, double invest, double fm, double ft, double *out) {
    grid_t s;
    double p0 = o[i0], denom = 0.0, peak, mdd = 0.0, v;
    long i, oor = 0;
    int g = 0, j;
    for (j = 1; j <= n; j++)
        if (fabs(lv[j] - p0) < fabs(lv[g] - p0)) g = j;
    for (j = 0; j < g; j++) denom += lv[j];
    denom += (double)(n - g) * p0 * (1.0 + ft);
    s.lv = lv; s.n = n; s.g = g; s.fm = fm;
    s.q = invest / denom;
    s.coin = s.q * (double)(n - g);
    s.fees = s.coin * p0 * ft;
    s.cash = invest - s.coin * p0 * (1.0 + ft);
    s.fills = 0; s.roundtrips = 0;
    out[5] = (double)g;
    peak = invest;
    for (i = i0; i < i1; i++) {
        double e1 = c[i] >= o[i] ? l[i] : h[i], e2 = c[i] >= o[i] ? h[i] : l[i];
        grid_leg(&s, o[i], e1, tk[i]);
        grid_leg(&s, e1, e2, tk[i]);
        grid_leg(&s, e2, c[i], tk[i]);
        if (c[i] < lv[0] || c[i] > lv[n]) oor++;
        v = s.cash + s.coin * c[i];
        if (v > peak) peak = v;
        if (1.0 - v / peak > mdd) mdd = 1.0 - v / peak;
    }
    out[0] = s.cash + s.coin * c[i1 - 1];
    out[1] = s.fees; out[2] = (double)s.fills; out[3] = (double)oor; out[4] = mdd;
    out[6] = s.coin; out[7] = (double)s.roundtrips;
    return 0;
}

/* ---------- infinity grid (Pionex): keep the coin's value at V; lines p0 * (1 + g)^k, k >= kmin ---------- */
typedef struct {
    double p0, lg, V, cash, coin, fees, fm;
    int k, kmin;
    long fills;
} inf_t;

static double inf_p(inf_t *s, int k) { return s->p0 * exp((double)k * s->lg); }

static void inf_leg(inf_t *s, double from, double to, double tick) {
    if (to < from) {
        while (s->k > s->kmin) {
            double p = inf_p(s, s->k - 1);
            if (p < to + tick) break;
            double dq = s->V / p - s->coin;
            s->cash -= dq * p * (1.0 + s->fm);
            s->fees += dq * p * s->fm;
            s->coin = s->V / p;
            s->k -= 1;
            s->fills += 1;
        }
    } else if (to > from) {
        for (;;) {
            double p = inf_p(s, s->k + 1);
            if (p > to - tick) break;
            double dq = s->coin - s->V / p;
            s->cash += dq * p * (1.0 - s->fm);
            s->fees += dq * p * s->fm;
            s->coin = s->V / p;
            s->k += 1;
            s->fills += 1;
        }
    }
}

/* out[5] = V (USDT kept in coin), out[6] = the lowest line's price, out[7] = coin held at the end */
int inf_run(const double *o, const double *h, const double *l, const double *c, const double *tk, long i0, long i1,
            double g, double floor_frac, double invest, double fm, double ft, double *out) {
    inf_t s;
    double peak, mdd = 0.0, v, pmin;
    long i, oor = 0;
    s.p0 = o[i0]; s.lg = log(1.0 + g); s.fm = fm;
    s.kmin = -(int)floor(log(1.0 / floor_frac) / s.lg + 1e-9);
    /* cash must cover every buy down to the lowest line: each costs V * g / (1 + g) plus the maker fee */
    s.V = invest / ((1.0 + ft) + (double)(-s.kmin) * (g / (1.0 + g)) * (1.0 + fm));
    s.coin = s.V / s.p0;
    s.fees = s.V * ft;
    s.cash = invest - s.V * (1.0 + ft);
    s.k = 0; s.fills = 0;
    pmin = inf_p(&s, s.kmin);
    peak = invest;
    for (i = i0; i < i1; i++) {
        double e1 = c[i] >= o[i] ? l[i] : h[i], e2 = c[i] >= o[i] ? h[i] : l[i];
        inf_leg(&s, o[i], e1, tk[i]);
        inf_leg(&s, e1, e2, tk[i]);
        inf_leg(&s, e2, c[i], tk[i]);
        if (c[i] < pmin) oor++;
        v = s.cash + s.coin * c[i];
        if (v > peak) peak = v;
        if (1.0 - v / peak > mdd) mdd = 1.0 - v / peak;
    }
    out[0] = s.cash + s.coin * c[i1 - 1];
    out[1] = s.fees; out[2] = (double)s.fills; out[3] = (double)oor; out[4] = mdd;
    out[5] = s.V; out[6] = pmin; out[7] = s.coin;
    return 0;
}

/* ---------- DCA bot (3Commas / Binance Spot DCA): base order + nso safety orders + take profit ---------- */
/* out[3] = rounds closed at take profit, out[5] = the worst bag (most negative unrealized P&L of an open round, USDT,
 * at a bar's close), out[6] = bars with every safety order filled, out[7] = the longest round in bars (open at the
 * end counts), out[8] = unrealized P&L of the round still open at the end, out[9] = safety orders filled */
int dca_run(const double *o, const double *h, const double *l, const double *c, const double *tk, long i0, long i1,
            double dev, double vscale, double tp, int nso, double invest, double fm, double ft, double *out) {
    double unit, tot = 1.0, sz[64], px[64], cash = invest, coin = 0.0, cost = 0.0, fees = 0.0, tpp = 0.0;
    double peak = invest, mdd = 0.0, v, worst = 0.0, legs[4];
    long i, next_bo = i0, rounds = 0, fills = 0, full = 0, start = 0, longest = 0, sofills = 0;
    int k, filled = 0, inround = 0, L;
    if (nso > 63) nso = 63;
    for (k = 0; k < nso; k++) tot += pow(vscale, (double)k);
    unit = invest / tot;
    for (k = 0; k < nso; k++) sz[k] = unit * pow(vscale, (double)k);
    for (i = i0; i < i1; i++) {
        if (!inround && i >= next_bo) {
            double p = o[i];
            coin = unit / p; cost = unit;
            cash -= unit * (1.0 + ft); fees += unit * ft;
            for (k = 0; k < nso; k++) px[k] = p * (1.0 - dev * (double)(k + 1));
            filled = 0; inround = 1; start = i; fills++;
            tpp = (cost / coin) * (1.0 + tp);
        }
        legs[0] = o[i];
        legs[1] = c[i] >= o[i] ? l[i] : h[i];
        legs[2] = c[i] >= o[i] ? h[i] : l[i];
        legs[3] = c[i];
        for (L = 0; L < 3 && inround; L++) {
            double a = legs[L], b = legs[L + 1];
            if (b < a) {
                while (filled < nso && px[filled] >= b + tk[i]) {
                    double p = px[filled], q = sz[filled] / p;
                    coin += q; cost += sz[filled];
                    cash -= sz[filled] * (1.0 + fm); fees += sz[filled] * fm;
                    filled++; fills++; sofills++;
                    tpp = (cost / coin) * (1.0 + tp);
                }
            } else if (b > a) {
                if (tpp <= b - tk[i]) {
                    cash += coin * tpp * (1.0 - fm); fees += coin * tpp * fm;
                    coin = 0.0; cost = 0.0; inround = 0; rounds++; fills++;
                    if (i - start + 1 > longest) longest = i - start + 1;
                    next_bo = i + 2; /* 60-second cooldown: the open of the bar after next */
                }
            }
        }
        if (inround) {
            double u = coin * c[i] - cost;
            if (u < worst) worst = u;
            if (filled == nso) full++;
        }
        v = cash + coin * c[i];
        if (v > peak) peak = v;
        if (1.0 - v / peak > mdd) mdd = 1.0 - v / peak;
    }
    if (inround && i1 - start > longest) longest = i1 - start;
    out[0] = cash + coin * c[i1 - 1];
    out[1] = fees; out[2] = (double)fills; out[3] = (double)rounds; out[4] = mdd;
    out[5] = worst; out[6] = (double)full; out[7] = (double)longest;
    out[8] = inround ? coin * c[i1 - 1] - cost : 0.0;
    out[9] = (double)sofills;
    return 0;
}
