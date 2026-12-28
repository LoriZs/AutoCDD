"""A mérőcsomag (pontozólap, ráhúzható mérés) tesztjei."""
import shutil
from pathlib import Path

import openpyxl
import pytest

from meres import huzd_ra
from meres.elvart import cegkivonat_pdf, ttny_pdf
from meres.kinyeres_pontossag import tipus_felismerese
from meres.pontozolap import pontozolap


def test_tipus_felismerese():
    assert tipus_felismerese(ttny_pdf("Ü-0001")) == "ttny"
    assert tipus_felismerese(cegkivonat_pdf("Ü-0001")) == "cegkivonat"


@pytest.mark.parametrize("pdf,tipus", [(ttny_pdf("Ü-0002"), "ttny"), (cegkivonat_pdf("Ü-0002"), "cegkivonat")])
def test_pontozolap(tmp_path, pdf, tipus):
    ut = tmp_path / "lap.xlsx"
    mezok, figy = pontozolap(pdf, ut, tipus)
    wb = openpyxl.load_workbook(ut)
    ws = wb["Pontozás"]
    assert [c.value for c in ws[1][:5]] == ["Mező", "Kinyert érték", "Oldal", "Helyes? (i/n)", "Megjegyzés"]
    assert ws.max_row - 1 >= mezok  # (a jobb oldali útmutató sorai is számítanak)
    assert ws["A2"].value and ws["B2"].value
    assert ws["H2"].value == '=COUNTIF(D:D,"i")'
    assert ws["H5"].value == '=IFERROR(H2/H4,"")'
    dv = ws.data_validations.dataValidation
    assert len(dv) == 1 and dv[0].formula1 == '"i,n"'
    assert wb["Figyelmeztetések"]["A2"].value == "(nincs)" and figy == 0


def test_tiltott_hely(tmp_path):
    assert huzd_ra.tiltott_hely(ttny_pdf("Ü-0001")) is None  # szintetikus minta: rendben
    assert "program mappájában" in huzd_ra.tiltott_hely(huzd_ra.GYOKER / "valami.pdf")
    assert huzd_ra.tiltott_hely(tmp_path / "Pmt_meres" / "ttny.pdf") is None


def test_ratett_pdf_mellett_keszul_es_nem_ir_felul(tmp_path):
    pdf = tmp_path / "ttny1.pdf"
    shutil.copy(ttny_pdf("Ü-0001"), pdf)
    assert huzd_ra.main([str(pdf), "--nem-var"]) == 0
    assert huzd_ra.main([str(pdf), "--nem-var"]) == 0
    assert sorted(p.name for p in tmp_path.glob("*.xlsx")) == ["ttny1_pontozolap.xlsx", "ttny1_pontozolap_2.xlsx"]


def test_nem_pdf_hibat_ad(tmp_path):
    rossz = tmp_path / "level.txt"
    rossz.write_text("nem pdf", encoding="utf-8")
    assert huzd_ra.main([str(rossz), "--nem-var"]) == 1
