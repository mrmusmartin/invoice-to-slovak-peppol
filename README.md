# sk-efaktura-xml

**Slovensky** · [English](#english)

Skill pre Claude, ktorý z PDF faktúr, dobropisov a iných daňových dokladov vyrobí **slovenské e-faktúry v XML**
vo formáte **Peppol BIS Billing 3.0 (UBL 2.1)**, teda vo formáte povinnej e-faktúry na Slovensku od 1. 1. 2027.

Claude doklady prečíta a rozhodne, čo ktorý údaj znamená. Pribalené skripty v Pythone urobia všetko mechanické:
poskladajú XML, prepočítajú súčty, doplnia slovenské náležitosti (elektronická adresa `0245` = DIČ, schéma IČO
`0158` …) a výsledok skontrolujú.

**Verzia:** 1.2 · **Pravidlá:** CEN EN 16931 1.3.17, Peppol BIS Billing 3.1.0 (sťahujú sa zvlášť, pozri nižšie)

## Inštalácia

### claude.ai a aplikácia Claude

1. Stiahni `sk-efaktura-xml-1.2.skill` z [posledného vydania](https://github.com/mrmusmartin/invoice-to-slovak-peppol/releases/latest).
2. V Claude otvor **Nastavenia → Capabilities → Skills** a súbor nahraj.

### Claude Code

```
/plugin marketplace add mrmusmartin/invoice-to-slovak-peppol
/plugin install sk-efaktura-xml@sk-efaktura-xml
```

## Použitie

Ukáž Claudovi priečinok s PDF dokladmi a napíš napríklad „sprav mi z týchto faktúr e-faktúry v XML“. Výstup
vznikne v podpriečinku `efaktury-xml`: XML ku každému dokladu a v `_data` ich JSON popisy, z ktorých sa XML dá
kedykoľvek vyrobiť znova.

## Požiadavky

- Python 3 (vytváranie a vnútorná kontrola XML nepotrebujú žiadne ďalšie knižnice).
- Pre oficiálnu validáciu: `python -m pip install saxonche xmlschema`.

## Validácia a pravidlá Peppol

`scripts/validate_peppol.py` spúšťa lokálne (faktúry nikam neposiela) tri vrstvy, rovnaké ako prístupové body
siete Peppol:

| Vrstva | V balíku |
|---|---|
| schéma UBL 2.1 (OASIS) | áno |
| pravidlá normy EN 16931 od CEN (`BR-…`) | áno (EUPL 1.2) |
| pravidlá Peppol BIS Billing vrátane slovenských `SK-R-…` | **nie** |

Pravidlá Peppol OpenPeppol nezverejňuje pod licenciou, ktorá by dovoľovala ich ďalšie šírenie, preto nie sú
súčasťou balíka. Pred prvou validáciou ich raz stiahni priamo od OpenPeppol:

```
python scripts/update_peppol_rules.py
```

Bez nich validácia vrstvu Peppol preskočí a upozorní na to.

## Čo skill nerobí

- Neodosiela faktúry do siete Peppol ani Finančnej správe SR a nevytvára oznamovací dokument. To robí
  certifikovaný poskytovateľ.
- Nezaručuje, že faktúru prijme prístupový bod alebo Finančná správa. Je určený najmä na prípravu testovacích
  dát a prevod dokladov. Pre ostrú prevádzku over aktuálne pravidlá na
  [financnasprava.sk](https://www.financnasprava.sk/sk/podnikatelia/dane/dan-z-pridanej-hodnoty/e-faktura) a
  [docs.peppol.eu](https://docs.peppol.eu/poacc/billing/3.0/).

## Licencia

Skripty a texty skillu: [MIT](LICENSE). Pribalené schémy UBL a pravidlá CEN majú vlastné licencie, pozri
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## English

A Claude skill that turns PDF invoices, credit notes and other tax documents into **Slovak e-invoices in XML**
(**Peppol BIS Billing 3.0 / UBL 2.1**), the format of the mandatory e-invoice in Slovakia from 1 January 2027.

Claude reads the documents and decides what each value means. The bundled Python scripts build the XML,
recalculate the totals, add the Slovak specifics (electronic address scheme `0245` = tax ID, company ID scheme
`0158`) and check the result.

**Language:** the skill instructions and the script messages are in Slovak. You can write to Claude in English;
the skill tells it to write the final report in your language.

**Install in claude.ai or the Claude app:** download `sk-efaktura-xml-1.2.skill` from the
[latest release](https://github.com/mrmusmartin/invoice-to-slovak-peppol/releases/latest) and upload it in
**Settings → Capabilities → Skills**.

**Install in Claude Code:**

```
/plugin marketplace add mrmusmartin/invoice-to-slovak-peppol
/plugin install sk-efaktura-xml@sk-efaktura-xml
```

**Use:** point Claude to a folder with your PDFs and ask, for example, "convert these invoices to Slovak
e-invoice XML". The XML files are saved to an `efaktury-xml` subfolder.

**Requirements:** Python 3. The official validation also needs `python -m pip install saxonche xmlschema`.

**Peppol rules are not bundled**, because OpenPeppol does not publish them under a licence that allows
redistribution. Run this once from the skill folder before the first validation to download them from OpenPeppol:

```
python scripts/update_peppol_rules.py
```

Without them, validation covers only the UBL 2.1 schema and the CEN EN 16931 rules, skips the Peppol layer
(including the Slovak `SK-R-…` rules) and says so.

**Limits:** the skill does not send invoices to the Peppol network or to the Slovak tax authority, and it does not
guarantee that an access point or the authority will accept them.

**Licence:** [MIT](LICENSE) for the scripts and texts; the bundled UBL schemas and CEN rules keep their own
licences, see [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
