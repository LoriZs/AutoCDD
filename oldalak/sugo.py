"""Súgó: a `sugo.md` szövege lenyíló részekben; a képernyőkről érkezve a megfelelő rész nyitva."""
import re
from pathlib import Path

import streamlit as st

from oldalak import _megjelenes

SUGO = Path(__file__).resolve().parent.parent / "sugo.md"


def reszek(szoveg: str) -> list[tuple[str, str]]:
    """A „## ” címek szerinti részek (cím, tartalom); a megjegyzés (<!-- -->) kimarad."""
    szoveg = re.sub(r"<!--.*?-->", "", szoveg, flags=re.S)
    darabok = re.split(r"^## +(.+?)\s*$", szoveg, flags=re.M)
    return [(darabok[i].strip(), darabok[i + 1].strip()) for i in range(1, len(darabok) - 1, 2)]


_megjelenes.fejlec("Súgó", sugo_resz=False)
try:
    osszes = reszek(SUGO.read_text(encoding="utf-8"))
except OSError:
    st.error(f"A súgó szövege nem található: {SUGO}")
    st.stop()

kert = st.query_params.get("resz")
keres = st.text_input("Keresés a súgóban", placeholder="pl. okmány, határidő, Excel").strip().casefold()
talalat = [(c, t) for c, t in osszes if not keres or keres in c.casefold() or keres in t.casefold()]
if not talalat:
    st.info("Nincs találat.")
with st.container(key="sugo_reszek"):
    for cim, tartalom in talalat:
        with st.expander(cim, expanded=bool(keres) or cim == kert):
            st.markdown(tartalom)
st.caption(f"A súgó szövege a program mappájában lévő `{SUGO.name}` fájlban van, Jegyzettömbbel szerkeszthető.")
