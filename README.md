# Dashboard Penjualan PT Azeela Soemdianha Group

Tahap Deployment (CRISP-DM) dari penelitian *Market Basket Analysis dan Product Bundling* pada data setoran harian sales keliling PT Azeela Soemdianha Group. Dashboard ini menerjemahkan hasil model (aturan asosiasi FP-Growth yang lolos uji null model curveball + Benjamini-Hochberg, optimasi isi tas, isi tas khusus sales, dan aturan aktivasi Paket Sekolah) menjadi alat kerja harian. Tampilan menyesuaikan laptop dan HP.

## Halaman

| Halaman | Untuk siapa | Isi |
|---|---|---|
| Ringkasan & pemantauan | Pemilik / admin | KPI 7 hari vs masa sebelum, tren mingguan dengan penanda Ramadan, tabel per sales, produk sering dibawa tapi jarang laku. Penggeser tanggal memutar ulang data seolah-olah masuk harian. |
| Rekomendasi hari ini | Sales (HP) | Status Paket Sekolah (aturan 14 hari, batas 5%), isi tas umum atau khusus sales, urutan menawarkan. Nama sales tersimpan di alamat halaman (`?sales=lita`), jadi bisa disimpan di layar utama HP. |
| Simulator paket | Pemilik | Pilih 2–3 produk: lift terkontrol dan p dari null model curveball (dihitung langsung), selisih setoran terkontrol, peluang ikut laku, pola per bulan, slider diskon dan titik impas. |
| Simulator isi tas | Pemilik / sales | Centang produk, bandingkan dengan isi tas optimal (knapsack 0-1) untuk ukuran yang sama, saran tukar, kurva ukuran tas. |
| Pola & profil sales | Pemilik | Heatmap produk × bulan, profil sales (Lita, Ralen, Anca). |
| Kelola model | Admin | Upload buku kerja baru, latih ulang seluruh pipeline (±1 menit), cek kesehatan aturan, unduh model (.joblib). |

## Struktur

```
app.py                  # navigasi
views/                  # 6 halaman
azeela/
  data.py               # baca & validasi buku kerja, gabung 26 produk fashion -> FASHION
  stats.py              # curveball, Benjamini-Hochberg, selisih setoran terkontrol
  bag.py                # knapsack isi tas, shrinkage per sales
  pipeline.py           # pipeline lengkap -> satu objek model
  ui.py, state.py       # tampilan & model aktif
models/model_paper.joblib   # model versi paper (dibangun dari data/dataset.xlsx)
models/riset/               # artefak hasil riset (pembanding untuk tes)
tests/test_paper_numbers.py # memastikan model = angka paper
build_paper_model.py        # membangun ulang models/model_paper.joblib
```

## Menjalankan lokal

```bash
pip install -r requirements.txt
streamlit run app.py
python -m pytest -q          # 8 tes: angka paper tereproduksi
python build_paper_model.py  # opsional, bangun ulang model (±1 menit)
```

## Deploy (Streamlit Community Cloud)

1. Masuk ke https://share.streamlit.io dengan akun GitHub pemilik repo.
2. Create app → pilih repo ini, branch `main`, main file `app.py`.
3. Advanced settings → Python 3.11. Deploy.
4. Bila repo private, atur siapa yang boleh membuka aplikasi lewat Settings → Sharing.

## Parameter (sesuai paper)

Support 5%, confidence 30%, maks. 3 item; null model curveball 1.000 sampel (seed 42), BH q < 0,05; validasi periode uji (mulai 17-03-2025) dan tanpa 3 sales terbesar; isi tas K = 26 (23 non-fashion + 3 slot fashion), shrinkage kategori m = 20; isi tas khusus sales m = 5 (dipilih dengan validasi internal), syarat ≥30 setoran latih dan ≥15 uji; Paket Sekolah aktif bila support Buku Tulis + Pulpen Snowman ≥5% dalam 14 hari sebelumnya.

## Catatan data

Data berasal dari salinan buku kerja transaksi harian; nama sales dipertahankan sesuai sumber. Satu transaksi = setoran satu sales dalam satu hari, sehingga aturan dibaca sebagai "produk yang laku di rute dan hari yang sama", bukan keranjang satu pembeli. Data tidak memuat lokasi, sehingga profil rute hanya dugaan dari profil produk.
