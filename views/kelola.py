import io
import joblib
import numpy as np
import pandas as pd
import streamlit as st
from azeela import ui
from azeela.data import DataError
from azeela.pipeline import build_model
from azeela.state import model, is_paper, model_key

ui.setup("Kelola model", "Upload buku kerja transaksi terbaru untuk melatih ulang model, cek kesehatan aturan, dan unduh model.")
M = model(); prm = M["param"]

st.subheader("Model aktif")
ui.kpis([
    dict(label="Sumber", value="Versi paper" if is_paper() else "Upload sesi ini", fmt="text", delta=M["sumber"]),
    dict(label="Setoran dipakai", value=float(len(M["data"]["V"])), fmt="num0", delta=f"data latih sebelum {ui.tgl(prm['cut'])}"),
    dict(label="Paket lolos semua uji", value=float(len(M["iterasi2_4"]["final"])), fmt="num0", delta=f"dari {len(M['iterasi1']['rules'])} aturan awal"),
    dict(label="Waktu latih", value=f"{ui.num(M['waktu_detik'], 0)} detik", fmt="text", delta=f"null model {prm['n_null']} sampel"),
])
with st.expander("Parameter (tetap, sesuai paper)"):
    ui.df_view(pd.DataFrame([
        ("Algoritma", "FP-Growth"), ("Support minimum", "5%"), ("Confidence minimum", "30%"), ("Maks. produk per aturan", "3"),
        ("Uji kebetulan", f"Null model curveball, {prm['n_null']} sampel, seed {prm['seed']}"), ("Koreksi uji berganda", "Benjamini-Hochberg, q < 0,05"),
        ("Validasi", "Periode uji (data terbaru) + tanpa 3 sales terbesar"), ("Fashion", "Produk fashion digabung jadi satu item FASHION"),
        ("Isi tas", f"K = {prm['K']} jenis, {prm['fashion_slots']} slot fashion, min. 1 produk per kategori"),
        ("Isi tas khusus sales", f"Shrinkage m = {ui.num(prm['m_personal'], 0)}; syarat ≥30 setoran latih dan ≥15 uji"),
        ("Paket Sekolah", "Aktif bila laku bersama ≥5% setoran dalam 14 hari terakhir"),
    ], columns=["Bagian", "Nilai"]))

st.subheader("Kesehatan aturan")
V = M["data"]["V"]; X = M["data"]["X"]; rf = M["iterasi2_4"]["rules_final"]
last = st.segmented_control("Bandingkan dengan", [30, 60, 90], default=60, format_func=lambda d: f"{d} hari terakhir") or 60
recent = V[V.Tanggal > V.Tanggal.max() - pd.Timedelta(days=last)].index
Xr = X.loc[recent]; rows = []
for r in rf.sort_values("confidence", ascending=False).drop_duplicates("itemset").itertuples():
    A = Xr[list(r.antecedents)].all(axis=1); B = Xr[list(r.consequents)].all(axis=1); nA = int(A.sum())
    cr = (A & B).sum() / nA if nA else np.nan
    st_ = "Data kurang" if nA < 5 else "Stabil" if cr >= r.confidence * 0.7 else "Melemah" if cr >= r.confidence * 0.4 else "Turun jauh"
    rows.append({"Aturan": " + ".join(ui.nice(i) for i in sorted(r.antecedents)) + " → " + " + ".join(ui.nice(i) for i in sorted(r.consequents)),
                 "Saat dilatih": r.confidence * 100, "Terbaru": cr * 100, "Hari pemicu": nA, "Status": st_})
H = pd.DataFrame(rows)
if len(H):
    cnt = H.Status.value_counts()
    ui.note(" · ".join(f"{k}: {v}" for k, v in cnt.items()) + f" (dari {len(H)} paket; {len(recent)} setoran dalam {last} hari terakhir).")
    if cnt.get("Turun jauh", 0) >= max(3, len(H) // 3):
        ui.status("Banyak aturan melemah", "Pola penjualan mungkin sudah berubah (misalnya musim atau rute baru). Disarankan melatih ulang dengan data terbaru.", "warn")
    ui.df_view(H[["Aturan", "Terbaru", "Status"]] if ui.is_mobile() else H, fmt={"Saat dilatih": "pct", "Terbaru": "pct", "Hari pemicu": "int"})
    ui.note("Angka = confidence aturan. Stabil: confidence terbaru minimal 70% dari saat dilatih. Melemah: 40–70%. Turun jauh: di bawah 40%. Data kurang: produk pemicu laku di kurang dari 5 hari.")

st.subheader("Latih ulang dengan data baru")
ui.note("Format harus sama dengan Dataset_Transaksi_Harian_Sales_Azeela.xlsx (sheet Transaksi_Header, Matriks_Produk, Master_Produk, Barang_Dibawa, Transaksi_Item). "
        "Model baru hanya dipakai selama sesi ini; unduh file model bila ingin menyimpannya. Untuk mengganti model permanen, kirim filenya ke pengelola repo.")
up = st.file_uploader("Buku kerja Excel", type=["xlsx"])
c1, c2 = st.columns(2)
with c1:
    mode = st.radio("Batas data latih dan uji", ["Otomatis (30% data terbaru jadi data uji)", "Pilih tanggal"])
with c2:
    cut_new = st.date_input("Data uji mulai tanggal", value=pd.Timestamp(prm["cut"]).date(), format="DD/MM/YYYY", disabled=mode.startswith("Otomatis"))
fast = st.toggle("Mode cepat (200 sampel null model)", value=False, help="Untuk mencoba-coba. Hasil final sebaiknya memakai 1.000 sampel seperti di paper.")
if st.button("Latih ulang", type="primary", disabled=up is None):
    bar = st.progress(0.0, text="Memulai…")
    try:
        new = build_model(up.getvalue(), cut=None if mode.startswith("Otomatis") else pd.Timestamp(cut_new),
                          n_null=200 if fast else 1000, n_boot=500 if fast else 2000,
                          progress=lambda m, f: bar.progress(min(1.0, f), text=m), source_name=up.name)
    except (DataError, ValueError, KeyError) as e:
        bar.empty(); st.error(f"Gagal melatih ulang: {e}")
    else:
        st.session_state["model_upload"] = new
        bar.empty(); st.toast(f"Model baru aktif: {len(new['iterasi2_4']['final'])} paket lolos semua uji.")
        st.rerun()
if not is_paper() and st.button("Kembali ke model versi paper"):
    st.session_state["model_upload"] = None; st.rerun()

st.subheader("Unduh model")


@st.cache_data(show_spinner="Menyiapkan file…", max_entries=4)
def dump(key):
    buf = io.BytesIO(); joblib.dump(model(), buf, compress=3); return buf.getvalue()


st.download_button("Unduh model aktif (.joblib)", dump(model_key()), file_name=f"model_azeela_{pd.Timestamp(M['dibuat']):%Y%m%d_%H%M}.joblib",
                   mime="application/octet-stream")
ui.note("Isi file: data bersih, aturan dan hasil uji, nilai paket, urutan penawaran, isi tas umum dan per sales, pola bulanan. Baca dengan joblib.load(nama_file).")
