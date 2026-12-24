## sk-efaktura-xml 1.2

Prvé verejné vydanie skillu pre slovenské e-faktúry v XML (Peppol BIS Billing 3.0 / UBL 2.1).

**Inštalácia do claude.ai:** stiahni `sk-efaktura-xml-1.2.skill` nižšie a nahraj ho v Nastaveniach → Capabilities → Skills.

**Claude Code:** `/plugin marketplace add mrmusmartin/invoice-to-slovak-peppol`, potom `/plugin install sk-efaktura-xml@sk-efaktura-xml`.

Pravidlá Peppol (vrátane slovenských `SK-R-…`) nie sú v balíku, lebo ich licencia nedovoľuje ďalšie šírenie.
Pred prvou validáciou ich stiahne `python scripts/update_peppol_rules.py`. Zoznam zmien je v [CHANGELOG.md](https://github.com/mrmusmartin/invoice-to-slovak-peppol/blob/main/CHANGELOG.md).

Pribalené: schéma UBL 2.1 (OASIS), pravidlá CEN EN 16931 1.3.17 (EUPL 1.2).
