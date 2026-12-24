# -*- coding: utf-8 -*-
"""
check_efaktura.py - nezávislá kontrola hotových XML e-faktúr (Peppol BIS Billing 3.0 / UBL 2.1).

Použitie:
    python check_efaktura.py <priečinok_s_xml>

Znovu načíta každé XML a overí poradie elementov, povinné údaje, slovenské náležitosti a počtové
pravidlá normy EN 16931 (BR-CO-10 až 17, BR-S-08, R120 ...). Nie je to oficiálny validátor Peppol -
je to poistka, že XML je vnútorne konzistentné. Potrebuje len štandardnú knižnicu Pythonu 3.
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET
from decimal import Decimal as D, ROUND_HALF_UP

CAC = "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}"
CBC = "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}"
ORDER_INV = ["CustomizationID", "ProfileID", "ID", "IssueDate", "DueDate", "InvoiceTypeCode", "Note", "TaxPointDate",
             "DocumentCurrencyCode", "TaxCurrencyCode", "AccountingCost", "BuyerReference", "InvoicePeriod", "OrderReference",
             "BillingReference", "DespatchDocumentReference", "ReceiptDocumentReference", "OriginatorDocumentReference",
             "ContractDocumentReference", "AdditionalDocumentReference", "ProjectReference", "AccountingSupplierParty",
             "AccountingCustomerParty", "PayeeParty", "TaxRepresentativeParty", "Delivery", "PaymentMeans", "PaymentTerms",
             "AllowanceCharge", "TaxTotal", "LegalMonetaryTotal", "InvoiceLine"]
ORDER_CN = ["CustomizationID", "ProfileID", "ID", "IssueDate", "TaxPointDate", "CreditNoteTypeCode", "Note",
            "DocumentCurrencyCode", "TaxCurrencyCode", "AccountingCost", "BuyerReference", "InvoicePeriod", "OrderReference",
            "BillingReference", "DespatchDocumentReference", "ReceiptDocumentReference", "ContractDocumentReference",
            "AdditionalDocumentReference", "OriginatorDocumentReference", "AccountingSupplierParty", "AccountingCustomerParty",
            "PayeeParty", "TaxRepresentativeParty", "Delivery", "PaymentMeans", "PaymentTerms", "AllowanceCharge", "TaxTotal",
            "LegalMonetaryTotal", "CreditNoteLine"]
ORDER_PARTY = ["EndpointID", "PartyIdentification", "PartyName", "PostalAddress", "PartyTaxScheme", "PartyLegalEntity", "Contact"]
NULOVE = ("E", "AE", "K", "G", "O", "Z")


def loc(e):
    return e.tag.split("}")[1]


def iban_ok(s):
    s = s.replace(" ", "").upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{8,30}", s):
        return False
    r = s[4:] + s[:4]
    return int("".join(str(int(c, 36)) for c in r)) % 97 == 1


def cat_key(tc):
    p = tc.findtext(CBC + "Percent")
    return (tc.findtext(CBC + "ID"), D(p) if p is not None else None)


def check(path):
    errs, info = [], []
    root = ET.parse(path).getroot()
    kind = loc(root)
    cn = kind == "CreditNote"
    order = ORDER_CN if cn else ORDER_INV
    try:
        idx = [order.index(loc(c)) for c in root]
        if idx != sorted(idx):
            errs.append("poradie elementov v koreni")
    except ValueError as e:
        errs.append("neznámy element v koreni: %s" % e)
    for p in root.iter(CAC + "Party"):
        i = [ORDER_PARTY.index(loc(c)) for c in p]
        if i != sorted(i):
            errs.append("poradie elementov v Party")

    def g(path_):
        return root.findtext(path_.replace("cbc:", CBC).replace("cac:", CAC))

    cur, taxcur = g("cbc:DocumentCurrencyCode"), g("cbc:TaxCurrencyCode")
    if g("cbc:CustomizationID") != "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0":
        errs.append("CustomizationID")
    if g("cbc:ProfileID") != "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0":
        errs.append("ProfileID")
    sp, cp = "cac:AccountingSupplierParty/cac:Party/", "cac:AccountingCustomerParty/cac:Party/"
    for m in ["cbc:ID", "cbc:IssueDate", "cbc:CreditNoteTypeCode" if cn else "cbc:InvoiceTypeCode", "cbc:DocumentCurrencyCode",
              sp + "cac:PartyLegalEntity/cbc:RegistrationName", cp + "cac:PartyLegalEntity/cbc:RegistrationName",
              sp + "cac:PostalAddress/cac:Country/cbc:IdentificationCode", cp + "cac:PostalAddress/cac:Country/cbc:IdentificationCode"]:
        if not g(m):
            errs.append("chýba " + m)
    if len(root.findall(CBC + "Note")) > 1:
        errs.append("PEPPOL-EN16931-R002: na úrovni dokladu smie byť len jedna poznámka")
    if not (g("cbc:BuyerReference") or g("cac:OrderReference/cbc:ID")):
        errs.append("PEPPOL-EN16931-R003: chýba BuyerReference aj OrderReference")
    for d in root.iter():
        if d.text is not None and not d.text.strip() and len(d) == 0:
            errs.append("prázdny element " + loc(d))
        if loc(d).endswith("Date") and d.text and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d.text):
            errs.append("formát dátumu " + d.text)
        if "currencyID" in d.attrib and d.attrib["currencyID"] not in (cur, taxcur):
            errs.append("mena v " + loc(d))

    # ---- strany a slovenské náležitosti
    for role in ("Supplier", "Customer"):
        ep = root.find(CAC + "Accounting%sParty/%sParty/%sEndpointID" % (role, CAC, CBC))
        if ep is None or not ep.get("schemeID") or not ep.text:
            errs.append("EndpointID (%s) je pre SK povinný" % role)
        elif ep.get("schemeID") == "0245" and not re.fullmatch(r"\d{10}", ep.text):
            errs.append("schéma 0245 = DIČ, 10 číslic: " + ep.text)
    sup = root.find(CAC + "AccountingSupplierParty/" + CAC + "Party")
    ep = sup.find(CBC + "EndpointID")
    vat = sup.findtext(CAC + "PartyTaxScheme/" + CBC + "CompanyID")
    ico = sup.findtext(CAC + "PartyLegalEntity/" + CBC + "CompanyID")
    if not (vat or ico):
        errs.append("BR-CO-26: predávajúci bez IČO aj IČ DPH")
    if ep is not None and ep.get("schemeID") == "0245" and vat and vat.startswith("SK") and vat != "SK" + (ep.text or ""):
        errs.append("DIČ v EndpointID nesedí s IČ DPH")
    if sup.findtext(CAC + "PostalAddress/" + CAC + "Country/" + CBC + "IdentificationCode") == "SK":
        for t in ("StreetName", "CityName", "PostalZone"):
            if not sup.findtext(CAC + "PostalAddress/" + CBC + t):
                errs.append("SK predávajúci: chýba " + t)
    cust = root.find(CAC + "AccountingCustomerParty/" + CAC + "Party")
    if cust.findtext(CAC + "PostalAddress/" + CBC + "StreetName") is None:
        info.append("kupujúci bez adresy")
    for acc in root.iter(CAC + "PayeeFinancialAccount"):
        i = acc.findtext(CBC + "ID") or ""
        if re.match(r"[A-Z]{2}\d{2}", i) and not iban_ok(i):
            errs.append("IBAN má zlý kontrolný súčet: " + i)
    for pm in root.findall(CAC + "PaymentMeans"):
        code = pm.findtext(CBC + "PaymentMeansCode")
        if code in ("30", "58") and pm.find(CAC + "PayeeFinancialAccount") is None:
            errs.append("BR-61: prevod bez čísla účtu")
        if code in ("49", "59") and pm.find(CAC + "PaymentMandate") is None:
            errs.append("PEPPOL-EN16931-R061: inkaso bez mandátu")

    # ---- riadky
    ltag = CAC + ("CreditNoteLine" if cn else "InvoiceLine")
    qtag = CBC + ("CreditedQuantity" if cn else "InvoicedQuantity")
    lsum, groups = D(0), {}
    rows = root.findall(ltag)
    if not rows:
        errs.append("BR-16: žiadny riadok")
    for l in rows:
        n = l.findtext(CBC + "ID")
        q, net = D(l.findtext(qtag)), D(l.findtext(CBC + "LineExtensionAmount"))
        pr = D(l.findtext(CAC + "Price/" + CBC + "PriceAmount"))
        if pr < 0:
            errs.append("BR-27: záporná cena, riadok " + n)
        if abs(net - q * pr) > D("0.02"):
            errs.append("PEPPOL-EN16931-R120 riadok %s: %s vs %s" % (n, net, q * pr))
        if not l.find(qtag).get("unitCode"):
            errs.append("chýba unitCode, riadok " + n)
        if not l.findtext(CAC + "Item/" + CBC + "Name"):
            errs.append("chýba názov položky, riadok " + n)
        k = cat_key(l.find(CAC + "Item/" + CAC + "ClassifiedTaxCategory"))
        groups[k] = groups.get(k, D(0)) + net
        lsum += net
    al = ch = D(0)
    for ac in root.findall(CAC + "AllowanceCharge"):
        a = D(ac.findtext(CBC + "Amount"))
        k = cat_key(ac.find(CAC + "TaxCategory"))
        if not ac.findtext(CBC + "AllowanceChargeReason"):
            errs.append("BR-33/BR-38: zrážka/prirážka bez dôvodu")
        if ac.findtext(CBC + "ChargeIndicator") == "true":
            ch += a
            groups[k] = groups.get(k, D(0)) + a
        else:
            al += a
            groups[k] = groups.get(k, D(0)) - a

    # ---- DPH a súčty
    lm = root.find(CAC + "LegalMonetaryTotal")

    def m(t):
        return D(lm.findtext(CBC + t) or "0")

    tts = root.findall(CAC + "TaxTotal")
    with_sub = [t for t in tts if t.find(CAC + "TaxSubtotal") is not None]
    no_sub = [t for t in tts if t.find(CAC + "TaxSubtotal") is None]
    if len(with_sub) != 1:
        errs.append("PEPPOL-EN16931-R053: práve jeden TaxTotal s rozpisom")
        return kind, cur, None, errs, info
    if bool(taxcur) != (len(no_sub) == 1):
        errs.append("PEPPOL-EN16931-R054/BR-53: TaxCurrencyCode a druhý TaxTotal musia byť spolu")
    tt = with_sub[0]
    vat_total, ssum, seen = D(tt.findtext(CBC + "TaxAmount")), D(0), {}
    for st in tt.findall(CAC + "TaxSubtotal"):
        tc = st.find(CAC + "TaxCategory")
        k = cat_key(tc)
        base, tax = D(st.findtext(CBC + "TaxableAmount")), D(st.findtext(CBC + "TaxAmount"))
        ssum += tax
        seen[k] = base
        calc = (base * (k[1] or 0) / 100).quantize(D("0.01"), rounding=ROUND_HALF_UP)
        if abs(tax - calc) >= 1:
            errs.append("BR-CO-17: DPH %s vs %s" % (tax, calc))
        elif tax != calc:
            info.append("DPH %s, zo základu vychádza %s" % (tax, calc))
        if k[0] in NULOVE and tax != 0:
            errs.append("kategória %s musí mať nulovú daň" % k[0])
        if k[0] in NULOVE and k[0] != "Z" and not (tc.findtext(CBC + "TaxExemptionReason") or tc.findtext(CBC + "TaxExemptionReasonCode")):
            errs.append("kategória %s bez dôvodu oslobodenia" % k[0])
        if k[0] == "O" and k[1] is not None:
            errs.append("BR-O-05: kategória O nesmie mať sadzbu")
    if seen != groups:
        errs.append("základy dane nesedia s riadkami (BR-S-08 a pod.): rozpis %s, riadky %s" % (seen, groups))
    if any(k[0] == "O" for k in seen) and len(seen) > 1:
        errs.append("BR-O-11: kategória O spolu s inými")
    if any(k[0] != "O" for k in seen) and not vat:
        errs.append("predávajúci bez IČ DPH pri zdaniteľných položkách")
    if ssum != vat_total:
        errs.append("BR-CO-14")
    if m("LineExtensionAmount") != lsum:
        errs.append("BR-CO-10")
    if m("AllowanceTotalAmount") != al:
        errs.append("BR-CO-11")
    if m("ChargeTotalAmount") != ch:
        errs.append("BR-CO-12")
    if m("TaxExclusiveAmount") != lsum - al + ch:
        errs.append("BR-CO-13")
    if m("TaxInclusiveAmount") != m("TaxExclusiveAmount") + vat_total:
        errs.append("BR-CO-15")
    if m("PayableAmount") != m("TaxInclusiveAmount") - m("PrepaidAmount") + m("PayableRoundingAmount"):
        errs.append("BR-CO-16")
    due = root.findtext(CAC + "PaymentMeans/" + CBC + "PaymentDueDate") if cn else g("cbc:DueDate")
    if m("PayableAmount") > 0 and not (due or g("cac:PaymentTerms/cbc:Note")):
        errs.append("BR-CO-25: kladná suma na úhradu bez splatnosti a platobných podmienok")
    if cn and root.find(CAC + "BillingReference") is None:
        info.append("dobropis bez odkazu na pôvodnú faktúru")
    totals = (m("TaxExclusiveAmount"), vat_total, m("TaxInclusiveAmount"), m("PayableAmount"))
    return kind, cur, totals, errs, info


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    files = sorted(glob.glob(os.path.join(glob.escape(sys.argv[1]), "*.xml")))
    if not files:
        print("V priečinku %s nie je žiadne *.xml" % sys.argv[1])
        return 2
    bad = 0
    for f in files:
        try:
            kind, cur, t, errs, info = check(f)
        except Exception as e:  # nečitateľné XML je tiež nález
            kind, cur, t, errs, info = "?", "?", None, ["XML sa nedá spracovať: %s" % e], []
        bad += bool(errs)
        sums = "bez DPH %10s  DPH %8s  spolu %10s  na úhradu %10s" % t if t else ""
        print("%-5s  %-44s %-10s %s  %s" % ("CHYBA" if errs else "OK", os.path.basename(f), kind, cur, sums))
        for e in errs:
            print("         ! " + e)
        for i in info:
            print("         - " + i)
    print("\nSkontrolovaných: %d, s chybou: %d" % (len(files), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
