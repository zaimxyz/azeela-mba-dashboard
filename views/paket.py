import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from azeela import ui
from azeela.state import model, model_key, stack
from azeela.stats import null_test, strat_diff

ui.setup("Simulator paket", "Pilih 2 atau 3 produk. Dashboard menghitung seberapa sering produk itu laku bersama, apakah polanya nyata atau kebetulan, dan berapa diskon yang masih masuk akal.")
M = model(); V = M["data"]["V"]; X = M["data"]["X"]; MP = M["data"]["MP"]
final = set(M["iterasi2_4"]["final"].index)
prods = sorted([c for c in X.columns if c != "FASHION"], key=lambda p: -X[p].sum())
B = M["paket"]
default = list(sorted(B.iloc[0].itemset)) if len(B) else prods[:2]

with st.expander("Paket yang lolos semua uji di model"):
    if len(B):
        ex = pd.DataFrame({"Paket": B.paket.map(lambda s: " + ".join(ui.nice(x) for x in s.split(" + "))), "Hari laku bersama": B.n_hari,
                           "Lift terkontrol": B.clift, "Selisih setoran": B.selisih_setoran})
        ui.df_view(ex, fmt={"Hari laku bersama": "int", "Lift terkontrol": "num2", "Selisih setoran": "rp+"})
        ui.note("Selisih setoran: rata-rata setoran pada hari paket laku dikurangi hari lain dengan jumlah jenis laku yang sama.")
    else:
        ui.note("Belum ada paket yang lolos semua uji pada model ini.")

sel = st.multiselect("Produk dalam paket", prods, default=default, max_selections=3, format_func=ui.nice)
if len(sel) < 2:
    st.info("Pilih minimal 2 produk.")
    st.stop()


@st.cache_data(show_spinner="Menghitung…", max_entries=256)
def analyse(key, items):
    items = list(items)
    m = X[items].all(axis=1).values
    nt = null_test(X.values, [frozenset(items)], list(X.columns), stack()).iloc[0]
    d, w, p = strat_diff(m, V.Nilai_Transaksi_Rp.values, V.Jumlah_Produk_Laku.values, nperm=1000, seed=42)
    sup = {i: float(X[i].mean()) for i in items}
    conf = {i: float(m.sum() / max(1, X[[j for j in items if j != i]].all(axis=1).sum())) for i in items}
    month = pd.Series(m, index=V.Tanggal.dt.to_period("M").astype(str)).groupby(level=0).agg(["mean", "sum", "size"])
    return dict(n=int(m.sum()), support=float(m.mean()), sup=sup, conf=conf, clift=float(nt.clift), p=float(nt.p),
                diff=float(d), diff_p=float(p), month=month)


R = analyse(model_key(), tuple(sorted(sel)))
harga = float(sum(MP.Harga_Jual_Rp.get(i, np.nan) for i in sel)); modal = float(sum(MP.Harga_Modal_Rp.get(i, np.nan) for i in sel))
its = frozenset(sel)
if its in final:
    verdict, kind, why = "Pola kuat", "on", "Lolos semua uji di model: signifikan di data latih, tetap ada di periode uji, dan tetap ada tanpa 3 sales terbesar."
elif R["clift"] > 1 and R["p"] < 0.05:
    verdict, kind, why = "Pola ada, belum lolos semua uji", "warn", "Laku bersama lebih sering dari kebetulan pada seluruh data, tapi tidak lolos salah satu uji ketat model (signifikansi setelah koreksi, periode uji, atau kestabilan)."
elif R["clift"] > 1:
    verdict, kind, why = "Lemah, bisa jadi kebetulan", "warn", f"Sedikit lebih sering dari kebetulan, tapi selisihnya belum meyakinkan (p = {ui.num(R['p'], 3)})."
else:
    verdict, kind, why = "Tidak ada pola", "off", "Produk ini tidak laku bersama lebih sering dari kebetulan, setelah ukuran keranjang dan popularitas produk dikendalikan."
ui.status(verdict, why, kind)

if R["n"] < 20:
    ui.status("Data belum cukup", f"Produk ini baru laku bersama di {R['n']} hari. Angka di bawah mudah berubah.", "warn")
cheap = [i for i in sel if MP.Harga_Jual_Rp.get(i, 1e9) < 10000]
if cheap and np.isfinite(R["diff"]) and R["diff"] < 0:
    ui.status("Hati-hati dengan produk murah",
              f"Paket ini berisi {', '.join(ui.nice(c) for c in cheap)}. Hari ketika paket ini laku justru setorannya lebih rendah dari hari lain yang jumlah jenis lakunya sama. "
              "Produk murah sering laku di hari yang sepi produk mahal, jadi paket ini berisiko menurunkan nilai setoran.", "warn")

ui.kpis([
    dict(label="Hari laku bersama", value=float(R["n"]), fmt="num0", delta=f"{ui.pct(R['support'] * 100)} dari {len(V)} setoran"),
    dict(label="Lift terkontrol", value=R["clift"], fmt="num1", delta=f"1,0 = sama dengan kebetulan · p = {ui.num(R['p'], 3)}"),
    dict(label="Selisih setoran saat paket laku", value=R["diff"], fmt="rp",
         delta=f"vs hari dengan jumlah jenis laku sama · p = {ui.num(R['diff_p'], 2)}", tone="up" if R["diff"] > 0 else "down"),
    dict(label="Harga normal paket", value=harga, fmt="rp", delta=f"modal {ui.rp(modal)}" if np.isfinite(modal) else "modal belum tercatat"),
])

st.subheader("Peluang ikut laku")
rows = []
for i in sel:
    rest = [j for j in sel if j != i]
    rows.append({"Jika laku": " + ".join(ui.nice(j) for j in rest), "Ikut laku": ui.nice(i), "Peluang": R["conf"][i] * 100, "Biasanya": R["sup"][i] * 100})
if ui.is_mobile():
    st.markdown("".join(f'<div class="az-step" style="grid-template-columns:1fr"><div><div class="w">Jika {r["Jika laku"]} laku: {r["Ikut laku"]} ikut laku {ui.pct(r["Peluang"], 0)}</div>'
                        f'<div class="s">biasanya {ui.pct(r["Biasanya"], 0)}</div></div></div>' for r in rows), unsafe_allow_html=True)
else:
    ui.df_view(pd.DataFrame(rows), fmt={"Peluang": "pct0", "Biasanya": "pct0"})
r0 = rows[0]
ui.note(f"Cara baca baris pertama: pada hari {r0['Jika laku']} laku, {r0['Ikut laku']} ikut laku di {ui.pct(r0['Peluang'], 0)} hari tersebut, "
        f"padahal biasanya hanya {ui.pct(r0['Biasanya'], 0)}. Angka di sini dihitung dari seluruh data, jadi bisa sedikit beda dari angka di halaman Rekomendasi yang memakai data latih.")

st.subheader("Kapan paling sering laku bersama")
mo = R["month"].reset_index(names="bulan")
lab = [f"{ui.BULAN[pd.Period(b).month - 1]}<br>{str(pd.Period(b).year)[2:]}" if ui.is_mobile() else ui.bln(pd.Period(b).start_time) for b in mo.bulan]
fig = go.Figure(go.Bar(x=lab, y=mo["mean"] * 100, marker_color=ui.BLUE,
                       customdata=np.c_[mo["sum"], mo["size"]], hovertemplate="%{y:.1f}% setoran<br>%{customdata[0]} dari %{customdata[1]} setoran<extra></extra>"))
fig.add_hline(y=5, line=dict(color=ui.SUBTLE, dash="dot", width=1), annotation_text="5%", annotation_position="top left", annotation_font=dict(size=11, color=ui.MUTED))
fig.update_layout(yaxis=dict(title="" if ui.is_mobile() else "% setoran", ticksuffix="%"), xaxis=dict(tickangle=0), bargap=0.35)
ui.chart(fig, 260, 220)

st.subheader("Diskon dan titik impas")
if not np.isfinite(modal) or harga <= modal:
    ui.note("Harga modal salah satu produk belum tercatat, jadi titik impas tidak bisa dihitung.")
else:
    lb = harga - modal
    d = st.slider("Diskon paket (Rp)", 0, int(lb // 500 * 500), min(5000, int(lb * 0.3 // 500 * 500)), step=500, format="Rp%d")
    per_bulan = R["n"] / max(1, len(R["month"]))
    need = lb / (lb - d) - 1 if d < lb else np.inf
    c1, c2 = st.columns([2, 3])
    with c1:
        st.markdown(f"Laba kotor per paket turun dari {ui.rp(lb)} menjadi {ui.rp(lb - d)}.")
        st.markdown(f"Supaya laba total tidak turun, paket harus laku minimal {ui.pct(need * 100, 0)} lebih sering: "
                    f"dari sekitar {ui.num(per_bulan, 1)} menjadi {ui.num(per_bulan * (1 + need), 1)} hari per bulan.")
        ui.note("Memakai harga jual dan modal di Master_Produk, dan menganggap tanpa diskon paket tetap laku seperti sekarang. Uji coba di lapangan tetap diperlukan.")
    with c2:
        ds = np.arange(0, lb * 0.9, max(250, lb / 60)); ys = (lb / (lb - ds) - 1) * 100
        f2 = go.Figure(go.Scatter(x=ds, y=ys, mode="lines", line=dict(color=ui.BLUE, width=2), hovertemplate="Diskon Rp%{x:,.0f}: perlu +%{y:.0f}%<extra></extra>"))
        f2.add_trace(go.Scatter(x=[d], y=[need * 100], mode="markers", marker=dict(size=10, color=ui.INK), hoverinfo="skip"))
        f2.update_layout(showlegend=False, xaxis=dict(title="Diskon (Rp)", tickformat=",.0f"), yaxis=dict(title="" if ui.is_mobile() else "Kenaikan yang dibutuhkan", ticksuffix="%", rangemode="tozero"))
        ui.chart(f2, 240, 220)
