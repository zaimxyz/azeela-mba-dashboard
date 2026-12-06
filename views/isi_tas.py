import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from azeela import ui
from azeela.bag import solve
from azeela.config import FASHION_SLOTS, NONFASHION_CATS
from azeela.state import model, model_key

ui.setup("Simulator isi tas", "Centang produk yang mau dibawa. Dashboard memperkirakan setoran per hari dan membandingkannya dengan isi tas terbaik untuk ukuran yang sama.")
M = model(); T = M["isi_tas"]; P = M["personal"]
cand = T["kandidat"]; cats = T["kategori"]; FL = T["fashion_latih"]
c1, c2 = st.columns(2)
with c1:
    who = st.selectbox("Pakai nilai produk dari", ["Umum"] + list(P["sales"]), format_func=lambda x: x if x == "Umum" else f"Khusus {ui.nice(x)}")
with c2:
    nf = st.number_input("Slot fashion", 0, 6, FASHION_SLOTS, help="Fashion dihitung sebagai slot dengan nilai rata-rata per jenis fashion yang dibawa.")
val = (T["nilai_latih"][["p", "r", "v"]] if who == "Umum" else P["model"][who]["nilai"][["p", "r", "v"]]).reindex(cand)
v = val.v.to_dict()
start = P["model"][who]["isi_tas"][26] if who != "Umum" else T["S1"][26]["sel"]
key = f"bag_{who}_{model_key()}"


def set_all(items):
    for p in cand:
        st.session_state[f"{key}_{p}"] = p in items


if f"{key}_init" not in st.session_state:
    set_all(start); st.session_state[f"{key}_init"] = True
b1, b2, _ = st.columns([1, 1, 3])
b1.button("Isi rekomendasi", width="stretch", on_click=set_all, args=(start,))
b2.button("Kosongkan", width="stretch", on_click=set_all, args=([],))


def block(c):
    for p in sorted([p for p in cand if cats[p] == c], key=lambda p: -v[p]):
        st.checkbox(f"{ui.nice(p)} · {ui.rp(v[p])}", key=f"{key}_{p}")


if ui.is_mobile():
    for i, c in enumerate(NONFASHION_CATS):
        n_on = sum(st.session_state.get(f"{key}_{p}", False) for p in cand if cats[p] == c)
        with st.expander(f"{ui.nice(c)} · {n_on} dipilih", expanded=(i == 0)):
            block(c)
else:
    for col, c in zip(st.columns(3), NONFASHION_CATS):
        with col:
            st.markdown(f'<div class="az-cat">{ui.nice(c)}</div>', unsafe_allow_html=True)
            block(c)
chosen = [p for p in cand if st.session_state.get(f"{key}_{p}", False)]
ui.note("Angka di samping produk = perkiraan setoran per hari bila produk itu dibawa (peluang laku × nilai rata-rata saat laku, dari data latih).")

K = len(chosen) + nf
est = sum(v[p] for p in chosen) + nf * FL["v"]
best = solve(v, cand, cats, len(chosen)) if chosen else dict(sel=[], obj=0.0)
best_val = best["obj"] + nf * FL["v"]
full = sum(v.values()) + nf * FL["v"]
miss = [c for c in NONFASHION_CATS if not any(cats[p] == c for p in chosen)]
ok = est >= best_val - 0.5

st.subheader("Hasil")
ui.kpis([
    dict(label="Jenis dibawa", value=float(K), fmt="num0", delta=f"{len(chosen)} non-fashion + {nf} fashion"),
    dict(label="Perkiraan setoran per hari", value=float(est), fmt="rp", delta=f"{ui.pct(est / full * 100 if full else np.nan)} dari bawa semua {len(cand)} produk"),
    dict(label=f"Isi tas terbaik, {K} jenis", value=float(best_val), fmt="rp",
         delta="pilihanmu sudah terbaik" if ok else f"kurang {ui.rp(best_val - est)} per hari", tone="" if ok else "down"),
])
if miss:
    ui.status("Belum ada produk dari semua kategori", "Tambahkan minimal satu produk dari " + ", ".join(ui.nice(m) for m in miss) + ". Pembeli di rute biasanya mencari produk dari tiap kategori.", "warn")

if chosen and not ok:
    st.subheader("Saran tukar")
    outs = sorted(set(chosen) - set(best["sel"]), key=lambda p: v[p]); ins = sorted(set(best["sel"]) - set(chosen), key=lambda p: -v[p])
    rows = [{"Keluarkan": ui.nice(o), "Ganti dengan": ui.nice(i), "Tambahan per hari": v[i] - v[o]} for o, i in zip(outs, ins)]
    ui.df_view(pd.DataFrame(rows), fmt={"Tambahan per hari": "rp+"})


@st.cache_data(show_spinner=False, max_entries=16)
def curve(key_, who_, nf_):
    ks = list(range(len(NONFASHION_CATS), len(cand) + 1))
    return ks, [solve(v, cand, cats, k)["obj"] + nf_ * FL["v"] for k in ks]


st.subheader("Kurva ukuran tas")
ks, cv = curve(model_key(), who, nf)
fig = go.Figure(go.Scatter(x=[k + nf for k in ks], y=cv, mode="lines+markers", line=dict(color=ui.BLUE, width=2), marker=dict(size=4),
                           hovertemplate="%{x} jenis: Rp%{y:,.0f}<extra></extra>", name="Isi tas terbaik"))
fig.add_trace(go.Scatter(x=[K], y=[est], mode="markers", marker=dict(size=11, color=ui.INK), name="Pilihanmu", hovertemplate="Pilihanmu: Rp%{y:,.0f}<extra></extra>"))
fig.update_layout(xaxis=dict(title="Jumlah jenis dibawa"), yaxis=dict(title="" if ui.is_mobile() else "Perkiraan setoran per hari", tickformat=",.0f"))
ui.chart(fig, 280, 240)
ui.note("Setelah sekitar 20 jenis, tambahan produk hanya menambah sedikit setoran. Kombinasi produk yang sering laku bersama tidak dihitung sebagai bonus, karena di paper bonus itu terbukti tidak memperbaiki isi tas.")
