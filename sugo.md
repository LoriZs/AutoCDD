<!--
A program Súgója. A „## ” kezdetű címek lenyíló részek lesznek; a sorrend itt a megjelenés sorrendje.
A képernyőkről a Súgó a képernyő nevével egyező részhez visz (pl. „## Teendők”), ezért ezeket a címeket
ne nevezze át. A szöveg Jegyzettömbbel szerkeszthető; a program a következő megnyitáskor már az újat mutatja.
-->

## Röviden a programról

A program az ügyfél-átvilágítás (Pmt.) adminisztratív lépéseit segíti: kiolvassa a cégkivonat és a TTNY-lekérdezés adatait, kitölti a keretszerződést és az adatlapot, levéltervezetet készít, ellenőrzőlistát ad a beérkezett iratokról, és vezeti a nyilvántartást.

**Mit végez a program, és mit az ember?**
- A program **előkészít**: adatot olvas ki, dokumentumot és levéltervezetet készít, számolja a határidőket.
- Az ember **ellenőriz és dönt**: jóváhagyja a kiolvasott adatokat, elküldi a leveleket, ellenőrzi az aláírást és az iratokat, és dönt a kockázati besorolásról.

**Adatbiztonság**
- A program csak ezen a gépen fut. Adatot nem küld külső szolgáltatásnak, és levelet sem küld: a leveleket Outlook-piszkozatként adja, azokat Ön küldi el.
- Minden változás bekerül a nyilvántartás **Változásnapló** lapjára (ki, mikor, mit módosított), és a program minden mentés előtt biztonsági másolatot készít.

**Hol vannak az adatok?**
- **Nyilvántartás:** az Excel-munkafüzet, amelyet a Beállításokban megadott. Minden adat ebben van; a program ezt olvassa és írja.
- **Ügyfélmappák:** a Beállításokban megadott mappában ügyfelenként egy mappa. A program egységes névvel menti ide az iratokat (`Átvilágítás` és `Szerződés` almappa).

## Az átvilágítás menete

| Lépés | Mi történik | Hol a programban |
|---|---|---|
| ① ② | A cégkivonat letöltése az e-cégjegyzékből, a TTNY-lekérdezés a NAV felületén (kézzel) | – |
| ③ | A két PDF beolvasása, az adatok ellenőrzése és jóváhagyása | Új átvilágítás |
| ④ | A keretszerződés és az adatlap elkészítése | Új átvilágítás (újra: Nyilvántartás) |
| ⑤ | Meglévő ügyfélnél a lejárt vagy hamarosan lejáró okmányok | Teendők, Kommunikáció |
| ⑥ | Kockázati besorolás (a kijelölt vezető dönt) | Kockázati besorolás |
| ⑦ | Levéltervezet: szerződés, adatlap, okmánybekérés; a kiküldés rögzítése | Kommunikáció |
| ⑧ | A beérkezett iratok ellenőrzése, „Hiánytalan?”, „Eltérés a TTNY-től?” | Beérkezett iratok |
| ⑨ | Hiány esetén emlékeztető levél | Beérkezett iratok |
| ⑩ ⑪ | Mentés az ügyfélmappába, a nyilvántartás frissítése | automatikusan, minden lépésnél |
| ⑫ | Határidők: felülvizsgálat, okmánylejárat, eltérésjelzés, megőrzés | Teendők |

**Új ügyfél, röviden:** Új átvilágítás → Kockázati besorolás → Kommunikáció → (az ügyfél visszaküldi) → Beérkezett iratok. A Teendők képernyő mutatja, hol tart az ügyfél.

## Teendők

**Mire való?** Egy helyen mutatja, melyik ügyféllel mi a teendő. A program a nyilvántartás adataiból számolja, ugyanazokkal a szabályokkal, mint a munkafüzet képletei. A képernyő csak megjelenít, nem módosít.

**A színek**
- **Piros:** lejárt határidő, hiányzó kötelező adat vagy eltérés (pl. lejárt okmány, hiányzó TTNY-lekérdezés, hiányzó besorolás).
- **Sárga:** 30 napon belül esedékes (pl. felülvizsgálat, okmánylejárat).

A lista elején a piros, utána a sárga sorok állnak.

**Az Állapot oszlop:** *Teendő* (van legalább egy teendő), *Rendben* (nincs teendő), *Megszűnt* (az üzleti kapcsolat megszűnt, és nincs teendő).

**Használat**
- „Szűrés teendő szerint”: csak a kiválasztott teendőket mutatja (pl. csak a lejárt okmányokat).
- „Csak a teendővel érintett ügyfelek”: kikapcsolva minden ügyfél látszik.
- A lista alatt állítható, hány tétel legyen egy oldalon (10, 20, 50), és lapozni lehet.
- „Frissítés”: újraolvassa a nyilvántartást (pl. ha valaki közben az Excelben módosított).
- „Nyilvántartás megnyitása Excelben”: a teljes munkafüzet.

**Tájékoztató jelzés:** ha a kockázati tényezők szabályzata megváltozott, a program jelzi, mely ügyfelek besorolása készült még a korábbi változat szerint. Ez nem teendő, csak tájékoztatás a következő felülvizsgálathoz.

## Új átvilágítás

**Mire való?** Új ügyfél felvétele (vagy meglévő újra-átvilágítása) a cégkivonat és a TTNY-lekérdezés PDF-jéből.

**Lépések**
1. Húzza be a két PDF-et (cégkivonat, TTNY-lekérdezés), majd „Beolvasás”.
2. A program figyelmeztet, ha a cégkivonat vagy a lekérdezés régi, vagy ha a két irat nem ugyanarra a cégre vonatkozik.
3. **Ellenőrző nézet:** bal oldalon a kiolvasott adatok, jobb oldalon a forrás, kiemelve a helyet, ahonnan az adat származik. A hibás adatot javítsa; a javítás bekerül a Változásnaplóba.
4. Jelölje be: „Az adatokat összevetettem a forrással, és helyesek.”, majd „Jóváhagyás és beírás”. Az adatok bekerülnek a nyilvántartásba, a PDF-ek az ügyfélmappába.
5. „Keretszerződés és adatlap elkészítése”: a program kitölti a cég mintáját. A ki nem tölthető mezők sárgák; ezeket az ügyfél tölti ki. Az ügyfél kockázati szintje nem kerül az adatlapra (a III. pontot kézzel kell kitölteni).
6. „Tovább a kiküldéshez (Kommunikáció)”: a levéltervezet.

**Kipróbálás:** a „Kipróbálás minta-PDF-ekkel” részben kitalált adatokkal kipróbálható a folyamat.

## Kommunikáció

**Mire való?** Levéltervezet az ügyfélnek, Outlook-piszkozatként (.eml). A program nem küld levelet.

**A kétféle levél**
- **Keretszerződés és adatlap megküldése:** mellékletként csatolja az elkészült szerződést (Word), és bekéri az okmánymásolatokat.
- **Okmánybekérés:** meglévő ügyfélnél, ha egy okmány lejárt vagy hamarosan lejár.

**Lépések**
1. Válassza ki az ügyfelet. „Csak a levélre váró ügyfelek”: akinek elkészült a szerződése, de a kiküldése még nincs rögzítve, vagy akinek okmánya lejárt, illetve hamarosan lejár.
2. **Kitől kérünk okmánymásolatot?** Előre be van jelölve, akinek nincs érvényes okmánya, vagy 30 napon belül lejár. A jelölés módosítható.
3. Ellenőrizze a címzettet (a Kapcsolattartás lapról), a másolatot (az Admin címe a Beállításokból; törölhető) és a szöveget. A szöveg itt szerkeszthető.
4. „Outlook-piszkozat letöltése (.eml)”: nyissa meg a letöltött fájlt, ellenőrizze az Outlookban, és onnan küldje el.
5. **„Elküldtem – rögzítés a nyilvántartásban”:** csak a tényleges elküldés után. A szerződésnél ettől kerül dátum az „Adatlap kiküldve” mezőbe, és ettől várja a program az aláírt adatlapot (Teendők, Beérkezett iratok).
   - **Meglévő ügyfélnek újra kiküldött szerződés:** az „Adatlap kiküldve” az új dátumot kapja, a korábbi visszaérkezés dátuma megmarad. Amíg a visszaérkezés korábbi a kiküldésnél, a program az új aláírt adatlapot várja: a Teendők között „Aláírt adatlap hiányzik” szerepel, és a régi aláírt példány nem számít „megvan”-nak. Ha a legutóbbi kiküldés után új szerződés készült, a Kommunikáció „a szerződés kiküldésre vár” jelzést mutatja.

**A levelek szövege:** a „Levélszövegek mappájának megnyitása” gombbal elérhető szövegfájlokban, Jegyzettömbbel módosítható. A mappában lévő útmutató leírja, mit lehet benne átírni.

## Beérkezett iratok

**Mire való?** Az ügyféltől visszaérkezett iratok ellenőrzése (⑧) és hiány esetén az emlékeztető (⑨).

**Lépések**
1. Válassza ki az ügyfelet. Alapesetben csak azok látszanak, akiktől az aláírt adatlapot várjuk.
2. **Ellenőrzőlista:** mely irat van meg az ügyfélmappában, kinek az okmánya hiányzik vagy jár le.
3. **Iratok hozzáadása:** húzza be a beérkezett fájlokat, és adja meg a típusukat (okmánynál a személyt, az okmány típusát és érvényességét). A program egységes néven menti őket. A mappában lévő, más néven mentett fájlokat itt lehet besorolni.
4. **Kiemelt közszereplői nyilatkozat:** az aláírt adatlap alapján rögzítse személyenként (igen / nem). Amíg nincs rögzítve, a Teendők között szerepel.
5. **Kinek nem kell okmánymásolat?** Akinél nem szükséges, azt itt jelölje; ő kimarad a bekérésből.
6. **Új személy felvétele:** ha az adatlapon olyan személy szerepel (pl. tényleges tulajdonos), aki a TTNY-ben nem.
7. **Az Admin döntése:** nyissa meg és ellenőrizze az iratokat (aláírás, olvashatóság, az adatok egyezése), majd döntsön: „Hiánytalan?” és „Eltérés a TTNY-től?”. „Rögzítés a nyilvántartásban.”
   - Eltérés esetén a program 5 munkanapos eltérésjelzési határidőt számol, és a Teendők között jelzi.
8. **Ha hiányos:** a program emlékeztető levelet készít a hiányzó iratokról (Outlook-piszkozat); az elküldést itt rögzítse.

## Kockázati besorolás

**Mire való?** Az ügyfél kockázati szintjének megállapítása (alacsony / átlagos / magas) a kockázati tényezők alapján. A döntést a kijelölt vezető hozza.

**Lépések**
1. Válassza ki az ügyfelet. Alapesetben a besorolásra vagy felülvizsgálatra váró ügyfelek látszanak.
2. **Kockázati tényezők:** a program a nyilvántartás adataiból előre bejelöli, amit tud (pl. kiemelt közszereplő, harmadik országbeli személy, szankciós találat). A többit Ön jelöli.
3. **Javasolt szint:** alapesetben átlagos; ha bármely magas kockázati tényező fennáll, magas; ha alacsony kockázatra utaló feltétel teljesül, és nincs magas tényező, alacsony.
4. **Megállapított szint és indoklás:** a kijelölt vezető dönt. Indoklás kötelező az első alacsony vagy magas besorolásnál, a szint változásakor, és ha a döntés eltér a javaslattól.
5. „Besorolás rögzítése a nyilvántartásban”. A következő felülvizsgálat a besorolástól számított 12 hónap.

**A kockázati tényezők táblázata** külön Excel-fájl (a Beállításokban adható meg). A cég szabályzatának változásakor ott módosítható; a régi tényezőt ne törölje, hanem állítsa inaktívra.

## Nyilvántartás

**Mire való?** Az ügyfelek listája és adatlapja.

**A lista**
- Keresés névre, azonosítóra, cégjegyzékszámra vagy adószámra.
- Szűrés **Állapot** (Teendő, Rendben, Megszűnt) és **Kockázati szint** szerint (a „nincs besorolva” a még be nem sorolt ügyfeleket mutatja).
- A lista alatt állítható, hány tétel legyen egy oldalon, és lapozni lehet.
- Kattintson egy ügyfélre az adatlapja megnyitásához.

**Az ügyféladatlap részei:** az ügyfél adatai, a személyek, a Változásnapló, az ügyfélmappa iratai (megnyitás, letöltés), a szerződés és az adatlap újbóli elkészítése, az adatok módosítása (újra-átvilágítás új PDF-ekből).

**A teljes nyilvántartás** a jobb felső „Nyilvántartás megnyitása Excelben” gombbal érhető el: minden lap, minden adat.

## Beállítások

**Mire való?** A program egyszeri beállítása. A mezők mellett a ? jel magyarázatot ad.

- **Az Ön neve:** ez kerül a Változásnaplóba.
- **A nyilvántartás helye:** az Excel-munkafüzet teljes útvonala.
- **Az ügyfélmappák helye:** az a mappa, amelyben ügyfelenként egy mappa van.
- **A cég szerződésmintája:** a Word-fájl, amelyet a program kitölt.
- **A kockázati tényezők táblázata** és **a kijelölt vezető neve.**
- **Az Admin e-mail-címe:** a levéltervezeteken másolatot kap.
- **A levélszövegek mappája.**

## Gyakori kérdések és hibák

**„A nyilvántartás nyitva van” hibaüzenet.** Ha a munkafüzet nyitva van az Excelben (Önnél vagy egy kollégánál), a program nem ír bele, hogy ne vesszen el adat. Zárja be, és próbálja újra.

**Hol vannak a biztonsági másolatok?** A nyilvántartás mappájában, a `Mentések` almappában, dátummal és időponttal a fájlnévben. Hiba esetén a legutóbbi másolat visszamásolható.

**Az Excelben módosítottam, de a program a régit mutatja.** Kattintson a Teendők képernyőn a „Frissítés” gombra.

**Szabad-e az Excelben közvetlenül módosítani?** Igen, de a képletes (a munkafüzet által számolt) oszlopokat ne írja felül. Az Excelben tett módosítás nem kerül a Változásnaplóba; ezt kézzel pótolja, ha szükséges.

**Hogyan módosítható a levelek szövege vagy a kockázati tényezők listája?** A levelek szövege a levélszövegek mappájában (Kommunikáció képernyő, „Levélszövegek mappájának megnyitása”), a kockázati tényezők a tényezőtáblázatban (Kockázati besorolás képernyő, „Tényezőtáblázat megnyitása”).

**Mi történik, ha rossz adatot rögzítettem?** Javítsa az Excelben vagy az adott képernyőn; a korábbi érték a Változásnaplóban és a biztonsági másolatban megmarad.
