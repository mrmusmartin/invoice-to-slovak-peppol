# -*- coding: utf-8 -*-
"""Zostaví dist/sk-efaktura-xml-<verzia>.skill na nahratie do claude.ai a ako príloha GitHub Release.

Použitie:  python build_release.py

Verziu berie z .claude-plugin/plugin.json a overí, že sedí s metadata.version v SKILL.md.
Do balíka nepridá vygenerované pravidlá Peppol (licencia nedovoľuje ich šírenie) ani __pycache__.
"""
import json
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.join(ROOT, "skills", "sk-efaktura-xml")
EXCLUDE_FILES = {"PEPPOL-EN16931-UBL.xslt"}
EXCLUDE_DIRS = {"__pycache__"}


def main():
    with open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
        plugin_version = json.load(f)["version"]
    with open(os.path.join(SKILL, "SKILL.md"), encoding="utf-8") as f:
        m = re.search(r'^\s+version:\s*"?([0-9.]+)"?\s*$', f.read().split("---")[1], re.M)
    skill_version = m.group(1) if m else None
    short = ".".join(plugin_version.split(".")[:2]) if plugin_version.endswith(".0") else plugin_version
    if skill_version not in (plugin_version, short):
        print("CHYBA: verzia v plugin.json (%s) nesedí s SKILL.md (%s)." % (plugin_version, skill_version))
        return 1

    out_dir = os.path.join(ROOT, "dist")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "sk-efaktura-xml-%s.skill" % skill_version)
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for base, dirs, files in os.walk(SKILL):
            dirs[:] = sorted(d for d in dirs if d not in EXCLUDE_DIRS)
            for name in sorted(files):
                if name in EXCLUDE_FILES or name.endswith(".pyc"):
                    continue
                path = os.path.join(base, name)
                arc = os.path.join("sk-efaktura-xml", os.path.relpath(path, SKILL)).replace(os.sep, "/")
                z.write(path, arc)
                n += 1
    print("Hotovo: %s (%d súborov, %d kB)" % (os.path.relpath(out, ROOT), n, os.path.getsize(out) // 1024))
    return 0


if __name__ == "__main__":
    sys.exit(main())
