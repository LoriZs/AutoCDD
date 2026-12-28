"""Excel-pontozólap a valódi PDF-eken végzett kézi pontozáshoz.

A lap a kinyert mezőket sorolja fel; a felhasználó a „Helyes? (i/n)” oszlopot
tölti ki (legördülő listából), az eredményt képletek számolják.
"""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from atvilagitas.kinyeres.cegkivonat import kinyer_cegkivonat
from atvilagitas.kinyeres.ttny import kinyer_ttny

SARGA = PatternFill("solid", fgColor="FFF2CC")  # a nyilvántartás színkódja: a felhasználó tölti ki
SZURKE = PatternFill("solid", fgColor="E7E6E6")  # a program tölti ki
FELKOVER = Font(bold=True)
TIPUSNEV = {"cegkivonat": "Cégkivonat", "ttny": "TTNY-lekérdezés"}


def pontozolap(pdf: Path, xlsx: Path, tipus: str) -> tuple[int, int]:
    """Elkészíti a pontozólapot; visszaadja a mezők és a figyelmeztetések számát."""
    adat = kinyer_cegkivonat(pdf) if tipus == "cegkivonat" else kinyer_ttny(pdf)
    mezok = adat.mezok()

    wb = Workbook()
    ws = wb.active
    ws.title = "Pontozás"
    fejlec = ["Mező", "Kinyert érték", "Oldal", "Helyes? (i/n)", "Megjegyzés"]
    ws.append(fejlec)
    for c in ws[1]:
        c.font, c.fill = FELKOVER, SZURKE
    for mezo, m in mezok.items():
        ws.append([mezo, m.ertek if m else "", m.oldal if m else "", None, None])
    utolso = ws.max_row
    for sor in ws.iter_rows(min_row=2, max_row=utolso):
        sor[3].fill = SARGA
        sor[4].fill = SARGA
        for c in sor:
            c.alignment = Alignment(vertical="center", wrap_text=True)

    # Legördülő lista az i/n oszlophoz (a felhasználó által hozzáadott sorokra is)
    dv = DataValidation(type="list", formula1='"i,n"', allow_blank=True,
                        error="Csak „i” (helyes) vagy „n” (hibás) adható meg.", showErrorMessage=True)
    ws.add_data_validation(dv)
    dv.add(f"D2:D{utolso + 100}")

    # Összesítés
    ws["G1"], ws["H1"] = "Dokumentum", f"{TIPUSNEV[tipus]} – {pdf.name}"
    ws["G2"], ws["H2"] = "Helyes (i)", '=COUNTIF(D:D,"i")'
    ws["G3"], ws["H3"] = "Hibás (n)", '=COUNTIF(D:D,"n")'
    ws["G4"], ws["H4"] = "Pontozva", "=H2+H3"
    ws["G5"], ws["H5"] = "Pontosság", '=IFERROR(H2/H4,"")'
    ws["H5"].number_format = "0.0%"
    ws["G6"], ws["H6"] = "Még pontozandó", f"={utolso - 1}-COUNTA(D2:D{utolso})"
    for c in ("G1", "G2", "G3", "G4", "G5", "G6"):
        ws[c].font = FELKOVER
    ws["G8"] = "Teendő:"
    ws["G8"].font = FELKOVER
    utmutato = [
        "1. Minden sorban vesse össze a kinyert értéket a PDF-fel (az „Oldal” oszlop mutatja, hol keresse).",
        "2. A „Helyes?” oszlopban: i = pontosan egyezik; n = hibás vagy hiányos.",
        "3. Ha a PDF-ben van olyan adat, amely itt hiányzik, vegye fel új sorként, „n” értékkel.",
        "4. Nézze át a „Figyelmeztetések” lapot is (pl. ismeretlen címkék).",
        "5. Továbbadni csak a számokat és a hibák típusát szabad, a kinyert adatot nem.",
    ]
    for i, szoveg in enumerate(utmutato, start=9):
        ws[f"G{i}"] = szoveg

    for oszlop, szel in {"A": 34, "B": 60, "C": 7, "D": 13, "E": 30, "F": 3, "G": 16, "H": 45}.items():
        ws.column_dimensions[oszlop].width = szel
    ws.freeze_panes = "A2"

    f = wb.create_sheet("Figyelmeztetések")
    f.append(["Figyelmeztetés"])
    f["A1"].font, f["A1"].fill = FELKOVER, SZURKE
    for figy in adat.figyelmeztetesek or ["(nincs)"]:
        f.append([figy])
    f.column_dimensions["A"].width = 120

    wb.save(xlsx)
    return len(mezok), len(adat.figyelmeztetesek)
