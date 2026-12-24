# Zvláštne prípady pri prevode dokladov

Prečítaj si časť, ktorá sa týka dokladu, čo práve spracúvaš. Každé riešenie tu vzniklo na skutočnom doklade,
pri ktorom PDF nesedelo s tým, čo vyžaduje norma EN 16931 / Peppol BIS. Spoločná zásada: zachovaj sumy
z dokladu, rozdiel vyjadri prostriedkami normy a napíš o tom vetu do `comments`.

## Obsah
1. Sumy nesedia o cent
2. Doklad uvádza len ceny s DPH
3. Zľavy a záporné položky
4. Dobropis a ťarchopis
5. Zálohy a vyúčtovacie faktúry
6. Položky bez DPH a osobitné režimy
7. Cudzia mena
8. Zahraničný dodávateľ alebo kupujúci
9. Chýbajúce údaje
10. Platby
11. Kódy pravidiel, ktoré hlásia skripty

## 1. Sumy nesedia o cent

Norma počíta zdola nahor: suma riadku = množstvo × cena, základ dane = súčet riadkov, spolu = základ + DPH.
Veľa fakturačných programov počíta zhora (z ceny s DPH), a tak na doklade vznikajú centové rozdiely.

- **Množstvo × jednotková cena nedáva sumu riadku** (napr. 5 × 1,62 = 8,10, ale na doklade je 8,09):
  uveď jednotkovú cenu presnejšie, `price` = suma riadku ÷ množstvo (tu 1.618). Cena môže mať viac
  desatinných miest, suma riadku sa zaokrúhli na centy.
- **Súčet riadkov sa líši od základu dane v rekapitulácii** (napr. riadky 26,74, základ 26,75): riadky nechaj
  podľa dokladu a rozdiel pridaj do `allowances` ako prirážku (`"charge": true`) alebo zrážku s dôvodom
  „Zaokrúhlenie základu dane“ a rovnakou sadzbou.
- **DPH sa líši o cent od základ × sadzba:** nič neupravuj, do `vat` daj sumu z dokladu. Norma to toleruje.
- **Suma na úhradu je zaokrúhlená** (hotovosť na 5 centov): rozdiel daj do `rounding` (môže byť záporný).

## 2. Doklad uvádza len ceny s DPH

Typické pre faktúry telekomunikačných operátorov a účtenky. Cenu bez DPH každého riadku dopočítaj
(cena s DPH ÷ (1 + sadzba/100), na centy) a skontroluj, že súčet dáva základ z rekapitulácie; ak nie, použi
postup z bodu 1. Ak doklad neuvádza ani základ a DPH (len sumu s DPH a sadzbu), dopočítaj ich a `expect`
vyplň z vlastného výpočtu – v `comments` to uveď.

## 3. Zľavy a záporné položky

- **Zľava ako riadok dokladu:** nechaj ju riadkom so záporným množstvom (`"qty": "-1"`) a kladnou cenou.
  Je to najvernejšie voči PDF.
- **Zľava na celý doklad** uvedená mimo položiek (v súhrne) alebo taká, ktorú doklad uvádza len v cene s DPH:
  daj ju do `allowances` (`"charge": false`), suma bez DPH, dôvod = text z dokladu.
- **Zľava v percentách pri riadku** už započítaná v cene: použi cenu po zľave, zľavu spomeň v `desc`.
- Riadky s nulovou cenou (doprava zadarmo, spôsob platby) pokojne ponechaj – norma ich dovoľuje.

## 4. Dobropis a ťarchopis

- Dobropis je samostatný typ dokumentu (`"kind": "CreditNote"`). Sumy sú **kladné**; ak má doklad vrátený
  tovar so záporným znamienkom, v JSON bude kladný. Riadky, ktoré majú na doklade opačné znamienko než
  ostatné (napr. vrátenie poskytnutej zľavy), budú mať záporné množstvo.
- Číslo a dátum pôvodnej faktúry daj do `billing_ref`. Ak na doklade nie je, skript len upozorní.
- Dátum splatnosti sa pri dobropise zapisuje do platobných údajov, preto ho skript zapíše len vtedy, keď
  je vyplnené `payment_means`. Ak doklad splatnosť ani spôsob vrátenia nemá a suma je kladná, vyplň
  `payment_terms` vetou z dokladu (napr. „Sumu vám vrátime na účet.“).
- Ťarchopis je faktúra s `"type_code": "383"` a s `billing_ref`.

## 5. Zálohy a vyúčtovacie faktúry

- **Zálohová (proforma) faktúra** nie je daňový doklad – neprevádzaj ju.
- **Faktúra k prijatej platbe** (daňový doklad k zálohe): bežná faktúra, `"type_code": "386"`.
- **Vyúčtovacia faktúra, keď k zálohe už existuje daňový doklad:** DPH zo zálohy už bola priznaná, preto ju
  táto faktúra nesmie obsahovať znova. Zálohu odpočítaj záporným riadkom s rovnakou sadzbou
  (`"name": "Odpočet zálohy"`, `"qty": "-1"`, `price` = základ zálohy) a doklad k zálohe uveď
  v `additional_docs`. Základ aj DPH potom vyjdú tak, ako ich doklad uvádza „k uplatneniu“ – často 0,00.
- **Faktúra uhradená vopred bez daňového dokladu k zálohe** (zálohový list, platba kartou v e-shope,
  „NEPLAŤTE, uhradené“): DPH je na tejto faktúre v plnej výške, uhradenú sumu daj do `prepaid`; suma na
  úhradu vyjde 0,00.

## 6. Položky bez DPH a osobitné režimy

Pri týchto kategóriách je `tax` vždy 0 a v `vat` musí byť `reason` – text z dokladu alebo odkaz na zákon.

| Situácia | `cat` | Poznámka |
|---|---|---|
| Oslobodené plnenie (pošta, poistenie, nájom, vzdelávanie...) | `E` | `reason` napr. „Oslobodené od dane podľa § 28 – § 42 zákona o DPH“ alebo text z dokladu |
| Prenesenie daňovej povinnosti (stavebné práce, vybrané tovary) | `AE` | `reason` musí byť „prenesenie daňovej povinnosti“; kupujúci musí mať IČ DPH |
| Dodanie tovaru do iného štátu EÚ | `K` | obe strany s IČ DPH, `delivery` s krajinou určenia |
| Vývoz mimo EÚ | `G` | |
| Predávajúci nie je platiteľ DPH | `O` | **všetky** riadky `O`, `vat_id` predávajúceho nevypĺňaj, `reason` napr. „Nie je platiteľ DPH“ |
| Jedna položka mimo predmetu dane na inak zdaniteľnej faktúre (splátka zariadenia, poštovné preúčtované bez dane) | `E` | kategóriu `O` norma nedovoľuje kombinovať s inými (BR-O-11), preto `E` s textom z dokladu |

Viac sadzieb na jednom doklade (23 %, 19 %, 5 %): každý riadok má vlastnú `rate` a `vat` má jednu položku za
každú sadzbu.

## 7. Cudzia mena

- `currency` = mena dokladu. Všetky sumy sú v nej.
- Ak doklad vyčísľuje DPH aj v inej mene (slovenský platiteľ fakturujúci v cudzej mene ju uvádza v eurách),
  vyplň `tax_currency` a `tax_currency_vat`. Kurz a jeho dátum daj do `notes`.

## 8. Zahraničný dodávateľ alebo kupujúci

Slovenská povinná e-fakturácia sa týka tuzemských dodaní medzi slovenskými podnikateľmi. Zahraničný doklad
sa dá previesť ako bežná Peppol faktúra, ale v `comments` aj v správe uveď, že pod slovenskú povinnosť nespadá.

- Elektronická adresa zahraničného subjektu = jeho IČ DPH so schémou z číselníka EAS. Skript pozná
  CZ (`9929`), PL (`9945`), HU (`9910`), AT (`9914`), DE (`9930`), IE (`9935`); overené sú CZ a PL. Pre inú krajinu vyplň
  `endpoint` ručne podľa https://docs.peppol.eu/poacc/billing/3.0/codelist/eas/.
- **Zahraničná firma registrovaná pre DPH na Slovensku** (sídlo v Írsku, Česku..., ale na doklade
  `IČ DPH: SK40...`): `country` je krajina sídla, `vat_id` slovenské IČ DPH. Skript jej dá elektronickú adresu
  `0245` + slovenské DIČ, lebo to je identifikátor, pod ktorým je vedená v slovenskom systéme.
- IČ DPH píš s predponou krajiny (poľské NIP → `PL` + číslo).
- Schéma IČO sa dopĺňa len pre SK (`0158`) a CZ (`0154`). Česká firma so slovenským IČ DPH má adresu
  prevádzkarne v SR, ale české IČO – vtedy uveď `"ico_scheme": "0154"` ručne.

## 9. Chýbajúce údaje

| Čo chýba | Čo urobiť |
|---|---|
| Adresa kupujúceho | vyplň len `country`, v `comments` uveď, že adresa na doklade nie je. Pri tuzemskej faktúre to oficiálna validácia ohlási varovaním `SK-R-005` až `SK-R-007` – adresu nevymýšľaj, varovanie uveď v správe |
| DIČ slovenského predávajúceho | nič – skript ho odvodí z IČ DPH |
| Dátum vystavenia | použi dátum dodania alebo úhrady a uveď to v `comments` |
| Číslo objednávky aj referencia kupujúceho | nič – skript doplní `NA`; ak je na doklade číslo zákazníka, daj ho do `buyer_ref` (variabilný symbol nie) |
| Dátum splatnosti pri kladnej sume na úhradu | vyplň `payment_terms` textom z dokladu |
| Jednotková cena (len suma riadku, alebo je suma len v súhrne a doklad má jedinú položku) | `qty` podľa dokladu alebo 1, `price` = suma ÷ množstvo |
| Spôsob úhrady | `payment_means` vynechaj; neháď kód |
| Kód krajiny | doplň podľa adresy (aj pri predávajúcom) |
| Nejednoznačný formát dátumu (`11/02/2024` – deň/mesiac alebo mesiac/deň?) | rozhodni podľa jazyka a krajiny dokladu a podľa ostatných dátumov na ňom; výklad uveď v `comments` |

Slovenský predávajúci musí mať ulicu, mesto a PSČ (zákon o DPH § 74) – ak ich doklad nemá, nie je to
prevoditeľná faktúra; uveď ju medzi neprevedenými.

## 10. Platby

- Variabilný symbol patrí do `vs` (najviac 10 číslic). Ak ho doklad uvádza s lomkou či textom, daj tam len
  číselnú časť a celé znenie do `contract` alebo `notes`.
- IBAN píš bez medzier. Starý formát účtu (číslo/kód banky) do `iban` nedávaj, ak IBAN na doklade nie je.
- Prevod (kód 30 alebo 58) vyžaduje číslo účtu. Ak ho doklad nemá, použi iný kód podľa skutočnej platby.
- Dobierka: kód `10` s `name` „Dobierka“. Platobná brána, PayPal a pod.: kód `68`.
- Inkaso (kód 49) vyžaduje číslo mandátu v `mandate`; ak na doklade nie je, použi kód 30 s účtom a inkaso
  spomeň v `notes`.

## 11. Kódy pravidiel, ktoré hlásia skripty

| Kód | Význam |
|---|---|
| BR-27 | jednotková cena nesmie byť záporná |
| BR-33, BR-38 | zrážka/prirážka na úrovni dokladu musí mať dôvod |
| BR-61 | pri prevode musí byť číslo účtu |
| BR-CO-10 | súčet riadkov = „súčet čistých súm riadkov“ |
| BR-CO-13 | základ spolu = riadky − zrážky + prirážky |
| BR-CO-15 | spolu s DPH = základ + DPH |
| BR-CO-16 | na úhradu = spolu − zaplatené + zaokrúhlenie |
| BR-CO-17 | DPH = základ × sadzba (s toleranciou) |
| BR-CO-25 | kladná suma na úhradu potrebuje splatnosť alebo platobné podmienky |
| BR-CO-26 | predávajúci musí mať IČO alebo IČ DPH |
| BR-S-08 | základ dane za sadzbu = súčet riadkov s tou sadzbou |
| BR-O-11 | kategória O sa nekombinuje s inými |
| PEPPOL-EN16931-R003 | musí byť referencia kupujúceho alebo číslo objednávky |
| PEPPOL-EN16931-R053/R054 | jeden rozpis DPH; DPH v druhej mene len spolu s jej kódom |
| PEPPOL-EN16931-R061 | inkaso potrebuje mandát |
| PEPPOL-EN16931-R120 | suma riadku = množstvo × cena |
