# Pribalené validačné pravidlá

Tento priečinok používa `scripts/validate_peppol.py`. Presná verzia pravidiel je vo `VERSION.json`.

| Priečinok | Čo to je | Odkiaľ |
|---|---|---|
| `peppol/PEPPOL-EN16931-UBL.xslt` | Pravidlá Peppol BIS Billing 3.0 vrátane národných (aj slovenských `SK-R-…`), skompilované zo Schematronu. **Nie je pribalený** – vytvorí ho `update_peppol_rules.py` | https://github.com/OpenPEPPOL/peppol-bis-invoice-3 (`rules/sch/PEPPOL-EN16931-UBL.sch`) |
| `peppol/CEN-EN16931-UBL.xslt` | Pravidlá normy EN 16931 od CEN TC434 v tej verzii, ktorú vydanie Peppol obsahuje, skompilované zo Schematronu | to isté vydanie Peppol (`rules/sch/CEN-EN16931-UBL.sch`); pôvod https://github.com/ConnectingEurope/eInvoicing-EN16931 |
| `ubl-2.1/` | Schémy UBL 2.1 (verzia `xsdrt`, bez dokumentačných anotácií) pre Invoice a CreditNote | https://docs.oasis-open.org/ubl/os-UBL-2.1/xsdrt/ |

Súbory `.xslt` sa neupravujú ručne. Vyrába ich `scripts/update_peppol_rules.py`: stiahne vydanie Peppol,
kompilátor SchXslt (z Maven Central, `name.dmaus.schxslt:schxslt`) a oba Schematrony preloží do XSLT.

## Aktualizácia

OpenPeppol vydáva pravidlá zhruba dvakrát ročne (jarné a jesenné vydanie). Nové vydanie môže pridať pravidlá
alebo zmeniť varovanie na chybu, preto staré pravidlá môžu hlásiť „OK“ pri faktúre, ktorú sieť už odmietne.

    python scripts/update_peppol_rules.py            # posledné vydanie
    python scripts/update_peppol_rules.py --tag 3.1.0

Potrebuje internet a `pip install saxonche`. `validate_peppol.py` na zastarané pravidlá sám upozorní.

## Čo pravidlá nepokrývajú

- Slovenské pravidlá v Peppol (`SK-R-001` až `SK-R-007`, od vydania 3.1.0) sa týkajú adries pri tuzemskej
  faktúre a opravnej faktúry s kódom 384. Elektronickú adresu so schémou `0245` (DIČ) a ďalšie požiadavky
  Finančnej správy SR nekontrolujú – tie stráži `scripts/check_efaktura.py`.
- Prechod validáciou neznamená, že faktúru prijme prístupový bod alebo Finančná správa (registrácia príjemcu,
  obálka SBDH, oznamovací dokument SK TDD sú mimo tohto skillu).

## Licencie

- **Pravidlá CEN** (`peppol/CEN-EN16931-UBL.xslt`): European Union Public Licence (EUPL) 1.2. Skompilovaný súbor
  je odvodené dielo, preto zostáva pod EUPL 1.2; upozornenie je v jeho hlavičke, text licencie v
  `peppol/LICENSE-EUPL-1.2.txt`, zdroj v https://github.com/OpenPEPPOL/peppol-bis-invoice-3/tree/3.1.0/rules/sch.
- **Pravidlá Peppol** (`peppol/PEPPOL-EN16931-UBL.xslt`): OpenPeppol AISBL ich zverejňuje bez licencie, ktorá by
  dovoľovala ďalšie šírenie (zdrojový Schematron uvádza len, že obchodné termíny EN 16931 sú použité so
  súhlasom CEN). Preto nie sú pribalené a každý si ich stiahne priamo od OpenPeppol cez
  `update_peppol_rules.py`. Vygenerovaný súbor do repozitára ani do `.skill` balíka nepridávaj.
- **Schémy UBL 2.1** (`ubl-2.1/`): © OASIS Open 2013, nezmenené kópie; podmienky šírenia sú v
  `ubl-2.1/NOTICE-OASIS.txt`.
- **SchXslt** (kompilátor, nie je pribalený, sťahuje ho `update_peppol_rules.py`): MIT.
