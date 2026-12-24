# -*- coding: utf-8 -*-
"""
pdf_text.py - vytiahne text zo všetkých PDF v priečinku do .txt súborov, aby sa dali rýchlo prejsť.

Použitie:
    python pdf_text.py <priečinok_s_pdf> <výstupný_priečinok>

Skúša postupne: program pdftotext (zachová rozloženie stĺpcov), knižnice pypdf, pdfplumber, PyMuPDF.
Ak z PDF nevyjde žiadny text (sken, obrázok), vypíše to - taký doklad treba prečítať vizuálne.
Text je len pomôcka: pri tabuľkách sa stĺpce často pomiešajú, sumy preto vždy over pohľadom do PDF.
"""
import glob
import os
import shutil
import subprocess
import sys


def via_pdftotext(pdf):
    exe = shutil.which("pdftotext")
    if not exe:
        return None
    r = subprocess.run([exe, "-layout", "-enc", "UTF-8", pdf, "-"], capture_output=True)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def via_pypdf(pdf):
    try:
        import pypdf
    except ImportError:
        return None
    return "\n\f".join((p.extract_text() or "") for p in pypdf.PdfReader(pdf).pages)


def via_pdfplumber(pdf):
    try:
        import pdfplumber
    except ImportError:
        return None
    with pdfplumber.open(pdf) as doc:
        return "\n\f".join((p.extract_text() or "") for p in doc.pages)


def via_fitz(pdf):
    try:
        import fitz
    except ImportError:
        return None
    with fitz.open(pdf) as doc:
        return "\n\f".join(p.get_text() for p in doc)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    pdfs = sorted(p for p in glob.glob(os.path.join(glob.escape(src), "*")) if p.lower().endswith(".pdf"))
    if not pdfs:
        print("V priečinku %s nie je žiadne PDF" % src)
        return 2
    for pdf in pdfs:
        with open(pdf, "rb") as f:
            start = f.read(1024)
        if b"%PDF-" not in start:
            preview = start[:60].decode("utf-8", "replace").replace("\n", " ").replace("\r", " ")
            print("%-50s NIE JE PDF (%d bajtov, začína: \"%s\") - neprevádzaj, uveď v správe"
                  % (os.path.basename(pdf), os.path.getsize(pdf), preview))
            continue
        text, how = None, None
        for name, fn in (("pdftotext", via_pdftotext), ("pypdf", via_pypdf), ("pdfplumber", via_pdfplumber), ("PyMuPDF", via_fitz)):
            try:
                text = fn(pdf)
            except Exception:
                text = None
            if text and text.strip():
                how = name
                break
        base = os.path.splitext(os.path.basename(pdf))[0]
        if how:
            with open(os.path.join(out, base + ".txt"), "w", encoding="utf-8") as f:
                f.write(text)
            print("%-50s %6d znakov  (%s)" % (os.path.basename(pdf), len(text.strip()), how))
        else:
            print("%-50s BEZ TEXTU - prečítaj PDF vizuálne (sken alebo chýba nástroj na PDF)" % os.path.basename(pdf))
    return 0


if __name__ == "__main__":
    sys.exit(main())
