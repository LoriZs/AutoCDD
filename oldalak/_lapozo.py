"""Közös lapozó a hosszú listákhoz (Teendők, Nyilvántartás): 10 / 20 / 50 tétel oldalanként.

Használat: `eleje, vege = lapozo.oldal(n, "kulcs", szuro)` a táblázat előtt, majd `lapozo.vezerlo(n, "kulcs")`
a táblázat alatt. Ha a szűrés (`szuro`) megváltozik, a lista az első oldalra ugrik.
"""
import streamlit as st

MERETEK = [10, 20, 50]
ALAP = 20


def _meret(kulcs: str) -> int:
    return st.session_state.get(f"{kulcs}_meret", ALAP)


def _oldalszam(n: int, kulcs: str) -> int:
    return max(1, -(-n // _meret(kulcs)))


def oldal(n: int, kulcs: str, szuro=None) -> tuple[int, int]:
    """Az aktuális oldal tételeinek tartománya (eleje, vége) az `n` hosszú listában."""
    if st.session_state.get(f"{kulcs}_szuro") != repr(szuro):
        st.session_state[f"{kulcs}_szuro"] = repr(szuro)
        st.session_state[f"{kulcs}_oldal"] = 0
    o = min(st.session_state.get(f"{kulcs}_oldal", 0), _oldalszam(n, kulcs) - 1)
    st.session_state[f"{kulcs}_oldal"] = o
    eleje = o * _meret(kulcs)
    return eleje, min(eleje + _meret(kulcs), n)


def _lep(kulcs: str, d: int) -> None:
    st.session_state[f"{kulcs}_oldal"] = st.session_state.get(f"{kulcs}_oldal", 0) + d


def _uj_meret(kulcs: str) -> None:
    st.session_state[f"{kulcs}_oldal"] = 0


def vezerlo(n: int, kulcs: str) -> None:
    """Oldalméret-választó, „Előző” és „Következő” gomb, tájékoztató felirat."""
    o, db = st.session_state.get(f"{kulcs}_oldal", 0), _oldalszam(n, kulcs)
    eleje, vege = o * _meret(kulcs), min((o + 1) * _meret(kulcs), n)
    sor = st.container(horizontal=True, vertical_alignment="bottom")
    sor.selectbox("Tételek oldalanként", MERETEK, index=MERETEK.index(ALAP), key=f"{kulcs}_meret", width=150,
                  on_change=_uj_meret, args=(kulcs,))
    sor.button("‹ Előző", key=f"{kulcs}_elozo", disabled=o == 0, on_click=_lep, args=(kulcs, -1))
    sor.button("Következő ›", key=f"{kulcs}_kovetkezo", disabled=o >= db - 1, on_click=_lep, args=(kulcs, 1))
    sor.caption(f"{eleje + 1}–{vege}. tétel, összesen {n} ({o + 1}/{db}. oldal)" if n else "Nincs tétel.")
