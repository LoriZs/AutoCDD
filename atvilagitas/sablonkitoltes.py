"""A keretszerződés és az ügyfél-átvilágítási adatlap kitöltése (a folyamat ④ lépése).

Tervezési döntések:

* A cég valódi szerződésmintája **nem kerül a nyilvános repositoryba**. A helyét a
  Beállításokban kell megadni. A repository csak egy kitalált minta-sablont tartalmaz
  (``sablonok/minta_keretszerzodes_adatlap.docx``), ugyanazzal a szerkezettel.
* A Tanácsadó (a saját cég) adatai a Beállításokból jönnek.
* Az adatlap I./1. pontját a program a kiválasztott vezető cégkivonatbeli adataival
  tölti elő (név, anyja neve, születési idő, lakcím).
* A II./2. pont „nyilatkoztatás mellőzésével” jelölését a program nem jelöli be.
  Az ügyfél a gyakorlatban aláírja a nyilatkozatot (Pmt. 9. § (1b)). A mellőzésről
  (Pmt. 9. § (5)–(6)) a Partner dönt.

Működés: az eredeti Word-fájlból a program minden kitöltéskor maga készíti el a
docxtpl-sablont. A kitöltendő helyeket (``[…]``, pontsor, üres címke) a szövegük alapján
ismeri fel, a formázást megtartja. Így a szerződésminta frissítése után nincs külön
teendő. A ki nem tölthető helyekre sárga kiemelésű „[kitöltendő]” kerül.
"""
from __future__ import annotations

import copy
import io
import re
import zipfile
from dataclasses import dataclass, field

from docxtpl import DocxTemplate

from .nyilvantartas.atvetel import _szam_hu
from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
HIANYZO = "[kitöltendő]"
PONTOK = re.compile(r"[…]+[….]*|\.{3,}[….]*|_{3,}")


def q(tag: str) -> str:
    return f"{{{W}}}{tag}"


# A kitöltendő helyek megnevezése (a képernyőn a hiányzó adatok listájához)
MEGNEVEZESEK = {
    "m.nev": "Megbízó neve", "m.szekhely": "Megbízó székhelye", "m.cegjegyzekszam": "Megbízó cégjegyzékszáma",
    "m.adoszam": "Megbízó adószáma", "m.kepviselo": "Megbízó képviselője",
    "m.kepviselo_tisztseg": "a képviselő tisztsége", "m.kapcsolattarto": "Megbízó kapcsolattartója",
    "m.email": "Megbízó kapcsolattartójának e-mail-címe", "m.telefon": "Megbízó kapcsolattartójának telefonszáma",
    "m.nev_rovid": "név, rövidített név (adatlap)", "m.rovid_nev": "Megbízó rövid neve (élőláb)", "m.fotevekenyseg": "főtevékenység (adatlap)",
    "m.kepviselok": "képviseletre jogosultak (adatlap)", "hatalybalepes": "a szerződés hatálybalépésének napja",
    "t.szekhely": "Tanácsadó székhelye", "t.cegjegyzekszam": "Tanácsadó cégjegyzékszáma",
    "t.adoszam": "Tanácsadó adószáma", "t.email": "Tanácsadó e-mail-címe", "t.telefon": "Tanácsadó telefonszáma",
    "k.nev": "az eljáró személy neve", "k.szuletesi_ido": "az eljáró személy születési ideje",
    "k.anyja_neve": "az eljáró személy anyja neve", "k.lakcim": "az eljáró személy lakcíme",
    "tt.nev": "tényleges tulajdonos neve", "tt.szuletesi_nev": "tényleges tulajdonos születési neve",
    "tt.allampolgarsag": "tényleges tulajdonos állampolgársága",
    "tt.szuletes": "tényleges tulajdonos születési helye, ideje", "tt.lakcim": "tényleges tulajdonos lakcíme",
    "tt.erdekeltseg": "tényleges tulajdonos érdekeltségének jellege, mértéke",
    "tt.ciklus": "a tényleges tulajdonosok blokkja (adatlap II./2.)",
    "ny.ciklus": "a kiemelt közszereplői nyilatkozat",
}

# Az adatlap címkéi szakaszonként (a címke eleje → változó)
ADATLAP_CIMKEK = {
    "I1": [("családi és utónév", "k.nev"), ("születési hely, idő", "k.szuletesi_ido"),
           ("anyja születési neve", "k.anyja_neve"), ("lakóhely", "k.lakcim")],
    "I2": [("név, rövidített név", "m.nev_rovid"), ("székhely", "m.szekhely"), ("főtevékenysége", "m.fotevekenyseg"),
           ("képviseletre jogosultak", "m.kepviselok"), ("cégjegyzékszám", "m.cegjegyzekszam"),
           ("adószám", "m.adoszam")],
    "II2": [("családi és utónév", "tt.nev"), ("születési családi és utónév", "tt.szuletesi_nev"),
            ("állampolgárság", "tt.allampolgarsag"), ("születési hely, idő", "tt.szuletes"),
            ("lakóhely", "tt.lakcim"), ("tulajdonosi érdekeltség", "tt.erdekeltseg")],
}
SZAKASZOK = [("I./1.", "I1"), ("I./2.", "I2"), ("II./1.", "II1"), ("II./2.", "II2"), ("III.", "III"),
             ("N Y I L A T K O Z A T", "NY"), ("NYILATKOZAT", "NY")]

# Ezeknek a helyeknek a sablonban meg kell lenniük (különben figyelmeztetés)
KOTELEZO_HELYEK = ["m.nev", "m.szekhely", "m.cegjegyzekszam", "m.adoszam", "m.kepviselo", "t.szekhely",
                   "m.nev_rovid", "m.kepviselok", "k.nev", "tt.nev", "tt.erdekeltseg", "ny.ciklus", "tt.ciklus"]


@dataclass
class Sablon:
    docx: bytes
    helyek: list[str] = field(default_factory=list)  # a sablonba került változók

    @property
    def hianyzo_helyek(self) -> list[str]:
        return [h for h in KOTELEZO_HELYEK if h not in self.helyek]


# ---------------------------------------------------------------------- sablonkészítés
def sablon_keszitese(eredeti: bytes) -> Sablon:
    """Az eredeti Word-fájlból docxtpl-sablon (a dokumentum szövege nem változik, csak a kitöltendő helyek)."""
    zin = zipfile.ZipFile(io.BytesIO(eredeti))
    doc = etree.fromstring(zin.read("word/document.xml"))
    helyek: list[str] = []
    _feldolgoz(doc, helyek)
    modositott = {"word/document.xml": doc}
    if "word/numbering.xml" in zin.namelist() and _uj_szamozas(doc):
        szamozas = etree.fromstring(zin.read("word/numbering.xml"))
        _szamozasok_letrehozasa(szamozas, doc)
        modositott["word/numbering.xml"] = szamozas
    for nev in zin.namelist():
        if re.fullmatch(r"word/(header|footer)\d+\.xml", nev):
            resz = etree.fromstring(zin.read(nev))
            if _elolab(resz, helyek):
                modositott[nev] = resz
    ki = io.BytesIO()
    with zipfile.ZipFile(ki, "w", zipfile.ZIP_DEFLATED) as zout:
        for i in zin.infolist():
            adat = (etree.tostring(modositott[i.filename], xml_declaration=True, encoding="UTF-8", standalone=True)
                    if i.filename in modositott else zin.read(i))
            zout.writestr(zipfile.ZipInfo(i.filename, i.date_time), adat, compress_type=zipfile.ZIP_DEFLATED)
    return Sablon(ki.getvalue(), helyek)


def _szoveg(p) -> str:
    return "".join(t.text or "" for t in p.iter(q("t")))


def _futasok(p) -> list:
    return [r for r in p.findall(q("r")) if r.find(q("t")) is not None]


def _feldolgoz(doc, helyek: list[str]) -> None:
    body = doc.find(q("body"))
    szakasz, oldal = "", ""
    ii2: list = []
    ny_eleje = None
    for p in list(body.iter(q("p"))):
        szoveg = _szoveg(p).strip()
        if not szoveg:
            continue
        cella = _cella_oszlop(p)
        for eleje, nev in SZAKASZOK:
            if szoveg.startswith(eleje):
                szakasz = nev
                if nev == "NY" and ny_eleje is None and p.getparent() is body:
                    ny_eleje = p
                break
        # --- szerződés
        if "mint megbízó" in szoveg:
            _pontok_cimke_utan(p, {"székhelye": "m.szekhely", "cégjegyzékszáma": "m.cegjegyzekszam",
                                   "adószáma": "m.adoszam", "képviseli": "m.kepviselo"}, helyek)
            _elso_zarojeles(p, "m.nev", helyek)
        elif "mint megbízott" in szoveg:
            _pontok_cimke_utan(p, {"székhelye": "t.szekhely", "cégjegyzékszáma": "t.cegjegyzekszam",
                                   "adószáma": "t.adoszam"}, helyek)
        elif szoveg.startswith("Megbízó oldalán"):
            oldal = "m"
        elif szoveg.startswith("Tanácsadó oldalán"):
            oldal = "t"
        elif oldal and szoveg.startswith("e-mail"):
            _pontok_csere(p, f"{oldal}.email", helyek)
        elif oldal and szoveg.startswith("tel"):
            _pontok_csere(p, f"{oldal}.telefon", helyek)
            oldal = ""
        elif oldal == "m" and szoveg in ("[…]", "[...]"):
            _pontok_csere(p, "m.kapcsolattarto", helyek)
        elif szoveg.startswith("Jelen Szerződés") and "napján lép hatályba" in szoveg:
            _hatalybalepes(p, helyek)
        elif cella == 0 and szoveg == "[Megbízó]":
            _teljes_csere(p, "m.nev", helyek)
        elif cella == 0 and szoveg in ("[…]", "[...]"):
            _teljes_csere(p, "m.kepviselo", helyek)
        elif cella == 0 and szoveg == "ügyvezető":
            _teljes_csere(p, "m.kepviselo_tisztseg", helyek)
        # --- adatlap
        elif szakasz in ADATLAP_CIMKEK and szoveg.endswith(":"):
            for eleje, valtozo in sorted(ADATLAP_CIMKEK[szakasz], key=lambda c: -len(c[0])):
                if szoveg.startswith(eleje):
                    _hozzafuz(p, valtozo, helyek)
                    if szakasz == "II2":
                        ii2.append(p)
                    break
        elif szakasz == "NY" and szoveg.startswith("Alulírott") and "(eljáró személy)" in szoveg:
            _pontok_csere(p, "k.nev", helyek)
        elif szakasz == "NY" and szoveg.startswith("hogy") and "(tényleges tulajdonos)" in szoveg:
            _pontok_csere(p, "tt.nev", helyek)
    if ii2:  # a tényleges tulajdonosok blokkja tulajdonosonként ismétlődik
        ii2[0].addprevious(_vezerlo("{%p for tt in tulajdonosok %}"))
        ii2[0].addprevious(_vezerlo("{%p if not loop.first %}"))
        ii2[0].addprevious(_vezerlo(""))
        ii2[0].addprevious(_vezerlo("{%p endif %}"))
        ii2[-1].addnext(_vezerlo("{%p endfor %}"))
        for b in ii2:  # minden tulajdonos 1-től számozott listát kap
            for n in b.iter(q("numId")):
                n.set("eredeti", n.get(q("val")))
                n.set(q("val"), f"{{{{ {SZAMOZAS_ALAP} + loop.index0 }}}}")
        helyek.append("tt.ciklus")
    if ny_eleje is not None:  # a nyilatkozat tulajdonosonként külön oldalon
        ny_eleje.addprevious(_vezerlo("{%p for tt in tulajdonosok %}"))
        utolso = [e for e in body if etree.QName(e).localname in ("p", "tbl")][-1]
        utolso.addnext(_vezerlo("{%p endfor %}"))
        helyek.append("ny.ciklus")


SZAMOZAS_ALAP, SZAMOZAS_DB = 9000, 30  # tulajdonosonként újrainduló listaszámozás


def _uj_szamozas(doc) -> list:
    """A tulajdonosi blokk számozott bekezdései (a ciklusban; a numId-t később cseréljük)."""
    return [n for n in doc.iter(q("numId")) if n.get(q("val"), "").startswith("{{")]


def _szamozasok_letrehozasa(szamozas, doc) -> None:
    """Minden tulajdonos külön listát kap (1-től induló számozással), ugyanazzal a listastílussal."""
    eredeti = {n.get("eredeti") for n in _uj_szamozas(doc)}
    for n in _uj_szamozas(doc):
        del n.attrib["eredeti"]
    for num_id in eredeti:
        num = next((n for n in szamozas.findall(q("num")) if n.get(q("numId")) == num_id), None)
        if num is None:
            continue
        absztrakt = num.find(q("abstractNumId")).get(q("val"))
        for i in range(SZAMOZAS_DB):
            uj = etree.SubElement(szamozas, q("num"))
            uj.set(q("numId"), str(SZAMOZAS_ALAP + i))
            etree.SubElement(uj, q("abstractNumId")).set(q("val"), absztrakt)
            lo = etree.SubElement(uj, q("lvlOverride"))
            lo.set(q("ilvl"), "0")
            etree.SubElement(lo, q("startOverride")).set(q("val"), "1")


def _elolab(resz, helyek: list[str]) -> bool:
    """Élőláb „… / Tanácsadó neve” alakú sora: a pontok helyére a Megbízó rövid neve."""
    valtozott = False
    for p in resz.iter(q("p")):
        if re.match(r"^\s*(\[?[….]+\]?)\s*/", _szoveg(p)):
            _pontok_csere(p, "m.rovid_nev", helyek, ket_pont=True)
            valtozott = True
    return valtozott


def _cella_oszlop(p) -> int | None:
    tc = next((a for a in p.iterancestors(q("tc"))), None)
    if tc is None:
        return None
    return tc.getparent().findall(q("tc")).index(tc)


def _vezerlo(szoveg: str):
    p = etree.Element(q("p"))
    if szoveg:
        r = etree.SubElement(p, q("r"))
        t = etree.SubElement(r, q("t"))
        t.text = szoveg
    return p


def _uj_futas(minta, szoveg: str, felkover: bool | None = None, kiemeles: bool = False,
              kiemeles_nelkul: bool = False):
    r = etree.Element(q("r"))
    rpr = minta.find(q("rPr")) if minta is not None else None
    if rpr is not None:
        rpr = copy.deepcopy(rpr)
        r.append(rpr)
        if kiemeles_nelkul:  # a sablon „[…]” helyei maguk is sárgák lehetnek
            for h in rpr.findall(q("highlight")) + rpr.findall(q("shd")):
                rpr.remove(h)
    if felkover is False and rpr is not None:
        for b in rpr.findall(q("b")) + rpr.findall(q("bCs")):
            rpr.remove(b)
    if kiemeles:
        if rpr is None:
            rpr = etree.SubElement(r, q("rPr"))
        for h in rpr.findall(q("highlight")):
            rpr.remove(h)
        etree.SubElement(rpr, q("highlight")).set(q("val"), "yellow")
    t = etree.SubElement(r, q("t"))
    t.text = szoveg
    t.set(XML_SPACE, "preserve")
    return r


def _valtozo_futasok(minta, valtozo: str, felkover: bool | None = None) -> list:
    """Két futás: a kitöltött érték az eredeti formázással; ha hiányzik, sárga „[kitöltendő]”."""
    return [_uj_futas(minta, f"{{% if {valtozo} %}}{{{{ {valtozo} }}}}{{% else %}}", felkover,
                      kiemeles_nelkul=True),
            _uj_futas(minta, f"{HIANYZO}{{% endif %}}", felkover, kiemeles=True)]


def _pontok_cimke_utan(p, cimkek: dict[str, str], helyek: list[str]) -> None:
    """„címke: ……” → „címke: {{ változó }}” a futáson belül (a formázás megmarad)."""
    minta = re.compile(rf"({'|'.join(map(re.escape, cimkek))}): ({PONTOK.pattern})")
    for r in _futasok(p):
        t = r.find(q("t"))
        reszek = minta.split(t.text or "")
        if len(reszek) == 1:
            continue
        uj = [_uj_futas(r, reszek[0])]
        for i in range(1, len(reszek), 3):
            cimke, utana = reszek[i], reszek[i + 2]
            uj.append(_uj_futas(r, f"{cimke}: "))
            uj += _valtozo_futasok(r, cimkek[cimke])
            uj.append(_uj_futas(r, utana))
            helyek.append(cimkek[cimke])
        for u in uj:
            r.addprevious(u)
        p.remove(r)


def _elso_zarojeles(p, valtozo: str, helyek: list[str]) -> None:
    """A bekezdés eleji „[…]” → változó."""
    for r in _futasok(p):
        t = r.find(q("t"))
        if (t.text or "").strip() in ("[…]", "[...]"):
            for u in _valtozo_futasok(r, valtozo):
                r.addprevious(u)
            p.remove(r)
            helyek.append(valtozo)
            return


def _pontok_csere(p, valtozo: str, helyek: list[str], ket_pont: bool = False) -> None:
    """Az első pontsor vagy „[…]” helyére a változó; a további pontsorok az adott helyhez tartoznak, törlődnek.
    ``ket_pont``: a darabokra tördelt rövid pontsor („..”, „.”) is pontsornak számít (élőláb)."""
    megvan = False
    minta = re.compile(r"[….]+") if ket_pont else PONTOK
    for r in _futasok(p):
        t = r.find(q("t"))
        s = (t.text or "").replace("[…]", "…").replace("[...]", "…")
        if not minta.search(s):
            if megvan and s.strip():
                break
            continue
        if megvan:
            t.text = minta.sub("", s)
            continue
        eleje, vege = minta.split(s, 1)
        if vege.startswith("("):  # „……(tényleges tulajdonos)” egy futásban
            vege = " " + vege
        if not vege:  # „……(tényleges tulajdonos)” – a név után szóköz kell
            utana = "".join((x.find(q("t")).text or "") for x in r.itersiblings(q("r"))
                            if x.find(q("t")) is not None)
            if utana.lstrip("….").startswith("("):
                vege = " "
        t.text = eleje
        t.set(XML_SPACE, "preserve")
        uj = _valtozo_futasok(r, valtozo, felkover=False)
        uj.append(_uj_futas(r, vege))
        for u in reversed(uj):
            r.addnext(u)
        megvan = True
    if megvan:
        helyek.append(valtozo)


def _teljes_csere(p, valtozo: str, helyek: list[str]) -> None:
    futasok = _futasok(p)
    for u in _valtozo_futasok(futasok[0], valtozo):
        futasok[0].addprevious(u)
    for r in futasok:
        p.remove(r)
    helyek.append(valtozo)


def _hozzafuz(p, valtozo: str, helyek: list[str]) -> None:
    futasok = _futasok(p)
    if not (futasok[-1].find(q("t")).text or "").endswith(" "):
        p.append(_uj_futas(futasok[-1], " ", felkover=False))
    for u in _valtozo_futasok(futasok[-1], valtozo, felkover=False):
        p.append(u)
    helyek.append(valtozo)


def _hatalybalepes(p, helyek: list[str]) -> None:
    """„Jelen Szerződés 2021. […] […]. napján” → „Jelen Szerződés {{ hatalybalepes }} napján”."""
    futasok = _futasok(p)
    teljes = "".join(r.find(q("t")).text or "" for r in futasok)
    m = re.search(r"Jelen Szerződés (.*?) napján", teljes)
    if not m:
        return
    for r in futasok:
        t = r.find(q("t"))
        s = t.text or ""
        if "Jelen Szerződés" in s:
            t.text = s.split("Jelen Szerződés")[0] + "Jelen Szerződés "
            t.set(XML_SPACE, "preserve")
            uj = _valtozo_futasok(r, "hatalybalepes")
            maradek = s.split("Jelen Szerződés", 1)[1]
            if " napján" in maradek:
                uj.append(_uj_futas(r, maradek[maradek.index(" napján"):]))
            for u in reversed(uj):
                r.addnext(u)
        elif " napján" in s:
            t.text = s[s.index(" napján"):]
            break
        else:
            t.text = ""
    helyek.append("hatalybalepes")


# ---------------------------------------------------------------------- kitöltés
def kitolt(eredeti: bytes, adatok: dict) -> tuple[bytes, list[str], list[str]]:
    """Kitöltött Word-fájl, a hiányzó adatok megnevezése és a sablonból hiányzó helyek."""
    sablon = sablon_keszitese(eredeti)
    tpl = DocxTemplate(io.BytesIO(sablon.docx))
    tpl.render(adatok, autoescape=True)
    ki = io.BytesIO()
    tpl.save(ki)
    return ki.getvalue(), hianyzo_adatok(sablon.helyek, adatok), sablon.hianyzo_helyek


def hianyzo_adatok(helyek: list[str], adatok: dict) -> list[str]:
    ki: list[str] = []
    for h in dict.fromkeys(helyek):
        if "." not in h or h.endswith(".ciklus"):
            if h == "hatalybalepes" and not adatok.get(h):
                ki.append(MEGNEVEZESEK[h])
            continue
        elotag, nev = h.split(".", 1)
        if elotag == "tt":
            for i, tt in enumerate(adatok.get("tulajdonosok") or [{}], 1):
                if not tt.get(nev):
                    ki.append(f"{MEGNEVEZESEK[h]} ({i}.)")
        elif not adatok.get(elotag, {}).get(nev):
            ki.append(MEGNEVEZESEK[h])
    return ki


# ---------------------------------------------------------------------- adatok
def _e(m) -> str:
    return m.ertek if m is not None and m.ertek else ""


def _d(m) -> str:
    """Dátum egységes alakban („1972. 07. 08.”), ha felismerhető; különben az eredeti szöveg."""
    d = m.datum() if m is not None and m.ertek else None
    return f"{d:%Y.%m.%d.}" if d else _e(m)


def _tisztseg(v) -> str:
    return re.sub(r"\s*\(.*\)\s*$", "", _e(v.tisztseg)) if v is not None else ""


def adatok_osszeallitasa(ck, ttny, tanacsado: dict[str, str], eljaro: int = 0) -> dict:
    """A sablon változói a (jóváhagyott) kinyert adatokból. ``eljaro``: a képviseletben eljáró vezető sorszáma."""
    vezetok = [v for v in (ck.vezetok if ck else []) if v.nev]
    k = vezetok[eljaro] if 0 <= eljaro < len(vezetok) else None
    fo = ck.fotevekenyseg if ck else None
    nev, rovid = _e(ck.nev) if ck else "", _e(ck.rovid_nev) if ck else ""
    if ttny is not None and not nev:
        nev = _e(ttny.adatszolgaltato.nev)
    m = {
        "nev": nev, "szekhely": _e(ck.szekhely) if ck else "",
        "cegjegyzekszam": _e(ck.cegjegyzekszam) if ck else _e(ttny.adatszolgaltato.cegjegyzekszam) if ttny else "",
        "adoszam": _e(ck.adoszam) if ck else _e(ttny.adatszolgaltato.adoszam) if ttny else "",
        "kepviselo": _e(k.nev) if k else "", "kepviselo_tisztseg": _tisztseg(k),
        "nev_rovid": ", ".join(x for x in (nev, rovid) if x), "rovid_nev": rovid or nev,
        "fotevekenyseg": " ".join(x for x in (_e(fo.teaor), _e(fo.megnevezes)) if x) if fo else "",
        "kepviselok": "; ".join(f"{_e(v.nev)} ({_tisztseg(v)})" if _tisztseg(v) else _e(v.nev) for v in vezetok),
        "kapcsolattarto": "", "email": "", "telefon": "",
    }
    kk = {"nev": _e(k.nev), "szuletesi_ido": _d(k.szuletesi_ido), "anyja_neve": _e(k.anyja_neve),
          "lakcim": _e(k.lakcim)} if k else {}
    tulajdonosok = []
    for tu in (ttny.tulajdonosok if ttny else []):
        mertek = tu.mertek_szazalek
        jelleg = _e(tu.erdekeltseg_jellege)
        tulajdonosok.append({
            "nev": _e(tu.viselt_nev), "szuletesi_nev": _e(tu.szuletesi_nev),
            "allampolgarsag": _e(tu.allampolgarsag),
            "szuletes": ", ".join(x for x in (_e(tu.szuletesi_hely), _d(tu.szuletesi_ido)) if x),
            "lakcim": _e(tu.cim),
            "erdekeltseg": jelleg + (f" ({_szam_hu(mertek)}%)" if mertek is not None else ""),
        })
    return {"m": m, "t": {k_: tanacsado.get(k_, "") for k_ in ("szekhely", "cegjegyzekszam", "adoszam", "email",
                                                              "telefon")},
            "k": kk, "tulajdonosok": tulajdonosok or [{}], "hatalybalepes": ""}
