"""Beérkezett iratok (⑧/b, ⑨): ellenőrzőlista az ügyfélmappából, iratok besorolása,
az Admin két döntése („Hiánytalan?”, „Eltérés a TTNY-től?”), hiánypótlási emlékeztető."""
import os
from datetime import date, datetime
from pathlib import Path

import streamlit as st

from atvilagitas import beallitasok, hataridok
from atvilagitas import ellenorzo_adatok as ea
from atvilagitas import iratok as ir
from atvilagitas import ugyfelmappa as um
from atvilagitas.nyilvantartas import beerkezes
from atvilagitas.nyilvantartas.excel import NyilvantartasHiba
from oldalak import _megjelenes
from atvilagitas import naptar

fejlec_ugyfel = _megjelenes.fejlec("Beérkezett iratok")
b = beallitasok.betolt()
hiany = list(b.hianyzik) + ([] if b.ugyfelmappak and Path(b.ugyfelmappak).is_dir() else ["az ügyfélmappák helye"])
if hiany:
    st.info("Először adja meg a beállításokat: " + ", ".join(hiany) + ".")
    st.page_link("oldalak/beallitasok.py", label="Beállítások megnyitása", icon=":material/settings:")
    st.stop()
NYT = Path(b.nyilvantartas)
DATUMFORMA = "YYYY.MM.DD"


@st.cache_data(show_spinner="A nyilvántartás beolvasása…")
def _adatok(ut: str, mtime: float):
    return hataridok.beolvas(ut)


def _ir(muvelet, *args, **kw) -> bool:
    """Írás a nyilvántartásba; hiba esetén magyar üzenet (pl. nyitva van az Excelben)."""
    try:
        muvelet(NYT, b.felhasznalo, *args, **kw)
    except NyilvantartasHiba as hiba:
        st.error(str(hiba))
        return False
    st.cache_data.clear()
    return True


adatok = _adatok(str(NYT), NYT.stat().st_mtime)
ugyfelek = [u for u in adatok["Ügyfelek"] if u.get("Ügyfél-azonosító")]


def _varakozik(u: dict) -> bool:
    """Kiküldtük az adatlapot, de az aláírt példány még nem érkezett vissza, vagy csak egy korábbi kiküldésé
    (újraküldés meglévő ügyfélnek) – a Teendők „Aláírt adatlap hiányzik” sora."""
    return hataridok.adatlapra_var(u.get("Adatlap kiküldve"), u.get("Aláírt adatlap visszaérkezett")) \
        and not u.get("Üzleti kapcsolat megszűnése")


# ====================================================================== ügyfél kiválasztása
varakozok = [u for u in ugyfelek if _varakozik(u)]
csak_varakozok = st.toggle(f"Csak azok az ügyfelek, akiktől az aláírt adatlapot várjuk ({len(varakozok)})",
                           value=bool(varakozok),
                           help="A nyilvántartás szerint az adatlapot kiküldtük, de az aláírt példány még nem "
                                "érkezett vissza (a Teendők „Aláírt adatlap hiányzik” sora).")
lista = varakozok if csak_varakozok else ugyfelek
cimkek = {f"{u['Ügyfél-azonosító']} – {u.get('Rövidített név') or u.get('Név / cégnév') or ''}"
          + (" · aláírt adatlap még nem érkezett" if _varakozik(u) else ""): u["Ügyfél-azonosító"] for u in lista}
valasztott = st.selectbox("Ügyfél", list(cimkek), index=None, placeholder="Válasszon ügyfelet",
                          key="bi_valaszto")
azon = cimkek.get(valasztott) if valasztott else None
if not azon:
    st.stop()
u = next(x for x in ugyfelek if x["Ügyfél-azonosító"] == azon)
_megjelenes.ugyfel_a_fejlecben(fejlec_ugyfel, u.get('Rövidített név') or u.get('Név / cégnév'), azon)
szemelyek = [s for s in adatok["Személyek"] if s.get("Ügyfél-azonosító") == azon]
mappa = um.ugyfel_mappaja(Path(b.ugyfelmappak), azon, u.get("Rövidített név"), u.get("Név / cégnév"))
k = azon  # a vezérlők kulcsa ügyfelenként külön, hogy ügyfélváltáskor ne öröklődjenek az értékek

ksz = ea.szoveg(u.get("Adatlap kiküldve")) or "–"
st.caption(f"Mappa: `{mappa}` · Adatlap kiküldve: {ksz} · "
           f"Aláírt adatlap visszaérkezett: {ea.szoveg(u.get('Aláírt adatlap visszaérkezett')) or '–'}")
if not mappa.is_dir():
    st.warning("Az ügyfélnek még nincs mappája; az első mentett irat létrehozza.")

# ====================================================================== ellenőrzőlista
# az ellenőrzőlista jelei ikonként (a menüével azonos, egyszínű ikonkészlet)
_IKONOK = {"✓": ("check", _megjelenes.ZOLD), "✕": ("close", _megjelenes.PIROS),
           "!": ("warning", _megjelenes.SARGA), "✎": ("edit", _megjelenes.KEK), "–": ("remove", _megjelenes.SZURKE_KOZEP)}
tetelek = ir.ellenorzolista(mappa, azon, szemelyek, naptar.ma(), u)
with st.container(border=True):
    st.subheader("Ellenőrzőlista")
    _megjelenes.ikonos_tablazat([{"": t.jel, "Tétel": t.megnevezes, "Állapot": t.allapot, "Megjegyzés": t.megjegyzes,
                                  "Fájl": ", ".join(f.name for f in t.fajlok)} for t in tetelek], _IKONOK,
                                 egysoros=("Állapot",))
    if ir.hianytalan(tetelek):
        st.success("A lista szerint minden irat megvan. Az aláírást, az olvashatóságot és az adatok egyezését "
                   "ellenőrizze az iratok megnyitásával.")
    else:
        st.warning("A lista szerint hiányzik: " + "; ".join(t.megnevezes + f" ({t.allapot})" for t in tetelek if t.hiany))

    if tetelek[0].allapot == ir.NYILVANTARTAS_SZERINT:
        st.info("A nyilvántartás szerint az aláírt adatlap már megérkezett, de a program nem találja a fájlt (pl. a "
                "program használata előtt, más néven került a mappába). Ha a mappában van, sorolja be az „Iratok "
                "hozzáadása” részben; ha máshol van, a nyilvántartás „Adatlap helye (fájl)” mezőjébe írja be a helyét.")

fajlok = [f for t in tetelek for f in t.fajlok]
if fajlok:
    with st.expander("Iratok megnyitása ellenőrzésre"):
        for i, f in enumerate(fajlok):
            sor = st.columns([5, 1], vertical_alignment="center")
            sor[0].write(f"`{f.relative_to(mappa) if f.is_relative_to(mappa) else f}`")
            if sor[1].button("Megnyitás", key=f"bi_nyit_{k}_{i}"):
                os.startfile(f)  # noqa: S606 – helyi fájl megnyitása az alapértelmezett programmal

# ====================================================================== iratok hozzáadása
szemely_nevek = {s["Személy-azonosító"]: str(s.get("Név") or "") for s in szemelyek}


def _irat_beallitasai(kulcs: str) -> dict | None:
    """Egy irat besorolása: típus, okmánynál személy, okmánytípus, érvényesség; egyébnél leírás."""
    c = st.columns([2, 2, 2, 2])
    tipus = c[0].selectbox("Irattípus", ir.IRATTIPUSOK, index=None, placeholder="Válasszon", key=f"{kulcs}_tipus")
    if tipus == ir.OKMANY:
        szemely = c[1].selectbox("Személy", list(szemely_nevek), format_func=szemely_nevek.get, index=None,
                                 placeholder="Válasszon", key=f"{kulcs}_szemely")
        okm = c[2].selectbox("Okmány típusa", ir.OKMANYTIPUSOK, index=None, placeholder="Válasszon",
                             key=f"{kulcs}_okmany")
        erv = c[3].date_input("Érvényes eddig", value=None, min_value=date(2000, 1, 1), max_value=date(2099, 12, 31),
                              format=DATUMFORMA, key=f"{kulcs}_erv")
        if not (szemely and okm and erv):
            return None
        return {"tipus": tipus, "szemely_azon": szemely, "okmany": okm, "erv": erv}
    if tipus == ir.EGYEB:
        leiras = c[1].text_input("Rövid leírás", placeholder="pl. cégstruktúra", key=f"{kulcs}_leiras")
        return {"tipus": tipus, "leiras": leiras.strip() or "irat"}
    return {"tipus": tipus} if tipus else None


def _okmany_rogzitese(beall: dict) -> bool:
    if beall["tipus"] != ir.OKMANY:
        return True
    return _ir(beerkezes.okmany, azon, beall["szemely_azon"], beall["okmany"], beall["erv"])


with st.expander("Iratok hozzáadása", expanded=not ir.hianytalan(tetelek)):
    st.caption("Húzza ide a beérkezett fájlokat, és mindegyikhez adja meg az irat típusát. A program egységes néven "
               "menti őket az ügyfélmappába (az aláírt szerződést és adatlapot a Szerződés mappába, a többit az "
               "Átvilágítás almappába); meglévő fájlt nem ír felül.")
    feltoltes_kulcs = f"bi_feltoltes_{k}_{st.session_state.get('bi_verzio', 0)}"
    feltoltott = st.file_uploader("Beérkezett iratok", accept_multiple_files=True, key=feltoltes_kulcs)
    beallitasok_ = []
    for i, f in enumerate(feltoltott or []):
        st.markdown(f"**{f.name}**")
        beallitasok_.append((f, _irat_beallitasai(f"bi_f_{k}_{i}")))
    if feltoltott:
        kesz = all(x for _, x in beallitasok_)
        if st.button("Mentés az ügyfélmappába", type="primary", disabled=not kesz, key=f"bi_ment_{k}"):
            for f, beall in beallitasok_:
                ut, uj = ir.ment(mappa, azon, beall["tipus"], f.name, f.getvalue(),
                                 szemely=szemely_nevek.get(beall.get("szemely_azon")), leiras=beall.get("leiras"))
                st.write(f"- `{ut.name}`" + ("" if uj else " (már megvolt, azonos tartalommal)"))
                if not _okmany_rogzitese(beall):
                    st.stop()
            st.session_state["bi_verzio"] = st.session_state.get("bi_verzio", 0) + 1
            st.rerun()
        if not kesz:
            st.caption("Minden fájlnál adja meg a típust (okmánynál a személyt, az okmány típusát és az érvényességet).")

    kulon = ir.besorolatlan(mappa, azon) if mappa.is_dir() else []
    if kulon:
        st.markdown("**A mappában lévő, még be nem sorolt fájlok**")
        st.caption("Ezek nem a program elnevezése szerint kerültek a mappába. Besoroláskor a program átnevezi őket.")
        for i, f in enumerate(kulon):
            st.markdown(f"`{f.relative_to(mappa)}`")
            beall = _irat_beallitasai(f"bi_b_{k}_{i}")
            if st.button("Besorolás", disabled=beall is None, key=f"bi_besorol_{k}_{i}"):
                ir.besorol(mappa, azon, f, beall["tipus"], szemely_nevek.get(beall.get("szemely_azon")),
                           beall.get("leiras"))
                if _okmany_rogzitese(beall):
                    st.rerun()

# ====================================================================== személyek
def _kozszereplo(s: dict) -> str | None:
    v = str(s.get(beerkezes.KOZSZEREPLO) or "").strip().casefold()
    return v if v in beerkezes.KOZSZEREPLO_ERTEKEK else None


rogzitetlen = [s for s in szemelyek if _kozszereplo(s) is None]
with st.expander("Kiemelt közszereplői nyilatkozat (az adatlap alapján)"
                 + (f" – {len(rogzitetlen)} személynél nincs rögzítve" if rogzitetlen else ""),
                 expanded=bool(rogzitetlen and u.get("Adatlap kiküldve"))):
    st.caption("Az aláírt adatlap nyilatkozata szerint rögzítse személyenként, hogy kiemelt közszereplő-e. Amíg "
               "valamelyik személynél nincs rögzítve, a Teendők között „Kiemelt közszereplői nyilatkozat rögzítése” "
               "szerepel. Az „igen” a kockázati besorolásnál magas kockázati tényezőként jelenik meg.")
    kszv = {}
    for s in szemelyek:
        regi = _kozszereplo(s)
        kszv[s["Személy-azonosító"]] = st.radio(
            f"{s.get('Név')} ({s.get('Szerep') or ''})", beerkezes.KOZSZEREPLO_ERTEKEK, horizontal=True,
            index=beerkezes.KOZSZEREPLO_ERTEKEK.index(regi) if regi else None,
            key=f"bi_ksz_{k}_{s['Személy-azonosító']}")
    valtozott_ksz = {a: v for a, v in kszv.items()
                     if v and v != _kozszereplo(next(s for s in szemelyek if s["Személy-azonosító"] == a))}
    if st.button("Mentés", disabled=not valtozott_ksz, key=f"bi_ksz_ment_{k}"):
        if _ir(beerkezes.kozszereplo_beallit, azon, valtozott_ksz):
            st.rerun()

with st.expander("Kinek nem kell okmánymásolat?"):
    st.caption("Alapesetben minden személy okmánymásolata szerepel a listán. Akinél nem szükséges okmánymásolat, "
               "azt itt jelölje (a nyilvántartásban a személy Megjegyzés mezőjébe kerül).")
    jelolesek = {}
    for s in szemelyek:
        jelolesek[s["Személy-azonosító"]] = st.checkbox(f"{s.get('Név')} ({s.get('Szerep') or ''}) – nem szükséges",
                                                        value=ir.nem_szukseges(s),
                                                        key=f"bi_nsz_{k}_{s['Személy-azonosító']}")
    valtozott = [(a, v) for a, v in jelolesek.items()
                 if v != ir.nem_szukseges(next(s for s in szemelyek if s["Személy-azonosító"] == a))]
    if st.button("Mentés", disabled=not valtozott, key=f"bi_nsz_ment_{k}"):
        if all(_ir(beerkezes.nem_szukseges_beallit, azon, a, v) for a, v in valtozott):
            st.rerun()

with st.expander("Új személy felvétele (az adatlap alapján)"):
    st.caption("Pl. ha az adatlapon olyan tényleges tulajdonos szerepel, aki a TTNY-ben nem. A Személyek lap végére "
               "kerül, „adatlap” adatforrással.")
    with st.form(f"bi_uj_szemely_{k}", clear_on_submit=True):
        c = st.columns(2)
        nev = c[0].text_input("Név")
        szerep = c[1].selectbox("Szerep", ["tényleges tulajdonos", "ügyvezető", "meghatalmazott", "tag", "egyéb"])
        c = st.columns(2)
        jelleg = c[0].text_input("Érdekeltség jellege (Pmt. 3. § 38.)", placeholder="pl. a)")
        merteke = c[1].number_input("Érdekeltség mértéke (%)", min_value=0.0, max_value=100.0, value=None, step=1.0)
        if st.form_submit_button("Felvétel"):
            if not nev.strip():
                st.error("Adja meg a nevet.")
            elif _ir(beerkezes.uj_szemely, azon, nev, szerep, jelleg.strip() or None, merteke):
                st.rerun()

# ====================================================================== döntések
with st.container(border=True):
    st.subheader("Az Admin ellenőrzése és döntése")
    alairt = next((t for t in tetelek if not t.szemely_nev), None)
    ellenorizte = st.checkbox("Az iratokat megnyitottam és ellenőriztem: aláírás, olvashatóság, az adatok egyezése",
                              key=f"bi_ell_{k}")
    c = st.columns(2)
    hianytalan = c[0].radio("Hiánytalan?", ["igen", "nem"], index=0 if ir.hianytalan(tetelek) else 1, horizontal=True,
                            key=f"bi_hiany_{k}")
    # az adatlap nem érkezhetett vissza a (legutóbbi) kiküldése előtt
    kikuldve = u.get("Adatlap kiküldve")
    kikuldve = kikuldve.date() if isinstance(kikuldve, datetime) else kikuldve if isinstance(kikuldve, date) else None
    legkorabbi = kikuldve if kikuldve and kikuldve <= naptar.ma() else None
    visszaerkezett = c[1].date_input("Az aláírt adatlap visszaérkezésének napja", value=naptar.ma(),
                                     min_value=legkorabbi, max_value=naptar.ma(), format=DATUMFORMA,
                                     key=f"bi_vissza_{k}", disabled=hianytalan == "nem",
                                     help="Legkorábban az adatlap kiküldésének napja." if legkorabbi else None)
    regi_elteres = u.get("Eltérés a TTNY-től (Admin jelöli)")
    c = st.columns(2)
    elteres = c[0].selectbox("Eltérés a TTNY-től?", beerkezes.ELTERES_ERTEKEK,
                             index=beerkezes.ELTERES_ERTEKEK.index(regi_elteres)
                             if regi_elteres in beerkezes.ELTERES_ERTEKEK else None,
                             placeholder="Válasszon", key=f"bi_elteres_{k}",
                             help="A TTNY szerinti és az adatlapon nyilatkozott tényleges tulajdonosok összevetése. "
                                  "Az elírás nem érdemi eltérés.")
    st.caption("TTNY szerint: " + (ea.szoveg(u.get("Tényleges tulajdonos(ok) a TTNY szerint (név, arány)")) or "–"))
    adatlap_tt = None
    if elteres == "eltérés":
        adatlap_tt = c[1].text_input("Tényleges tulajdonos(ok) az adatlap szerint (név, arány)",
                                     ea.szoveg(u.get("Tényleges tulajdonos(ok) az adatlap szerint (ha eltér)")),
                                     key=f"bi_adatlap_tt_{k}")
        st.info("Eltérés esetén a munkafüzet a mai naptól 5 munkanapos eltérésjelzési határidőt számol, és a Teendők "
                "között jelzi (Afad tv. 10–11. §).")
    if hianytalan == "igen" and (alairt is None or not alairt.fajlok):
        st.error("Hiánytalannak csak akkor jelölhető, ha az aláírt szerződés és adatlap az ügyfélmappában van.")
    elif hianytalan == "igen" and not ir.hianytalan(tetelek):
        st.warning("Az ellenőrzőlista szerint hiányzik irat vagy adat; biztosan hiánytalan?")
    tiltva = not ellenorizte or (hianytalan == "igen" and (alairt is None or not alairt.fajlok)) \
        or (elteres == "eltérés" and not (adatlap_tt or "").strip())
    if st.button("Rögzítés a nyilvántartásban", type="primary", disabled=tiltva, key=f"bi_rogzit_{k}"):
        if _ir(beerkezes.dontes, azon, hianytalan=hianytalan == "igen", visszaerkezett=visszaerkezett,
               adatlap_helye=str(alairt.fajlok[-1]) if alairt and alairt.fajlok else None, elteres=elteres,
               adatlap_szerinti_tt=adatlap_tt):
            st.session_state["bi_uzenet"] = f"{azon}: a döntés bekerült a nyilvántartásba."
            st.rerun()
    if st.session_state.get("bi_uzenet", "").startswith(azon):
        st.success(st.session_state.pop("bi_uzenet"))

# ====================================================================== ⑨ emlékeztető
if hianytalan == "nem":
    with st.container(border=True):
        st.subheader("Hiánypótlási emlékeztető")
        hianyok = ir.hianyzo_tetelek(tetelek)
        if not hianyok:
            st.write("Az ellenőrzőlista szerint az ügyféltől nem kell irat; a hiányt (pl. rögzítendő okmányadat) "
                     "a programban pótolhatja.")
        else:
            targy, szoveg = ir.emlekezteto(u.get("Rövidített név") or u.get("Név / cégnév") or azon, tetelek,
                                           b.felhasznalo, b.level_mappa)
            cimek = ir.emailcimek(NYT, azon)
            cimzett = st.text_input("Címzett", ", ".join(cimek[:1]), key=f"bi_cimzett_{k}",
                                    help="A Kapcsolattartás lap szerinti cím; módosítható.")
            masolat = st.text_input("Másolat (CC)", b.admin_email, key=f"bi_cc_{k}",
                                    help="Az Admin címe a Beállításokból; törölhető.")
            st.text_input("Tárgy", targy, key=f"bi_targy_{k}", disabled=True)
            szoveg = st.text_area("Szöveg (szerkeszthető)", szoveg, height=300, key=f"bi_szoveg_{k}")
            st.caption("A program nem küld levelet: a piszkozatot nyissa meg az Outlookban, ellenőrizze, és onnan küldje el.")
            c = st.container(horizontal=True)
            c.download_button("Outlook-piszkozat letöltése (.eml)", ir.eml(targy, szoveg, cimzett, masolat),
                              f"Emlékeztető_{azon}.eml", mime="message/rfc822", key=f"bi_eml_{k}")
            if c.button("Elküldtem – rögzítés a nyilvántartásban", key=f"bi_kuldve_{k}"):
                if _ir(beerkezes.emlekezteto_rogzitese, azon, hianyok):
                    st.session_state["bi_uzenet"] = f"{azon}: az emlékeztető kiküldése bekerült a Megjegyzés oszlopba."
                    st.rerun()
