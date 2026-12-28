"""Beállítások: a nyilvántartás, az ügyfélmappák és a szerződésminta helye, a felhasználó neve,
a Tanácsadó (a saját cég) adatai."""
import shutil
import warnings
from pathlib import Path

import openpyxl
import streamlit as st

from atvilagitas import beallitasok
from oldalak import _megjelenes

MINTA = beallitasok.GYOKER / "tesztadatok" / "20261217_Nyilvántartás_v7.xlsx"
MINTA_MASOLAT = beallitasok.GYOKER / "kimenet" / "minta_nyilvantartas.xlsx"

_megjelenes.fejlec("Beállítások")
b = beallitasok.betolt()


def _ellenoriz(ut: str) -> str | None:
    p = Path(ut.strip().strip('"'))
    if not p.is_file():
        return "A megadott fájl nem található."
    if p.suffix.lower() != ".xlsx":
        return "A nyilvántartásnak .xlsx fájlnak kell lennie."
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            wb = openpyxl.load_workbook(p, read_only=True)
        lapok = set(wb.sheetnames)
        wb.close()
    except Exception:
        return "A fájl nem nyitható meg Excel-munkafüzetként."
    if not {"Ügyfelek", "Személyek", "Kockázati besorolások"} <= lapok:
        return "A fájl nem a nyilvántartás (hiányzik az Ügyfelek, a Személyek vagy a Kockázati besorolások lap)."
    return None


with st.form("beallitasok"):
    nyt = st.text_input("A nyilvántartás helye (teljes útvonal)", b.nyilvantartas,
                        help="Például: C:\\Users\\…\\OneDrive\\…\\Nyilvántartás.xlsx. A Fájlkezelőben a fájlon "
                             "Shift + jobb kattintás → „Másolás elérési útként”.")
    mappak = st.text_input("Az ügyfélmappák helye (02_CLIENTS)", b.ugyfelmappak,
                           help="Ide kerülnek az ügyfelek iratai: 02_CLIENTS\\<Ügyfélnév>\\Szerződés\\Átvilágítás")
    nev = st.text_input("Az Ön neve (ez kerül a Változásnaplóba)", b.felhasznalo)
    st.markdown("**Keretszerződés és adatlap**")
    sablon = st.text_input("A cég szerződésmintájának helye (Word-fájl)", b.sablon,
                           help="A keretszerződés és az 1. számú melléklet (adatlap) mintája. Ha üres, a program "
                                "egy kitalált minta-sablont használ (csak kipróbáláshoz).")
    st.caption("A Tanácsadó (a saját cég) adatai – ezek kerülnek a szerződés megfelelő helyeire:")
    c1, c2, c3 = st.columns(3)
    t_szekhely = c1.text_input("Székhely", b.tanacsado_szekhely)
    t_cgj = c2.text_input("Cégjegyzékszám", b.tanacsado_cegjegyzekszam)
    t_ado = c3.text_input("Adószám", b.tanacsado_adoszam)
    c4, c5 = st.columns(2)
    t_email = c4.text_input("Kapcsolattartó e-mail-címe", b.tanacsado_email)
    t_tel = c5.text_input("Kapcsolattartó telefonszáma", b.tanacsado_telefon)
    st.markdown("**Kockázati besorolás**")
    c6, c7 = st.columns(2)
    tenyezok = c6.text_input("A kockázati tényezők táblázatának helye", b.kockazati_tenyezok,
                             help="Excel-fájl a szabályzat kockázati tényezőivel. Ha üres, a program mappájában lévő "
                                  f"táblázatot használja ({beallitasok.TENYEZOTABLA.relative_to(beallitasok.GYOKER)}).")
    vezeto = c7.text_input("A kijelölt vezető neve", b.kijelolt_vezeto,
                           help="A kockázati besorolást a kijelölt vezető végzi; a neve előre kitöltve jelenik meg.")
    st.markdown("**Kommunikáció (e-mail-tervezetek)**")
    c8, c9 = st.columns(2)
    admin = c8.text_input("Az Admin e-mail-címe (másolatot kap)", b.admin_email,
                          help="A levéltervezetekben másolatként (CC) szerepel, hogy az Admin követni tudja a "
                               "hiánypótlást. A Partner a levélből kitörölheti.")
    levelek = c9.text_input("A levélszövegek mappája", b.levelszovegek,
                            help="A szerkeszthető levélszövegek (.txt) helye. Ha üres, a program mappájában lévő "
                                 "„levelek” mappát használja; a hiányzó szövegeket a mintából hozza létre.")
    if st.form_submit_button("Mentés", type="primary"):
        hiba = _ellenoriz(nyt) if nyt.strip() else "Adja meg a nyilvántartás helyét."
        if mappak.strip() and not Path(mappak.strip().strip('"')).is_dir():
            hiba = hiba or "Az ügyfélmappák helyén nem található mappa."
        if not nev.strip():
            hiba = hiba or "Adja meg a nevét."
        sablon = sablon.strip().strip('"')
        if sablon and (not Path(sablon).is_file() or Path(sablon).suffix.lower() != ".docx"):
            hiba = hiba or "A szerződésminta nem található, vagy nem Word-fájl (.docx)."
        tenyezok = tenyezok.strip().strip('"')
        if tenyezok and (not Path(tenyezok).is_file() or Path(tenyezok).suffix.lower() != ".xlsx"):
            hiba = hiba or "A kockázati tényezők táblázata nem található, vagy nem Excel-fájl (.xlsx)."
        levelek = levelek.strip().strip('"')
        if levelek and not Path(levelek).is_dir():
            hiba = hiba or "A levélszövegek mappája nem található."
        if admin.strip() and "@" not in admin:
            hiba = hiba or "Az Admin e-mail-címe nem érvényes."
        if hiba:
            st.error(hiba)
        else:
            beallitasok.ment(beallitasok.Beallitasok(
                nyilvantartas=nyt.strip().strip('"'), ugyfelmappak=mappak.strip().strip('"'), felhasznalo=nev.strip(),
                sablon=sablon, tanacsado_szekhely=t_szekhely.strip(), tanacsado_cegjegyzekszam=t_cgj.strip(),
                tanacsado_adoszam=t_ado.strip(), tanacsado_email=t_email.strip(), tanacsado_telefon=t_tel.strip(),
                kockazati_tenyezok=tenyezok, kijelolt_vezeto=vezeto.strip(), admin_email=admin.strip(),
                levelszovegek=levelek))
            st.success("A beállításokat mentettem.")

with st.container(border=True):
    st.subheader("Kipróbálás mintaadatokkal")
    st.write("A program kipróbálható egy kitalált adatokat tartalmazó minta-nyilvántartással. "
             "A minta egy másolatba kerül, az eredeti nem változik.")
    if st.button("Minta-nyilvántartás használata"):
        MINTA_MASOLAT.parent.mkdir(exist_ok=True)
        if not MINTA_MASOLAT.exists():
            shutil.copy2(MINTA, MINTA_MASOLAT)
        b = beallitasok.betolt()
        b.nyilvantartas = str(MINTA_MASOLAT)
        b.felhasznalo = b.felhasznalo or "Teszt Admin"
        beallitasok.ment(b)
        st.success(f"A minta-nyilvántartás beállítva: {MINTA_MASOLAT}")
        st.rerun()
