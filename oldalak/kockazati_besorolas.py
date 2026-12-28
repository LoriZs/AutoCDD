"""Kockázati besorolás (⑥): a tényezők a kockázati tényezők táblázatából, előjelölés az adatokból,
javasolt szint; a végső szintet és az indoklást a kijelölt vezető állapítja meg."""
import os
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

from atvilagitas import beallitasok, hataridok
from atvilagitas import ellenorzo_adatok as ea
from atvilagitas import kockazat as kz
from atvilagitas import tenyezotabla as tt
from atvilagitas.nyilvantartas import besorolas
from atvilagitas.nyilvantartas.excel import NyilvantartasHiba
from oldalak import _megjelenes
from atvilagitas import naptar

fejlec_ugyfel = _megjelenes.fejlec("Kockázati besorolás")
b = beallitasok.betolt()
if b.hianyzik:
    st.info("Először adja meg a beállításokat: " + ", ".join(b.hianyzik) + ".")
    st.page_link("oldalak/beallitasok.py", label="Beállítások megnyitása", icon=":material/settings:")
    st.stop()
NYT = Path(b.nyilvantartas)
DATUMFORMA = "YYYY.MM.DD"

if uzenet := st.session_state.pop("kb_uzenet", None):
    st.success(uzenet)

# ====================================================================== a tényezőtáblázat
TABLA = b.tenyezotabla_utja
try:
    tabla = kz.betolt(TABLA)
except kz.TablaHiba as hiba:
    st.error(str(hiba))
    if not TABLA.exists() and not b.kockazati_tenyezok:
        st.write("A táblázat a szabályzat kockázati tényezőit tartalmazza. Létrehozható egy minta, amelyet utána "
                 "a cég a saját szabályzata szerint szerkeszthet (a forrásjelölés: „cégszabályzat”).")
        if st.button("Minta tényezőtáblázat létrehozása"):
            tt.keszit(TABLA)
            st.rerun()
    st.stop()

fejlec = st.container(horizontal=True, vertical_alignment="center")
fejlec.caption(f"Szabályzat: **{tabla.szabalyzat_nev}**, {tabla.valtozat} változat "
               f"(hatályos: {ea.szoveg(tabla.hatalybalepes) or '–'}). Tényezőtáblázat: `{TABLA.name}`.")
if fejlec.button("Tényezőtáblázat megnyitása", help="A tényezők szerkesztése Excelben (szabályzatváltozáskor). "
                                                     "Mentés után a program újraolvassa."):
    os.startfile(TABLA)  # noqa: S606 – helyi fájl megnyitása az alapértelmezett programmal


# ====================================================================== nyilvántartás, ügyfélválasztás
@st.cache_data(show_spinner="A nyilvántartás beolvasása…")
def _adatok(ut: str, mtime: float):
    return hataridok.beolvas(ut)


adatok = _adatok(str(NYT), NYT.stat().st_mtime)
ma = naptar.ma()
allapotok = {a.azonosito: a for a in hataridok.szamol(adatok, ma, (tabla.valtozat, tabla.hatalybalepes),
                                                       tabla.felulvizsgalat_honap)}
besorolasok = hataridok.besorolasok(adatok["Kockázati besorolások"])
ugyfelek = [u for u in adatok["Ügyfelek"] if u.get("Ügyfél-azonosító") and u["Ügyfél-azonosító"] in allapotok]


def _esedekes(a) -> str | None:
    """Miért vár besorolásra (None: nem vár)."""
    if a.megszunt:
        return None
    if not a.kockazati_szint:
        return "első besorolás"
    k = a.kovetkezo_felulvizsgalat
    if k and k < ma:
        return f"felülvizsgálat lejárt ({ea.szoveg(k)})"
    if k and k <= ma + timedelta(days=tabla.elore_jelzes_nap):
        return f"felülvizsgálat esedékes: {ea.szoveg(k)}"
    return None


varok = [u for u in ugyfelek if _esedekes(allapotok[u["Ügyfél-azonosító"]])]
csak_varok = st.toggle(f"Csak a besorolásra vagy felülvizsgálatra váró ügyfelek ({len(varok)})", value=bool(varok),
                       help="Nincs még besorolásuk, vagy a felülvizsgálatuk lejárt, illetve "
                            f"{tabla.elore_jelzes_nap} napon belül esedékes.")
lista = varok if csak_varok else ugyfelek


def _cimke(u: dict) -> str:
    a = allapotok[u["Ügyfél-azonosító"]]
    ok = _esedekes(a)
    szint = f" · jelenleg: {a.kockazati_szint}" if a.kockazati_szint else ""
    return f"{u['Ügyfél-azonosító']} – {u.get('Rövidített név') or u.get('Név / cégnév') or ''}{szint}" \
           + (f" · {ok}" if ok else "")


cimkek = {_cimke(u): u["Ügyfél-azonosító"] for u in lista}
valasztott = st.selectbox("Ügyfél", list(cimkek), index=None, placeholder="Válasszon ügyfelet", key="kb_valaszto")
azon = cimkek.get(valasztott) if valasztott else None
if not azon:
    st.stop()
u = next(x for x in ugyfelek if x["Ügyfél-azonosító"] == azon)
_megjelenes.ugyfel_a_fejlecben(fejlec_ugyfel, u.get('Rövidített név') or u.get('Név / cégnév'), azon)
a = allapotok[azon]
szemelyek = [s for s in adatok["Személyek"] if s.get("Ügyfél-azonosító") == azon]
elozo = besorolasok.get(azon, [])
utolso = max(elozo, key=lambda x: x["datum"] or date.min) if elozo else None
felulvizsgalat = utolso is not None
k = azon  # a vezérlők kulcsa ügyfelenként

st.caption(f"{u.get('Ügyfél típusa') or ''} · {u.get('Cégforma') or ''} · "
           + (f"Legutóbbi besorolás: **{utolso['szint']}** ({ea.szoveg(utolso['datum'])}, "
              f"{utolso['valtozat'] or 'szabályzatváltozat nincs rögzítve'})" if utolso else "**Első besorolás**"))
if a.regi_szabalyzat:
    st.info("A legutóbbi besorolás a szabályzat korábbi változata szerint készült. Ez tájékoztatás; a soron kívüli "
            "felülvizsgálatról a cég dönt.")
if elozo:
    with st.expander(f"Korábbi besorolások ({len(elozo)})"):
        _megjelenes.tablazat(pd.DataFrame([{
            "Dátum": ea.szoveg(x["datum"]), "Szint": x["szint"], "Indoklás": x["indoklas"] or "",
            "Tényezők": "; ".join(kz.tenyezo_azonositok(x["tenyezok"])), "Szabályzat": x["valtozat"] or "",
            "Besorolta": x["besorolta"] or ""} for x in elozo]))

nap = st.date_input("A besorolás / felülvizsgálat napja", value=ma, max_value=ma, format=DATUMFORMA,
                    key=f"kb_nap_{k}", help="A program az ezen a napon hatályos tényezőket mutatja.")
tenyezok = tabla.ervenyes(nap)
korabbi_azonositok = kz.tenyezo_azonositok(utolso["tenyezok"]) if utolso else None
elo = kz.elojelol(tenyezok, u, szemelyek, korabbi_azonositok)
for f in elo.figyelmeztetesek:
    st.warning(f)

# ====================================================================== tényezők
with st.container(border=True):
    st.subheader("Kockázati tényezők")
    st.caption("Jelölje be a fennálló tényezőket. Az előjelölés a nyilvántartás adataiból (vagy a legutóbbi "
               "besorolásból) származik; ha nem áll fenn, vegye ki a jelölést. Alacsony-feltételt a program nem jelöl elő.")
    bejelolt: set[str] = set()
    for i, cs in enumerate(kz.csoportok(tenyezok, felulvizsgalat)):
        elojelolt = [t for t in cs.tenyezok if t.azonosito in elo.jelolt]
        with st.expander(f"{cs.cim} ({len(cs.tenyezok)})", expanded=i == 0 or bool(elojelolt)):
            for t in cs.tenyezok:
                sugo = " · ".join(x for x in (t.forras, t.megjegyzes) if x)
                if st.checkbox(f"**{t.azonosito}** – {t.szoveg}", value=t.azonosito in elo.jelolt,
                               key=f"kb_t_{k}_{t.azonosito}", help=sugo or None):
                    bejelolt.add(t.azonosito)
                if t.azonosito in elo.jelolt:
                    st.caption("↳ " + elo.jelolt[t.azonosito])

# ====================================================================== javaslat és döntés
with st.container(border=True):
    st.subheader("Javasolt szint és döntés")
    jav = kz.javaslat(tenyezok, bejelolt)
    megjelenes = {kz.MAGAS: st.error, kz.ATLAGOS: st.info, kz.ALACSONY: st.success}
    megjelenes[jav](f"A program javaslata: **{jav}**"
                    + (" (magas kockázati tényező áll fenn)" if jav == kz.MAGAS else
                       " (alacsony-feltétel teljesül, magas tényező nincs)" if jav == kz.ALACSONY else
                       " (alacsony-feltétel és magas tényező nincs bejelölve)"))

    szint = st.radio("Megállapított kockázati szint (a kijelölt vezető dönt)", kz.SZINTEK, index=kz.SZINTEK.index(jav),
                     horizontal=True, key=f"kb_szint_{k}_{jav}")
    if szint != jav:
        st.warning(f"A döntés eltér a javaslattól ({jav}); az indoklás kötelező.")
    if szint == kz.ALACSONY and (fig := kz.alacsony_figyelmeztetes(u)):
        st.warning(fig + " Alacsony szint csak a kijelölt vezető indokolt döntésével adható.")
    if szint == kz.MAGAS:
        st.warning("Magas kockázat: az üzleti kapcsolat létesítéséhez a kijelölt vezető jóváhagyása szükséges, és az "
                   "üzleti kapcsolatot megerősített eljárásban kell figyelemmel kísérni (szabályzat).")

    kotelezo = kz.indoklas_kotelezo(szint, utolso["szint"] if utolso else None, jav)
    tervezet = kz.indoklas_tervezet(szint, tenyezok, bejelolt, jav)
    indoklas = st.text_area("Indoklás" + (" (kötelező)" if kotelezo else " (nem kötelező)"), tervezet, height=120,
                            key=f"kb_ind_{k}_{szint}_{jav}_{'-'.join(sorted(bejelolt))}",
                            help="A tervezetet a program a bejelölt tényezőkből készíti; szabadon módosítható. "
                                 f"A „{kz.VEZETO_INDOKLASA}” helyére a döntés indokát kell írni.")
    c1, c2 = st.columns(2)
    besorolta = c1.text_input("Besorolta / felülvizsgálta (kijelölt vezető)", b.kijelolt_vezeto or b.felhasznalo,
                              key=f"kb_vezeto_{k}")
    megjegyzes = c2.text_input("Megjegyzés (nem kötelező)", key=f"kb_megj_{k}")

    hibak = []
    if kotelezo and kz.hianyzo_indoklas(indoklas):
        hibak.append("az indoklás" + (f" (a „{kz.VEZETO_INDOKLASA}” helyére írja be a döntés indokát)"
                                      if kz.VEZETO_INDOKLASA in indoklas else ""))
    if not besorolta.strip():
        hibak.append("a besoroló neve")
    if hibak:
        st.caption("A rögzítéshez hiányzik: " + "; ".join(hibak) + ".")
    if st.button("Besorolás rögzítése a nyilvántartásban", type="primary", disabled=bool(hibak), key=f"kb_rogzit_{k}"):
        try:
            besorolas.rogzit(NYT, b.felhasznalo, azon, datum=nap, szint=szint,
                             indoklas="" if not kotelezo and kz.hianyzo_indoklas(indoklas) else indoklas,
                             besorolta=besorolta, valtozat=tabla.valtozat,
                             tenyezok=[t.azonosito for t in tenyezok if t.azonosito in bejelolt], megjegyzes=megjegyzes)
        except NyilvantartasHiba as hiba:
            st.error(str(hiba))
        else:
            st.cache_data.clear()
            st.session_state["kb_uzenet"] = (f"A besorolást rögzítettem ({azon}: {szint}, {ea.szoveg(nap)}). "
                                             f"A következő felülvizsgálat: "
                                             f"{ea.szoveg(hataridok.edate(nap, tabla.felulvizsgalat_honap))}.")
            st.rerun()
