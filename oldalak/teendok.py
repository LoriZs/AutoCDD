"""Teendők nézet: számlálók és a teendővel érintett ügyfelek (csak olvas)."""
import os
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from atvilagitas import beallitasok, hataridok
from atvilagitas import kockazat as kz
from oldalak import _lapozo as lapozo
from oldalak import _megjelenes
from atvilagitas import naptar

def _d(d: date | None) -> str:
    return f"{d:%Y.%m.%d.}" if d else ""


PIROS, SARGA = "piros", "sarga"  # lejárt / 30 napon belül (a munkafüzet színkódjának megfelelően)
_SZINEK = {PIROS: (_megjelenes.PIROS_HATTER, _megjelenes.PIROS_BETU), SARGA: (_megjelenes.SARGA_HATTER, _megjelenes.SARGA)}

_megjelenes.fejlec("Teendők")
b = beallitasok.betolt()
if b.hianyzik:
    st.info("Először adja meg a beállításokat: " + ", ".join(b.hianyzik) + ".")
    st.page_link("oldalak/beallitasok.py", label="Beállítások megnyitása", icon=":material/settings:")
    st.stop()

ut = Path(b.nyilvantartas)
with st.container(horizontal=True, horizontal_alignment="right"):
    if st.button("Nyilvántartás megnyitása Excelben", icon=":material/open_in_new:",
                 help="A teljes nyilvántartás (minden lap, minden adat) a munkafüzetben van."):
        os.startfile(ut)  # noqa: S606 – helyi fájl megnyitása az alapértelmezett programmal


@st.cache_data(show_spinner="A nyilvántartás beolvasása…")
def _allapotok(ut: str, mtime: float, ma: date, szabalyzat, honap: int):
    return hataridok.szamol(hataridok.beolvas(ut), ma, szabalyzat, honap)


ma = naptar.ma()
try:  # a szabályzatváltozat és a felülvizsgálati idő a kockázati tényezők táblázatából (ha elérhető)
    tabla = kz.betolt(b.tenyezotabla_utja)
except kz.TablaHiba:
    tabla = None
try:
    allapotok = _allapotok(str(ut), ut.stat().st_mtime, ma, (tabla.valtozat, tabla.hatalybalepes) if tabla else None,
                           tabla.felulvizsgalat_honap if tabla else 12)
except Exception as e:  # pl. sérült vagy nem a nyilvántartás
    st.error(f"A nyilvántartás nem olvasható: {e}")
    st.stop()

# ------------------------------------------------------------------ számlálók
szamok = hataridok.szamlalok(allapotok)
with st.container(border=True, key="te_szamlalok"):
    for oszlop, (nev, ertek) in zip(st.columns(len(szamok), vertical_alignment="bottom"), szamok.items()):
        oszlop.metric(nev, ertek)

# ------------------------------------------------------------------ tájékoztatás: szabályzatváltozás
regiek = [a for a in allapotok if a.regi_szabalyzat]
if regiek:
    with st.expander(icon=":material/info:", label=f"Szabályzatváltozás: {len(regiek)} ügyfél legutóbbi besorolása a korábbi változat szerint "
                     "készült"):
        st.caption(f"Az aktuális szabályzat: {tabla.megnevezes}. Ez tájékoztatás, nem kötelező soron kívüli "
                   "felülvizsgálat; arról a cég dönt.")
        _megjelenes.tablazat(pd.DataFrame([{"Ügyfél-azonosító": a.azonosito, "Név": a.nev, "Kockázati szint": a.kockazati_szint,
                                    "Legutóbbi besorolás": _d(a.legutobbi_besorolas),
                                    "Szabályzatváltozat": a.besorolas_valtozata or "nincs rögzítve"}
                                   for a in regiek]))

# ------------------------------------------------------------------ szűrés
lista_kartya = st.container(border=True)
bal, jobb = lista_kartya.columns([3, 1], vertical_alignment="bottom")
tipusok = sorted({t.szoveg for a in allapotok for t in a.teendok})
valasztott = bal.multiselect("Szűrés teendő szerint", tipusok, placeholder="Minden teendő")
csak_teendo = jobb.checkbox("Csak a teendővel érintett ügyfelek", value=True)

sorok = [a for a in allapotok if (not csak_teendo or a.teendok)
         and (not valasztott or any(t.szoveg in valasztott for t in a.teendok))]


def _szin(a) -> str:
    return PIROS if any(t.surgos for t in a.teendok) else SARGA if a.teendok else ""


# sorrend: a piros (sürgős), majd a sárga (30 napon belül), végül a többi; csoporton belül a nyilvántartás sorrendje
sorok.sort(key=lambda a: (PIROS, SARGA, "").index(_szin(a)))
eleje, vege = lapozo.oldal(len(sorok), "te_lap", (tuple(valasztott), csak_teendo))
oldal = sorok[eleje:vege]


if not sorok:
    lista_kartya.success("Nincs a szűrésnek megfelelő teendő.")
else:
    df = pd.DataFrame([{
        "Ügyfél-azonosító": a.azonosito, "Név": a.nev, "Állapot": a.allapot, "Kockázati szint": a.kockazati_szint,
        "Következő felülvizsgálat": _d(a.kovetkezo_felulvizsgalat),
        "Legkorábbi okmánylejárat": _d(a.legkorabbi_okmanylejarat),
        "Eltérésjelzés határideje": _d(a.elteresjelzes_hatarideje),
        "Teendők": "; ".join(t.szoveg for t in a.teendok),
    } for a in oldal])
    szinek = [_szin(a) for a in oldal]
    stilus = df.style.apply(lambda s: ["background-color: {}; color: {}".format(*_SZINEK[szinek[s.name]])
                                       if szinek[s.name] else ""] * len(s), axis=1)
    ph, pb = _SZINEK[PIROS]
    sh, sb = _SZINEK[SARGA]
    with lista_kartya:
        st.html(f'<div class="jelmagyarazat"><span style="--szin:{ph};--keret:{pb}">Lejárt határidő, hiányzó kötelező '
                f'adat vagy eltérés</span><span style="--szin:{sh};--keret:{sb}">30 napon belül esedékes</span></div>')
        with st.container(key="te_tabla"):
            _megjelenes.tablazat(stilus)
        lapozo.vezerlo(len(sorok), "te_lap")

# ------------------------------------------------------------------ műveletek
st.divider()
if st.button("Frissítés", help="A nyilvántartás újraolvasása", icon=":material/refresh:"):
    st.cache_data.clear()
    st.rerun()
st.caption(f"Forrás: {ut.name}. A teendőket a program a nyilvántartás adataiból számolja, ugyanazokkal a "
           "szabályokkal, mint a munkafüzet képletei. Az eltérésjelzés határideje csak a hétvégéket hagyja ki, "
           "a munkaszüneti napokat nem.")
