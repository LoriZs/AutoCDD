"""Közös megjelenés: színek, stíluslap, fejléc a képernyők tetején, magyar feliratok.

Csak a kinézetet érinti, a működést nem. Az `app.py` minden futáskor betölti a stíluslapot (`stilus()`),
a képernyők a címük helyén a `fejlec()` függvényt hívják.
"""
import hashlib
import html
import re

import streamlit as st

from oldalak import _sugo

# ---------------------------------------------------------------------- színek
KEK = "#047AFF"          # fő kiemelőszín (aktív gomb, bekapcsolt kapcsoló, kijelölés)
KEK_VEGE = "#24A6FF"     # a fejléc színátmenetének jobb oldala
HALVANYKEK = "#D3E2FD"   # elsődleges gomb alaphelyzetben, kijelölt sor
SZURKE_VILAGOS = "#C5C7C5"  # keretek, elválasztók
SZURKE_KOZEP = "#ADADAD"    # másodlagos jelek (ikonok, helykitöltő szöveg)
SZURKE_SOTET = "#444444"    # szöveg
_DATUM = re.compile(r"\d{4}\.\d{2}\.\d{2}\. \d{2}:\d{2}")  # dátum időponttal: ne törjön két sorba
PIROS = "#F55450"        # hiány, hiba (ikon)
PIROS_BETU = "#B32521"   # Teendők: lejárt határidő, hiányzó kötelező adat, eltérés (betű)
PIROS_HATTER = "#FEEBE9"  # ugyanez háttérként (#FDE0DD 35%-kal halványítva)
SARGA = "#8A6A22"        # Teendők: 30 napon belül esedékes (betű); figyelmeztető ikon
SARGA_HATTER = "#FFF7DC"  # ugyanez háttérként (#FFF3C9 35%-kal halványítva)
ZOLD = "#34CA5D"         # rendben (pipa)


def fejlec(cim: str, sugo_resz: str | None = None):
    """A képernyő címe a felül rögzített, kék színátmenetes sávban, mellette a Súgó ikonja.

    Visszaadja a sáv jobb szélén lévő helyet, ahová az `ugyfel_a_fejlecben()` az ügyfelet írja."""
    with st.container(key="fejlec", horizontal=True, vertical_alignment="center", gap="small"):
        st.title(cim, anchor=False)
        if sugo_resz is not False:
            _sugo.hivatkozas(sugo_resz or cim)
        return st.container(key="fejlec_ugyfel")


def ugyfel_a_fejlecben(hely, nev: str | None, azonosito: str | None = None) -> None:
    """A kiválasztott ügyfél a fejléc jobb szélén, a címmel egy sorban: „Név · Ü-0003”."""
    szoveg = " · ".join(x for x in (nev, azonosito) if x)
    if szoveg:
        hely.html(f'<div class="fejlec-ugyfel">{html.escape(szoveg)}</div>')


def ertesites(szoveg: str, tipus: str, elrejtett: set) -> None:
    """Kompakt, egy kis „OK” gombbal eltüntethető tájékoztatás (tipus: "info" kék, "figyelem" sárga).
    Az eltüntetett szövegek az `elrejtett` halmazba kerülnek (pl. az adott átvilágítás idejére)."""
    k = hashlib.md5(szoveg.encode("utf-8")).hexdigest()[:12]
    if k in elrejtett:
        return
    with st.container(key=f"ertes_{tipus}_{k}", horizontal=True, vertical_alignment="center", gap="small"):
        st.markdown(szoveg)
        st.button("OK", key=f"ertes_ok_{k}", help="Az üzenet elrejtése", on_click=elrejtett.add, args=(k,))


def _egyben(v):
    """Az időpontos dátum („2026.12.16. 10:15”) ne törjön két sorba: nem törő szóköz az idő előtt."""
    return _DATUM.sub(lambda m: m.group(0).replace(" ", "\u00a0"), v) if isinstance(v, str) else v


def tablazat(adat) -> None:
    """Csak olvasható táblázat: minden oszlop elfér, a hosszú szöveg sorba törik (nincs levágás, nincs
    vízszintes görgetés). A kijelölhető listák (pl. Nyilvántartás) maradnak `st.dataframe`-ek."""
    df = adat.data if hasattr(adat, "data") else adat  # pandas Styler esetén a mögötte lévő táblázat
    df[:] = df.map(_egyben)
    st.table(adat, hide_index=True, border=True)


def ikonos_tablazat(sorok: list[dict], ikonok: dict, egysoros: tuple[str, ...] = ()) -> None:
    """Csak olvasható táblázat, amelynek első oszlopában ikon áll (a menüével azonos ikonkészletből).
    Az első oszlop értéke kulcs az `ikonok` szótárban: (ikonnév, szín). A kinézet egyezik a `tablazat()`-éval.
    Az `egysoros` oszlopok szövege nem törik (pl. az Állapot rövid szavai)."""
    if not sorok:
        return
    fej = "".join(f"<th>{html.escape(str(k))}</th>" for k in sorok[0])
    torzs = []
    for sor in sorok:
        cellak = []
        for i, (k, v) in enumerate(sor.items()):
            if i == 0:
                nev, szin = ikonok.get(v, ("", SZURKE_KOZEP))
                cellak.append(f'<td class="ikon-cella"><span class="ikon" style="color:{szin}">{nev}</span></td>')
            else:
                osztaly = ' class="egysoros"' if k in egysoros else ""
                cellak.append(f"<td{osztaly}>{html.escape(_egyben('' if v is None else str(v)))}</td>")
        torzs.append("<tr>" + "".join(cellak) + "</tr>")
    st.html(f'<div class="tabla-keret"><table class="tabla"><thead><tr>{fej}</tr></thead>'
            f'<tbody>{"".join(torzs)}</tbody></table></div>')


def stilus() -> None:
    """A közös stíluslap és a magyarító szkript (minden futáskor, az app.py-ból)."""
    st.html(_CSS)
    st.html(_MAGYARITO, unsafe_allow_javascript=True)


_CSS = f"""<style>
/* ---- alap: szöveg és keretek a megadott szürkékkel ---- */
.stApp, .stMarkdown, [data-testid="stWidgetLabel"] p {{ color: {SZURKE_SOTET}; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{ color: {SZURKE_SOTET}; opacity: .85; }}
hr {{ border-color: {SZURKE_VILAGOS} !important; }}
input::placeholder, textarea::placeholder {{ color: {SZURKE_KOZEP} !important; }}

/* ---- a Streamlit saját felső sávja: átlátszó, a menü rejtve (az oldalsáv nyitógombja marad) ---- */
[data-testid="stHeader"] {{ background: transparent; pointer-events: none; }}
[data-testid="stHeader"] * {{ pointer-events: auto; }}
[data-testid="stMainMenu"], [data-testid="stAppDeployButton"], [data-testid="stDecoration"] {{ display: none; }}
[data-testid="stStatusWidget"] {{ filter: brightness(0) invert(1); }}
[data-testid="stMainBlockContainer"] {{ padding: 0 3rem 5rem 3rem; max-width: none; }}

/* ---- logó a bal felső sarokban, a menü fölött ---- */
/* a logó az oldalsáv saját felső sávjában (a becsukógomb mellett), a fejléccel egy magasságban;
   alatta a menü és a többi elem feljebb kerül */
[data-testid="stSidebarHeader"] {{ height: 4.25rem; margin-bottom: 0; display: flex; align-items: center;
  justify-content: space-between; }}
[data-testid="stSidebarHeader"]::before {{ content: "AutoCDD"; padding-left: .75rem;
  font-size: 1.6rem; font-weight: 800; letter-spacing: .01em; color: {KEK}; }}
[data-testid="stSidebarNav"] {{ padding-top: .25rem; }}
/* a menü alatti vonal utáni rész (felhasználó, tájékoztatás) az oldalsáv aljára igazodik */
[data-testid="stSidebarContent"] {{ display: flex; flex-direction: column; }}
[data-testid="stSidebarNavSeparator"] {{ display: none; }}  /* a vonal az alsó rész fölé kerül */
/* a szélesség és a sortörés a régi; a vonal a menüé volt szélességben, a szöveg fölött */
[data-testid="stSidebarUserContent"] {{ margin-top: auto; padding: 1rem 0 1.5rem 0;
  background: linear-gradient({SZURKE_VILAGOS}, {SZURKE_VILAGOS}) no-repeat top center / calc(100% - 1.3rem) 1px; }}

/* ---- fejléc: felül rögzített sáv, kék színátmenet balról jobbra ---- */
[data-testid="stLayoutWrapper"]:has(> .st-key-fejlec) {{
  position: sticky; top: 0; z-index: 999; margin: -1rem -3rem .5rem -3rem; width: calc(100% + 6rem) !important; max-width: none !important;
}}
.st-key-fejlec {{
  padding: 0 3rem; min-height: 4.25rem;
  background: linear-gradient(90deg, {KEK} 0%, {KEK_VEGE} 100%);
  box-shadow: 0 1px 4px rgba(0, 0, 0, .12);
}}
.st-key-fejlec > div {{ flex: 0 0 auto; width: auto; }}
.st-key-fejlec h1 {{ color: #FFFFFF; font-size: 1.6rem; font-weight: 600; padding: 0; margin: 0; line-height: 1.2; }}
.st-key-fejlec [data-testid="stPageLink"] a {{ padding: .15rem .25rem; background: transparent; }}
.st-key-fejlec [data-testid="stPageLink"] a p {{ display: none; }}
.st-key-fejlec [data-testid="stPageLink"] a span {{ color: rgba(255, 255, 255, .85); font-size: 1.25rem; }}
.st-key-fejlec [data-testid="stPageLink"] a:hover span {{ color: #FFFFFF; }}
.st-key-fejlec > .st-key-fejlec_ugyfel, .st-key-fejlec > div:has(> .st-key-fejlec_ugyfel) {{
  margin-left: auto; flex: 0 1 auto; min-width: 0; }}
.fejlec-ugyfel {{ color: #FFFFFF; font-size: 1.05rem; font-weight: 300; white-space: nowrap; overflow: hidden;
  text-overflow: ellipsis; }}

/* ---- elsődleges gomb: halványkék alap, rámutatáskor és aktívan teli kék ---- */
button[data-testid^="stBaseButton-primary"] {{
  background-color: {HALVANYKEK}; border-color: {HALVANYKEK}; color: {KEK};
}}
button[data-testid^="stBaseButton-primary"] p {{ color: inherit; }}
button[data-testid^="stBaseButton-primary"]:hover,
button[data-testid^="stBaseButton-primary"]:active,
button[data-testid^="stBaseButton-primary"]:focus-visible {{
  background-color: {KEK}; border-color: {KEK}; color: #FFFFFF;
}}
button[data-testid^="stBaseButton-primary"]:disabled {{
  background-color: transparent; border-color: {SZURKE_VILAGOS}; color: {SZURKE_KOZEP};
}}
/* másodlagos gomb: szürke keret, rámutatáskor kék */
button[data-testid^="stBaseButton-secondary"] {{ border-color: {SZURKE_VILAGOS}; color: {SZURKE_SOTET}; }}
button[data-testid^="stBaseButton-secondary"]:hover {{ border-color: {KEK}; color: {KEK}; }}

/* ---- számlálók: a felirat nincs levágva, szükség esetén két sorba törik ---- */
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * {{ white-space: normal !important; overflow: visible !important;
  text-overflow: clip !important; }}

/* ---- Teendők, számlálók: a feliratok teteje és a számok egy vonalban, bármilyen ablakszélességnél
   (a több sorba törő felirat lefelé nő, a szám mindig a doboz alján áll) ---- */
.st-key-te_szamlalok [data-testid="stHorizontalBlock"] {{ align-items: stretch; }}
.st-key-te_szamlalok [data-testid="stColumn"] > [data-testid="stVerticalBlock"],
.st-key-te_szamlalok [data-testid="stColumn"] [data-testid="stElementContainer"] {{ height: 100%; }}
.st-key-te_szamlalok [data-testid="stMetric"], .st-key-te_szamlalok [data-testid="stMetric"] > div {{ height: 100%;
  display: flex; flex-direction: column; justify-content: space-between; }}
/* halványszürke háttér (mint a táblázatfejléceké), a számok egy fokozattal kisebbek (2.25rem → 1.75rem) */
.st-key-te_szamlalok {{ background: #F4F5F4; }}
.st-key-te_szamlalok [data-testid="stMetricValue"], .st-key-te_szamlalok [data-testid="stMetricValue"] * {{
  font-size: 1.75rem !important; }}

/* ---- Nyilvántartás, ügyféladatlap: az állapotsor értékei normál méretűek, félkövérek ---- */
.st-key-ny_allapot {{ padding: .6rem 1rem; }}
.st-key-ny_allapot [data-testid="stMetricValue"], .st-key-ny_allapot [data-testid="stMetricValue"] * {{
  font-size: 1rem !important; font-weight: 600; line-height: 1.4; }}
.st-key-ny_allapot [data-testid="stMetricLabel"] p {{ font-size: .8rem; }}

/* ---- a Streamlit üzenetdobozai: ugyanolyan kompakt, egymagasságú dobozok, mint az eltüntethetők ---- */
[data-testid="stAlert"] > div {{ min-height: 3.25rem; padding: .55rem 1rem; display: flex; align-items: center;
  border-radius: .5rem; }}
[data-testid="stAlert"] p {{ font-size: .875rem; line-height: 1.35; margin: 0; }}
[data-testid="stAlert"] [data-testid="stMarkdownContainer"] {{ margin-bottom: 0; }}

/* ---- csak olvasható táblázatok (st.table): a szöveg sorba törik; ha keskeny ablakban így sem fér el,
   a táblázat a keretén belül vízszintesen görgethető (mint a Nyilvántartás táblázata) ---- */
/* keret: lekerekített, mint a kártyáké; függőleges és vízszintes elválasztó vonalak */
[data-testid="stTable"] > div, .tabla-keret {{ border: 1px solid {SZURKE_KOZEP} !important; border-radius: .6rem;
  overflow-x: auto; overflow-y: hidden; }}
[data-testid="stTable"] table, table.tabla {{ font-size: .85rem; color: {SZURKE_SOTET}; width: 100%;
  border-collapse: separate; border-spacing: 0; border: none !important; }}
[data-testid="stTable"] th, table.tabla th {{ font-weight: 600; color: {SZURKE_SOTET}; vertical-align: middle;
  text-align: left; background: #F4F5F4; }}
[data-testid="stTable"] td, [data-testid="stTable"] th, table.tabla td, table.tabla th {{
  border: none !important; border-right: 1px solid {SZURKE_KOZEP} !important; border-bottom: 1px solid {SZURKE_KOZEP} !important;
  padding: .35rem .5rem; }}
[data-testid="stTable"] tr > :last-child, table.tabla tr > :last-child {{ border-right: none !important; }}
[data-testid="stTable"] tbody tr:last-child > *, table.tabla tbody tr:last-child > * {{ border-bottom: none !important; }}
table.tabla td {{ vertical-align: top; overflow-wrap: anywhere; }}
/* Teendők: keskeny ablakban a név olvasható szélességű marad, a táblázat inkább görgethető */
.st-key-te_tabla th:nth-child(2), .st-key-te_tabla td:nth-child(2) {{ min-width: 13rem; }}
table.tabla td.egysoros {{ white-space: nowrap; overflow-wrap: normal; }}
/* az ikon a szöveg első sorához igazodik, mérete a szöveghez illik */
table.tabla .ikon-cella {{ width: 2.2rem; text-align: center; vertical-align: top; }}
table.tabla .ikon {{ font-family: "Material Symbols Rounded"; font-size: 1.15rem; line-height: 1.25rem;
  font-weight: 400; display: inline-block; vertical-align: top; -webkit-font-smoothing: antialiased; }}
/* kijelölhető listák (st.dataframe): a rácsvonalak ugyanazzal a szürkével */
[data-testid="stDataFrame"] {{ --gdg-border-color: {SZURKE_KOZEP}; --gdg-horizontal-border-color: {SZURKE_KOZEP}; }}
[data-testid="stDataFrame"] > div {{ border-radius: .6rem; }}

/* ---- kártyák (keretes tárolók) ---- */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {{ border-radius: .6rem; }}
[data-testid="stExpander"] details {{ border-color: {SZURKE_VILAGOS}; border-radius: .6rem; }}

/* ---- Súgó: a lenyitható részek címe félkövér, a lenyitott szöveg kisebb és vékonyabb ---- */
.st-key-sugo_reszek [data-testid="stExpander"] summary p {{ font-weight: 600; font-size: 1rem; }}
.st-key-sugo_reszek [data-testid="stExpanderDetails"] p, .st-key-sugo_reszek [data-testid="stExpanderDetails"] li {{
  font-size: .875rem; font-weight: 300; line-height: 1.5; }}
.st-key-sugo_reszek [data-testid="stExpanderDetails"] strong {{ font-weight: 600; }}
.st-key-sugo_reszek [data-testid="stExpanderDetails"] h3, .st-key-sugo_reszek [data-testid="stExpanderDetails"] h4 {{
  font-size: .95rem; font-weight: 600; padding: .5rem 0 .2rem 0; }}

/* ---- kódbetűs fájlnevek és útvonalak: kisebb méret ---- */
.stMarkdown code, [data-testid="stCaptionContainer"] code, [data-testid="stAlert"] code {{
  font-size: .78em; color: {SZURKE_SOTET}; background: #F4F5F4; word-break: break-all;
}}

/* ---- táblázat eszköztára: a CSV-letöltés rejtve (ne keletkezzen ellenőrizetlen másolat az ügyféladatokról;
   a teljes nyilvántartás a munkafüzetben van). A keresés és a nagyítás megmarad. ---- */
[data-testid="stElementToolbarButton"]:has(button[aria-label="Download as CSV"]),
[data-testid="stElementToolbarButton"]:has(button[aria-label="Letöltés CSV-ként"]),
button[aria-label="Download as CSV"] {{ display: none !important; }}

/* ---- Teendők: színmagyarázat ---- */
.jelmagyarazat {{ display: flex; gap: 1.25rem; font-size: .8rem; color: {SZURKE_SOTET}; margin: .1rem 0 .25rem 0; }}
.jelmagyarazat span::before {{ content: ""; display: inline-block; width: .8rem; height: .8rem; border-radius: .2rem;
  margin-right: .35rem; vertical-align: -.1rem; background: var(--szin);
  box-shadow: inset 0 0 0 1px var(--keret, transparent); }}

/* ---- eltüntethető tájékoztatások (kék: info, sárga: figyelem), egyforma magassággal ---- */
[class*="st-key-ertes_info_"], [class*="st-key-ertes_figyelem_"] {{
  min-height: 3.25rem; padding: .35rem .5rem .35rem 1rem; border-radius: .5rem; gap: .75rem; }}
[class*="st-key-ertes_info_"] {{ background: #EAF2FF; }}
[class*="st-key-ertes_figyelem_"] {{ background: #FFF6D6; }}
[class*="st-key-ertes_info_"] p, [class*="st-key-ertes_figyelem_"] p {{ margin: 0; font-size: .875rem; line-height: 1.35; }}
[class*="st-key-ertes_info_"] p {{ color: #0B4FA3; }}
[class*="st-key-ertes_figyelem_"] p {{ color: #7A5B00; }}
[class*="st-key-ertes_info_"] [data-testid="stMarkdownContainer"],
[class*="st-key-ertes_figyelem_"] [data-testid="stMarkdownContainer"] {{ margin-bottom: 0; }}
[class*="st-key-ertes_info_"] > div:first-child, [class*="st-key-ertes_figyelem_"] > div:first-child {{ flex: 1 1 auto; }}
[class*="st-key-ertes_ok_"] {{ flex: 0 0 auto; width: auto !important; }}
[class*="st-key-ertes_ok_"] button {{ background: #FFFFFF; }}  /* a többi másodlagos gombbal azonos */
[data-testid="stVerticalBlock"]:has(> [data-testid="stLayoutWrapper"] > [class*="st-key-ertes_"]) {{ gap: .5rem; }}

/* ---- Ellenőrző nézet: a módosító sor ---- */
.st-key-ua_szerk {{ padding: .5rem .9rem; }}
.st-key-ua_szerk p {{ margin: 0; font-size: .875rem; }}
.st-key-ua_szerk [data-testid="stCaptionContainer"] p {{ font-size: .8rem; }}
.st-key-ua_szerk [data-testid="stMarkdownContainer"], .st-key-ua_szerk [data-testid="stCaptionContainer"] {{
  margin-bottom: 0; }}  /* a Streamlit negatív alsó margója miatt a szöveg kilógna a dobozból */

/* ---- Ellenőrző nézet: kattintható sorok a kinyert adatokban ---- */
[class*="st-key-ua_sor_"], [class*="st-key-ua_sorv_"] {{
  position: relative; border-bottom: 1px solid {SZURKE_KOZEP}; padding: .3rem .5rem; gap: 0;
}}
[class*="st-key-ua_sor_"]:hover {{ background: #F2F6FE; }}
[class*="st-key-ua_sorv_"] {{ background: {HALVANYKEK}; box-shadow: inset 3px 0 0 {KEK}; }}
[class*="st-key-ua_sor_"] p, [class*="st-key-ua_sorv_"] p {{ margin: 0; font-size: .875rem; overflow-wrap: anywhere; }}
[class*="st-key-ua_sor_"] [data-testid="stMarkdownContainer"], [class*="st-key-ua_sorv_"] [data-testid="stMarkdownContainer"],
.st-key-ua_fej [data-testid="stMarkdownContainer"] {{ margin-bottom: 0; }}
[class*="st-key-ua_sor_"] > [data-testid="stLayoutWrapper"], [class*="st-key-ua_sorv_"] > [data-testid="stLayoutWrapper"] {{
  pointer-events: none; }}  /* a kattintás a sort fedő gombra jusson */
[class*="st-key-ua_gomb_"] {{ position: absolute !important; inset: 0; z-index: 2; width: 100% !important;
  height: 100% !important; }}
[class*="st-key-ua_gomb_"] [data-testid="stButton"], [class*="st-key-ua_gomb_"] [data-testid="stTooltipHoverTarget"] {{
  width: 100%; height: 100%; }}
[class*="st-key-ua_gomb_"] button {{ width: 100%; height: 100%; min-height: 0; opacity: 0; cursor: pointer; }}
.st-key-ua_fej {{ border-bottom: 1px solid {SZURKE_KOZEP}; padding: 0 !important; gap: 0; background: #F4F5F4; }}
/* táblázatszerű keret: lekerekítve, csak vízszintes elválasztó vonalak */
.st-key-ua_tabla {{ border: 1px solid {SZURKE_KOZEP}; border-radius: .6rem; overflow: hidden; gap: 0; }}
[class*="st-key-ua_sor"], .st-key-ua_fej {{ padding: 0 !important; }}
[class*="st-key-ua_sor"] [data-testid="stHorizontalBlock"], .st-key-ua_fej [data-testid="stHorizontalBlock"] {{ gap: 0; }}
[class*="st-key-ua_sor"] [data-testid="stColumn"], .st-key-ua_fej [data-testid="stColumn"] {{
  padding: .35rem .5rem; align-self: stretch; display: flex; flex-direction: column; justify-content: center; }}
.st-key-ua_fej p {{ margin: 0; font-size: .875rem; font-weight: 600; color: {SZURKE_SOTET}; white-space: nowrap; }}
/* a sor cellái: egyforma betűméret, a felső szélük egy vonalban */
.ua-racs {{ display: grid; align-items: start; font-size: .875rem; line-height: 1.4; color: {SZURKE_SOTET}; }}
.ua-racs > div {{ padding: .4rem .5rem; overflow-wrap: anywhere; }}
.st-key-ua_fej .ua-racs {{ font-weight: 600; white-space: nowrap; }}
.ua-racs .ua-hianyzik {{ color: {SZURKE_KOZEP}; }}
[class*="st-key-ua_sor"] [data-testid="stElementContainer"]:has(.ua-racs) {{ pointer-events: none; }}
.ua-csoport {{ font-size: .875rem; font-weight: 600; color: {KEK}; padding: .6rem .5rem .3rem .5rem;
  border-bottom: 1px solid {SZURKE_KOZEP}; }}
</style>"""

# A Streamlit néhány beépített felirata angol, és beállítással nem fordítható (feltöltő, táblázat-eszköztár,
# naptár). A szkript a képernyőn megjelenő pontos szövegeket cseréli magyarra; ügyféladatot nem olvas és nem küld.
# Streamlit-frissítés után ellenőrizni kell, mert a feliratok változhatnak.
_MAGYARITO = """<script>
(function () {
  if (window.__magyarito) return;
  window.__magyarito = true;
  const SZOVEG = {
    "Upload": "Feltöltés", "Browse files": "Fájlok tallózása",
    "Drag and drop files here": "Húzza ide a fájlokat", "Drag and drop file here": "Húzza ide a fájlt",
    "Search": "Keresés", "Search…": "Keresés…", "Search...": "Keresés…", "Fullscreen": "Teljes képernyő",
    "Close fullscreen": "Kilépés a teljes képernyőből", "Close": "Bezárás", "Download as CSV": "Letöltés CSV-ként",
    "Show/hide columns": "Oszlopok megjelenítése", "Sort ascending": "Rendezés növekvő sorrendbe",
    "Sort descending": "Rendezés csökkenő sorrendbe", "Pin column": "Oszlop rögzítése",
    "Unpin column": "Oszlop rögzítésének feloldása", "Hide column": "Oszlop elrejtése", "Autosize": "Automatikus szélesség",
    "Format": "Formátum", "Press Enter to apply": "Az Enter billentyűvel érvényesíthető",
    "Press Enter to submit form": "Az Enter billentyűvel elküldhető",
    "Press Ctrl+Enter to apply": "A Ctrl+Enter billentyűkkel érvényesíthető",
    "No results": "Nincs találat", "Clear all": "Összes törlése", "Remove": "Eltávolítás",
    "Copy to clipboard": "Másolás a vágólapra", "Running...": "Fut…", "Stop": "Leállítás",
    "Choose an option": "Válasszon", "Choose options": "Válasszon",
    "Mo": "H", "Tu": "K", "We": "Sze", "Th": "Cs", "Fr": "P", "Sa": "Szo", "Su": "V",
  };
  const MINTAK = [
    [/^(Limit )?(\\d+)\\s?MB per file/, (m, l, n) => "Legfeljebb " + n + " MB fájlonként"],
    [/^(January|February|March|April|May|June|July|August|September|October|November|December)( \\d{4})?$/,
     (m, h, ev) => ({January: "január", February: "február", March: "március", April: "április", May: "május",
       June: "június", July: "július", August: "augusztus", September: "szeptember", October: "október",
       November: "november", December: "december"})[h] + (ev || "")],
  ];
  const NAPTAR = '[data-baseweb="calendar"]';
  function szoveg(t, naptarban) {
    const s = t.trim();
    if (!s) return null;
    if (Object.prototype.hasOwnProperty.call(SZOVEG, s) && (s.length > 2 || naptarban)) return t.replace(s, SZOVEG[s]);
    for (const [minta, csere] of MINTAK) {
      if ((minta === MINTAK[1][0]) && !naptarban) continue;
      if (minta.test(s)) return t.replace(s, s.replace(minta, csere));
    }
    return null;
  }
  function attributumok(el) {
    for (const nev of ["aria-label", "title", "placeholder"]) {
      const v = el.getAttribute && el.getAttribute(nev);
      if (v && SZOVEG[v] && SZOVEG[v].length) el.setAttribute(nev, SZOVEG[v]);
    }
  }
  function bejar(gyoker) {
    if (gyoker.nodeType === 3) {
      const p = gyoker.parentElement;
      // a felhasználói tartalom (szövegek, ikonnevek) érintetlen; a feltöltő gombjának felirata kivétel
      if (!p || p.closest("textarea, input, [data-testid='stIconMaterial']")) return;
      if (p.closest("[data-testid='stMarkdownContainer']") && !p.closest("[data-testid='stFileUploaderDropzone']")) return;
      const uj = szoveg(gyoker.nodeValue, !!p.closest(NAPTAR));
      if (uj !== null && uj !== gyoker.nodeValue) gyoker.nodeValue = uj;
      return;
    }
    if (gyoker.nodeType !== 1) return;
    attributumok(gyoker);
    const w = document.createTreeWalker(gyoker, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
    let n;
    while ((n = w.nextNode())) {
      if (n.nodeType === 1) attributumok(n); else bejar(n);
    }
  }
  new MutationObserver((valtozasok) => {
    for (const v of valtozasok) {
      if (v.type === "characterData") bejar(v.target);
      else if (v.type === "attributes") attributumok(v.target);
      else v.addedNodes.forEach(bejar);
    }
  }).observe(document.body, {childList: true, subtree: true, characterData: true, attributes: true,
                              attributeFilter: ["aria-label", "title", "placeholder"]});
  bejar(document.body);
})();
</script>"""
