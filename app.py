"""Az ügyfél-átvilágítási segédprogram belépési pontja (Streamlit).

Indítás: Inditas.bat (dupla kattintás), fejlesztés közben:
    .venv\\Scripts\\python.exe -m streamlit run app.py
"""
import streamlit as st

from atvilagitas import beallitasok
from oldalak import _megjelenes

st.set_page_config(page_title="Ügyfél-átvilágítás", page_icon="📋", layout="wide")


oldalak = st.navigation([
    st.Page("oldalak/teendok.py", title="Teendők", icon=":material/checklist:", default=True),
    st.Page("oldalak/uj_atvilagitas.py", title="Új átvilágítás", icon=":material/note_add:"),
    st.Page("oldalak/kommunikacio.py", title="Kommunikáció", icon=":material/mail:"),
    st.Page("oldalak/beerkezett_iratok.py", title="Beérkezett iratok", icon=":material/inbox:"),
    st.Page("oldalak/kockazati_besorolas.py", title="Kockázati besorolás", icon=":material/balance:"),
    st.Page("oldalak/nyilvantartas.py", title="Nyilvántartás", icon=":material/table_view:"),
    st.Page("oldalak/beallitasok.py", title="Beállítások", icon=":material/settings:"),
    st.Page("oldalak/sugo.py", title="Súgó", icon=":material/help:"),
])

# Közös megjelenés: színek, fejléc, kártyák, magyar feliratok; a CSV-letöltés rejtése is itt van.
_megjelenes.stilus()

b = beallitasok.betolt()
with st.sidebar:
    if b.felhasznalo:
        st.caption(f"Felhasználó: **{b.felhasznalo}**")
    st.caption("A program csak ezen a gépen fut; adatot nem küld külső szolgáltatásnak.")

oldalak.run()
