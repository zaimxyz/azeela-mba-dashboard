import html
import pandas as pd
import streamlit as st
from azeela import ui
from azeela.config import FASHION_SLOTS
from azeela.pipeline import signal_for_date
from azeela.state import model

ui.setup("Rekomendasi hari ini", "Apa yang dibawa dan urutan menawarkannya. Pilih nama sales.")
M = model(); V = M["data"]["V"]; X = M["data"]["X"]
T = M["isi_tas"]; P = M["personal"]
cand = T["kandidat"]; Kmax = len(cand) + FASHION_SLOTS
NEW = "Sales baru / lainnya"
opts = list(P["sales"]) + [s for s in V.Sales.value_counts().index if s not in P["sales"]] + [NEW]
qs = st.query_params.get("sales", "").upper()
c1, c2 = st.columns(2)
with c1:
    s = st.selectbox("Sales", opts, index=opts.index(qs) if qs in opts else 0, format_func=lambda x: x if x == NEW else ui.nice(x))
with c2:
    date = st.date_input("Untuk tanggal", value=(V.Tanggal.max() + pd.Timedelta(days=1)).date(), format="DD/MM/YYYY")
if s != NEW:
    st.query_params["sales"] = s.lower()
with st.expander("Ukuran tas"):
    K = st.slider("Jumlah jenis produk yang muat di tas", 8, Kmax, min(26, Kmax),
                  help=f"Termasuk {FASHION_SLOTS} slot fashion. Default 26 jenis sesuai kebiasaan saat ini.")

personal = s in P["sales"]
bag = P["model"][s]["isi_tas"][K] if personal else T["S1"][K]["sel"]
umum = T["S1"][K]["sel"]

sig = signal_for_date(V, X, date)
pk = " + ".join(ui.nice(i) for i in M["param"]["paket_sekolah"])
if sig["aktif"]:
    ui.status(f"Paket Sekolah aktif: tawarkan {pk} sebagai satu paket",
              f"Dalam 14 hari terakhir keduanya laku bersama di {ui.pct(sig['sinyal'] * 100)} setoran (batas 5%).", "on")
else:
    why = (f"Dalam 14 hari terakhir keduanya hanya laku bersama di {ui.pct(sig['sinyal'] * 100)} setoran (batas 5%)."
           if sig["n"] else "Belum ada data 14 hari terakhir sebelum tanggal ini, jadi status memakai aturan default (nonaktif).")
    ui.status(f"Paket Sekolah nonaktif: jual {pk} satuan dulu", why, "off")
if pd.Timestamp(date) > V.Tanggal.max() + pd.Timedelta(days=14):
    ui.note(f"Data terakhir {ui.tgl(V.Tanggal.max())}. Untuk tanggal yang jauh setelahnya, upload data terbaru di Kelola model agar status ini akurat.")

st.subheader("Bawa produk ini")
ui.note(f"Rekomendasi khusus {ui.nice(s)}, disesuaikan dari {P['model'][s]['nilai'].dibawa_latih.sum():.0f} catatan barang bawaannya."
        if personal else "Rekomendasi umum, dipakai untuk semua sales yang datanya belum cukup untuk rekomendasi khusus.")
cats = T["kategori"]; parts = []
for c in ["ALAT TULIS", "PERAWATAN DIRI", "RUMAH TANGGA"]:
    items = [p for p in bag if cats[p] == c]
    if items:
        parts.append(f'<div class="az-cat">{ui.nice(c)} · {len(items)}</div>' + ui.tags(items))
parts.append(f'<div class="az-cat">Fashion · {FASHION_SLOTS} slot</div><span class="az-tag">Pilih {FASHION_SLOTS} jenis fashion yang paling dicari</span>')
st.markdown("".join(parts), unsafe_allow_html=True)
left = [p for p in cand if p not in bag]
if left:
    st.markdown('<div class="az-cat">Tidak perlu dibawa</div>' + ui.tags(left, "out"), unsafe_allow_html=True)
if personal:
    a = sorted(set(bag) - set(umum)); b = sorted(set(umum) - set(bag))
    if a or b:
        ui.note("Beda dengan rekomendasi umum: " + (("tambah " + ", ".join(ui.nice(x) for x in a)) if a else "") +
                ("; " if a and b else "") + (("kurangi " + ", ".join(ui.nice(x) for x in b)) if b else "") + ".")
    else:
        ui.note("Untuk ukuran tas ini, isinya sama dengan rekomendasi umum.")

st.subheader("Urutan menawarkan")
O = M["penawaran"]
O = O[(O.ev_latih > 0) & O.cons.isin(bag) & O.ante.apply(lambda a: all(i in bag for i in a))]
O = O.sort_values("ev_latih", ascending=False).drop_duplicates("cons").head(5)
if len(O):
    steps = []
    for i, r in enumerate(O.itertuples(), 1):
        a = " dan ".join(ui.nice(x) for x in r.ante)
        steps.append(f'<div class="az-step"><div class="n">{i}</div><div><div class="w">Kalau {html.escape(a)} laku, tawarkan {html.escape(ui.nice(r.cons))}</div>'
                     f'<div class="s">Peluang ikut laku {ui.pct(r.conf_latih * 100, 0)}, biasanya {ui.pct(r.base_latih * 100, 0)}. Nilai rata-rata saat laku {ui.rp(r.nilai_cons)}.</div></div></div>')
    st.markdown("".join(steps), unsafe_allow_html=True)
    ui.note("Disusun dari aturan asosiasi yang lolos uji kebetulan (null model curveball + koreksi Benjamini-Hochberg) dan validasi periode uji. "
            "Artinya produk sering laku di rute dan hari yang sama, belum tentu dibeli oleh pembeli yang sama.")
else:
    ui.note("Tidak ada aturan penawaran yang semua produknya ada di tas ini.")
ui.note("Tip: simpan alamat halaman ini di layar utama HP. Nama sales ikut tersimpan di alamatnya, jadi rekomendasi langsung terbuka.")
