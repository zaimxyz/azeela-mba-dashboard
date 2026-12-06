"""Membaca & membersihkan buku kerja transaksi harian (format Dataset_Transaksi_Harian_Sales_Azeela.xlsx)."""
from __future__ import annotations
import io
import pandas as pd
from .config import REQUIRED_SHEETS


class DataError(ValueError):
    pass


def read_workbook(src) -> dict:
    if isinstance(src, (bytes, bytearray)):
        src = io.BytesIO(src)
    try:
        x = pd.read_excel(src, sheet_name=None)
    except Exception as e:  # noqa: BLE001
        raise DataError(f"File tidak bisa dibaca sebagai Excel: {e}") from e
    missing = [s for s in REQUIRED_SHEETS if s not in x]
    if missing:
        raise DataError("Sheet wajib tidak ditemukan: " + ", ".join(missing))
    need = {
        "Transaksi_Header": ["ID_Transaksi", "Tanggal", "Sales", "Jumlah_Produk_Laku", "Nilai_Transaksi_Rp", "Jumlah_Produk_Dibawa", "Status_Transaksi"],
        "Master_Produk": ["Produk", "Kategori", "Harga_Jual_Rp", "Harga_Modal_Rp"],
        "Barang_Dibawa": ["ID_Transaksi", "Tanggal", "Produk", "Laku_(1/0)"],
        "Transaksi_Item": ["ID_Transaksi", "Tanggal", "Produk", "Qty", "Nilai_Rp"],
        "Matriks_Produk": ["ID_Transaksi"],
    }
    for s, cols in need.items():
        miss = [c for c in cols if c not in x[s].columns]
        if miss:
            raise DataError(f"Kolom wajib di sheet {s} tidak ada: " + ", ".join(miss))
    return x


def prepare(x: dict) -> dict:
    """Header valid (V), matriks biner (X, 26 produk fashion digabung jadi FASHION), master, barang dibawa, item."""
    H = x["Transaksi_Header"].copy(); H["Tanggal"] = pd.to_datetime(H.Tanggal)
    MP = x["Master_Produk"].drop_duplicates("Produk").set_index("Produk")
    V = H[(H.Status_Transaksi == "VALID") & (H.Jumlah_Produk_Laku > 0)].set_index("ID_Transaksi")
    M = x["Matriks_Produk"].set_index("ID_Transaksi")
    ids = V.index.intersection(M.index)
    if len(ids) < 50:
        raise DataError(f"Transaksi valid terlalu sedikit ({len(ids)}); minimal 50.")
    V = V.loc[ids]; M = M.loc[V.index]  # urutan baris asli dipertahankan (memengaruhi rantai curveball)
    unknown = [c for c in M.columns if c not in MP.index]
    if unknown:
        raise DataError("Produk di Matriks_Produk tidak ada di Master_Produk: " + ", ".join(unknown[:5]))
    fas = [c for c in M.columns if MP.loc[c, "Kategori"] == "FASHION"]
    X = M.drop(columns=fas).copy()
    if fas:
        X["FASHION"] = M[fas].max(axis=1)
    X = X.astype(bool)
    Bd = x["Barang_Dibawa"]; It = x["Transaksi_Item"]
    Bd = Bd[Bd.ID_Transaksi.isin(V.index)].copy(); It = It[It.ID_Transaksi.isin(V.index)].copy()
    for d in (Bd, It):
        d["Tanggal"] = pd.to_datetime(d.Tanggal)
        d["kat"] = d.Produk.map(MP.Kategori)
        d["Sales"] = d.ID_Transaksi.map(V.Sales)
    return dict(V=V, X=X, MP=MP, Bd=Bd, It=It, fashion=fas)


def default_cut(V: pd.DataFrame, test_share: float) -> pd.Timestamp:
    d = V.Tanggal.sort_values().reset_index(drop=True)
    return pd.Timestamp(d.iloc[int(round(len(d) * (1 - test_share)))]).normalize()
