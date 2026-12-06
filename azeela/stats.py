"""Uji statistik: null model curveball (Strona et al., 2014), koreksi Benjamini-Hochberg, selisih setoran terkontrol."""
from __future__ import annotations
import numpy as np
import pandas as pd


def curveball_samples(M, n_samples=1000, seed=42, burn=None, thin=None) -> np.ndarray:
    """Matriks null dengan ukuran keranjang (jumlah baris) & frekuensi produk (jumlah kolom) identik. Hasil (S, n, k) bool."""
    rng = np.random.default_rng(seed); M = np.asarray(M, bool); n = M.shape[0]
    rows = [set(np.flatnonzero(r)) for r in M]
    burn = burn or 20 * n; thin = thin or 2 * n

    def trade():
        a, b = rng.choice(n, 2, replace=False); ra, rb = rows[a], rows[b]
        ao = list(ra - rb); bo = list(rb - ra)
        if not ao or not bo:
            return
        pool = ao + bo; rng.shuffle(pool); k = len(ao)
        inter = ra & rb; rows[a] = inter | set(pool[:k]); rows[b] = inter | set(pool[k:])

    for _ in range(burn):
        trade()
    out = np.zeros((n_samples,) + M.shape, bool)
    for s in range(n_samples):
        for _ in range(thin):
            trade()
        for i, r in enumerate(rows):
            if r:
                out[s, i, list(r)] = True
    return out


def null_test(M, itemsets, cols, stack):
    """Kemunculan bersama amatan vs null: obs, null, clift (lift terkontrol), p satu sisi."""
    M = np.asarray(M, bool); idx = {c: i for i, c in enumerate(cols)}; res = []
    for its in itemsets:
        j = [idx[c] for c in its]
        obs = M[:, j].all(1).sum(); nul = stack[:, :, j].all(2).sum(1); mu = nul.mean()
        res.append((int(obs), float(mu), obs / mu if mu > 0 else np.nan, (1 + (nul >= obs).sum()) / (1 + len(nul))))
    return pd.DataFrame(res, columns=["obs", "null", "clift", "p"], index=list(itemsets))


def bh(p):
    p = np.asarray(p, float); n = len(p)
    if n == 0:
        return p
    o = np.argsort(p); ranked = p[o] * n / np.arange(1, n + 1)
    adj = np.minimum.accumulate(ranked[::-1])[::-1]; out = np.empty(n); out[o] = np.minimum(adj, 1)
    return out


def strat_diff(mask, y, k, nperm=1000, seed=42):
    """Selisih setoran hari 'paket laku' vs hari lain dengan jumlah jenis laku sama; p dua sisi (permutasi dalam strata)."""
    rng = np.random.default_rng(seed); mask = np.asarray(mask, bool); y = np.asarray(y, float); k = np.asarray(k)
    groups = [np.where(k == g)[0] for g in np.unique(k)]

    def d(m):
        num = 0.0; w = 0
        for s in groups:
            a = m[s]; na = a.sum()
            if 0 < na < len(s):
                num += na * (y[s][a].mean() - y[s][~a].mean()); w += na
        return (num / w if w else np.nan), w

    obs, w = d(mask)
    if w == 0 or nperm == 0:
        return obs, w, np.nan
    perms = np.empty(nperm)
    for i in range(nperm):
        m2 = mask.copy()
        for s in groups:
            m2[s] = rng.permutation(mask[s])
        perms[i] = d(m2)[0]
    return obs, w, (1 + (np.abs(perms) >= abs(obs)).sum()) / (1 + nperm)
