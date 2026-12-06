"""Memastikan model yang dibangun ulang identik dengan angka paper (draft_paper_v10)."""
import joblib
import numpy as np

M = joblib.load("models/model_paper.joblib")
REF4 = joblib.load("models/riset/iterasi-4.joblib")["itemset"]; REF4 = REF4[REF4.lolos_final]
KM = joblib.load("models/riset/model-optimasi-isi-tas.joblib")
EVAL = joblib.load("models/riset/evaluation.joblib")
I7 = joblib.load("models/riset/iterasi-7.joblib")


def test_data_counts():
    V = M["data"]["V"]; assert len(V) == 634
    assert (V.Tanggal < "2025-03-17").sum() == 439
    assert round(V.Nilai_Transaksi_Rp.mean()) == 155902


def test_rules_iter1():
    assert len(M["iterasi1"]["rules"]) == 997


def test_19_final_itemsets():
    fin = M["iterasi2_4"]["final"]
    assert len(fin) == 19 and set(fin.index) == set(REF4.index)
    assert np.allclose(fin.clift.values, REF4.clift.reindex(fin.index).values)


def test_bag_S1_K26():
    assert M["isi_tas"]["kandidat"] == KM["kandidat"]
    assert M["isi_tas"]["S1"][26]["sel"] == sorted(KM["solusi"][23]["S1"]["sel"])
    drop = set(M["isi_tas"]["kandidat"]) - set(M["isi_tas"]["S1"][26]["sel"])
    assert drop == {"ALAT TULIS 1 SET", "PENSIL 2B", "SPIDOL SNOWMAN"}
    assert "PULPEN LEM" not in M["isi_tas"]["kandidat"]  # tidak pernah dibawa di periode latih


def test_bundle_value():
    B = M["paket"].set_index("paket"); E = EVAL["paket_bundling"].set_index("itemset")
    assert np.allclose(B.selisih_setoran.values, E.delta.reindex(B.index).values)
    assert round(B.loc["BUKU TULIS + PULPEN SNOWMAN", "selisih_setoran"]) == 28447


def test_offer_top_rule():
    O = M["penawaran"]; assert O.iloc[0].rule == "PULPEN SNOWMAN → BUKU TULIS"
    assert round(O.iloc[0].conf_latih, 3) == 0.521


def test_personal_table15():
    assert M["personal"]["m"] == 5.0
    EV = M["personal"]["evaluasi"].set_index(["sales", "K"]); R = I7["evaluasi_personal_vs_umum"].set_index(["sales", "K"])
    for key in R.index:
        assert round(EV.loc[key, "selisih"]) == round(R.loc[key, "selisih"])
        assert round(EV.loc[key, "ci_lo"]) == round(R.loc[key, "ci_lo"]) and round(EV.loc[key, "ci_hi"]) == round(R.loc[key, "ci_hi"])


def test_paket_sekolah_rule():
    s = M["paket_sekolah"]; u = s[s.Tanggal >= "2025-03-17"]
    assert s[(s.Tanggal >= "2025-03-01") & (~s.aktif)].Tanggal.min().strftime("%Y-%m-%d") == "2025-03-13"
    assert u.aktif.sum() == 0 and abs(u.k.sum() / u.n.sum() - 1 / 195) < 1e-9
