import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from azeela import ui
from azeela.state import model

ui.setup("Pola & profil sales", "Produk mana laku di bulan apa, dan apa yang khas dari tiap sales. Data baru mencakup sekitar enam bulan, jadi pola musiman belum bisa dipastikan berulang tiap tahun.")
M = model(); H = M["pola"]["heatmap"]; n = M["pola"]["n_bulan"]; X = M["data"]["X"]; V = M["data"]["V"]
mob = ui.is_mobile()
order = X.mean().sort_values(ascending=False).index
top = st.slider("Jumlah produk ditampilkan", 8, len(order), min(12 if mob else 20, len(order)))
Hs = H.loc[order[:top]]
if mob:
    cols = [f"{ui.BULAN[pd.Period(c).month - 1]}<br>{str(pd.Period(c).year)[2:]}" for c in Hs.columns]
else:
    cols = [f"{ui.bln(pd.Period(c).start_time)}<br><span style='font-size:10px'>{n.get(c, 0)} setoran</span>" for c in Hs.columns]
fig = go.Figure(go.Heatmap(z=Hs.values, x=cols, y=[ui.nice(p) for p in Hs.index], colorscale=[[0, "#ffffff"], [0.5, "#78a9ff"], [1, "#002d9c"]],
                           xgap=1, ygap=1, hovertemplate="%{y}, %{x}: %{z:.1f}% setoran<extra></extra>",
                           colorbar=dict(title="", ticksuffix="%", thickness=8, orientation="h" if mob else "v", y=-0.08 if mob else 0.5, len=0.8)))
fig.update_layout(yaxis=dict(autorange="reversed"), xaxis=dict(side="top"))
for i, c in enumerate(Hs.columns):
    if c == "2025-03":
        fig.add_vrect(x0=i - 0.5, x1=i + 0.5, line=dict(color="#b28600", width=2), fillcolor="rgba(0,0,0,0)")
ui.chart(fig, max(320, 22 * top + 80), max(300, 24 * top + 110))
ui.note("Warna = persentase setoran pada bulan itu yang memuat produk tersebut. Kotak kuning menandai Maret 2025 (Ramadan). Bulan dengan setoran sedikit lebih mudah naik-turun.")

st.subheader("Profil sales")
P = M["pola"]["profil"]
if not P:
    ui.note("Belum ada sales dengan data cukup (minimal 30 setoran latih dan 15 setoran uji).")
else:
    s = st.segmented_control("Sales", list(P), default=list(P)[0], format_func=ui.nice) or list(P)[0]
    p = P[s]
    ui.kpis([dict(label="Setoran tercatat", value=float(p["n"]), fmt="num0"),
             dict(label="Setoran rata-rata", value=p["aov"], fmt="rp", delta=f"semua sales {ui.rp(V.Nilai_Transaksi_Rp.mean())}"),
             dict(label="Jenis laku per setoran", value=p["jenis"], fmt="num1", delta=f"semua sales {ui.num(V.Jumlah_Produk_Laku.mean())}")])
    d = (p["support"] - p["support_lain"]).sort_values()
    sh = pd.concat([d.head(5), d.tail(7)]); sh = sh[~sh.index.duplicated()]; sh = sh[sh.abs() > 0.5]
    fig = go.Figure(go.Bar(x=sh.values, y=[ui.nice(i) for i in sh.index], orientation="h",
                           marker_color=[ui.BLUE if x > 0 else "#a8a8a8" for x in sh.values],
                           customdata=np.c_[p["support"][sh.index], p["support_lain"][sh.index]],
                           hovertemplate="%{y}: %{customdata[0]:.0f}% vs sales lain %{customdata[1]:.0f}%<extra></extra>"))
    fig.update_layout(xaxis=dict(title="Selisih poin persen dibanding sales lain", ticksuffix=" pp", zeroline=True, zerolinecolor=ui.LINE))
    ui.chart(fig, 40 + 26 * len(sh), 50 + 28 * len(sh))
    ui.note("Batang biru = produk yang lebih sering laku di setoran sales ini dibanding sales lain. Sales dengan keranjang besar cenderung unggul di banyak produk sekaligus. "
            "Dugaan profil rute (misalnya dekat sekolah atau permukiman) tidak bisa dipastikan karena data tidak memuat lokasi; konfirmasikan ke perusahaan.")
