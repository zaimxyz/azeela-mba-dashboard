"""Parameter model (sesuai paper). Tidak perlu diubah untuk pemakaian normal."""
SEED = 42
N_NULL = 1000             # jumlah matriks null curveball
MIN_SUPPORT = 0.05
MIN_CONFIDENCE = 0.30
MAX_LEN = 3
FDR_Q = 0.05              # Benjamini-Hochberg
PAPER_CUT = "2025-03-17"  # batas latih/uji pada paper
TEST_SHARE = 0.30         # porsi uji untuk data baru (bila batas tidak ditentukan)
K_DEFAULT = 26            # kapasitas tas (jenis produk)
FASHION_SLOTS = 3
SHRINK_CAT = 20           # shrinkage peluang laku produk ke kategorinya
CAND_MIN_DAYS = 20        # produk kandidat isi tas: dibawa >= 20 hari di data latih
NONFASHION_CATS = ["ALAT TULIS", "PERAWATAN DIRI", "RUMAH TANGGA"]
PERSONAL_MIN_TRAIN = 30
PERSONAL_MIN_TEST = 15
PERSONAL_M_GRID = [0, 5, 10, 20, 40, 80, 160, float("inf")]
PAKET_SEKOLAH = ("BUKU TULIS", "PULPEN SNOWMAN")
PAKET_WINDOW_DAYS = 14
PAKET_THRESHOLD = 0.05
# Perkiraan Ramadan (awal, akhir) untuk penanda pola musiman
RAMADAN = {2024: ("2024-03-11", "2024-04-09"), 2025: ("2025-03-01", "2025-03-30"),
           2026: ("2026-02-18", "2026-03-19"), 2027: ("2027-02-08", "2027-03-09")}
REQUIRED_SHEETS = ["Transaksi_Header", "Matriks_Produk", "Master_Produk", "Barang_Dibawa", "Transaksi_Item"]
