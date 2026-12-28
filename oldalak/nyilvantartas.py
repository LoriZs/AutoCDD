"""Nyilvántartás (⑪): ügyféllista, ügyféladatlap összecsukható részekkel, iratok,
a szerződés és az adatlap újbóli elkészítése, az adatok módosítása (újra-átvilágítás)."""
import copy
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from atvilagitas import beallitasok, hataridok
from atvilagitas import ellenorzo_adatok as ea
from atvilagitas import forraskep as fk
from atvilagitas import sablonkitoltes as sk
from atvilagitas import ugyfelmappa as um
from oldalak import _lapozo as lapozo
from oldalak import _megjelenes
from atvilagitas import naptar

_megjelenes.fejlec("Nyilvántartás")
b = beallitasok.betolt()
if not b.hianyzik:
    with st.container(horizontal=True, horizontal_alignment="right"):
        if st.button("Nyilvántartás megnyitása Excelben", icon=":material/open_in_new:",
                     help="A teljes nyilvántartás (minden lap, minden adat) a munkafüzetben van."):
            os.startfile(Path(b.nyilvantartas))  # noqa: S606 – helyi fájl megnyitása az alapértelmezett programmal
if b.hianyzik:
    st.info("Először adja meg a beállításokat: " + ", ".join(b.hianyzik) + ".")
    st.page_link("oldalak/beallitasok.py", label="Beállítások megnyitása", icon=":material/settings:")
    st.stop()
NYT = Path(b.nyilvantartas)
LAPOK = ("Ügyfelek", "Személyek", "Kockázati besorolások", "Változásnapló")
# a képletes (a munkafüzet által számolt) oszlopok értékét a program maga számolja – ezeket külön mutatjuk
SZAMOLT = {"Állapot", "Teendők", "Teendő-sorszám (segédoszlop)", "Kockázati szint (legutóbbi besorolás)",
           "Következő felülvizsgálat (+1 év)", "Legkorábbi okmánylejárat", "Megőrzés vége (megszűnés + 8 év)",
           "Eltérésjelzés határideje (5 munkanap)"}


@st.cache_data(show_spinner="A nyilvántartás beolvasása…")
def _adatok(ut: str, mtime: float):
    adatok = hataridok.beolvas(ut, LAPOK)
    return adatok, {a.azonosito: a for a in hataridok.szamol(adatok, naptar.ma())}


@st.cache_data(show_spinner="Az iratok beolvasása…", max_entries=10)
def _kinyeres(fajlok: tuple[tuple[str, bytes], ...]):
    return ea.dokumentumok_beolvasasa(list(fajlok))


adatok, allapotok = _adatok(str(NYT), NYT.stat().st_mtime)
ugyfelek = [u for u in adatok["Ügyfelek"] if u.get("Ügyfél-azonosító")]

# ====================================================================== ügyféllista
NINCS = "nincs besorolva"
lista_kartya = st.container(border=True)
szurok = lista_kartya.columns([2, 1, 1])
keres = szurok[0].text_input("Keresés (név, azonosító, cégjegyzékszám, adószám)", placeholder="pl. Kékfény vagy Ü-0001")
allapot_szuro = szurok[1].multiselect("Állapot", ["Teendő", "Rendben", "Megszűnt"], placeholder="Mind")
szint_szuro = szurok[2].multiselect("Kockázati szint", ["alacsony", "átlagos", "magas", NINCS], placeholder="Mind")


def _illeszkedik(u: dict) -> bool:
    if not keres.strip():
        return True
    k = keres.strip().casefold()
    return any(k in str(u.get(m) or "").casefold() for m in
               ("Ügyfél-azonosító", "Név / cégnév", "Rövidített név", "Cégjegyzékszám / nyilvántartási szám",
                "Adószám"))


def _szuronek_megfelel(u: dict) -> bool:
    a = allapotok.get(u["Ügyfél-azonosító"])
    allapot, szint = (a.allapot, a.kockazati_szint or NINCS) if a else ("", NINCS)
    return (not allapot_szuro or allapot in allapot_szuro) and (not szint_szuro or szint in szint_szuro)


talalat = [u for u in ugyfelek if _illeszkedik(u) and _szuronek_megfelel(u)]
szuro = (keres.strip(), tuple(allapot_szuro), tuple(szint_szuro))
eleje, vege = lapozo.oldal(len(talalat), "nyt_lap", szuro)
lista = talalat[eleje:vege]
df = pd.DataFrame([{
    "Azonosító": u["Ügyfél-azonosító"], "Név": u.get("Rövidített név") or u.get("Név / cégnév") or "",
    "Állapot": allapotok[u["Ügyfél-azonosító"]].allapot if u["Ügyfél-azonosító"] in allapotok else "",
    "Kockázati szint": allapotok[u["Ügyfél-azonosító"]].kockazati_szint if u["Ügyfél-azonosító"] in allapotok else "",
    "Átvilágítás kezdete": ea.szoveg(u.get("Átvilágítás kezdete")),
    "Jóváhagyva": ea.szoveg(u.get("Jóváhagyás ideje")),
} for u in lista])
esemeny = lista_kartya.dataframe(df, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                       key=f"nyt_lista_{abs(hash(szuro))}_{eleje}", height=48 + 35 * max(len(lista), 1))
if esemeny.selection.rows:
    st.session_state["nyt_valasztott"] = lista[esemeny.selection.rows[0]]["Ügyfél-azonosító"]
with lista_kartya:
    lapozo.vezerlo(len(talalat), "nyt_lap")
    st.caption("Kattintson egy ügyfélre az adatlapja megnyitásához.")

azon = st.session_state.get("nyt_valasztott")
u = next((x for x in ugyfelek if x["Ügyfél-azonosító"] == azon), None)
if u is None:
    st.stop()

# ====================================================================== ügyféladatlap
allapot = allapotok.get(azon)
st.subheader(f"{azon} – {u.get('Név / cégnév') or ''}")
if allapot:
    sor = st.container(border=True, key="ny_allapot").columns(4)
    sor[0].metric("Állapot", allapot.allapot)
    sor[1].metric("Kockázati szint", allapot.kockazati_szint or "–")
    sor[2].metric("Következő felülvizsgálat", ea.szoveg(allapot.kovetkezo_felulvizsgalat) or "–")
    sor[3].metric("Legkorábbi okmánylejárat", ea.szoveg(allapot.legkorabbi_okmanylejarat) or "–")
    if allapot.teendok:
        st.warning("Teendők: " + "; ".join(t.szoveg for t in allapot.teendok))

with st.expander("Ügyfél adatai"):
    _megjelenes.tablazat(pd.DataFrame([{"Adat": k, "Érték": ea.szoveg(v)} for k, v in u.items()
                                       if k not in SZAMOLT and v not in (None, "") and not str(v).startswith("=")]))

szemelyek = [s for s in adatok["Személyek"] if s.get("Ügyfél-azonosító") == azon]
with st.expander(f"Személyek ({len(szemelyek)})"):
    if szemelyek:
        oszlopok = ["Személy-azonosító", "Név", "Szerep", "Adatforrás", "Érdekeltség jellege (Pmt. 3. § 38.)",
                    "Érdekeltség mértéke (%)", "Állampolgárság", "Okmány típusa", "Okmány érvényessége",
                    "Kiemelt közszereplő (nyilatkozat alapján)", "Megjegyzés"]
        _megjelenes.tablazat(pd.DataFrame([{o: ea.szoveg(s.get(o)) for o in oszlopok} for s in szemelyek]))
    else:
        st.write("Nincs rögzített személy.")

naplo = [n for n in adatok.get("Változásnapló", []) if n.get("Ügyfél-azonosító") == azon]
with st.expander(f"Változásnapló ({len(naplo)} bejegyzés)"):
    if naplo:
        _megjelenes.tablazat(pd.DataFrame([{o: ea.szoveg(n.get(o)) for o in ("Időpont", "Felhasználó", "Lap", "Mező",
                                                                               "Régi érték", "Új érték", "Forrás")}
                                           for n in reversed(naplo)]))
        st.caption("A legfrissebb bejegyzés van felül. Az „Ellenőrző nézet” lapú sorok a kinyert adatok kézi javításai.")
    else:
        st.write("Ehhez az ügyfélhez nincs bejegyzés.")

mappa = None
if b.ugyfelmappak and Path(b.ugyfelmappak).is_dir():
    mappa = um.ugyfel_mappaja(Path(b.ugyfelmappak), azon, u.get("Rövidített név"), u.get("Név / cégnév"))
    if not mappa.is_dir():
        mappa = None
fajlok = um.iratok(mappa) if mappa else []
with st.expander(f"Iratok az ügyfélmappában ({len(fajlok)})"):
    if mappa is None:
        st.write("Az ügyfélnek nincs mappája (vagy az ügyfélmappák helye nincs beállítva).")
    else:
        st.caption(f"Mappa: `{mappa}`")
        for i, f in enumerate(fajlok):
            sor = st.columns([5, 1, 1], vertical_alignment="center")
            sor[0].write(f"`{f.relative_to(mappa)}`")
            if sor[1].button("Megnyitás", key=f"nyt_nyit_{i}"):
                os.startfile(f)  # noqa: S606 – helyi fájl megnyitása az alapértelmezett programmal
            sor[2].download_button("Letöltés", f.read_bytes(), f.name, key=f"nyt_letolt_{i}")

# ---------------------------------------------------------------------- műveletek
pdfek = um.legfrissebb_pdfek(mappa) if mappa else {}


def _beolvasott():
    """A legfrissebb cégkivonat és TTNY kinyerése, a korábbi kézi javítások alkalmazásával."""
    ck, ttny, dok, hibak = _kinyeres(tuple((p.name, p.read_bytes()) for p in pdfek.values()))
    ck, ttny = copy.deepcopy(ck), copy.deepcopy(ttny)  # a gyorsítótárban lévő példány ne változzon
    sorok = ea.adatsorok(ck, ttny)
    db = ea.korabbi_javitasok_alkalmazasa(sorok, naplo, azon)
    return ck, ttny, dok, sorok, db, hibak


with st.expander("Szerződés és adatlap újra"):
    st.info("A szerződés és az adatlap az ügyfélmappában lévő **legfrissebb cégkivonat és TTNY-lekérdezés** "
            "adataiból készül, nem a nyilvántartásból. A korábbi átvilágításkor kézzel javított adatokat a program "
            "a Változásnapló alapján ismét alkalmazza. Ha a nyilvántartásban azóta más is változott, előbb "
            "használja az „Adatok módosítása” lehetőséget.")
    if not pdfek:
        st.write("Az ügyfél Átvilágítás mappájában nincs cégkivonat vagy TTNY-lekérdezés.")
    else:
        st.write("Forrás: " + ", ".join(f"`{p.name}`" for p in pdfek.values()))
        if fk.TTNY not in pdfek:
            st.warning("Nincs TTNY-lekérdezés: a tényleges tulajdonosok adatai „[kitöltendő]” jelölést kapnak.")
        ck, ttny, _, _, db, hibak = _beolvasott()
        for h in hibak:
            st.error(h)
        if db:
            st.caption(f"{db} korábbi kézi javítás alkalmazva.")
        vezetok = [v for v in (ck.vezetok if ck else []) if v.nev]
        eljaro = 0
        if len(vezetok) > 1:
            eljaro = st.selectbox("Az ügyfél képviseletében eljáró személy (adatlap I./1.)", range(len(vezetok)),
                                  format_func=lambda i: vezetok[i].nev.ertek, key="nyt_eljaro")
        if b.minta_sablon:
            st.caption("A cég szerződésmintája nincs megadva, a program a kitalált minta-sablont használja.")
        if st.button("Szerződés és adatlap elkészítése", type="primary"):
            try:
                docx, hiany, helyek = sk.kitolt(b.sablon_utja.read_bytes(),
                                                sk.adatok_osszeallitasa(ck, ttny, b.tanacsado, eljaro))
            except Exception as hiba:
                st.error(f"A szerződésminta kitöltése nem sikerült: {hiba}")
                st.stop()
            nev = um.fajlnev(naptar.ma(), mappa.name, azon, "keretszerződés_adatlap", ".docx")
            ut, _ = um.ment(mappa / um.SZERZODES_MAPPA, nev, docx)
            st.success(f"Elkészült: `{ut}`")
            st.download_button("Letöltés", docx, ut.name, key="nyt_szerzodes_letolt",
                               mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            if hiany:
                st.warning("Kézzel kitöltendő (sárga „[kitöltendő]” jelöli): " + "; ".join(hiany) + ".")

with st.expander("Adatok módosítása (újra-átvilágítás)"):
    st.write("Az ügyfélmappában lévő legfrissebb iratokkal megnyitja az ellenőrző nézetet erre az ügyfélre. "
             "Javítás és jóváhagyás után a változások naplózva bekerülnek a nyilvántartásba, és az "
             "„Átvilágítás kezdete” a mai nap lesz. Új iratokkal: Új átvilágítás → Meglévő ügyfél.")
    if not pdfek:
        st.write("Az ügyfél Átvilágítás mappájában nincs cégkivonat vagy TTNY-lekérdezés.")
    elif st.button("Ellenőrző nézet megnyitása"):
        ck, ttny, dok, sorok, db, _ = _beolvasott()
        st.session_state["ua"] = {"kezdete": naptar.ma(), "ck": ck, "ttny": ttny, "dok": dok, "ugyfel": azon,
                                  "sorok": sorok, "valasztott": 0, "korabbi_javitasok": db}
        st.switch_page("oldalak/uj_atvilagitas.py")
