import streamlit as st

st.set_page_config(page_title="Azeela · Dashboard Penjualan", page_icon="assets/favicon.png", layout="wide",
                   initial_sidebar_state="auto")

pages = {
    "Harian": [
        st.Page("views/pantau.py", title="Ringkasan & pemantauan", icon=":material/monitoring:", default=True),
        st.Page("views/rekomendasi.py", title="Rekomendasi hari ini", icon=":material/backpack:"),
    ],
    "Simulasi": [
        st.Page("views/paket.py", title="Simulator paket", icon=":material/join:"),
        st.Page("views/isi_tas.py", title="Simulator isi tas", icon=":material/inventory_2:"),
    ],
    "Analisis": [
        st.Page("views/pola.py", title="Pola & profil sales", icon=":material/calendar_month:"),
        st.Page("views/kelola.py", title="Kelola model", icon=":material/settings:"),
    ],
}
nav = st.navigation(pages)

from azeela.state import model_label, model  # noqa: E402

with st.sidebar:
    m = model(); V = m["data"]["V"]
    st.caption(f"{model_label()}  \nData {V.Tanggal.min():%d-%m-%Y} s.d. {V.Tanggal.max():%d-%m-%Y} · {len(V)} setoran")
nav.run()
