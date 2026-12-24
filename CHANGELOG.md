# Zmeny

## 1.2 – 2026-12-24

Prvé verejné vydanie.

- Skill má číslo verzie (`metadata.version` v `SKILL.md`, `version` v `.claude-plugin/plugin.json`).
- Pravidlá Peppol BIS Billing (`PEPPOL-EN16931-UBL.xslt`) už nie sú pribalené, lebo ich licencia nedovoľuje
  ďalšie šírenie. `scripts/update_peppol_rules.py` ich stiahne priamo od OpenPeppol.
- `validate_peppol.py` funguje aj bez pravidiel Peppol: spustí schému UBL a pravidlá CEN, vrstvu Peppol
  preskočí a upozorní na to (predtým skončil kódom 2).
- `update_peppol_rules.py` prenáša licenčné upozornenie zo Schematronu do skompilovaného XSLT.
- Pribalené pravidlá CEN majú v hlavičke upozornenie EUPL 1.2 a vedľa text licencie; schémy UBL majú
  upozornenie OASIS.
- Príklad názvu súboru v `SKILL.md` nahradený vymysleným.

Pravidlá CEN EN 16931 1.3.17 z vydania Peppol 3.1.0 (2026 November Release), schéma UBL 2.1.
