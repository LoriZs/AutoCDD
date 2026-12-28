"""Hivatkozás a Súgó adott képernyőhöz tartozó részére (kis ikon a képernyő címe mellett, a fejlécben)."""
import streamlit as st
from streamlit.errors import StreamlitPageNotFoundError

SUGO_OLDAL = "oldalak/sugo.py"


def hivatkozas(resz: str) -> None:
    try:
        st.page_link(SUGO_OLDAL, label="Segítség ehhez a képernyőhöz: Súgó", icon=":material/help:",
                     help="Segítség ehhez a képernyőhöz (Súgó)", query_params={"resz": resz})
    except StreamlitPageNotFoundError:  # a képernyő önállóan fut (pl. tesztben), navigáció nélkül
        pass
