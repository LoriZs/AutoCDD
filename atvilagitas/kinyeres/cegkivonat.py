"""Az e-cegjegyzek.hu „Tárolt cégkivonat” PDF-jének beolvasása.

Használat::

    from atvilagitas.kinyeres.cegkivonat import kinyer_cegkivonat
    ck = kinyer_cegkivonat("MINTA_cegkivonat_U-0001_Kekfeny.pdf")
    ck.hatalyos_datum.datum(), ck.vezetok[0].nev.ertek

A kivonat rovatokból áll (pl. „13. A vezető tisztségviselő(k) …”), a rovatok
tételekből („13/1.”). A rovatokat a számuk alapján dolgozzuk fel; ha a valódi
kivonat egy címkéje másképp szerepel, az alábbi címkéket kell módosítani.
"""
from __future__ import annotations

import re
from pathlib import Path

from .modellek import Bankszamla, Cegkivonat, Mezo, Tag, Telephely, Tevekenyseg, VezetoTisztsegviselo
from .pdf_alap import Sor, Tetel, cimkes_ertek, egyesit, helyek_finomitasa, normal_szokoz, rovatok_bontasa, sorok_beolvasasa

ZAJ = [
    r"^\d{4}\. \d{2}\. \d{2}\. \d{2}:\d{2}$",  # fejléc: nyomtatás ideje
    r"^Tárolt cégkivonat - ",  # fejléc: cím
    r"^\d+/\d+$",  # oldalszám (lábléc)
    r"^https?://",  # böngészőből mentett oldal URL-je
    r"^\d{1,2}/\d{1,2}/\d{2,4},? \d{1,2}:\d{2}(?::\d{2})?(?: ?[AaPp][Mm])?$",  # böngésző nyomtatási fejléce
    r"^MINTA – ",  # a minta-PDF-ek jelölései
    r"^Tesztelési célú, kitalált adatokat",
]
RESZ = re.compile(r"^(I|II)\.\s+Cégformától")
ZARO = re.compile(r"^Készült:")
KESZULT = re.compile(r"^Készült:\s*(\d{4}/\d{2}/\d{2} \d{2}:\d{2}(?::\d{2})?)")
BEVEZETO = re.compile(
    r"A Cg\.\s*(?P<cgj>\S+) cégjegyzékszámú (?P<nev>.+?) \((?P<szekhely>.+?); adószám: (?P<adoszam>[\d-]+)\) "
    r"cég (?P<hataly>\d{4}\. \S+ \d{1,2}\.) napján hatályos"
)
NEV_ANYJA = re.compile(r"^(?P<nev>.+?)\s*\(an\.:\s*(?P<an>.+?)\)\s*$")
SZAVAZAT = re.compile(r"szavazati jog mértéke meghaladja", re.I)
BIZALMI = re.compile(r"bizalmi\s+vagyonkezel", re.I)
ALAIRAS = re.compile(r"^A hiteles cégaláírási nyilatkozat")
TEAOR = re.compile(r"^(?P<kod>\d{4}\s*'\d{2})\s+(?P<megn>.+)$")
FOTEVEKENYSEG = re.compile(r"^Főtevékenység\.?$")

# Rovatszám-megfeleltetés: a valódi kivonatban a tevékenységek a 902. rovatban
# állnak (tételszámuk „9/…”); ezt a 9. rovatként dolgozzuk fel.
ROVAT_ALNEVEK = {"I/902": "9"}

# A feldolgozott rovatok (rész/szám); a többiről figyelmeztetés készül.
ROVATOK = {"I/1", "I/2", "I/3", "I/5", "I/8", "I/9", "I/11", "I/13", "I/20", "I/21", "I/32", "I/45", "I/49", "I/60", "II/1"}
# Feldolgozott, de nem minden kivonatban szereplő rovatok (hiányuk nem hiba): 6. telephely, 7. fióktelep.
OPCIONALIS_ROVATOK = {"I/6", "I/7"}
# A II. rész tagrovatai („A tag(ok) adatai”, Bt-nél „A beltag(ok) adatai”, „A kültag(ok) adatai”):
# mind tagként dolgozzuk fel, a rovatszámtól függetlenül.
TAGROVAT = re.compile(r"(bel|kül)?tag\(ok\) adatai", re.I)
# Ismert, a nyilvántartáshoz nem szükséges rovatok: figyelmeztetés nélkül kihagyjuk
# (59. hivatalos elektronikus elérhetőség / cégkapu).
KIHAGYOTT_ROVATOK = {"I/59"}


def _vege_pont(m: Mezo | None) -> Mezo | None:
    """A cégkivonat egyes értékek végére pontot tesz („Adószám: 12345678-2-43.”); ezt levágjuk."""
    if m is not None and m.ertek.endswith("."):
        m.ertek = m.ertek[:-1].rstrip()
    return m


def _sor_mezo(sor: Sor, ertek: str | None = None) -> Mezo:
    return Mezo(normal_szokoz(ertek if ertek is not None else sor.szoveg), sor.oldal, sor.teglalap)


def _sorok_mezo(sorok: list[Sor]) -> Mezo | None:
    """Több (pl. tördelt) sor együtt egy érték; a téglalap az első oldalon lévő sorokat fogja át."""
    if not sorok:
        return None
    elso = sorok[0].oldal
    return Mezo(normal_szokoz(" ".join(s.szoveg for s in sorok)), elso,
                egyesit([s.teglalap for s in sorok if s.oldal == elso]))


def _cimkes(tetel: Tetel, cimke: str) -> Mezo | None:
    for s in tetel.sorok:
        if (m := cimkes_ertek(s, cimke)) is not None:
            return m
    return None


def _cimke_nelkuli(tetel: Tetel, kihagy: tuple[re.Pattern, ...] = ()) -> list[Sor]:
    """A tétel azon sorai, amelyek nem „Címke: érték” alakúak és nem illeszkednek a kihagyandókra."""
    return [s for s in tetel.sorok if ":" not in s.szoveg and not any(k.search(s.szoveg) for k in kihagy)]


def _hatalyos(tetel: Tetel) -> bool:
    """Hatályos-e a tétel: a „Hatályos: 2018/06/11 ...” nyitott; ha lezárt időszak, nem."""
    h = tetel.meta.get("Hatályos")
    return h is None or h.rstrip().endswith("...")


def kinyer_cegkivonat(pdf: str | Path) -> Cegkivonat:
    pdf = Path(pdf)
    ck = Cegkivonat(fajl=pdf.name)
    sorok = sorok_beolvasasa(pdf, ZAJ)

    # Elkészítés időpontja (a záró mondatból)
    for s in sorok:
        if m := KESZULT.match(s.szoveg):
            ck.keszult = _sor_mezo(s, m[1])
            break

    rovatok, elotte = rovatok_bontasa(sorok, RESZ, ZARO)
    for r in rovatok:
        r.szam = ROVAT_ALNEVEK.get(r.kulcs, r.szam)

    # Bevezető mondat: cégjegyzékszám, név, székhely, adószám, hatály
    bev = _sorok_mezo(bevezeto_sorai(elotte))
    bev_adatok: dict[str, str] = {}
    if bev and (m := BEVEZETO.search(bev.ertek)):
        bev_adatok = m.groupdict()
        ck.hatalyos_datum = Mezo(m["hataly"], bev.oldal, bev.teglalap)
    else:
        ck.figyelmeztetesek.append("A bevezető mondat (a hatály dátuma) nem ismerhető fel.")

    feldolgozott: set[str] = set()
    for rovat in rovatok:
        k = "II/1" if rovat.resz == "II" and TAGROVAT.search(rovat.cim) else rovat.kulcs
        if k in KIHAGYOTT_ROVATOK:
            continue
        if k not in ROVATOK | OPCIONALIS_ROVATOK:
            ck.figyelmeztetesek.append(f"Nem feldolgozott rovat: {rovat.kulcs.replace('/', ' – ')}. {rovat.cim}")
            continue
        feldolgozott.add(k)
        tetelek = [t for t in rovat.tetelek if _hatalyos(t)]
        if len(tetelek) < len(rovat.tetelek):
            ck.figyelmeztetesek.append(f"A(z) {rovat.kulcs} rovatban nem hatályos tétel is van; kihagytuk.")
        _rovat_feldolgozasa(ck, k, tetelek)

    # Ellenőrzések
    for kulcs_ in ROVATOK - feldolgozott:
        ck.figyelmeztetesek.append(f"Hiányzó rovat: {kulcs_}")
    for nev, bev_nev in (("cegjegyzekszam", "cgj"), ("nev", "nev"), ("szekhely", "szekhely"), ("adoszam", "adoszam")):
        rovatbol = getattr(ck, nev)
        if bev_adatok and rovatbol and normal_szokoz(bev_adatok[bev_nev]) != rovatbol.ertek:
            ck.figyelmeztetesek.append(
                f"A bevezető mondat és a rovat eltér ({nev}): „{bev_adatok[bev_nev]}” – „{rovatbol.ertek}”.")
    if ck.fotevekenyseg is None and ck.tevekenysegek:
        ck.figyelmeztetesek.append("Nincs megjelölt főtevékenység.")

    helyek_finomitasa(pdf, ck.mezok().values())
    return ck


def bevezeto_sorai(elotte: list[Sor], max_sor: int = 5) -> list[Sor]:
    """A bevezető mondat sorai: az „A Cg.” kezdetű sortól a „…következők:” végű sorig.

    Ha ilyen záró sor nincs, a „hatályos adatai” szöveget tartalmazó sorig.

    A formázást (félkövér vagy sem) nem vesszük figyelembe: a mintában félkövér,
    a valódi kivonatban normál betűs.
    """
    for i, s in enumerate(elotte):
        if s.szoveg.startswith("A Cg."):
            sorok = elotte[i:i + max_sor]
            for j, t in enumerate(sorok):
                if t.szoveg.endswith(":"):
                    return sorok[:j + 1]
            for j, t in enumerate(sorok):
                if "hatályos adatai" in t.szoveg:
                    return sorok[:j + 1]
            return sorok[:1]
    return []


def _rovat_feldolgozasa(ck: Cegkivonat, k: str, tetelek: list[Tetel]) -> None:
    elso = tetelek[0] if tetelek else None
    if elso is None:
        return
    if k == "I/1":
        ck.cegjegyzekszam = _cimkes(elso, "Cégjegyzékszám")
        ck.cegforma = _cimkes(elso, "Cégforma")
        ck.bejegyzes_datuma = _cimkes(elso, "Bejegyezve")
    elif k == "I/2":
        ck.nev = _sorok_mezo(elso.sorok)
    elif k == "I/3":
        ck.rovid_nev = _sorok_mezo(elso.sorok)
    elif k == "I/5":
        ck.szekhely = _sorok_mezo(elso.sorok)
    elif k in ("I/6", "I/7"):
        cel = ck.telephelyek if k == "I/6" else ck.fioktelepek
        for t in tetelek:
            cel.append(Telephely(cim=_sorok_mezo(_cimke_nelkuli(t))))
    elif k == "I/8":
        ck.letesito_okirat_kelte = _sorok_mezo(elso.sorok)
    elif k == "I/9":
        for t in tetelek:
            tev = Tevekenyseg()
            megn_sorok: list[Sor] = []
            for s in t.sorok:
                if FOTEVEKENYSEG.match(s.szoveg):
                    tev.fotevekenyseg = _sor_mezo(s)
                elif m := TEAOR.match(s.szoveg):
                    tev.teaor = _sor_mezo(s, m["kod"])
                    tev.megnevezes = _sor_mezo(s, m["megn"])
                elif tev.megnevezes is not None and s.teglalap[0] > tev.teaor.teglalap[0] + 20 and ":" not in s.szoveg:
                    megn_sorok.append(s)  # a megnevezés folytatósora (beljebb kezdődik, mint a kód)
            if megn_sorok:
                tev.megnevezes = Mezo(normal_szokoz(" ".join([tev.megnevezes.ertek] + [s.szoveg for s in megn_sorok])),
                                      tev.megnevezes.oldal, tev.megnevezes.teglalap)
            ck.tevekenysegek.append(tev)
    elif k == "I/11":
        for s in elso.sorok:  # a táblázat „Összesen” sora: összeg és pénznem ugyanabban a magasságban
            if s.szoveg == "Összesen":
                tars = sorted((x for x in elso.sorok if x is not s and x.oldal == s.oldal
                               and abs(x.teglalap[1] - s.teglalap[1]) < 2), key=lambda x: x.teglalap[0])
                if len(tars) >= 1:
                    ck.jegyzett_toke = _sor_mezo(tars[0])
                if len(tars) >= 2:
                    ck.toke_penznem = _sor_mezo(tars[1])
    elif k == "I/13":
        for t in tetelek:
            v = VezetoTisztsegviselo()
            _nev_anyja(t, v)
            v.szuletesi_ido = _cimkes(t, "Születési ideje")
            v.adoazonosito_jel = _cimkes(t, "Adóazonosító jel")
            v.kepviselet_modja = _cimkes(t, "A képviselet módja")
            v.tisztseg = _cimkes(t, "A képviseletre jogosult tisztsége")
            v.jogviszony_kezdete = _cimkes(t, "Jogviszony kezdete")
            cim = _cimke_nelkuli(t, (NEV_ANYJA, ALAIRAS))
            v.lakcim = _sor_mezo(cim[0]) if cim else None
            ck.vezetok.append(v)
    elif k == "I/20":
        ck.statisztikai_szamjel = _vege_pont(_sorok_mezo(elso.sorok))
    elif k == "I/21":
        ck.adoszam = _vege_pont(_cimkes(elso, "Adószám"))
        ck.kozossegi_adoszam = _vege_pont(_cimkes(elso, "Közösségi adószám"))
        ck.adoszam_statusza = _cimkes(elso, "Adószám státusza")
    elif k == "I/32":
        for t in tetelek:
            b = Bankszamla()
            szam = _cimke_nelkuli(t)
            b.szamlaszam = _sor_mezo(szam[0]) if szam else None
            b.nyitas_datuma = _vege_pont(_cimkes(t, "A számla megnyitásának dátuma"))
            b.kezelo = _cimkes(t, "A pénzforgalmi jelzőszámot kezeli")
            ck.bankszamlak.append(b)
    elif k == "I/45":
        # a kézbesítési cím és az e-mail cím külön tételben (45/1., 45/2.) is állhat
        ck.kezbesitesi_cim = next(filter(None, (_cimkes(t, "A cég kézbesítési címe") for t in tetelek)), None)
        ck.email = next(filter(None, (_cimkes(t, "A cég e-mail címe") for t in tetelek)), None)
    elif k == "I/49":
        for s in elso.sorok:
            if m := re.match(r"^Vezetve a (.+?) nyilvántartásában\.?$", s.szoveg):
                ck.cegbirosag = _sor_mezo(s, m[1])
    elif k == "I/60":
        ck.euid = _cimkes(elso, "EUID")
    elif k == "II/1":
        for t in tetelek:
            tag = Tag()
            if not _nev_anyja(t, tag):  # cég tag: az első sor a cégnév
                sorok = _cimke_nelkuli(t, (SZAVAZAT, BIZALMI))
                tag.nev = _sor_mezo(sorok[0]) if sorok else None
                sorok = sorok[1:]
            else:
                sorok = _cimke_nelkuli(t, (NEV_ANYJA, SZAVAZAT, BIZALMI))
            tag.cim = _sor_mezo(sorok[0]) if sorok else None
            tag.szuletesi_ido = _cimkes(t, "Születési ideje")
            tag.cegjegyzekszam = _cimkes(t, "Cégjegyzékszám")
            tag.euid = _cimkes(t, "EUID")
            tag.tagsag_kezdete = _cimkes(t, "A tagsági jogviszony kezdete")
            tag.szavazati_tobbseg = next((_sor_mezo(s) for s in t.sorok if SZAVAZAT.search(s.szoveg)), None)
            tag.bizalmi_vagyonkezeles = next((_sor_mezo(s) for s in t.sorok if BIZALMI.search(s.szoveg)), None)
            ck.tagok.append(tag)


def _nev_anyja(tetel: Tetel, cel) -> bool:
    """„Név (an.: Anyja neve)” sor feldolgozása; True, ha volt ilyen sor."""
    for s in tetel.sorok:
        if m := NEV_ANYJA.match(s.szoveg):
            cel.nev = _sor_mezo(s, m["nev"])
            cel.anyja_neve = _sor_mezo(s, m["an"])
            return True
    return False
