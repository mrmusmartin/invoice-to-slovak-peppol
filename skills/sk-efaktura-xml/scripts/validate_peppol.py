# -*- coding: utf-8 -*-
"""
validate_peppol.py - validácia XML e-faktúr oficiálnymi pravidlami Peppol BIS Billing 3.0.

Použitie:
    python validate_peppol.py <priečinok_s_xml alebo súbor.xml ...> [--json report.json]

Spúšťa tri vrstvy, tie isté, ktoré používajú prístupové body siete Peppol a online validátory:
  1. XSD      - schéma UBL 2.1 od OASIS (štruktúra a poradie elementov),
  2. EN16931  - pravidlá európskej normy od CEN TC434 (kódy BR-...),
  3. Peppol   - pravidlá OpenPeppol vrátane národných, aj slovenských (PEPPOL-EN16931-R..., SK-R-...).

Pravidlá sú pribalené v priečinku rules/ (ich verzia je v rules/VERSION.json) a spúšťajú sa lokálne -
faktúry sa nikam neposielajú. Aktualizuje ich scripts/update_peppol_rules.py.

Potrebuje knižnicu saxonche (vrstvy 2 a 3) a xmlschema (vrstva 1):
    python -m pip install saxonche xmlschema

Pravidlá CEN (EUPL 1.2) a schémy UBL sú pribalené. Pravidlá Peppol pribalené nie sú (OpenPeppol ich
nezverejňuje pod licenciou na ďalšie šírenie); kým ich update_peppol_rules.py nestiahne, vrstva Peppol
sa preskočí a skript na to upozorní.

Návratový kód: 0 = bez chýb (varovania sú dovolené), 1 = aspoň jedna chyba,
               2 = validácia sa nedá spustiť (chýba saxonche alebo všetky pravidlá).
"""
import argparse
import datetime
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = os.path.join(os.path.dirname(HERE), "rules")
SVRL = "{http://purl.oclc.org/dsdl/svrl}"
UBL_NS = {
    "{urn:oasis:names:specification:ubl:schema:xsd:Invoice-2}Invoice": "Invoice",
    "{urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2}CreditNote": "CreditNote",
}
SCH_LAYERS = [("EN16931", "CEN-EN16931-UBL.xslt"), ("Peppol", "PEPPOL-EN16931-UBL.xslt")]
MAX_XSD_ERRORS = 15
MAX_LOCATIONS = 3  # koľko miest vypísať pri pravidle porušenom opakovane
STALE_DAYS = 210  # Peppol vydáva pravidlá zhruba dvakrát ročne (máj, november)


def read_text(path):
    with open(path, "rb") as f:
        data = f.read()
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    return data.decode("utf-8")


def strip_decl(text):
    """Saxon dostáva XML ako text, preto deklarácia kódovania nesmie odporovať skutočnosti."""
    return re.sub(r"^\s*<\?xml[^>]*\?>", "", text, count=1)


def short_loc(loc):
    loc = re.sub(r"Q\{[^}]*\}", "", loc or "")
    loc = re.sub(r"\b[a-zA-Z][\w.-]*:", "", loc)
    return loc.replace("[1]", "")


def clean_msg(text, rule_id):
    text = " ".join((text or "").split())
    if rule_id and text.startswith("[%s]" % rule_id):
        text = text[len(rule_id) + 2:].lstrip("-– ")
    return text


def load_version():
    try:
        with open(os.path.join(RULES, "VERSION.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def rules_label(v):
    if not v:
        return "neznáma verzia (chýba rules/VERSION.json)"
    return "Peppol BIS Billing %s (vydané %s), CEN EN 16931 validácia %s, schéma UBL 2.1" % (
        v.get("peppol_release", "?"), v.get("peppol_published", "?"), v.get("cen_en16931_validation") or "?")


def stale_note(v):
    try:
        published = datetime.date.fromisoformat(v["peppol_published"])
    except (KeyError, ValueError, TypeError):
        return None
    age = (datetime.date.today() - published).days
    if age > STALE_DAYS:
        return ("Pribalené pravidlá sú staré %d dní. Peppol vydáva nové zhruba dvakrát ročne - aktualizuj ich: "
                "python scripts/update_peppol_rules.py" % age)
    return None


class XsdLayer:
    """Schéma UBL 2.1. Bez knižnice xmlschema sa vrstva preskočí."""

    def __init__(self):
        self.schemas = {}
        try:
            import xmlschema
            self.xmlschema = xmlschema
        except ImportError:
            self.xmlschema = None

    @property
    def available(self):
        return self.xmlschema is not None

    def check(self, kind, text):
        if kind not in self.schemas:
            xsd = os.path.join(RULES, "ubl-2.1", "maindoc", "UBL-%s-2.1.xsd" % kind)
            self.schemas[kind] = self.xmlschema.XMLSchema(xsd)
        found = []
        for err in self.schemas[kind].iter_errors(strip_decl(text)):
            reason = " ".join(str(err.reason or err.message or "").split())
            found.append({"layer": "XSD", "severity": "fatal", "id": "XSD",
                          "location": short_loc(err.path or ""), "text": reason})
            if len(found) >= MAX_XSD_ERRORS:
                found.append({"layer": "XSD", "severity": "fatal", "id": "XSD", "location": "",
                              "text": "... ďalšie chyby schémy sú vynechané (zobrazených prvých %d)." % MAX_XSD_ERRORS})
                break
        return found


class SchematronLayers:
    """Skompilované Schematrony CEN a Peppol, spúšťané cez SaxonC-HE."""

    def __init__(self, layer_defs):
        from saxonche import PySaxonProcessor
        self.proc = PySaxonProcessor(license=False)
        xslt = self.proc.new_xslt30_processor()
        self.layers = []
        for name, fname in layer_defs:
            path = os.path.join(RULES, "peppol", fname)
            self.layers.append((name, xslt.compile_stylesheet(stylesheet_text=strip_decl(read_text(path)))))

    def check(self, text):
        node = self.proc.parse_xml(xml_text=strip_decl(text))
        found = []
        for name, exe in self.layers:
            svrl = exe.transform_to_string(xdm_node=node)
            if not svrl:
                raise RuntimeError("vrstva %s nevrátila výsledok" % name)
            root = ET.fromstring(strip_decl(svrl))
            for el in root.iter():
                if el.tag not in (SVRL + "failed-assert", SVRL + "successful-report"):
                    continue
                rule_id = el.get("id") or ""
                flag = (el.get("flag") or "fatal").lower()
                msg = "".join((el.find(SVRL + "text").itertext()) if el.find(SVRL + "text") is not None else [])
                found.append({"layer": name, "severity": "warning" if flag in ("warning", "warn", "info") else "fatal",
                              "id": rule_id, "location": short_loc(el.get("location")), "text": clean_msg(msg, rule_id)})
        return found


def group(findings):
    """Rovnaké pravidlo porušené na viacerých miestach vypíše raz, so zoznamom miest (JSON report má všetko)."""
    grouped = {}
    for x in findings:
        grouped.setdefault((x["severity"], x["layer"], x["id"], x["text"]), []).append(x["location"])
    return [(key, [loc for loc in locs if loc]) for key, locs in grouped.items()]


def collect(paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            files += sorted(glob.glob(os.path.join(glob.escape(p), "*.xml")))
        elif os.path.isfile(p):
            files.append(p)
        else:
            print("Nenašiel som: %s" % p)
    return files


def validate_file(path, xsd, sch):
    """Vráti (status, vrstvy, nálezy). status: OK | VAROVANIE | CHYBA | PRESKOČENÉ."""
    try:
        text = read_text(path)
        root = ET.fromstring(strip_decl(text).encode("utf-8"))
    except (OSError, UnicodeDecodeError, ET.ParseError) as e:
        return "CHYBA", {}, [{"layer": "XML", "severity": "fatal", "id": "XML", "location": "",
                              "text": "Súbor sa nedá načítať ako XML v UTF-8: %s" % e}]
    kind = UBL_NS.get(root.tag)
    if not kind:
        return "PRESKOČENÉ", {}, [{"layer": "XML", "severity": "info", "id": "", "location": "",
                                    "text": "Koreňový element nie je UBL Invoice ani CreditNote."}]
    findings, layers = [], {}
    if xsd.available:
        try:
            f = xsd.check(kind, text)
        except Exception as e:  # chyba knižnice nesmie zhodiť ostatné vrstvy
            f = [{"layer": "XSD", "severity": "fatal", "id": "XSD", "location": "",
                  "text": "Kontrola schémy zlyhala: %s" % e}]
        findings += f
        layers["XSD"] = "chyba" if f else "ok"
    else:
        layers["XSD"] = "preskočené"
    try:
        f = sch.check(text)
    except Exception as e:
        f = [{"layer": "Schematron", "severity": "fatal", "id": "", "location": "",
              "text": "Spustenie pravidiel zlyhalo: %s" % " ".join(str(e).split())}]
    findings += f
    loaded = [n for n, _ in sch.layers]
    for name, _ in SCH_LAYERS:
        if name not in loaded:
            layers[name] = "preskočené"
            continue
        mine = [x for x in f if x["layer"] in (name, "Schematron")]
        layers[name] = ("chyba" if any(x["severity"] == "fatal" for x in mine) else "varovanie" if mine else "ok")
    if any(x["severity"] == "fatal" for x in findings):
        status = "CHYBA"
    elif findings:
        status = "VAROVANIE"
    else:
        status = "OK"
    return status, layers, findings


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Validácia e-faktúr oficiálnymi pravidlami Peppol BIS Billing 3.0.")
    ap.add_argument("paths", nargs="+", help="priečinok s XML alebo jednotlivé XML súbory")
    ap.add_argument("--json", dest="json_out", help="kam zapísať podrobný report vo formáte JSON")
    args = ap.parse_args()

    version = load_version()
    present = [(n, f) for n, f in SCH_LAYERS if os.path.isfile(os.path.join(RULES, "peppol", f))]
    missing = [n for n, f in SCH_LAYERS if (n, f) not in present]
    if not present:
        print("Oficiálna validácia sa nedá spustiť: v skille chýbajú skompilované pravidlá.")
        print("Vytvor ich: python scripts/update_peppol_rules.py")
        return 2
    try:
        sch = SchematronLayers(present)
    except ImportError:
        print("Oficiálna validácia sa nedá spustiť: chýba knižnica saxonche.")
        print("Nainštaluj ju: python -m pip install saxonche xmlschema")
        print("Dovtedy platí len vnútorná kontrola check_efaktura.py - v správe to uveď.")
        return 2
    xsd = XsdLayer()

    files = collect(args.paths)
    if not files:
        print("Nenašiel som žiadne XML súbory.")
        return 1

    report, counts = [], {"OK": 0, "VAROVANIE": 0, "CHYBA": 0, "PRESKOČENÉ": 0}
    for path in files:
        status, layers, findings = validate_file(path, xsd, sch)
        counts[status] += 1
        summary = " · ".join("%s %s" % (k, v) for k, v in layers.items())
        print("%-10s %-44s %s" % (status, os.path.basename(path), summary))
        for (severity, layer, rule_id, msg), locs in group(findings):
            head = "[%s] %s %s" % ({"fatal": "chyba", "warning": "varovanie"}.get(severity, "info"), layer, rule_id)
            where = ", ".join(locs[:MAX_LOCATIONS])
            if len(locs) > MAX_LOCATIONS:
                where += " a %d ďalších miest" % (len(locs) - MAX_LOCATIONS)
            print("    %s%s" % (head.rstrip(), (" @ " + where) if where else ""))
            print("        %s" % msg)
        report.append({"file": os.path.basename(path), "status": status, "layers": layers, "findings": findings})

    print()
    print("Skontrolovaných: %d, bez nálezov: %d, s varovaním: %d, s chybou: %d%s" % (
        len(files) - counts["PRESKOČENÉ"], counts["OK"], counts["VAROVANIE"], counts["CHYBA"],
        (", preskočených: %d" % counts["PRESKOČENÉ"]) if counts["PRESKOČENÉ"] else ""))
    print("Pravidlá: %s" % rules_label(version))
    if not xsd.available:
        print("Poznámka: vrstva XSD je preskočená, chýba knižnica xmlschema (python -m pip install xmlschema).")
    if missing:
        print("POZOR: vrstva %s je preskočená - pravidlá Peppol (aj slovenské SK-R-...) nie sú v skille pribalené, "
              "lebo OpenPeppol ich nezverejňuje pod licenciou, ktorá by dovoľovala ďalšie šírenie. Stiahni ich "
              "priamo od OpenPeppol: python scripts/update_peppol_rules.py (potrebuje internet a saxonche). "
              "Bez nich doklad neprešiel úplnou validáciou - v správe to uveď." % ", ".join(missing))
    note = stale_note(version)
    if note:
        print("Poznámka: %s" % note)

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"rules": version, "xsd_layer": xsd.available, "files": report}, f, ensure_ascii=False, indent=2)
            f.write("\n")
    return 1 if counts["CHYBA"] else 0


if __name__ == "__main__":
    sys.exit(main())
