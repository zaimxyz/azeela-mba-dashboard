"""Optimasi isi tas (knapsack 0-1) dan isi tas personal dengan shrinkage."""
from __future__ import annotations
import warnings
import numpy as np
import pandas as pd
import pulp
from . import config as C

warnings.filterwarnings("ignore", message=".*deprecat.*")
warnings.filterwarnings("ignore", category=DeprecationWarning)


def product_params(Bd, It, MP, ids):
    b = Bd[Bd.ID_Transaksi.isin(ids)]; i = It[It.ID_Transaksi.isin(ids)]
    g = b.groupby("Produk").agg(dibawa=("ID_Transaksi", "nunique"), laku=("Laku_(1/0)", "sum"))
    g = g.join(i.groupby("Produk").Nilai_Rp.sum().rename("nilai")).fillna(0)
    g["kat"] = g.index.map(MP.Kategori)
    return g


def value_table(g, m=C.SHRINK_CAT):
    """v = p (peluang laku, di-shrink ke kategori) x r (nilai rata-rata saat laku)."""
    g = g.copy()
    kat = g.groupby("kat").agg(l=("laku", "sum"), d=("dibawa", "sum"), nv=("nilai", "sum"))
    kat["p"] = kat.l / kat.d; kat["r"] = kat.nv / kat.l
    g["p_raw"] = g.laku / g.dibawa
    g["p"] = (g.laku + m * g.kat.map(kat.p)) / (g.dibawa + m)
    g["r"] = (g.nilai / g.laku.where(g.laku > 0)).fillna(g.kat.map(kat.r))
    g["v"] = g.p * g.r
    g["v_raw"] = g.nilai / g.dibawa
    return g


def fashion_slot(g):
    f = g[g.kat == "FASHION"]
    if f.dibawa.sum() == 0:
        return dict(v=0.0, p=0.0, dibawa=0, laku=0)
    return dict(v=float(f.nilai.sum() / f.dibawa.sum()), p=float(f.laku.sum() / f.dibawa.sum()),
                dibawa=int(f.dibawa.sum()), laku=int(f.laku.sum()))


def solve(v: dict, cand, cats: dict, knf: int, required_cats=C.NONFASHION_CATS):
    """Pilih <= knf produk non-fashion yang memaksimalkan estimasi setoran, minimal 1 produk per kategori."""
    knf = int(max(0, min(knf, len(cand))))
    pr = pulp.LpProblem("isi_tas", pulp.LpMaximize)
    x = {p: pulp.LpVariable(f"x{k}", cat="Binary") for k, p in enumerate(cand)}
    pr += pulp.lpSum(v[p] * x[p] for p in cand)
    pr += pulp.lpSum(x.values()) <= knf
    if knf >= len(required_cats):
        for c in required_cats:
            ps = [p for p in cand if cats[p] == c]
            if ps:
                pr += pulp.lpSum(x[p] for p in ps) >= 1
    st = pr.solve(pulp.PULP_CBC_CMD(msg=0))
    return dict(status=pulp.LpStatus[st], sel=sorted(p for p in cand if x[p].value() and x[p].value() > 0.5),
                obj=float(pulp.value(pr.objective) or 0))


def shrink_personal(gs, G, m):
    if np.isinf(m):
        return G[["p", "r", "v"]].copy()
    p = (gs.laku + m * G.p) / (gs.dibawa + m); r = (gs.nilai + m * G.r) / (gs.laku + m)
    p = p.where(gs.dibawa + m > 0, G.p); r = r.where(gs.laku + m > 0, G.r)
    return pd.DataFrame(dict(p=p, r=r, v=p * r))
