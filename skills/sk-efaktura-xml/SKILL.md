---
name: sk-efaktura-xml
description: Vytvorí XML e-faktúry v slovenskej štruktúre (Peppol BIS Billing 3.0 / UBL 2.1 – formát povinnej e-faktúry od 1.1.2027) z PDF faktúr, dobropisov a iných daňových dokladov. Použi vždy, keď používateľ nahrá alebo ukáže priečinok či súbory s faktúrami a chce z nich e-faktúry, XML faktúry, „efaktúru“, Peppol alebo UBL súbory, testovacie dáta e-faktúr pre účtovný či fakturačný softvér, alebo sa pýta, ako má slovenská e-faktúra v XML vyzerať – aj keď slová Peppol či UBL nepadnú. Use also for English requests such as converting invoice PDFs into Slovak e-invoice (Peppol BIS / UBL) XML files.
license: MIT (skripty a texty skillu); pribalené pravidlá a schémy majú vlastné licencie, pozri rules/README.md
metadata:
  version: "1.2"
---

# Slovenské e-faktúry (XML) z PDF dokladov

Z priečinka s PDF dokladmi vyrobíš ku každému dokladu jeden XML súbor vo formáte, v akom sa na Slovensku
vymieňajú e-faktúry: **Peppol BIS Billing 3.0 (UBL 2.1)**. Slovensko nemá vlastný formát, len niekoľko záväzných
hodnôt navyše (sú nižšie a skript ich dopĺňa sám) a od vydania Peppol 3.1.0 pár národných pravidiel `SK-R-…`
(úplná adresa oboch strán pri tuzemskej faktúre, odkaz na pôvodnú faktúru pri kóde 384).

Práca je rozdelená zámerne: **ty čítaš doklady a rozhoduješ, čo ktorý údaj znamená**, pribalené skripty robia
všetko mechanické (XML, súčty, slovenské náležitosti, kontroly). Nepíš XML ručne – ľahko sa pomýli poradie
elementov a súčty, a skripty to strážia.

## Kam uložiť výstup

Skill je univerzálny – nepozná žiadny konkrétny počítač ani priečinok. Rozhoduj takto:

1. Ak používateľ povedal, kam chce výstup, ulož ho tam.
2. Inak vytvor podpriečinok `efaktury-xml` priamo v priečinku, kde sú doklady.
3. Ak sa tam zapisovať nedá (súbory sú len nahrané na čítanie), použi pracovný alebo výstupný priečinok
   relácie a výsledok odovzdaj ako ZIP.

Do výstupného priečinka idú XML súbory (názov = názov PDF s príponou `.xml`) a podpriečinok `_data` s JSON
popismi dokladov. JSON si nechaj – dá sa z nich XML kedykoľvek vyrobiť znova, napríklad s iným kupujúcim.
Ak výstupný priečinok už existuje, povedz to a prepíš len súbory s rovnakým menom.

Ak je názov PDF veľmi dlhý (nad približne 80 znakov) alebo plný znakov ako `%20`, daj výstupu kratší názov
poľom `file` (napr. `"file": "dodavatel-0000000000.xml"`) a v správe uveď, ktorému PDF patrí – dlhé cesty
vo Windows zlyhávajú pri kopírovaní.

## Postup

1. **Zisti, s čím pracuješ.** Vypíš súbory v priečinku. Ak používateľ priečinok neuviedol, opýtaj sa naň.
2. **Prečítaj každý doklad.** Najspoľahlivejšie je pozrieť sa na PDF priamo (ako na stránku), lebo pri
   tabuľkách sa v čistom texte stĺpce často pomiešajú. Pri väčšom počte dokladov si najprv vytiahni text:
   `python scripts/pdf_text.py <priečinok> <dočasný priečinok>` – a sumy, pri ktorých si nie si istý
   stĺpcom, over pohľadom do PDF. Doklad bez textu (sken) prečítaj vizuálne.
3. **Roztrieď doklady** podľa tabuľky „Čo sa prevádza“ nižšie. Čo sa neprevádza, vynechaj a uveď v správe.
4. **Ku každému prevádzanému dokladu napíš JSON** do `<výstup>/_data/` s názvom PDF bez prípony
   (`FV-2026-0042.pdf` → `_data/FV-2026-0042.json`; formát je nižšie).
   Ak doklad nie je úplne bežný – dobropis, zľavy, záloha, položka bez DPH, ceny len s DPH, cudzia mena,
   zahraničný dodávateľ, súčty nesedia o cent, na doklade niečo chýba alebo je nejednoznačné – prečítaj si
   najprv `references/specialne-pripady.md`.
5. **Vyrob XML:** `python scripts/build_efaktura.py <výstup>/_data <výstup>`.
   Skript pri každom doklade porovná svoje súčty so sumami z PDF (`expect`). Keď vypíše `CHYBA`, neobchádzaj
   ju úpravou `expect` – znamená, že riadky alebo sadzby v JSON nezodpovedajú dokladu. Vráť sa k PDF, oprav
   JSON a spusti znova.
6. **Skontroluj výsledok:** `python scripts/check_efaktura.py <výstup>` – nezávisle znovu načíta XML a overí
   štruktúru aj počtové pravidlá. Všetko musí byť `OK`.
7. **Validuj oficiálnymi pravidlami:** `python scripts/validate_peppol.py <výstup>` – podrobnosti sú v časti
   „Oficiálna validácia“ nižšie.
8. **Odovzdaj** výstup a napíš správu podľa šablóny na konci.

Skripty potrebujú len Python 3 (žiadne ďalšie knižnice); výnimkou je `validate_peppol.py`, ktorý potrebuje
`saxonche` a `xmlschema`. Cesty k skriptom sú relatívne k priečinku tohto skillu.

## Oficiálna validácia

`validate_peppol.py` spúšťa lokálne (faktúry nikam neposiela) tie isté tri vrstvy ako prístupové body siete
Peppol: schému UBL 2.1 (`XSD`), pravidlá normy EN 16931 od CEN (`BR-…`) a pravidlá Peppol BIS Billing 3.0
vrátane slovenských (`PEPPOL-EN16931-R…`, `SK-R-…`). Schéma UBL a pravidlá CEN sú pribalené v `rules/`, ich
verziu skript vypíše na konci a patrí do záverečnej správy.

**Pravidlá Peppol v skille nie sú** – OpenPeppol ich nezverejňuje pod licenciou, ktorá by dovoľovala ich ďalšie
šírenie. Ak v `rules/peppol/` chýba `PEPPOL-EN16931-UBL.xslt`, spusti pred prvou validáciou raz
`python scripts/update_peppol_rules.py` (potrebuje internet a `saxonche`) – stiahne ich priamo od OpenPeppol.
Ak to nejde, `validate_peppol.py` vrstvu Peppol preskočí a vypíše `POZOR`; vtedy v správe povedz, že XML prešli
schémou UBL a pravidlami CEN, ale nie pravidlami Peppol vrátane slovenských `SK-R-…`.

Čo robiť s výsledkom:

- **`OK`** – doklad prešiel všetkými spustenými vrstvami (ak výpis hlási `Peppol preskočené`, nie všetkými).
- **`CHYBA`** – XML neodovzdávaj ako hotové. Oprav príčinu v JSON a spusti kroky 5 až 7 znova; XML ručne
  neupravuj. Ak sa chyba nedá odstrániť údajmi z dokladu (napr. doklad sám porušuje normu), nechaj ju a
  v správe uveď kód pravidla a čo znamená.
- **`VAROVANIE`** – sieť doklad prijme, ale pravidlo odporúča niečo iné. Uveď to v správe; oprav, ak sa dá.
- **Skript skončí kódom 2 (chýba knižnica):** skús raz `python -m pip install saxonche xmlschema` a validáciu
  zopakuj. Ak inštalácia nejde (prostredie bez internetu alebo bez práv), pokračuj bez nej a v správe povedz,
  že XML prešli len vnútornou kontrolou.
- **Poznámka o starých pravidlách:** spusti `python scripts/update_peppol_rules.py` (potrebuje internet) a
  validáciu zopakuj. Ak to nejde, uveď v správe, akou verziou pravidiel sa validovalo. Viac je v `rules/README.md`.

`check_efaktura.py` spúšťaj vždy, aj keď oficiálna validácia prejde – stráži veci, ktoré pravidlá Peppol
neobsahujú: slovenskú elektronickú adresu (schéma `0245` = DIČ a jej zhodu s IČ DPH) a kontrolný súčet IBAN.

## Čo sa prevádza

| Doklad | Čo s ním |
|---|---|
| Faktúra, „faktúra – daňový doklad“ | `kind: "Invoice"`, kód 380 |
| Dobropis, opravný doklad so zápornou sumou | `kind: "CreditNote"`, kód 381, sumy kladné |
| Ťarchopis | `kind: "Invoice"`, `type_code: "383"` |
| Zjednodušený doklad alebo účtenka, na ktorej je meno kupujúceho | preveď, ale v `comments` aj v správe uveď, že podľa pravidiel FS to e-faktúra nie je |
| Pokladničný blok bez kupujúceho, vstupenka, objednávka, dodací list, zálohová (proforma) faktúra, výpis | neprevádzaj, uveď v správe s dôvodom |
| Poškodený, prázdny alebo zaheslovaný súbor, či súbor s príponou `.pdf`, ktorý PDF nie je | neprevádzaj, v správe povedz, čo súbor v skutočnosti obsahuje |

## Formát JSON

Minimálny príklad bežnej faktúry (údaje sú vymyslené):

```json
{
  "pdf": "FV-2026-0042.pdf",
  "kind": "Invoice",
  "id": "20260042",
  "issue": "2026-03-10",
  "tax_point": "2026-03-08",
  "due": "2026-03-24",
  "rate": "23",
  "order": {"id": "OBJ-118"},
  "seller": {
    "name": "Vzorová firma s.r.o.", "street": "Hlavná 12", "city": "Nitra", "zip": "949 01", "country": "SK",
    "ico": "12345678", "dic": "2012345678", "vat_id": "SK2012345678",
    "legal_form": "Obchodný register Okresného súdu Nitra, oddiel Sro, vložka č. 12345/N",
    "contact": {"name": "Jana Vzorová", "tel": "+421 900 000 000", "email": "fakturacia@vzorovafirma.example"}
  },
  "buyer": {
    "name": "Odberateľ Test s.r.o.", "street": "Dlhá 5", "city": "Trnava", "zip": "917 01", "country": "SK",
    "ico": "87654321", "dic": "2087654321", "vat_id": "SK2087654321"
  },
  "payment_means": [
    {"code": "30", "name": "Prevodom", "vs": "20260042", "iban": "SK3112000000198742637541", "bic": "TATRSKBX"}
  ],
  "lines": [
    {"code": "A-100", "name": "Kancelárska stolička", "qty": "2", "unit": "H87", "price": "49.90"},
    {"name": "Doprava", "qty": "1", "unit": "C62", "price": "4.07"}
  ],
  "vat": [{"cat": "S", "rate": "23", "tax": "23.89"}],
  "expect": {"net": "103.87", "vat": "23.89", "gross": "127.76", "payable": "127.76"},
  "comments": []
}
```

Všetky polia (sumy a množstvá píš ako text s bodkou, dátumy `RRRR-MM-DD`):

| Pole | Význam |
|---|---|
| `pdf` | názov zdrojového PDF; z neho vznikne názov XML |
| `file` | vlastný názov výstupného XML – len keď je názov PDF príliš dlhý alebo nepoužiteľný |
| `kind`, `type_code` | `Invoice` / `CreditNote`; kód typu len ak nie je 380 / 381 |
| `id`, `issue`, `due` | číslo dokladu, dátum vystavenia, splatnosť |
| `tax_point` | dátum dodania / vzniku daňovej povinnosti; ak je rovnaký ako `issue`, skript ho vynechá (tak to chce SK pravidlo) |
| `currency` | mena dokladu, predvolene `EUR` |
| `tax_currency`, `tax_currency_vat` | len ak je DPH na doklade vyčíslená aj v inej mene |
| `rate` | predvolená sadzba DPH pre riadky, ktoré nemajú vlastnú |
| `notes` | texty z dokladu, ktoré majú právny alebo platobný význam a nemajú vlastné pole (konštantný symbol, „prenesenie daňovej povinnosti“, „uhradené“, kurz, upozornenie k platbe). Reklamu, pozdravy a poučenia vynechaj. Skript ich spojí do jedinej poznámky, lebo Peppol viac nedovoľuje |
| `buyer_ref` | referencia kupujúceho: číslo zákazníka, číslo zmluvného účtu a pod. Variabilný symbol sem nedávaj (je to platobný údaj predávajúceho, patrí do `vs`). Ak chýba aj objednávka, skript doplní `NA` |
| `order` | `{"id", "sales_order_id"}` – číslo objednávky |
| `period` | `{"start", "end"}` – fakturačné obdobie celého dokladu. Ak majú položky rôzne obdobia, daj ich do `lines[].period`. Obdobie napísané v názve položky v názve ponechaj |
| `billing_ref` | `{"id", "date"}` – pôvodná faktúra pri dobropise či ťarchopise |
| `despatch`, `contract` | číslo dodacieho listu, číslo zmluvy |
| `additional_docs` | `[{"id", "desc"}]` – iné súvisiace doklady |
| `seller`, `buyer` | `name` (úradný názov alebo meno), `trading_name` (len ak doklad uvádza aj odlišný obchodný názov či značku), `street`, `city`, `zip` (tak, ako sú na doklade), `country` (dvojpísmenový kód), `ico`, `dic`, `vat_id`, `legal_form` (len predávajúci: zápis v registri), `contact{name, tel, email}` (kontaktná osoba alebo „vystavil“, nie podpisujúci konateľ); výnimočne `endpoint{scheme, id}` a `ico_scheme` |
| `delivery` | `date`, a ak je dodacia adresa iná: `name`, `street`, `city`, `zip`, `country` |
| `payment_means` | zoznam: `code` (30 prevod, 58 SEPA prevod, 48 karta, 10 hotovosť, 68 online platobná služba, 49 inkaso + `mandate`), `name` (text z dokladu), `vs`, `iban`, `account_name`, `bic`; viac účtov = viac položiek |
| `payment_terms` | text platobných podmienok |
| `allowances` | zrážky/prirážky na úrovni dokladu: `charge` (true = prirážka), `reason`, `amount` (kladná, bez DPH), `cat`, `rate` |
| `lines` | `name`, `qty`, `price` (jednotková cena **bez DPH**, nezáporná), `unit`, `code`, `desc`, `note`, `cat`, `rate`, `period` |
| `vat` | rozpis DPH z dokladu: `cat`, `rate`, `tax` (suma dane z PDF), `reason` (pri kategóriách bez dane) |
| `prepaid`, `rounding` | už zaplatená suma; zaokrúhlenie sumy na úhradu |
| `expect` | sumy **z rekapitulácie PDF**: `net`, `vat`, `gross`, `payable` |
| `comments` | čo si dopočítal, doplnil alebo vyložil – zapíše sa do komentára v XML |

Jednotky (`unit`): `H87` kus, `C62` služba alebo položka bez jednotky (použije sa aj vtedy, keď `unit` vynecháš),
`KGM` kg, `MTR` m, `MTK` m², `LTR` liter, `HUR` hodina, `DAY` deň, `MON` mesiac, `KWH` kWh, `KMT` km. Jednotku,
ktorá v zozname nie je (napr. „tarifa“, „balenie“), zapíš ako `C62` a pôvodný text uveď v `comments`.

Kategórie DPH (`cat`): `S` bežná sadzba, `E` oslobodené, `AE` prenesenie daňovej povinnosti, `K` dodanie do EÚ,
`G` vývoz, `O` neplatiteľ DPH / mimo predmetu dane. Podrobnosti sú v `references/specialne-pripady.md`.

## Pravidlá, ktoré platia vždy

- **Údaje ber z dokladu, nevymýšľaj ich.** XML má byť vernou štruktúrovanou podobou PDF. Čo na doklade nie je
  (adresa kupujúceho, IČO, účet, spôsob úhrady), do JSON nepíš. Výnimkou je krajina predávajúceho aj
  kupujúceho – je povinná a doklady ju často neuvádzajú, tak ju doplň podľa adresy. Všetko, čo si dopočítal
  alebo vyložil, patrí do `comments`: ten, kto XML testuje, musí vedieť, čo je z dokladu a čo je tvoj výklad.
- **Sadzbu DPH ber z dokladu.** Starší doklad má sadzbu platnú v čase vystavenia (napr. 20 %), nie dnešnú.
- **`expect` opisuj z rekapitulácie dokladu**, nie z vlastného výpočtu. Je to poistka, že si riadky prečítal
  správne. Vlastný výpočet je namieste len tam, kde doklad sumu neuvádza (napr. účtenka len s cenou s DPH).
- **Ceny v riadkoch sú bez DPH a nikdy nie sú záporné.** Zápornú položku (zľava, odpočet) vyjadri záporným
  množstvom pri kladnej cene.
- **Dobropis má sumy kladné** – typ dokladu už hovorí, že ide o vrátenie. Znamienka z PDF teda obráť.
- **Sumu DPH ber z dokladu**, aj keď zo základu vychádza o cent inak. Skript na to upozorní a hodnotu nechá.
- **Kupujúci zostáva taký, aký je na doklade.** Ak nemá DIČ (fyzická osoba), skript dá do jeho elektronickej
  adresy „náhradného účastníka“ `0245:9970300001`. Ak používateľ chce mať všade svoju testovaciu firmu,
  ulož jej údaje do JSON (`name, street, city, zip, country, ico, dic, vat_id`) a pridaj `--kupujuci súbor.json`.

Čo skript dopĺňa sám, takže to do JSON písať netreba: identifikátory špecifikácie (`CustomizationID`,
`ProfileID`), elektronickú adresu slovenských subjektov (schéma `0245` = DIČ; ak DIČ na doklade nie je, odvodí
ho z IČ DPH), schému IČO (`0158`), referenciu `NA` a poradie elementov.

## Záverečná správa

Napíš ju v jazyku používateľa a drž sa tejto osnovy:

1. Jedna veta: koľko dokladov z koľkých je prevedených, kde je výstup a čím XML prešli – oficiálnymi
   pravidlami Peppol (uveď verziu, ktorú vypísal `validate_peppol.py`), alebo len vnútornou kontrolou skriptu,
   ak sa oficiálna validácia nedala spustiť. Chyby a varovania validácie uveď pri konkrétnom doklade.
2. Tabuľka: XML súbor | dodávateľ a typ dokladu | spolu s DPH (a suma na úhradu, ak je iná) | čo je na ňom
   dopočítané alebo vyložené.
3. Neprevedené doklady s dôvodom.
4. Na čo si dať pozor – len ak sa to týka: kupujúci bez DIČ, zahraničné doklady, zjednodušené doklady.

## Čo tento skill nerobí

- Neodosiela faktúry do siete Peppol ani Finančnej správe a nevytvára oznamovací dokument (SK TDD) – to robí
  certifikovaný poskytovateľ („digitálny poštár“).
- Nezaručuje, že faktúru prijme prístupový bod alebo Finančná správa. `validate_peppol.py` spúšťa oficiálne
  pravidlá (schéma UBL, EN 16931, Peppol), ale len v pribalenej verzii a bez toho, čo sa overuje až pri
  doručovaní (registrácia príjemcu v sieti, obálka, oznamovací dokument).
- Pravidlá zodpovedajú stavu z decembra 2026 (pravidlá transpozície FS SR v1.13, architektúra Peppol v1.2).
  Ak používateľ potrebuje istotu pre ostrú prevádzku alebo je odvtedy dlho, over aktuálnu verziu na
  https://www.financnasprava.sk/sk/podnikatelia/dane/dan-z-pridanej-hodnoty/e-faktura a
  https://docs.peppol.eu/poacc/billing/3.0/.
