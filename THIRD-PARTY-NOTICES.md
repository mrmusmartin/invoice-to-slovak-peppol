# Third-party notices

Skripty a texty skillu sú pod licenciou MIT (súbor `LICENSE`). Nasledujúce súbory sú cudzie a majú vlastné
licencie.

| Súbory | Autor | Licencia | Kde je upozornenie |
|---|---|---|---|
| `skills/sk-efaktura-xml/rules/ubl-2.1/**` | OASIS Open (UBL 2.1), vnorené moduly ETSI, W3C, UN/CEFACT | povolenie OASIS na kopírovanie a šírenie nezmenených kópií s upozornením | `rules/ubl-2.1/NOTICE-OASIS.txt` a hlavičky súborov |
| `skills/sk-efaktura-xml/rules/peppol/CEN-EN16931-UBL.xslt` | CEN/TC 434, validačné artefakty EN 16931 (cez vydanie OpenPeppol 3.1.0), skompilované nástrojom SchXslt | EUPL 1.2 | hlavička súboru, `rules/peppol/LICENSE-EUPL-1.2.txt` |

Nepribalené (sťahuje ich `scripts/update_peppol_rules.py` priamo zo zdroja):

| Čo | Zdroj | Prečo nie je pribalené |
|---|---|---|
| Pravidlá Peppol BIS Billing 3.0 (`PEPPOL-EN16931-UBL.sch`) | https://github.com/OpenPEPPOL/peppol-bis-invoice-3 | repozitár nemá licenciu, ktorá by dovoľovala ďalšie šírenie |
| SchXslt 1.10.1 (kompilátor Schematronu) | Maven Central `name.dmaus.schxslt:schxslt`, https://doi.org/10.5281/zenodo.1495494 | netreba ho pribaľovať; licencia MIT |

Zdroje licencií (overené 24. 12. 2026):

- EUPL 1.2 pre pravidlá CEN: https://github.com/ConnectingEurope/eInvoicing-EN16931/blob/master/LICENSE.txt
  a hlavička `rules/sch/CEN-EN16931-UBL.sch` vo vydaní OpenPeppol 3.1.0.
- OASIS Notices: http://docs.oasis-open.org/ubl/os-UBL-2.1/UBL-2.1.html (časť Notices).
- SchXslt MIT: záznam Zenodo 10.5281/zenodo.1495494.
