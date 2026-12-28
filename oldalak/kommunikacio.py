"""Kommunikáció (⑦): e-mail-tervezet a keretszerződés és az adatlap megküldéséhez (okmánybekéréssel),
illetve okmánybekérés meglévő ügyfélnél; a kiküldés rögzítése a nyilvántartásban.

A program nem küld levelet: Outlook-piszkozatot (.eml) készít, amelyet a Partner átnéz és elküld."""
import os
from pathlib import Path

import streamlit as st

from atvilagitas import beallitasok, hataridok, levelek
from atvilagitas import ellenorzo_adatok as ea
from atvilagitas import iratok as ir
from atvilagitas import ugyfelmappa as um
from atvilagitas.nyilvantartas import kikuldes
from atvilagitas.nyilvantartas.excel import NyilvantartasHiba
from oldalak import _megjelenes
from atvilagitas import naptar

fejlec_ugyfel = _megjelenes.fejlec("Kommunikáció")
b = beallitasok.betolt()
hiany = list(b.hianyzik) + ([] if b.ugyfelmappak and Path(b.ugyfelmappak).is_dir() else ["az ügyfélmappák helye"])
if hiany:
    st.info("Először adja meg a beállításokat: " + ", ".join(hiany) + ".")
    st.page_link("oldalak/beallitasok.py", label="Beállítások megnyitása", icon=":material/settings:")
    st.stop()
NYT = Path(b.nyilvantartas)
DATUMFORMA = "YYYY.MM.DD"

if uzenet := st.session_state.pop("ko_uzenet", None):
    st.success(uzenet)


@st.cache_data(show_spinner="A nyilvántartás beolvasása…")
def _adatok(ut: str, mtime: float):
    return hataridok.beolvas(ut)


adatok = _adatok(str(NYT), NYT.stat().st_mtime)
ma = naptar.ma()
ugyfelek = [u for u in adatok["Ügyfelek"] if u.get("Ügyfél-azonosító") and not u.get("Üzleti kapcsolat megszűnése")]


def _szemelyek(azon: str) -> list[dict]:
    return [s for s in adatok["Személyek"] if s.get("Ügyfél-azonosító") == azon]


def _mappa(u: dict) -> Path:
    return um.ugyfel_mappaja(Path(b.ugyfelmappak), u["Ügyfél-azonosító"], u.get("Rövidített név"),
                             u.get("Név / cégnév"))


def _teendo(u: dict) -> str | None:
    """Miért vár levélre: kész szerződés kiküldés nélkül (meglévő ügyfélnél: a legutóbbi kiküldés után készült új
    szerződés), illetve lejárt vagy hamarosan lejáró okmány."""
    if levelek.szerzodes_kikuldesre_var(u.get("Adatlap kiküldve"), levelek.szerzodesfajlok(_mappa(u), u["Ügyfél-azonosító"])):
        return "a szerződés kiküldésre vár"
    if u.get("Adatlap kiküldve") and any(levelek.okmany_allapota(s, ma) not in (None, "nincs érvényes okmány rögzítve")
                                         for s in _szemelyek(u["Ügyfél-azonosító"])):
        return "okmány lejárt vagy hamarosan lejár"
    return None


# ====================================================================== ügyfél kiválasztása
teendok = {u["Ügyfél-azonosító"]: _teendo(u) for u in ugyfelek}
varok = [u for u in ugyfelek if teendok[u["Ügyfél-azonosító"]]]
elore = st.session_state.pop("ko_ugyfel", None)  # az Új átvilágítás képernyőről érkezve
csak_varok = st.toggle(f"Csak a levélre váró ügyfelek ({len(varok)})", value=bool(varok) and not elore,
                       help="Elkészült a szerződésük, de a kiküldésük még nincs rögzítve; vagy lejárt, illetve "
                            "30 napon belül lejár egy okmányuk.")
lista = varok if csak_varok else ugyfelek
cimkek = {f"{u['Ügyfél-azonosító']} – {u.get('Rövidített név') or u.get('Név / cégnév') or ''}"
          + (f" · {teendok[u['Ügyfél-azonosító']]}" if teendok[u["Ügyfél-azonosító"]] else ""): u["Ügyfél-azonosító"]
          for u in lista}
if elore:
    st.session_state["ko_valaszto"] = next((c for c, a in cimkek.items() if a == elore), None)
valasztott = st.selectbox("Ügyfél", list(cimkek), index=None, placeholder="Válasszon ügyfelet", key="ko_valaszto")
azon = cimkek.get(valasztott) if valasztott else None
if not azon:
    st.stop()
u = next(x for x in ugyfelek if x["Ügyfél-azonosító"] == azon)
_megjelenes.ugyfel_a_fejlecben(fejlec_ugyfel, u.get('Rövidített név') or u.get('Név / cégnév'), azon)
szemelyek = _szemelyek(azon)
mappa = _mappa(u)
nev = u.get("Rövidített név") or u.get("Név / cégnév") or azon
k = azon
st.caption(f"Mappa: `{mappa}` · Adatlap kiküldve: {ea.szoveg(u.get('Adatlap kiküldve')) or '–'} · "
           f"Aláírt adatlap visszaérkezett: {ea.szoveg(u.get('Aláírt adatlap visszaérkezett')) or '–'}")

# ====================================================================== levél típusa, melléklet
szerzodesek = levelek.szerzodesfajlok(mappa, azon)
tipusok = [levelek.SZERZODES, levelek.OKMANYBEKERES]
alap = 0 if not u.get("Adatlap kiküldve") else 1
tipus = st.radio("Levél", tipusok, index=alap, format_func=levelek.MEGNEVEZES.get, horizontal=True,
                 key=f"ko_tipus_{k}")
melleklet: list[Path] = []
if tipus == levelek.SZERZODES:
    if not szerzodesek:
        st.warning("Az ügyfél Szerződés mappájában nincs a program által készített keretszerződés és adatlap. "
                   "Előbb készítse el (Új átvilágítás vagy Nyilvántartás → „Szerződés és adatlap újra”).")
        st.stop()
    valasztott_fajl = st.selectbox("Melléklet", szerzodesek, format_func=lambda f: f.name, key=f"ko_mell_{k}",
                                   help="A legutóbb készült van elöl. Ha a Partner módosította a dokumentumot, "
                                        "a mentett változat kerül a levélbe.")
    melleklet = [valasztott_fajl]
    if st.button("Melléklet megnyitása ellenőrzésre", key=f"ko_nyit_{k}"):
        os.startfile(valasztott_fajl)  # noqa: S606 – helyi fájl megnyitása az alapértelmezett programmal
    if u.get("Aláírt adatlap visszaérkezett"):
        st.info("A korábbi aláírt adatlap visszaérkezésének napja "
                f"({ea.szoveg(u['Aláírt adatlap visszaérkezett'])}) megmarad a nyilvántartásban. A kiküldés rögzítése "
                "után a Teendők között „Aláírt adatlap hiányzik” szerepel, amíg az új aláírt adatlap visszaérkezését "
                "a Beérkezett iratok képernyőn nem rögzíti.")

# ====================================================================== okmánymásolat
with st.container(border=True):
    st.subheader("Kitől kérünk okmánymásolatot?")
    st.caption("Előre bejelölve: akinek a nyilvántartás szerint nincs érvényes okmánya, vagy 30 napon belül lejár. "
               "Akinél a „nem szükséges” jelölés szerepel, az kimarad.")
    kijelolt = []
    for s in szemelyek:
        if ir.nem_szukseges(s):
            continue
        ok = levelek.okmany_allapota(s, ma)
        cimke = f"{s.get('Név')}" + (f" ({s['Szerep']})" if s.get("Szerep") else "") + (f" – {ok}" if ok else "")
        if st.checkbox(cimke, value=ok is not None, key=f"ko_okm_{k}_{s.get('Személy-azonosító')}"):
            kijelolt.append(s.get("Személy-azonosító"))
    lista_szoveg = levelek.okmanylista(szemelyek, kijelolt, ma)
    if tipus == levelek.OKMANYBEKERES and not kijelolt:
        st.info("Jelöljön ki legalább egy személyt az okmánybekéréshez.")
        st.stop()

# ====================================================================== a levél
with st.container(border=True):
    st.subheader("A levél")
    try:
        lv = levelek.kitolt(tipus, b.level_mappa, **{"ügyfél": nev, "feladó": b.felhasznalo,
                                                     "okmánylista": lista_szoveg})
    except (ValueError, OSError) as hiba:
        st.error(f"A levélszöveg nem olvasható: {hiba}")
        st.stop()
    if lv.ismeretlen:
        st.warning("A levélszövegben ismeretlen kitöltendő hely maradt: " + ", ".join(f"{{{x}}}" for x in lv.ismeretlen)
                   + ". Ismert helyek: " + ", ".join(f"{{{x}}}" for x in levelek.VALTOZOK) + ".")
    cimek = ir.emailcimek(NYT, azon)
    c1, c2 = st.columns(2)
    cimzett = c1.text_input("Címzett", ", ".join(cimek[:1]), key=f"ko_cimzett_{k}",
                            help="A Kapcsolattartás lap szerinti cím; módosítható. Új ügyfélnél még üres lehet.")
    masolat = c2.text_input("Másolat (CC)", b.admin_email, key=f"ko_cc_{k}",
                            help="Az Admin címe a Beállításokból, hogy követni tudja a hiánypótlást; törölhető.")
    jel = "-".join(kijelolt)
    targy = st.text_input("Tárgy", lv.targy, key=f"ko_targy_{k}_{tipus}")
    szoveg = st.text_area("Szöveg (szerkeszthető)", lv.szoveg, height=320, key=f"ko_szoveg_{k}_{tipus}_{jel}")
    st.caption(f"A levélszövegek mintája a `{b.level_mappa}` mappában szerkeszthető (Jegyzettömb). A program nem küld "
               "levelet: a piszkozatot nyissa meg az Outlookban, ellenőrizze, és onnan küldje el.")
    c = st.container(horizontal=True)
    c.download_button("Outlook-piszkozat letöltése (.eml)", levelek.eml(targy, szoveg, cimzett, masolat, melleklet),
                      f"{levelek.MEGNEVEZES[tipus]}_{azon}.eml", mime="message/rfc822", key=f"ko_eml_{k}",
                      disabled=not cimzett.strip())
    if c.button("Levélszövegek mappájának megnyitása", key=f"ko_mappa_{k}"):
        os.startfile(levelek.fajl(tipus, b.level_mappa).parent)  # noqa: S606

# ====================================================================== rögzítés
with st.container(border=True):
    st.subheader("Kiküldés rögzítése")
    nap = st.date_input("A kiküldés napja", value=ma, max_value=ma, format=DATUMFORMA, key=f"ko_nap_{k}")
    nevek = [str(s.get("Név")) for s in szemelyek if s.get("Személy-azonosító") in kijelolt]
    if st.button("Elküldtem – rögzítés a nyilvántartásban", type="primary", key=f"ko_kuldve_{k}"):
        try:
            if tipus == levelek.SZERZODES:
                kikuldes.szerzodes_kikuldve(NYT, b.felhasznalo, azon, nap, nevek)
                st.session_state["ko_uzenet"] = (f"{azon}: az „Adatlap kiküldve” dátuma ({ea.szoveg(nap)}) bekerült a "
                                                 "nyilvántartásba. Az ügyfél a Beérkezett iratok várakozó listáján jelenik meg.")
            else:
                kikuldes.okmanybekeres_kikuldve(NYT, b.felhasznalo, azon, nevek, nap)
                st.session_state["ko_uzenet"] = f"{azon}: az okmánybekérés kiküldése bekerült a Megjegyzés oszlopba."
        except NyilvantartasHiba as hiba:
            st.error(str(hiba))
        else:
            st.cache_data.clear()
            st.rerun()
