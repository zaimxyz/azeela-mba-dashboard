import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from azeela import ui
from azeela.config import RAMADAN
from azeela.pipeline import signal_for_date
from azeela.state import model

ui.setup("Ringkasan & pemantauan",
         "Setoran harian dibandingkan dengan masa sebelum rekomendasi dipakai. Satu baris data = setoran satu sales dalam satu hari.")
M = model(); V = M["data"]["V"]; X = M["data"]["X"]; Bd = M["data"]["Bd"]
cut = pd.Timestamp(M["param"]["cut"])
days = sorted(V[V.Tanggal >= cut].Tanggal.dt.normalize().unique())

c1, c2 = st.columns([3, 2], vertical_alignment="bottom")
with c1:
    if len(days) > 1:
        upto = st.select_slider("Putar ulang sampai tanggal", options=days, value=days[-1], format_func=ui.tgl,
                                help="Menampilkan keadaan dashboard seolah-olah data baru masuk sampai tanggal ini.")
    else:
        upto = days[-1] if days else V.Tanggal.max()
with c2:
    pick = st.multiselect("Sales", sorted(V.Sales.unique()), placeholder="Semua sales", format_func=ui.nice)
upto = pd.Timestamp(upto)
Vf = V if not pick else V[V.Sales.isin(pick)]
basef = Vf[Vf.Tanggal < cut]; mon = Vf[(Vf.Tanggal >= cut) & (Vf.Tanggal <= upto)]
last7 = mon[mon.Tanggal > upto - pd.Timedelta(days=7)]


def delta(cur, ref, kind="num"):
    if not len(cur) or not np.isfinite(ref) or ref == 0:
        return "belum ada pembanding", ""
    d = cur.mean() / ref * 100 - 100
    return f"{ui.pct(d, sign=True)} vs masa sebelum ({ui.rp(ref) if kind == 'rp' else ui.num(ref)})", ("up" if d > 0 else "down")


d1, t1 = delta(last7.Nilai_Transaksi_Rp, basef.Nilai_Transaksi_Rp.mean(), "rp")
d2, t2 = delta(last7.Jumlah_Produk_Laku, basef.Jumlah_Produk_Laku.mean())
sig = signal_for_date(V, X, upto + pd.Timedelta(days=1))
ui.kpis([
    dict(label="Setoran rata-rata, 7 hari", value=float(last7.Nilai_Transaksi_Rp.mean()) if len(last7) else np.nan, fmt="rp", delta=d1, tone=t1),
    dict(label="Jenis laku per setoran, 7 hari", value=float(last7.Jumlah_Produk_Laku.mean()) if len(last7) else np.nan, fmt="num1", delta=d2, tone=t2),
    dict(label="Setoran masuk, 7 hari", value=float(len(last7)), fmt="num0", delta=f"{last7.Sales.nunique()} sales aktif"),
    dict(label="Paket Sekolah besok", value="Aktif" if sig["aktif"] else "Nonaktif", fmt="text",
         delta=f"laku bersama {ui.pct(sig['sinyal'] * 100 if np.isfinite(sig['sinyal']) else np.nan)} dalam 14 hari; aktif bila ≥5%"),
])
if not len(last7):
    ui.note("Belum ada setoran pada 7 hari terakhir untuk pilihan ini.")

st.subheader("Tren mingguan")
metric = st.segmented_control("Ukuran", ["Setoran rata-rata", "Jenis laku per setoran"], default="Setoran rata-rata", label_visibility="collapsed")
col = "Jumlah_Produk_Laku" if metric == "Jenis laku per setoran" else "Nilai_Transaksi_Rp"
w = Vf[Vf.Tanggal <= upto].set_index("Tanggal")[col].resample("W-SUN").agg(["mean", "size"]).reset_index()
w = w[w["size"] > 0]
fig = go.Figure()
for a, b in RAMADAN.values():
    a, b = pd.Timestamp(a), pd.Timestamp(b)
    if b >= V.Tanggal.min() and a <= V.Tanggal.max():
        ui.ramadan_band(fig, a, b, label="" if ui.is_mobile() else "Ramadan")
fig.add_trace(go.Scatter(x=w.Tanggal, y=w["mean"], mode="lines+markers", line=dict(color=ui.BLUE, width=2), marker=dict(size=5),
                         customdata=w["size"], text=[ui.tgl(t) for t in w.Tanggal],
                         hovertemplate="Minggu s.d. %{text}<br>%{y:,.0f}<br>%{customdata} setoran<extra></extra>"))
fig.add_hline(y=basef[col].mean(), line=dict(color=ui.SUBTLE, dash="dot", width=1), annotation_text="" if ui.is_mobile() else "rata-rata masa sebelum",
              annotation_position="bottom right", annotation_font=dict(size=11, color=ui.MUTED))
fig.add_vline(x=cut, line=dict(color=ui.INK, width=1))
fig.add_annotation(x=cut, y=0 if ui.is_mobile() else 1, yref="paper", yanchor="bottom", text="mulai pemantauan", showarrow=False, xanchor="left", xshift=4, font=dict(size=11, color=ui.INK))
fig.update_layout(showlegend=False, yaxis=dict(tickformat=",.0f" if col == "Nilai_Transaksi_Rp" else ".1f"))
ui.month_axis(fig, V.Tanggal.min(), upto)
ui.chart(fig, 320, 250)
ui.note("Garis titik-titik = rata-rata masa sebelum. Garis vertikal menandai awal masa pemantauan. Pita kuning menandai Ramadan; setoran rata-rata cenderung turun saat Ramadan, jadi bandingkan dengan hati-hati.")

st.subheader("Per sales selama masa pemantauan")
if len(mon):
    g = mon.groupby("Sales").agg(hari=("Tanggal", "size"), setoran=("Nilai_Transaksi_Rp", "mean"), jenis=("Jumlah_Produk_Laku", "mean"),
                                 dibawa=("Jumlah_Produk_Dibawa", "mean"))
    b = basef.groupby("Sales").Nilai_Transaksi_Rp.mean()
    g["rasio"] = g.jenis / g.dibawa * 100; g["vs"] = (g.setoran / b.reindex(g.index) - 1) * 100
    g = g.sort_values("setoran", ascending=False).reset_index()
    T = pd.DataFrame({"Sales": g.Sales.map(ui.nice), "Hari setor": g.hari, "Setoran rata-rata": g.setoran,
                      "vs masa sebelum": g.vs, "Jenis laku": g.jenis, "Laku dari yang dibawa": g.rasio})
    if ui.is_mobile():
        T = T[["Sales", "Setoran rata-rata", "vs masa sebelum"]].rename(columns={"Setoran rata-rata": "Setoran", "vs masa sebelum": "vs sebelum"})
    ui.df_view(T, fmt={"Hari setor": "int", "Setoran rata-rata": "rp", "Setoran": "rp", "vs sebelum": "pct+", "vs masa sebelum": "pct+", "Jenis laku": "num1", "Laku dari yang dibawa": "pct"})
    ui.note("Tanda – berarti sales itu belum pernah setor di masa sebelum, jadi belum ada pembanding.")
else:
    ui.note("Belum ada setoran di masa pemantauan.")

st.subheader("Sering dibawa, jarang laku")
B = Bd[Bd.ID_Transaksi.isin(mon.index)]; BL = Bd[Bd.ID_Transaksi.isin(basef.index)]
if len(B):
    n = B.ID_Transaksi.nunique()
    p = B.groupby("Produk").agg(dibawa=("ID_Transaksi", "nunique"), laku=("Laku_(1/0)", "mean"))
    p["porsi"] = p.dibawa / n * 100; p["lalu"] = BL.groupby("Produk")["Laku_(1/0)"].mean().reindex(p.index) * 100; p["laku"] *= 100
    p = p[p.porsi >= 30].sort_values("laku").head(8).reset_index()
    ui.df_view(pd.DataFrame({"Produk": p.Produk.map(ui.nice), "Dibawa di": p.porsi, "Laku saat dibawa": p.laku, "Masa sebelum": p.lalu})
               .rename(columns={"Laku saat dibawa": "Laku", "Masa sebelum": "Sebelum"} if ui.is_mobile() else {}),
               fmt={"Dibawa di": "pct0", "Laku saat dibawa": "pct", "Masa sebelum": "pct", "Laku": "pct", "Sebelum": "pct"})
    ui.note("Produk yang dibawa di sedikitnya 30% hari, diurutkan dari yang paling jarang laku. Kandidat untuk dikurangi atau ditukar di Simulator isi tas.")
