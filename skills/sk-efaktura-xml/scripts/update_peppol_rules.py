# -*- coding: utf-8 -*-
"""
update_peppol_rules.py - stiahne oficiálne validačné pravidlá Peppol BIS Billing 3.0 a skompiluje ich
do podoby, ktorú spúšťa validate_peppol.py.

Použitie:
    python update_peppol_rules.py              # posledné vydanie
    python update_peppol_rules.py --tag 3.1.0  # konkrétne vydanie

Čo robí:
  1. z GitHubu OpenPeppol/peppol-bis-invoice-3 stiahne vydanie a vyberie z neho
     rules/sch/CEN-EN16931-UBL.sch (pravidlá normy EN 16931 od CEN TC434) a
     rules/sch/PEPPOL-EN16931-UBL.sch (pravidlá Peppol vrátane národných, aj slovenských SK-R-...),
  2. z Maven Central stiahne kompilátor Schematronu SchXslt,
  3. oba Schematrony skompiluje do XSLT (rules/peppol/*.xslt) a zapíše rules/VERSION.json.

Potrebuje pripojenie na internet a knižnicu saxonche (pip install saxonche). Schémy UBL 2.1 (rules/ubl-2.1)
sa nemenia, preto ich neaktualizuje.
"""
import argparse
import datetime
import io
import json
import os
import re
import sys
import tempfile
import urllib.request
import zipfile

REPO = "OpenPEPPOL/peppol-bis-invoice-3"
SCHXSLT_VERSION = "1.10.1"
SCHXSLT_URL = ("https://repo1.maven.org/maven2/name/dmaus/schxslt/schxslt/"
               "{v}/schxslt-{v}.jar").format(v=SCHXSLT_VERSION)
SCH_FILES = ["CEN-EN16931-UBL.sch", "PEPPOL-EN16931-UBL.sch"]


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "sk-efaktura-xml-skill",
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def keep_notice(sch_path, compiled, tag):
    """Kompilácia zahodí komentáre zo Schematronu, a s nimi aj licenčné upozornenie (pri pravidlách CEN
    je to EUPL 1.2, ktorá vyžaduje, aby upozornenie zostalo aj v odvodenom diele). Vráti ho na začiatok XSLT."""
    with open(sch_path, encoding="utf-8-sig") as f:
        head = f.read(4000)
    notices = [c.strip() for c in re.findall(r"<!--(.*?)-->", head, re.S)
               if re.search(r"licen|copyright|permission", c, re.I)]
    notice = ("Skompilované zo Schematronu %s (OpenPeppol peppol-bis-invoice-3, vydanie %s) kompilátorom "
              "SchXslt %s. Pôvodné upozornenie zdrojového súboru:\n\n%s\n\nZdroj: https://github.com/%s/tree/%s/rules/sch"
              % (os.path.basename(sch_path), tag, SCHXSLT_VERSION,
                 "\n\n".join(notices) or "(zdroj neobsahuje licenčné upozornenie)", REPO, tag))
    if any("EUPL" in n for n in notices):
        notice += "\nText licencie: LICENSE-EUPL-1.2.txt v tomto priečinku."
    comment = "<!--\n%s\n-->\n" % notice.replace("--", "- -")
    m = re.match(r"\s*<\?xml[^>]*\?>\s*", compiled)
    cut = m.end() if m else 0
    return compiled[:cut] + comment + compiled[cut:]


def main():
    ap = argparse.ArgumentParser(description="Aktualizuje pribalené pravidlá Peppol BIS Billing 3.0.")
    ap.add_argument("--tag", help="značka vydania na GitHube (predvolene posledné vydanie)")
    args = ap.parse_args()

    try:
        from saxonche import PySaxonProcessor
    except ImportError:
        print("Chýba knižnica saxonche. Nainštaluj ju: python -m pip install saxonche")
        return 2

    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.join(os.path.dirname(here), "rules", "peppol")
    os.makedirs(out_dir, exist_ok=True)

    api = "https://api.github.com/repos/%s/releases/%s" % (REPO, ("tags/" + args.tag) if args.tag else "latest")
    rel = json.loads(fetch(api).decode("utf-8"))
    tag = rel["tag_name"]
    print("Vydanie Peppol: %s (%s), %s" % (tag, rel.get("name") or "", (rel.get("published_at") or "")[:10]))

    with tempfile.TemporaryDirectory() as tmp:
        z = zipfile.ZipFile(io.BytesIO(fetch(rel["zipball_url"])))
        root = z.namelist()[0]
        sch_dir = os.path.join(tmp, "sch")
        os.makedirs(sch_dir)
        for name in SCH_FILES:
            with open(os.path.join(sch_dir, name), "wb") as f:
                f.write(z.read(root + "rules/sch/" + name))
        try:
            readme = z.read(root + "rules/sch/README.md").decode("utf-8", "replace")
        except KeyError:
            readme = ""
        m = re.search(r"version\s+([0-9][0-9.]*[0-9])\s+of the TC434", readme)
        cen_version = m.group(1) if m else None

        jar = zipfile.ZipFile(io.BytesIO(fetch(SCHXSLT_URL)))
        sx_dir = os.path.join(tmp, "schxslt")
        for n in jar.namelist():
            if n.startswith("xslt/2.0/") and not n.endswith("/"):
                p = os.path.join(sx_dir, *n.split("/"))
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "wb") as f:
                    f.write(jar.read(n))
        pipeline = os.path.join(sx_dir, "xslt", "2.0", "pipeline-for-svrl.xsl")

        with PySaxonProcessor(license=False) as proc:
            xslt = proc.new_xslt30_processor()
            compiler = xslt.compile_stylesheet(stylesheet_file=pipeline)
            for name in SCH_FILES:
                src = os.path.join(sch_dir, name)
                compiled = compiler.transform_to_string(source_file=src)
                if not compiled or "<" not in compiled:
                    print("CHYBA: kompilácia %s nevrátila XSLT." % name)
                    return 1
                compiled = keep_notice(src, compiled, tag)
                dst = os.path.join(out_dir, name[:-4] + ".xslt")
                with open(dst, "w", encoding="utf-8", newline="\n") as f:
                    f.write(compiled)
                n_rules = len(re.findall(r"<svrl:failed-assert", compiled))
                print("  %s -> %s (%d pravidiel, %d kB)" % (name, os.path.basename(dst), n_rules, len(compiled) // 1024))

    version = {
        "peppol_release": tag,
        "peppol_release_name": rel.get("name"),
        "peppol_published": (rel.get("published_at") or "")[:10],
        "cen_en16931_validation": cen_version,
        "source": "https://github.com/%s/releases/tag/%s" % (REPO, tag),
        "schxslt": SCHXSLT_VERSION,
        "compiled_on": datetime.date.today().isoformat(),
    }
    with open(os.path.join(os.path.dirname(out_dir), "VERSION.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(version, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("Hotovo. rules/VERSION.json: %s" % json.dumps(version, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
