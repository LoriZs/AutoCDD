"""Új átvilágítás: PDF-ek beolvasása (③/a), ellenőrző nézet és jóváhagyás (③/b),
beírás a nyilvántartásba (⑪) és mentés az ügyfélmappába (⑩)."""
import html
from datetime import date, datetime
from pathlib import Path

import streamlit as st

from atvilagitas import beallitasok, ellenorzes, hataridok
from atvilagitas import ellenorzo_adatok as ea
from atvilagitas import forraskep as fk
from atvilagitas import sablonkitoltes as sk
from atvilagitas import ugyfelmappa as um
from atvilagitas.nyilvantartas.atvetel import atvesz
from atvilagitas.nyilvantartas.excel import NyilvantartasHiba
from oldalak import _megjelenes
from atvilagitas import naptar

KULCS = "ua"  # az átvilágítás állapota a munkamenetben
MINTA_NYT = beallitasok.GYOKER / "kimenet" / "minta_nyilvantartas.xlsx"
MINTA_PDF = beallitasok.GYOKER / "tesztadatok" / "pdf"
MINTA_UGYFELEK = ["U-0001", "U-0002", "U-0003", "U-0004"]

fejlec_ugyfel = _megjelenes.fejlec("Új átvilágítás")
b = beallitasok.betolt()
if b.hianyzik:
    st.info("Először adja meg a beállításokat: " + ", ".join(b.hianyzik) + ".")
    st.page_link("oldalak/beallitasok.py", label="Beállítások megnyitása", icon=":material/settings:")
    st.stop()
NYT = Path(b.nyilvantartas)


@st.cache_data(show_spinner=False)
def _nyilvantartas(ut: str, mtime: float):
    return hataridok.beolvas(ut)


@st.cache_data(show_spinner=False, max_entries=30)
def _kep(adat: bytes, oldal: int, teglalap) -> bytes:
    return fk.oldalkep(adat, oldal, teglalap)


@st.cache_data(show_spinner=False, max_entries=30)
def _kivagas(adat: bytes, oldal: int, teglalap) -> bytes:
    return fk.kivagas(adat, oldal, teglalap)


def _valaszt(i: int) -> None:
    st.session_state[KULCS]["valasztott"] = i


def _ujrakezd():
    st.session_state.pop(KULCS, None)
    st.session_state["ua_verzio"] = st.session_state.get("ua_verzio", 0) + 1


def _datum(m) -> date | None:
    i = m.idopont() if m else None
    return i.date() if i else (m.datum() if m else None)


adatok = _nyilvantartas(str(NYT), NYT.stat().st_mtime)
ugyfelek = [u for u in adatok["Ügyfelek"] if u.get("Ügyfél-azonosító")]
a = st.session_state.get(KULCS)

# ====================================================================== 1. beolvasás
if a is None:
    with st.container(border=True):
        st.write("Húzza ide az ügyfél **cégkivonatát** és **TTNY-lekérdezését** (PDF). A program a tartalom alapján "
                 "felismeri, melyik melyik. A fájlok ezen a gépen maradnak.")
        fajta = st.radio("Az ügyfél", ["Új ügyfél", "Meglévő ügyfél"], horizontal=True)
        valasztott = None
        if fajta == "Meglévő ügyfél":
            cimkek = {f"{u['Ügyfél-azonosító']} – {u.get('Rövidített név') or u.get('Név / cégnév') or ''}":
                      u["Ügyfél-azonosító"] for u in ugyfelek}
            valasztott = cimkek.get(st.selectbox("Ügyfél", list(cimkek), index=None, placeholder="Válasszon ügyfelet"))
        fajlok = st.file_uploader("Cégkivonat és TTNY-lekérdezés (PDF)", type="pdf", accept_multiple_files=True,
                                  key=f"ua_feltoltes_{st.session_state.get('ua_verzio', 0)}")
        beolvasando = [(f.name, f.getvalue()) for f in fajlok or []]
        if NYT.resolve() == MINTA_NYT.resolve():  # kipróbálás: a minta-PDF-ek a feltöltés helyett
            with st.expander("Kipróbálás minta-PDF-ekkel (kitalált adatok)"):
                minta = st.selectbox("Mintaügyfél", MINTA_UGYFELEK, index=None, placeholder="Válasszon")
                if minta:
                    beolvasando = [(p.name, p.read_bytes()) for p in sorted(MINTA_PDF.glob(f"MINTA_*_{minta}_*.pdf"))]
                    st.caption(", ".join(n for n, _ in beolvasando))
        tiltva = not beolvasando or (fajta == "Meglévő ügyfél" and valasztott is None)
        if st.button("Beolvasás", type="primary", disabled=tiltva):
            with st.spinner("Adatkinyerés…"):
                ck, ttny, dok, hibak = ea.dokumentumok_beolvasasa(beolvasando)
            if hibak:
                for h in hibak:
                    st.error(h)
            if ck or ttny:
                st.session_state[KULCS] = {"kezdete": naptar.ma(), "ck": ck, "ttny": ttny, "dok": dok,
                                           "ugyfel": valasztott, "sorok": ea.adatsorok(ck, ttny), "valasztott": 0}
                if not hibak:
                    st.rerun()
                st.button("Tovább az ellenőrzéshez")
    st.stop()

# ====================================================================== 3. eredmény
def _szerzodes(e: dict) -> None:
    """④ A keretszerződés és az adatlap kitöltése a jóváhagyott adatokból."""
    st.subheader("Keretszerződés és adatlap")
    if b.minta_sablon:
        st.info("A cég szerződésmintája nincs megadva a Beállításokban, ezért a program a kitalált "
                "minta-sablont használja (csak kipróbáláshoz).")
    elif not b.sablon_utja.is_file():
        st.error(f"A szerződésminta nem található: {b.sablon_utja}. Ellenőrizze a Beállításokat.")
        return
    vezetok = [v for v in (a["ck"].vezetok if a["ck"] else []) if v.nev]
    eljaro = 0
    if len(vezetok) > 1:
        eljaro = st.selectbox("Az ügyfél képviseletében eljáró személy (adatlap I./1.)", range(len(vezetok)),
                              format_func=lambda i: vezetok[i].nev.ertek
                              + (f" ({sk._tisztseg(vezetok[i])})" if sk._tisztseg(vezetok[i]) else ""))
    if st.button("Keretszerződés és adatlap elkészítése"):
        try:
            adat = sk.adatok_osszeallitasa(a["ck"], a["ttny"], b.tanacsado, eljaro)
            docx, hiany, helyek = sk.kitolt(b.sablon_utja.read_bytes(), adat)
        except Exception as hiba:  # pl. sérült vagy nem várt szerkezetű Word-fájl
            st.error(f"A szerződésminta kitöltése nem sikerült: {hiba}")
            return
        nev = um.fajlnev(naptar.ma(), e["ugyfelnev"], e["ugyfel"], "keretszerződés_adatlap", ".docx")
        ut = um.ment(e["mappa"] / um.SZERZODES_MAPPA, nev, docx)[0] if e.get("mappa") else None
        a["szerzodes"] = {"docx": docx, "nev": ut.name if ut else nev, "ut": ut, "hiany": hiany, "helyek": helyek}
    sz = a.get("szerzodes")
    if not sz:
        return
    if sz["ut"]:
        st.success(f"Elkészült, és az ügyfélmappába került: `{sz['ut']}`")
    st.download_button("Letöltés", sz["docx"], sz["nev"],
                       mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    if sz["hiany"]:
        st.warning("Kézzel kitöltendő (a dokumentumban sárga „[kitöltendő]” jelöli): " + "; ".join(sz["hiany"]) + ".")
    if sz["helyek"]:
        st.warning("A szerződésmintában nem található meg minden kitöltendő hely, ezek kimaradtak: "
                   + "; ".join(sk.MEGNEVEZESEK.get(h, h) for h in sz["helyek"]) + ".")
    st.caption("A kockázati szintet (III. pont) a besorolás után kell kitölteni. A dokumentum Word-fájl, "
               "a jóváhagyás előtt szerkeszthető.")
    if sz["ut"] and st.button("Tovább a kiküldéshez (Kommunikáció)", icon=":material/mail:"):
        st.session_state["ko_ugyfel"] = e["ugyfel"]
        st.switch_page("oldalak/kommunikacio.py")


if "eredmeny" in a:
    e = a["eredmeny"]
    _megjelenes.ugyfel_a_fejlecben(fejlec_ugyfel, e.get("rovid") or e["ugyfelnev"], e["ugyfel"])
    st.success(f"Az adatok bekerültek a nyilvántartásba: **{e['ugyfel']}** "
               f"({'új ügyfél' if e['uj'] else 'meglévő ügyfél frissítve'}).")
    st.write(f"- Módosított mezők: {e['modositott']}\n- Új személyek: {', '.join(e['szemelyek']) or 'nincs'}\n"
             f"- Kézi javítások (Változásnaplóban rögzítve): {e['javitasok']}\n"
             f"- Biztonsági mentés: `{e['mentes']}`")
    if e["fajlok"]:
        st.write("**Az ügyfélmappába mentett iratok:**")
        for ut, uj in e["fajlok"]:
            st.write(f"- `{ut}`" + ("" if uj else " (már megvolt, azonos tartalommal)"))
    else:
        st.info("Az iratok nem kerültek az ügyfélmappába, mert az ügyfélmappák helye nincs beállítva.")
    with st.container(border=True):
        _szerzodes(e)
    c1 = c2 = st.container(horizontal=True)
    if c1.button("Új átvilágítás indítása", type="primary"):
        _ujrakezd()
        st.rerun()
    c2.page_link("oldalak/teendok.py", label="Teendők", icon=":material/checklist:")
    st.stop()

# ====================================================================== 2. ellenőrző nézet
ck, ttny, sorok, dok = a["ck"], a["ttny"], a["sorok"], a["dok"]
cel = a["ugyfel"] or ea.ugyfel_keresese(ugyfelek, ck, ttny)
ugyfel_sor = next((u for u in ugyfelek if u["Ügyfél-azonosító"] == cel), None) if cel else None
szemelyek = [s for s in adatok["Személyek"] if cel and s.get("Ügyfél-azonosító") == cel]
_megjelenes.ugyfel_a_fejlecben(
    fejlec_ugyfel, (ugyfel_sor or {}).get("Rövidített név") or (ugyfel_sor or {}).get("Név / cégnév")
    or (ck.rovid_nev.ertek if ck and ck.rovid_nev else None) or (ck.nev.ertek if ck and ck.nev else None)
    or (ttny.adatszolgaltato.nev.ertek if ttny and ttny.adatszolgaltato.nev else None), cel or "új ügyfél")

elrejtett = a.setdefault("elrejtett", set())  # az „OK”-val eltüntetett üzenetek (erre az átvilágításra)
if a["ugyfel"]:
    st.caption(f"Meglévő ügyfél: **{cel}** · Az átvilágítás kezdete: {a['kezdete']:%Y.%m.%d.}")
    if a.get("korabbi_javitasok"):
        st.caption(f"{a['korabbi_javitasok']} korábbi kézi javítást a program a Változásnapló alapján alkalmazott.")
elif cel:
    _megjelenes.ertesites(f"Ez a cég már szerepel a nyilvántartásban (**{cel}**), az adatai ennél az ügyfélnél "
                          "frissülnek.", "info", elrejtett)
else:
    st.caption(f"Új ügyfél · Az átvilágítás kezdete: {a['kezdete']:%Y.%m.%d.}")

figyelmeztetesek = []
if ck:
    figyelmeztetesek.append(ellenorzes.fajlkor(ck, a["kezdete"]))
    figyelmeztetesek += ck.figyelmeztetesek
if ttny:
    figyelmeztetesek += ttny.figyelmeztetesek
if ck and ttny:
    figyelmeztetesek += ellenorzes.azonossag(ck, ttny)
if a["ugyfel"] and ugyfel_sor:
    forras = ck.cegjegyzekszam if ck else ttny.adatszolgaltato.cegjegyzekszam
    ado = ck.adoszam if ck else ttny.adatszolgaltato.adoszam
    figyelmeztetesek += ellenorzes.ugyfel_egyezes(forras.ertek if forras else None, ado.ertek if ado else None,
                                                  ugyfel_sor.get("Cégjegyzékszám / nyilvántartási szám"),
                                                  ugyfel_sor.get("Adószám"), cel)
for f in filter(None, figyelmeztetesek):
    _megjelenes.ertesites(f, "figyelem", elrejtett)
if not ck:
    _megjelenes.ertesites("Csak TTNY-lekérdezés érkezett: a cégadatok és a vezetők nem frissülnek.", "info", elrejtett)
if not ttny:
    _megjelenes.ertesites("Csak cégkivonat érkezett: a tényleges tulajdonosok nem frissülnek (TTNY-lekérdezés "
                          "hiányzik).", "info", elrejtett)

osszevetes = ea.nyilvantartas_oszlopai(sorok, ck, ttny, ugyfel_sor, szemelyek, naptar.ma())
ARANY = [3, 4, 1.4, 1.3]  # Adat, Érték, Változik, Javítva


def _racs(cellak: list) -> str:
    """Egy sor a kinyert adatok listájában: egyforma betűméret, a cellák felső széle egy vonalban.
    Az értéket a program nem formázza (pl. a „1.”-gyel kezdődő érték nem lesz felsorolás)."""
    racs = " ".join(f"{a}fr" for a in ARANY)
    tartalom = "".join(f'<div>{html.escape(c)}</div>' if c else
                       ('<div class="ua-hianyzik">– nem található –</div>' if i == 1 else "<div></div>")
                       for i, c in enumerate(cellak))
    return f'<div class="ua-racs" style="grid-template-columns:{racs}">{tartalom}</div>'

# a kiválasztott adat módosítója: teljes szélességben, egy sorban, a kinyert adatok és a forrás fölött
s = sorok[a["valasztott"]]
with st.container(border=True, key="ua_szerk"):
    n, e, g = st.columns([2.4, 3.6, 2], gap="small", vertical_alignment="center")
    n.markdown(f"**{s.csoport}: {s.megnevezes}**")
    n.caption(f"Nyilvántartásban: {osszevetes[s.kulcs][0] or '–'}"
              + (f" · Kinyert érték: {s.kinyert or '– nem található –'}" if s.javitott else ""))
    uj = e.text_input("Érték", value=s.ertek or "", key=f"ua_ertek_{a['valasztott']}_{s.ertek}",
                      label_visibility="collapsed")
    gombok_sora = g.container(horizontal=True, horizontal_alignment="right", gap="small")
    if s.javitott and gombok_sora.button("Eredeti érték"):
        s.beallit(s.kinyert)
        st.rerun()
    if gombok_sora.button("Javítás rögzítése", type="primary") and (uj.strip() or None) != s.ertek:
        s.beallit(uj)
        st.rerun()

bal, jobb = st.columns([1.1, 1], gap="medium")
with bal, st.container(border=True):
    st.subheader("Kinyert adatok")
    tabla = st.container(key="ua_tabla", gap=None)  # lekerekített keret, mint a többi táblázaté
    with tabla.container(key="ua_fej"):
        st.html(_racs(["Adat", "Érték", "Változik", "Javítva"]))
    with tabla.container(height=440, border=False):
        csoport = None
        for i, x in enumerate(sorok):
            if x.csoport != csoport:
                csoport = x.csoport
                st.html(f'<div class="ua-csoport">{csoport}</div>')
            # az egész sor kattintható (átlátszó gomb fedi); a kijelölt sor halványkék
            with st.container(key=f"ua_sorv_{i}" if i == a["valasztott"] else f"ua_sor_{i}"):
                st.html(_racs([x.megnevezes, x.ertek, "●" if osszevetes[x.kulcs][1] else "",
                               "✎" if x.javitott else ""]))
                st.button(f"{x.megnevezes} kijelölése", key=f"ua_gomb_{i}", on_click=_valaszt, args=(i,))
    st.caption("Kattintson egy sorra: a forrásban kiemelve látszik. Változik: a nyilvántartás értéke megváltozik. "
               "Javítva: kézzel javított érték.")

with jobb:
    with st.container(border=True):
        st.subheader("Forrás")
        tipusok = list(dok)
        alap = tipusok.index(s.forras) if s.forras in tipusok else 0
        tipus = st.radio("Dokumentum", tipusok, index=alap, horizontal=True, key=f"ua_dok_{a['valasztott']}",
                         label_visibility="collapsed")
        adat = dok[tipus].adat
        oldalak_szama = fk.oldalszam(adat)
        sajat = s.forras == tipus and s.mezo is not None and s.mezo.oldal > 0
        oldal = st.number_input(f"Oldal (összesen {oldalak_szama})", 1, oldalak_szama,
                                s.mezo.oldal if sajat else 1, key=f"ua_oldal_{a['valasztott']}_{tipus}")
        kiemeles = s.mezo.teglalap if sajat and s.mezo.oldal == oldal and any(s.mezo.teglalap) else None
        if kiemeles:
            st.caption(f"{s.megnevezes} – a forrás nagyítva")
            st.image(_kivagas(adat, int(oldal), kiemeles), width="stretch")
            with st.expander("A teljes oldal"):
                st.image(_kep(adat, int(oldal), kiemeles), width="stretch")
        else:
            st.image(_kep(adat, int(oldal), None), width="stretch")
        if s.forras == tipus and not sajat:
            st.caption("Ezt a mezőt a program nem találta meg a PDF-ben (vagy kézzel vették fel).")

# ---------------------------------------------------------------------- jóváhagyás
jovahagyas = st.container(border=True)
javitott = sum(s.javitott for s in sorok)
valtozik = sum(v[1] for v in osszevetes.values())
jovahagyas.write(f"{len(sorok)} adat · {javitott} kézzel javítva · {valtozik} változik a nyilvántartásban")
ellenorizte = jovahagyas.checkbox("Az adatokat összevetettem a forrással, és helyesek.")
gombok = jovahagyas.container(horizontal=True)
jovahagy = gombok.button("Jóváhagyás és beírás", type="primary", disabled=not ellenorizte,
                         help=f"Jóváhagyó: {b.felhasznalo} (a Beállításokban módosítható)")
if gombok.button("Elvetés"):
    _ujrakezd()
    st.rerun()
if jovahagy:
    try:
        with st.spinner("Beírás a nyilvántartásba…"):
            er = atvesz(NYT, ck, ttny, b.felhasznalo, ugyfel=a["ugyfel"], kezdete=a["kezdete"],
                        jovahagyas=datetime.now(), javitasok=ea.javitasok(sorok))
    except NyilvantartasHiba as hiba:
        st.error(str(hiba))
        st.stop()
    mentett, mappa = [], None
    rovid = (ck.rovid_nev.ertek if ck and ck.rovid_nev else None) or (ugyfel_sor or {}).get("Rövidített név")
    if b.ugyfelmappak and Path(b.ugyfelmappak).is_dir():
        nev = (ck.nev.ertek if ck and ck.nev else None) or (ugyfel_sor or {}).get("Név / cégnév") \
            or (ttny.adatszolgaltato.nev.ertek if ttny and ttny.adatszolgaltato.nev else None)
        mappa = um.ugyfel_mappaja(Path(b.ugyfelmappak), er.ugyfel, rovid, nev)
        for tipus, d in dok.items():
            forras_datum = _datum(ck.keszult if tipus == fk.CEGKIVONAT else ttny.idopont) or naptar.ma()
            irattipus = "cégkivonat" if tipus == fk.CEGKIVONAT else "TTNY"
            mentett.append(um.ment(mappa / um.ALMAPPA, um.fajlnev(forras_datum, mappa.name, er.ugyfel, irattipus),
                                   d.adat))
    st.cache_data.clear()
    a["eredmeny"] = {"ugyfel": er.ugyfel, "uj": er.uj_ugyfel, "modositott": er.modositott_mezok,
                     "szemelyek": er.uj_szemelyek, "javitasok": er.javitasok, "mentes": er.mentes,
                     "fajlok": mentett, "mappa": mappa,
                     "ugyfelnev": mappa.name if mappa else um.biztonsagos_nev(rovid or er.ugyfel), "rovid": rovid}
    st.rerun()
