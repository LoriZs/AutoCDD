# AutoCDD – ügyfél-átvilágítási segédprogram

Az AutoCDD (Automated Client Due Diligence) helyben futó, magyar nyelvű Python + Streamlit alkalmazás. Egy kis adótanácsadó cégnél részben automatizálja a pénzmosás elleni törvény (Pmt., 2017. évi LIII. törvény) szerinti ügyfél-átvilágítást és nyilvántartást.

A program szakdolgozati egyéni projektként készült (PPKE ITK, Mesterséges Intelligencia Alkalmazásai szakirányú továbbképzés).

> **Adatbiztonság:** a repository csak kitalált mintaadatokat tartalmaz. A program a saját gépen fut, ügyféladatot nem küld külső szolgáltatásnak.

## Mit tud a program?

| Képernyő | Feladat |
|---|---|
| **Teendők** | Határidők és hiányzó adatok ügyfelenként: felülvizsgálat, okmánylejárat, eltérésjelzés, megőrzési idő |
| **Új átvilágítás** | A cégkivonat és a TTNY-lekérdezés (tényleges tulajdonosi nyilvántartás) PDF-jének beolvasása; az adatok ellenőrzése a forráshely kiemelésével; jóváhagyás; a keretszerződés és az adatlap kitöltése |
| **Kommunikáció** | Outlook-piszkozat a szerződés megküldéséhez és az okmányok bekéréséhez |
| **Beérkezett iratok** | Ellenőrzőlista az ügyfél irataihoz, hiánypótlási emlékeztető |
| **Kockázati besorolás** | Kockázati tényezők és javasolt szint; a döntést a kijelölt vezető hozza |
| **Nyilvántartás** | Ügyféllista és ügyféladatlap, változásnapló |
| **Beállítások, Súgó** | Fájlhelyek és nevek megadása; a folyamat részletes leírása |

A program előkészít, az ember ellenőriz és dönt: az adatok jóváhagyása, a levelek elküldése és a kockázati besorolás mindig emberi lépés. A nyilvántartás egy Excel-munkafüzet, amelyet a program ír és olvas; minden írás előtt biztonsági másolat készül.

## Telepítés és indítás (Windows)

1. **Python:** telepítse a Python 3.14-et a <https://www.python.org/downloads/> oldalról. A telepítő első ablakában jelölje be az „Add python.exe to PATH” lehetőséget. A csomagok legalább 3.11-et kérnek; a program 3.14-gyel lett kipróbálva.
2. **Letöltés:** ezen az oldalon **Code → Download ZIP**, majd csomagolja ki a ZIP-et egy helyi mappába. A programot ne a ZIP-ből indítsa.
3. **Indítás:** kattintson duplán az `Inditas.bat` fájlra.
   - Az első indítás 1–5 perc, és internetkapcsolat kell hozzá: a program létrehozza a saját környezetét (`.venv`), és letölti a szükséges csomagokat.
   - Ha „A Windows megvédte a számítógépet” ablak jelenik meg: „További információ”, majd „Futtatás mégis”.
   - A program a böngészőben nyílik meg: `http://localhost:8501`.
4. **Leállítás:** zárja be a parancsablakot.

### Ha nem indul el

| Jelenség | Teendő |
|---|---|
| „nem talalhato megfelelo Python” | Telepítse a Python 3.14-et az 1. pont szerint, majd indítsa újra a programot. |
| „A program környezete hiányos vagy sérült” | Válaszoljon `i`-vel: a program törli és újra létrehozza a `.venv` mappát. Ebben csak letöltött csomagok vannak. |
| „a csomagok telepítése nem sikerült” | Ellenőrizze az internetkapcsolatot. Céges hálózaton a pypi.org elérése is szükséges. |

Egy régi Pythonra mutató `PYTHONHOME` vagy `PYTHONPATH` környezeti változó nem akadály: az indító a saját futása idejére figyelmen kívül hagyja.

## Kipróbálás mintaadatokkal

1. **Beállítások:** az oldal alján kattintson a „Minta-nyilvántartás használata” gombra. A program a minta másolatával dolgozik, az eredeti nem változik.
2. **Teendők:** megjelennek a kitalált ügyfelek határidői.
3. **Új átvilágítás:** nyissa le a „Kipróbálás minta-PDF-ekkel” részt, vagy húzza be a `tesztadatok/pdf` mappából a `MINTA_cegkivonat_U-0004_Tolgyfa.pdf` és a `MINTA_TTNY_U-0004_Tolgyfa.pdf` fájlt.
4. **Kockázati besorolás:** első használatkor kattintson a „Minta tényezőtáblázat létrehozása” gombra.

A lépéseket a program **Súgó** menüpontja írja le részletesen.

## Saját adatok használata

A Beállítások oldalon adható meg a nyilvántartás, az ügyfélmappák, a szerződésminta, a kockázati tényezők táblázata és a levélszövegek helye. Ezeket a fájlokat a program mappáján kívül érdemes tartani, és **nem szabad nyilvános repositoryba feltölteni**.

- **Szerződésminta:** a repositoryban csak egy rövid, kitalált minta van (`sablonok/minta_keretszerzodes_adatlap.docx`).
- **Kockázati tényezők:** a minta tényezői a NAV típusszabályzatában is szerepelnek, rövidített megfogalmazásban. Éles használat előtt a táblázatot a cég saját szabályzatához kell igazítani; ez Excelben, programozás nélkül elvégezhető.
- **Levélszövegek:** az általános minta a `sablonok/levelek` mappában van.

## A kinyerés pontossága

| Dokumentum | Kitalált minták | Valódi dokumentumok |
|---|---|---|
| TTNY-lekérdezés | 105/105 mező | 120/120 mező (5 irat) |
| Cégkivonat | 206/206 mező | 605/615 mező, 98,4% (7 irat) |

A valódi dokumentumok mérése helyben, kézi pontozással történt; ezek adatai nem szerepelnek a repositoryban. A cégkivonatok közül hatnál az eredmény a hibák egy részének javítása előtti állapotot mutatja, új mérés azóta nem készült.

A mérés a kitalált mintákon megismételhető:

```powershell
.\.venv\Scripts\python.exe -m meres.kinyeres_pontossag
```

Saját PDF méréséhez húzza a fájlt a `Meres_PDF.bat` ikonjára: a PDF mellé Excel-pontozólap készül. A `Szerkezet_PDF.bat` maszkolt leírást készít a PDF felépítéséről a hibakereséshez. Mindkét kimenetet ellenőrizze, mielőtt továbbadja; a pontozólap a PDF adatait is tartalmazza.

## Korlátok

- A program Windowsra készült; a levéltervezeteket Outlookhoz, a nyilvántartást Excelhez készíti.
- A nyilvántartásba egyszerre egy felhasználó írhat.
- Csak szöveges PDF-et olvas, szkennelt iratot nem (nincs OCR).
- Külföldi tag esetén a cégkivonat kézbesítési megbízottját tévesen tagként olvashatja be, ezért az ellenőrző nézetben különösen figyelni kell rá.
- Az eltérésjelzés 5 munkanapos határideje csak a hétvégéket hagyja ki, a munkaszüneti napokat nem.
- A program segédeszköz, nem jogi tanácsadás. A Pmt. szerinti kötelezettségek teljesítéséért a felhasználó felel.

## Fejlesztőknek

A `.venv` környezet az `Inditas.bat` nélkül is létrehozható:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

A tesztek futtatása (az Excelt vagy Wordöt igénylő néhány teszt ezek hiányában kimarad):

```powershell
.\.venv\Scripts\python.exe -m pytest
```

| Mappa / fájl | Tartalom |
|---|---|
| `app.py` | A program belépési pontja (menü) |
| `oldalak/` | A képernyők és a közös megjelenés |
| `atvilagitas/` | Szakmai logika a felülettől függetlenül: PDF-kinyerés, nyilvántartás, határidők, kockázat, dokumentumok, levelek |
| `sablonok/` | Kitalált szerződésminta és általános levélszövegek |
| `szabalyzat/` | A kockázati tényezők mintatáblázatának előállítása |
| `meres/` | A környezet előkészítése, a pontosság és a futási idő mérése |
| `tesztadatok/` | Kitalált minta-PDF-ek és minta-nyilvántartások |
| `tests/` | Automatikus tesztek |
| `sugo.md` | A Súgó szövege |

## A mesterséges intelligencia használata

A program 2026 decemberében a Claude Code fejlesztőeszközzel (Anthropic, Claude Opus 5.5) készült; az indítási hibakezelést és a közzétételi anyagokat a Claude Opus 5.6 készítette. A programkódot az MI írta; a követelményeket, a folyamat kialakítását, a szakmai döntéseket, az ellenőrzést és a valódi dokumentumokon végzett mérést a hallgató végezte.

A kész program nem használ felhős nyelvi modellt: az adatkinyerés szabályalapú.

## Licenc

Copyright © 2026 Lőrincz Zsuzsanna

A program a [GNU Affero General Public License 3.0](LICENSE) feltételei szerint használható, módosítható és terjeszthető, garancia nélkül. A módosított változat továbbadásakor vagy hálózati szolgáltatásként való működtetésekor a forráskódot ugyanilyen licenccel hozzáférhetővé kell tenni.

A licenc választását a PDF-feldolgozáshoz használt [PyMuPDF](https://pymupdf.readthedocs.io/) indokolja, amely szintén AGPL-3.0 (vagy kereskedelmi) licencű. A többi közvetlen függőség (Streamlit, openpyxl, pandas, docxtpl, holidays, pytest) a saját nyílt licence szerint használható.
