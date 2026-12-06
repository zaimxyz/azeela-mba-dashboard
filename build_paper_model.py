"""Membangun ulang model versi paper dari data/dataset.xlsx -> models/model_paper.joblib (±1 menit)."""
import time
import joblib
from azeela.config import PAPER_CUT
from azeela.pipeline import build_model

t = time.time()
M = build_model("data/dataset.xlsx", cut=PAPER_CUT, progress=lambda m, f: print(f"[{f * 100:5.1f}%] {m}", flush=True),
                source_name="Dataset_Transaksi_Harian_Sales_Azeela.xlsx")
joblib.dump(M, "models/model_paper.joblib", compress=3)
print("tersimpan", round(time.time() - t, 1), "detik")
