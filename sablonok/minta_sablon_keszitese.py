"""A kitalált minta-sablon (``minta_keretszerzodes_adatlap.docx``) előállítása.

A cég valódi szerződésmintája nem kerülhet a nyilvános repositoryba.
Ez a rövid, kitalált dokumentum ugyanazokat a kitöltendő helyeket
tartalmazza ugyanabban a szerkezetben, így a tesztek és a kipróbálás ezzel futnak.
Futtatás: .venv\\Scripts\\python.exe sablonok\\minta_sablon_keszitese.py
"""
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.shared import Pt

CEL = Path(__file__).with_name("minta_keretszerzodes_adatlap.docx")


def keszit(cel: Path = CEL) -> Path:
    d = Document()
    d.styles["Normal"].font.name = "Calibri"
    d.styles["Normal"].font.size = Pt(11)

    def bek(szoveg="", felkover=False, kozep=False, stilus=None):
        p = d.add_paragraph(style=stilus)
        if szoveg:
            p.add_run(szoveg).bold = felkover
        if kozep:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        return p

    bek("MINTA KERETSZERZŐDÉS (kitalált szöveg, csak kipróbáláshoz)", True, True)
    bek("amely létrejött egyrészről")
    p = d.add_paragraph()
    p.add_run("[…]").font.highlight_color = 7  # sárga, mint a valódi mintában
    p.add_run(" (székhelye: …………, cégjegyzékszáma: ……….., adószáma: …….…, képviseli: …….…), mint megbízó, és")
    bek("másrészről")
    bek("a Minta Tanácsadó Kft. (székhelye: ……, cégjegyzékszáma: ………., adószáma: ……, képviseli: Teszt Elek), "
        "mint megbízott – között.")
    bek("1. Kapcsolattartás", True)
    bek("Megbízó oldalán:")
    bek("[…]")
    p = bek("e-mail: ")
    p.add_run("[…]")
    p = bek("tel.: ")
    p.add_run("[…]")
    bek("Tanácsadó oldalán:")
    bek("Teszt Elek")
    bek("e-mail: ………")
    bek("tel.: ………..")
    p = bek("Jelen Szerződés 2021. ")
    p.add_run("[…] […].")
    p.add_run(" napján lép hatályba, és határozatlan időre szól.")
    t = d.add_table(rows=3, cols=2)
    for (s, o), szoveg in {(0, 0): "[Megbízó]", (0, 1): "Minta Tanácsadó Kft.", (1, 0): "[…]", (1, 1): "Teszt Elek",
                           (2, 0): "ügyvezető", (2, 1): "ügyvezető"}.items():
        t.cell(s, o).text = szoveg
    p = bek()
    p.add_run().add_break(WD_BREAK.PAGE)
    bek("1. számú melléklet – ÜGYFÉL-ÁTVILÁGÍTÁSI ADATLAP (minta)", True, True)
    bek("I./1. Az ügyfél nevében vagy képviseletében eljáró természetes személy adatai:", True)
    for c in ("családi és utónév:", "születési családi és utónév:", "születési hely, idő:", "anyja születési neve:",
              "lakóhely, ennek hiányában tartózkodási hely:", "azonosítási okmány típusa, száma:"):
        bek(c, stilus="List Number")
    bek("I./2. Jogi személy adatai:", True)
    for c in ("név, rövidített név:", "székhely:", "főtevékenysége:", "képviseletre jogosultak neve és beosztása:",
              "cégjegyzékszám:", "adószám:"):
        bek(c, stilus="List Number")
    bek("II./2. A tényleges tulajdonosra vonatkozó nyilatkozat – JOGI SZEMÉLY ÜGYFÉL ESETÉBEN", True)
    for c in ("családi és utónév:", "születési családi és utónév:", "állampolgárság:", "születési hely, idő:",
              "lakóhely, ennek hiányában tartózkodási hely:", "tulajdonosi érdekeltség jellege, mértéke:"):
        bek(c, stilus="List Number")
    bek("III. Üzleti kapcsolatra vonatkozó adatok: ügyfél kockázati szintje: átlagos/magas/alacsony")
    p = bek()
    p.add_run().add_break(WD_BREAK.PAGE)
    p.add_run("N Y I L A T K O Z A T").bold = True
    bek("Alulírott, …………………………………………. (eljáró személy) nyilatkozom arról,")
    bek("hogy ………………………………(tényleges tulajdonos) nem minősül kiemelt közszereplőnek.")
    bek("Kelt.:")
    lab = d.sections[0].footer.paragraphs[0]
    lab.text = "… / Minta Tanácsadó Kft."
    lab.alignment = WD_ALIGN_PARAGRAPH.CENTER
    d.core_properties.author = "Minta"
    d.core_properties.last_modified_by = "Minta"
    d.save(cel)
    return cel


if __name__ == "__main__":
    print(keszit())
