"""Pipeline lengkap: data -> FP-Growth -> curveball + BH -> validasi temporal & kestabilan -> evaluasi paket,
urutan penawaran -> optimasi isi tas umum & personal -> aturan aktivasi Paket Sekolah."""
from __future__ import annotations
import datetime as dt
import hashlib
import time
import numpy as np
import pandas as pd
from mlxtend.frequent_patterns import fpgrowth, association_rules
from . import config as C
from .data import read_workbook, prepare, default_cut
from .stats import curveball_samples, null_test, bh, strat_diff
from .bag import product_params, value_table, fashion_slot, solve, shrink_personal

MODEL_VERSION = 1


def _rname(a, c):
    return " + ".join(sorted(a)) + " → " + " + ".join(sorted(c))


def paket_signal(V, X, items=C.PAKET_SEKOLAH, window=C.PAKET_WINDOW_DAYS, min_tx=10):
    """Sinyal harian: support paket pada `window` hari sebelum tanggal d (tanpa hari d)."""
    if not all(i in X.columns for i in items):
        return pd.DataFrame(columns=["Tanggal", "sinyal", "n_window", "n", "k", "aktif"])
    pk = X.loc[V.index, list(items)].all(axis=1)
    D = pd.DataFrame(dict(Tanggal=V.Tanggal.values, pk=pk.values))
    rows = []
    for d in sorted(D.Tanggal.unique()):
        w = D[(D.Tanggal < d) & (D.Tanggal >= d - pd.Timedelta(days=window))]
        if len(w) < min_tx:
            continue
        cur = D[D.Tanggal == d]
        rows.append(dict(Tanggal=pd.Timestamp(d), sinyal=float(w.pk.mean()), n_window=len(w), n=len(cur), k=int(cur.pk.sum())))
    R = pd.DataFrame(rows)
    if len(R):
        R["aktif"] = R.sinyal >= C.PAKET_THRESHOLD
    return R


def signal_for_date(V, X, date, items=C.PAKET_SEKOLAH, window=C.PAKET_WINDOW_DAYS):
    date = pd.Timestamp(date)
    w = V[(V.Tanggal < date) & (V.Tanggal >= date - pd.Timedelta(days=window))]
    if len(w) == 0 or not all(i in X.columns for i in items):
        return dict(sinyal=np.nan, n=0, aktif=False)
    s = float(X.loc[w.index, list(items)].all(axis=1).mean())
    return dict(sinyal=s, n=len(w), aktif=s >= C.PAKET_THRESHOLD)


def build_model(src, cut=None, n_null=C.N_NULL, n_boot=2000, progress=None, source_name="dataset.xlsx"):
    t0 = time.time()

    def step(msg, frac):
        if progress:
            progress(msg, frac)

    raw = bytes(src) if isinstance(src, (bytes, bytearray)) else open(src, "rb").read()
    step("Membaca & memeriksa data", 0.02)
    d = prepare(read_workbook(raw))
    V, X, MP, Bd, It = d["V"], d["X"], d["MP"], d["Bd"], d["It"]
    cut = pd.Timestamp(cut) if cut is not None else default_cut(V, C.TEST_SHARE)
    tr = (V.Tanggal < cut).values
    if tr.sum() < 50 or (~tr).sum() < 20:
        raise ValueError("Pembagian latih/uji terlalu kecil (butuh >=50 transaksi latih dan >=20 uji).")
    cols = list(X.columns)
    top3 = V.Sales.value_counts().index[:3].tolist()
    D = {"train": X[tr], "test": X[~tr], "nontop3": X[~V.Sales.isin(top3).values], "all": X}

    S = {}
    for i, k in enumerate(["train", "test", "nontop3", "all"]):
        step(f"Null model curveball: data {k} ({n_null} sampel)", 0.05 + 0.13 * i)
        S[k] = curveball_samples(D[k].values, n_null, seed=C.SEED)

    # iterasi 1: FP-Growth
    step("FP-Growth & aturan asosiasi", 0.58)
    f = fpgrowth(D["train"], min_support=C.MIN_SUPPORT, use_colnames=True, max_len=C.MAX_LEN)
    r = association_rules(f, num_itemsets=len(D["train"]), metric="confidence", min_threshold=C.MIN_CONFIDENCE)
    r = r[["antecedents", "consequents", "antecedent support", "consequent support", "support", "confidence", "lift"]].reset_index(drop=True)
    r["itemset"] = [frozenset(a) | frozenset(c) for a, c in zip(r.antecedents, r.consequents)]
    r["rule"] = [_rname(a, c) for a, c in zip(r.antecedents, r.consequents)]
    its = sorted(set(r.itemset), key=lambda s: (len(s), sorted(s)))

    # iterasi 2-4: signifikansi, temporal, kestabilan
    step("Uji signifikansi, validasi temporal & kestabilan", 0.62)
    t = null_test(D["train"].values, its, cols, S["train"]); t["q"] = bh(t.p.values)
    t["lolos_train"] = (t.q < C.FDR_Q) & (t.clift > 1)
    te = null_test(D["test"].values, its, cols, S["test"]); nt = null_test(D["nontop3"].values, its, cols, S["nontop3"])
    t["test_obs"] = te.obs; t["test_null"] = te.null; t["test_clift"] = te.clift; t["test_p"] = te.p
    t["nontop3_clift"] = nt.clift; t["nontop3_p"] = nt.p
    t["lolos_temporal"] = t.lolos_train & (t.test_clift > 1)
    t["lolos_final"] = t.lolos_temporal & (t.nontop3_clift > 1)
    fin = t[t.lolos_final].copy()

    Xt, Xu = D["train"], D["test"]
    rf = r[r.itemset.isin(fin.index)].copy()

    def _cs(Xd, a, c):
        A = Xd[list(a)].all(axis=1); B = Xd[list(c)].all(axis=1); na = A.sum()
        return (A & B).mean(), ((A & B).sum() / na if na else np.nan), int(na)
    tst = [_cs(Xu, a, c) for a, c in zip(rf.antecedents, rf.consequents)]
    rf["test_support"] = [x[0] for x in tst]; rf["test_confidence"] = [x[1] for x in tst]; rf["test_n_ante"] = [x[2] for x in tst]

    # evaluasi paket
    step("Evaluasi nilai paket", 0.68)
    y = V.Nilai_Transaksi_Rp.values; k = V.Jumlah_Produk_Laku.values
    harga = MP.Harga_Jual_Rp
    bund = []
    for s_ in fin.index:
        m = X[list(s_)].all(axis=1).values
        dA, wA, pA = strat_diff(m, y, k, nperm=1000, seed=C.SEED)
        best = rf[rf.itemset == s_].sort_values("confidence", ascending=False).iloc[0]
        bund.append(dict(itemset=s_, paket=" + ".join(sorted(s_)), n_item=len(s_), n_hari=int(m.sum()), n_uji=int(m[~tr].sum()),
                         harga=float(sum(harga.get(i, np.nan) for i in s_)), selisih_setoran=dA, p_selisih=pA,
                         clift=fin.loc[[s_], "clift"].iloc[0], q=fin.loc[[s_], "q"].iloc[0], test_clift=fin.loc[[s_], "test_clift"].iloc[0],
                         nontop3_clift=fin.loc[[s_], "nontop3_clift"].iloc[0], aturan_terbaik=best.rule, confidence=best.confidence))
    B = pd.DataFrame(bund)
    if len(B):
        B = B.sort_values(["n_item", "clift"], ascending=[True, False]).reset_index(drop=True)

    # urutan penawaran
    rA = It.groupby("Produk").Nilai_Rp.sum() / It.groupby("Produk").ID_Transaksi.nunique()
    off = []
    for _, row in rf.iterrows():
        if len(row.consequents) != 1:
            continue
        c = next(iter(row.consequents)); a = sorted(row.antecedents)
        A = Xu[a].all(axis=1); Bc = Xu[c]; nA = int(A.sum())
        off.append(dict(rule=row.rule, ante=tuple(a), cons=c, conf_latih=row.confidence, base_latih=Xt[c].mean(),
                        nA_uji=nA, conf_uji=(A & Bc).sum() / nA if nA else np.nan, base_uji=Bc.mean(),
                        nilai_cons=float(rA.get(c, np.nan)), ev_latih=(row.confidence - Xt[c].mean()) * rA.get(c, np.nan)))
    O = pd.DataFrame(off, columns=["rule", "ante", "cons", "conf_latih", "base_latih", "nA_uji", "conf_uji", "base_uji", "nilai_cons", "ev_latih"])
    O = O.sort_values("ev_latih", ascending=False).reset_index(drop=True)

    # isi tas umum
    step("Optimasi isi tas umum", 0.74)
    tr_ids = V.index[tr]; te_ids = V.index[~tr]
    gL_all = value_table(product_params(Bd, It, MP, tr_ids)); gU_all = product_params(Bd, It, MP, te_ids)
    FL = fashion_slot(gL_all); FU = fashion_slot(gU_all)
    cand = [p for p in gL_all.index if gL_all.loc[p, "kat"] != "FASHION" and gL_all.loc[p, "dibawa"] >= C.CAND_MIN_DAYS
            and p in gU_all.index and gU_all.loc[p, "dibawa"] > 0]
    gL = gL_all.loc[cand]; cats = {p: MP.loc[p, "Kategori"] for p in cand}
    vL = gL.v.to_dict()
    KR = range(8, len(cand) + C.FASHION_SLOTS + 1)
    S1 = {K: solve(vL, cand, cats, K - C.FASHION_SLOTS) for K in KR}
    gU = gU_all.reindex(cand).fillna(0); vU = (gU.nilai / gU.dibawa.replace(0, np.nan)).fillna(0)

    # isi tas personal
    step("Isi tas personal (shrinkage + validasi internal)", 0.80)

    def gparams(ids):
        return product_params(Bd, It, MP, ids).reindex(cand).fillna(0).assign(kat=lambda q: q.index.map(MP.Kategori))

    def gvalue(ids):
        return value_table(product_params(Bd, It, MP, ids)).reindex(cand)

    def eval_v(ids, fallback):
        g = gparams(ids); raw = g.nilai / g.dibawa.replace(0, np.nan); use = g.dibawa >= 5
        return raw.where(use, fallback).to_dict(), int((~use).sum())

    cnt_tr = V[tr].Sales.value_counts(); cnt_te = V[~tr].Sales.value_counts()
    pers = [s for s in V.Sales.value_counts().index if s in cnt_tr.index and cnt_tr[s] >= C.PERSONAL_MIN_TRAIN
            and cnt_te.get(s, 0) >= C.PERSONAL_MIN_TEST]
    KNF = {K: K - C.FASHION_SLOTS for K in (15, 20, 25, 26) if K - C.FASHION_SLOTS <= len(cand)}
    G = gvalue(tr_ids)
    val_rows = []
    for s in pers:
        ids = V[(V.Sales == s) & tr].sort_values("Tanggal").index; ncut = int(round(len(ids) * 0.7)); fit, val = ids[:ncut], ids[ncut:]
        Gi = gvalue(tr_ids.difference(val)); gs = gparams(fit)
        fb = gparams(tr_ids.difference(val)); fb = (fb.nilai / fb.dibawa.replace(0, np.nan)).fillna(0)
        vval, _ = eval_v(val, fb); full = sum(vval[p] for p in cand)
        for m in C.PERSONAL_M_GRID:
            Pv = shrink_personal(gs, Gi, m).v.to_dict()
            for K, kn in KNF.items():
                bag = solve(Pv, cand, cats, kn)["sel"]
                val_rows.append(dict(sales=s, m=m, K=K, pct=sum(vval[p] for p in bag) / full * 100 if full else np.nan))
    VR = pd.DataFrame(val_rows)
    if len(VR):
        score = VR.groupby("m").pct.mean(); best = score[score == score.max()].index
        m_star = float(min(best, key=lambda m: -m if np.isfinite(m) else -1e9))  # seri -> m terbesar (konservatif)
    else:
        m_star = float("inf")
    rng = np.random.default_rng(C.SEED); MOD = {}; EV = []
    for s in pers:
        ids_tr = V[(V.Sales == s) & tr].index; ids_te = V[(V.Sales == s) & ~tr].index
        gs = gparams(ids_tr); P = shrink_personal(gs, G, m_star); Pv = P.v.to_dict()
        bags = {K: solve(Pv, cand, cats, K - C.FASHION_SLOTS)["sel"] for K in KR}
        vte, nfb = eval_v(ids_te, vU)
        te_list = list(ids_te); n = len(te_list)
        bb = Bd[Bd.ID_Transaksi.isin(te_list) & Bd.Produk.isin(cand)]; ii = It[It.ID_Transaksi.isin(te_list) & It.Produk.isin(cand)]
        Dm = pd.crosstab(bb.ID_Transaksi, bb.Produk).reindex(index=te_list, columns=cand, fill_value=0).values.astype(float)
        Nm = ii.pivot_table(index="ID_Transaksi", columns="Produk", values="Nilai_Rp", aggfunc="sum").reindex(index=te_list, columns=cand).fillna(0).values
        pos = {t_: j for j, t_ in enumerate(te_list)}
        W = np.zeros((n_boot, n))
        for b_ in range(n_boot):
            for t_ in rng.choice(te_list, n, replace=True):
                W[b_, pos[t_]] += 1
        dib = W @ Dm; nil = W @ Nm
        with np.errstate(divide="ignore", invalid="ignore"):
            vb = np.where(dib >= 5, nil / np.where(dib > 0, dib, np.nan), vU.reindex(cand).values[None, :])
        for K in KNF:
            ip = [cand.index(p) for p in bags[K]]; ig = [cand.index(p) for p in S1[K]["sel"]]
            arr = vb[:, ip].sum(1) - vb[:, ig].sum(1)
            a = sum(vte[p] for p in bags[K]); g0 = sum(vte[p] for p in S1[K]["sel"])
            EV.append(dict(sales=s, K=K, n_latih=len(ids_tr), n_uji=n, umum=g0, personal=a, selisih=a - g0,
                           ci_lo=np.percentile(arr, 2.5) if n_boot else np.nan, ci_hi=np.percentile(arr, 97.5) if n_boot else np.nan,
                           masuk=sorted(set(bags[K]) - set(S1[K]["sel"])), keluar=sorted(set(S1[K]["sel"]) - set(bags[K])),
                           produk_fallback=nfb))
        w = gs.dibawa / (gs.dibawa + m_star) if np.isfinite(m_star) else gs.dibawa * 0
        MOD[s] = dict(nilai=P.assign(bobot_sales=w, dibawa_latih=gs.dibawa), isi_tas=bags)
    EV = pd.DataFrame(EV)

    # pola bulanan & pemantauan
    step("Pola bulanan, profil & data pemantauan", 0.92)
    per = V.Tanggal.dt.to_period("M").astype(str)
    heat = X.groupby(per.values).mean().T * 100
    heat_n = per.value_counts().sort_index()
    sig = paket_signal(V, X)
    prof = {}
    for s in pers:
        Vs = V[V.Sales == s]
        prof[s] = dict(n=len(Vs), aov=float(Vs.Nilai_Transaksi_Rp.mean()), jenis=float(Vs.Jumlah_Produk_Laku.mean()),
                       support=(X.loc[Vs.index].mean() * 100), support_lain=(X.loc[V.index.difference(Vs.index)].mean() * 100))

    step("Selesai", 1.0)
    return dict(
        versi=MODEL_VERSION, dibuat=dt.datetime.now().isoformat(timespec="seconds"), sumber=source_name,
        md5=hashlib.md5(raw).hexdigest(), waktu_detik=round(time.time() - t0, 1),
        param=dict(min_support=C.MIN_SUPPORT, min_confidence=C.MIN_CONFIDENCE, max_len=C.MAX_LEN, n_null=n_null, seed=C.SEED,
                   fdr_q=C.FDR_Q, cut=str(cut.date()), top3=top3, K=C.K_DEFAULT, fashion_slots=C.FASHION_SLOTS,
                   shrink_kategori=C.SHRINK_CAT, m_personal=m_star, paket_sekolah=list(C.PAKET_SEKOLAH),
                   paket_window=C.PAKET_WINDOW_DAYS, paket_threshold=C.PAKET_THRESHOLD),
        data=dict(V=V, X=X, MP=MP, Bd=Bd[["ID_Transaksi", "Tanggal", "Sales", "Produk", "kat", "Laku_(1/0)"]],
                  It=It[["ID_Transaksi", "Tanggal", "Sales", "Produk", "kat", "Qty", "Nilai_Rp"]], fashion=d["fashion"]),
        iterasi1=dict(frequent_itemsets=f, rules=r),
        iterasi2_4=dict(itemset_uji=t, final=fin, rules_final=rf),
        paket=B, penawaran=O,
        isi_tas=dict(kandidat=cand, kategori=cats, nilai_latih=gL, nilai_uji=gU, nilai_uji_v=vU, fashion_latih=FL, fashion_uji=FU, S1=S1),
        personal=dict(sales=pers, m=m_star, validasi=VR, evaluasi=EV, model=MOD),
        pola=dict(heatmap=heat, n_bulan=heat_n, profil=prof),
        paket_sekolah=sig,
        null_all=dict(packed=np.packbits(S["all"], axis=-1), shape=S["all"].shape, cols=cols),
    )


def null_stack(model):
    p = model["null_all"]; S, n, k = p["shape"]
    return np.unpackbits(p["packed"], axis=-1, count=k).astype(bool)
