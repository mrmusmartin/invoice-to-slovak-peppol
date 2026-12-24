# -*- coding: utf-8 -*-
"""
build_efaktura.py - z JSON popisov dokladov vyrobí XML e-faktúry (Peppol BIS Billing 3.0 / UBL 2.1)
v štruktúre platnej pre slovenskú e-faktúru.

Použitie:
    python build_efaktura.py <priečinok_s_json> <výstupný_priečinok> [--kupujuci kupujuci.json]

Každý *.json v prvom priečinku opisuje jeden doklad (formát je v SKILL.md). Skript:
  - dopočíta sumy riadkov, základy dane a súčty,
  - porovná ich so sumami z PDF (pole "expect") a pri nezhode doklad odmietne,
  - doplní slovenské náležitosti (EndpointID 0245 = DIČ, schéma IČO 0158, náhradný účastník),
  - zapíše XML s komentárom o zdroji a o všetkom, čo bolo dopočítané alebo doplnené.

Potrebuje len štandardnú knižnicu Pythonu 3.
"""
import argparse
import glob
import json
import os
import re
import sys
from decimal import Decimal as D, ROUND_HALF_UP, InvalidOperation
from xml.sax.saxutils import escape, quoteattr

CUSTOMIZATION_ID = "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0"
PROFILE_ID = "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"
# Kupujúci, ktorý nepodlieha e-fakturácii (napr. fyzická osoba bez DIČ) - SK Solution Architecture v1.2, kap. 5.5
NAHRADNY_UCASTNIK = ("0245", "9970300001")
# EAS schémy pre IČ DPH zahraničných subjektov (overené: CZ, PL; ostatné over v číselníku EAS)
VAT_EAS = {"CZ": "9929", "PL": "9945", "HU": "9910", "AT": "9914", "DE": "9930", "IE": "9935"}
ICO_SCHEME = {"SK": "0158", "CZ": "0154"}
BEZ_SADZBY = ("O",)                       # kategória, pri ktorej sa sadzba neuvádza vôbec
NULOVE = ("E", "AE", "K", "G", "O", "Z")  # kategórie s nulovou daňou
CENT = D("0.01")


class Chyba(Exception):
    pass


def need(cond, msg):
    if not cond:
        raise Chyba(msg)


def dec(x, co):
    try:
        return D(str(x).replace(",", "."))
    except (InvalidOperation, ValueError):
        raise Chyba("'%s' nie je číslo (%s)" % (x, co))


def r2(x):
    return D(x).quantize(CENT, rounding=ROUND_HALF_UP)


def amt(x):
    return "%.2f" % r2(x)


def num(x):
    return format(D(x), "f")


def datum(x, co):
    need(re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(x or "")), "%s: dátum musí byť RRRR-MM-DD, je '%s'" % (co, x))
    return x


# ------------------------------------------------------------------ mini XML builder
def E(tag, *children, **attrs):
    return {"tag": tag, "attrs": {k: v for k, v in attrs.items() if v is not None},
            "text": None, "children": [c for c in children if c is not None]}


def T(tag, value, **attrs):
    if value is None or str(value).strip() == "":
        return None
    return {"tag": tag, "attrs": {k: v for k, v in attrs.items() if v is not None},
            "text": str(value).strip(), "children": []}


def render(node, out, level=0):
    pad = "  " * level
    attrs = "".join(" %s=%s" % (k, quoteattr(v)) for k, v in node["attrs"].items())
    if node["text"] is not None:
        out.append("%s<%s%s>%s</%s>" % (pad, node["tag"], attrs, escape(node["text"]), node["tag"]))
    elif node["children"]:
        out.append("%s<%s%s>" % (pad, node["tag"], attrs))
        for c in node["children"]:
            render(c, out, level + 1)
        out.append("%s</%s>" % (pad, node["tag"]))


# ------------------------------------------------------------------ strany
def address(p):
    return [T("cbc:StreetName", p.get("street")), T("cbc:CityName", p.get("city")),
            T("cbc:PostalZone", p.get("zip")),
            E("cac:Country", T("cbc:IdentificationCode", p.get("country")))]


def endpoint_of(p):
    ep = p.get("endpoint")
    if isinstance(ep, dict):
        return ep.get("scheme"), ep.get("id")
    if isinstance(ep, (list, tuple)) and len(ep) == 2:
        return ep[0], ep[1]
    return None


def resolve_seller(p, notes):
    p = dict(p)
    need(p.get("name"), "predávajúci: chýba názov")
    need(p.get("country"), "predávajúci: chýba kód krajiny")
    ep = endpoint_of(p)
    if not ep:
        vat = str(p.get("vat_id") or "")
        dic = p.get("dic")
        if not dic and vat.startswith("SK"):
            dic = vat[2:]
            notes.append("DIČ predávajúceho (EndpointID) nie je v PDF uvedené, je odvodené z IČ DPH.")
        if dic and (p["country"] == "SK" or vat.startswith("SK")):
            ep = ("0245", dic)
            if p["country"] != "SK":
                notes.append("Predávajúci sídli v zahraničí (%s), ale je registrovaný pre DPH v SR; jeho elektronická adresa je slovenské DIČ (schéma 0245)." % p["country"])
        elif p["country"] == "SK":
            raise Chyba("slovenský predávajúci nemá DIČ ani IČ DPH - EndpointID (schéma 0245) sa nedá určiť")
        elif vat and p["country"] in VAT_EAS:
            ep = (VAT_EAS[p["country"]], vat)
        else:
            raise Chyba("zahraničný predávajúci (%s): uveď 'endpoint': {'scheme','id'} podľa číselníka EAS" % p["country"])
    if ep[0] == "0245":
        need(re.fullmatch(r"\d{10}", str(ep[1])), "DIČ v EndpointID musí mať 10 číslic, je '%s'" % ep[1])
    p["_ep"] = ep
    if p.get("ico") and "ico_scheme" not in p:
        p["ico_scheme"] = ICO_SCHEME.get(p["country"])
    need(p.get("ico") or p.get("vat_id"), "predávajúci musí mať IČO alebo IČ DPH (BR-CO-26)")
    if p["country"] == "SK":
        for k, n in (("street", "ulica"), ("city", "mesto"), ("zip", "PSČ")):
            need(p.get(k), "slovenský predávajúci: chýba %s (zákon o DPH § 74 ods. 1 písm. a)" % n)
    return p


def resolve_buyer(p, override, notes):
    if override:
        p = dict(override)
        notes.append("Kupujúci je prepísaný testovacím subjektom (parameter kupujuci).")
    else:
        p = dict(p or {})
    need(p.get("name"), "kupujúci: chýba meno/názov")
    need(p.get("country"), "kupujúci: chýba kód krajiny (ak nie je v PDF, doplň ho a uveď to v 'comments')")
    ep = endpoint_of(p)
    if not ep:
        if p.get("dic"):
            ep = ("0245", p["dic"])
        elif str(p.get("vat_id", "")).startswith("SK"):
            ep = ("0245", p["vat_id"][2:])
        elif p.get("vat_id") and p["country"] in VAT_EAS:
            ep = (VAT_EAS[p["country"]], p["vat_id"])
        else:
            ep = NAHRADNY_UCASTNIK
            notes.append("Kupujúci nemá DIČ, preto je v EndpointID náhradný účastník 0245:9970300001.")
    if ep[0] == "0245":
        need(re.fullmatch(r"\d{10}", str(ep[1])), "DIČ kupujúceho musí mať 10 číslic, je '%s'" % ep[1])
    p["_ep"] = ep
    if p.get("ico") and "ico_scheme" not in p:
        p["ico_scheme"] = ICO_SCHEME.get(p["country"])
    return p


def party(p):
    ch = [T("cbc:EndpointID", p["_ep"][1], schemeID=p["_ep"][0])]
    if p.get("trading_name"):
        ch.append(E("cac:PartyName", T("cbc:Name", p["trading_name"])))
    ch.append(E("cac:PostalAddress", *address(p)))
    if p.get("vat_id"):
        ch.append(E("cac:PartyTaxScheme", T("cbc:CompanyID", p["vat_id"]),
                    E("cac:TaxScheme", T("cbc:ID", "VAT"))))
    ch.append(E("cac:PartyLegalEntity", T("cbc:RegistrationName", p["name"]),
                T("cbc:CompanyID", p.get("ico"), schemeID=p.get("ico_scheme")),
                T("cbc:CompanyLegalForm", p.get("legal_form"))))
    c = p.get("contact") or {}
    if c.get("name") or c.get("tel") or c.get("email"):
        ch.append(E("cac:Contact", T("cbc:Name", c.get("name")), T("cbc:Telephone", c.get("tel")),
                    T("cbc:ElectronicMail", c.get("email"))))
    return E("cac:Party", *ch)


def tax_category(tag, cat, rate, reason=None):
    return E(tag, T("cbc:ID", cat), None if cat in BEZ_SADZBY else T("cbc:Percent", rate),
             T("cbc:TaxExemptionReason", reason), E("cac:TaxScheme", T("cbc:ID", "VAT")))


def vat_key(item, doc, co):
    cat = item.get("cat", "S")
    if cat in BEZ_SADZBY:
        return (cat, None)
    rate = item.get("rate", "0" if cat in NULOVE else doc.get("rate"))
    need(rate is not None, "%s: chýba sadzba DPH ('rate' na riadku alebo na doklade)" % co)
    return (cat, str(rate))


# ------------------------------------------------------------------ doklad
def build(doc, buyer_override=None):
    notes, warnings = [], []
    kind = doc.get("kind", "Invoice")
    need(kind in ("Invoice", "CreditNote"), "'kind' musí byť Invoice alebo CreditNote")
    credit = kind == "CreditNote"
    cur = doc.get("currency", "EUR")
    need(doc.get("id"), "chýba číslo dokladu ('id')")
    datum(doc.get("issue"), "issue")
    for k in ("due", "tax_point"):
        if doc.get(k):
            datum(doc[k], k)
    need(doc.get("lines"), "doklad nemá žiadny riadok")

    def A(tag, v):
        return T(tag, amt(v), currencyID=cur)

    # ---- riadky
    lines, line_sum, groups = [], D(0), {}
    for i, ln in enumerate(doc["lines"], 1):
        need(ln.get("name"), "riadok %d: chýba názov položky" % i)
        qty, price = dec(ln.get("qty", "1"), "riadok %d qty" % i), dec(ln.get("price"), "riadok %d price" % i)
        need(price >= 0, "riadok %d: cena nesmie byť záporná (BR-27) - zápornú sumu vyjadri záporným množstvom" % i)
        net = r2(qty * price)
        line_sum += net
        key = vat_key(ln, doc, "riadok %d" % i)
        groups[key] = groups.get(key, D(0)) + net
        per = ln.get("period")
        lines.append(E(
            "cac:CreditNoteLine" if credit else "cac:InvoiceLine",
            T("cbc:ID", i),
            T("cbc:Note", ln.get("note")),
            T("cbc:CreditedQuantity" if credit else "cbc:InvoicedQuantity", num(qty), unitCode=ln.get("unit") or "C62"),
            A("cbc:LineExtensionAmount", net),
            E("cac:InvoicePeriod", T("cbc:StartDate", per.get("start")), T("cbc:EndDate", per.get("end"))) if per else None,
            E("cac:Item",
              T("cbc:Description", ln.get("desc")),
              T("cbc:Name", ln["name"]),
              E("cac:SellersItemIdentification", T("cbc:ID", ln.get("code"))) if ln.get("code") else None,
              tax_category("cac:ClassifiedTaxCategory", key[0], key[1])),
            E("cac:Price", T("cbc:PriceAmount", num(price), currencyID=cur)),
        ))

    # ---- zrážky / prirážky na úrovni dokladu
    ac_nodes, allow_sum, charge_sum = [], D(0), D(0)
    for ac in doc.get("allowances", []):
        a = r2(dec(ac.get("amount"), "allowance amount"))
        need(a >= 0, "zrážka/prirážka: suma musí byť kladná, smer určuje 'charge'")
        need(ac.get("reason"), "zrážka/prirážka: chýba dôvod (BR-33/BR-38)")
        key = vat_key(ac, doc, "zrážka/prirážka")
        if ac.get("charge"):
            charge_sum += a
            groups[key] = groups.get(key, D(0)) + a
        else:
            allow_sum += a
            groups[key] = groups.get(key, D(0)) - a
        ac_nodes.append(E("cac:AllowanceCharge",
                          T("cbc:ChargeIndicator", "true" if ac.get("charge") else "false"),
                          T("cbc:AllowanceChargeReason", ac["reason"]),
                          A("cbc:Amount", a),
                          tax_category("cac:TaxCategory", key[0], key[1])))

    # ---- rozdelenie DPH: základ = súčet riadkov, suma dane = hodnota z PDF
    need(not (("O", None) in groups and len(groups) > 1),
         "kategória O sa nesmie kombinovať s inými kategóriami DPH (BR-O-11) - položku mimo predmetu dane daj do E s textom dôvodu")
    vat_in = {}
    for v in doc.get("vat", []):
        vat_in[vat_key(v, doc, "vat")] = v
    subtotals, vat_sum = [], D(0)
    for key in sorted(groups, key=lambda k: (k[0] != "S", k[0], D(k[1] or 0))):
        need(key in vat_in, "v poli 'vat' chýba položka pre kategóriu %s, sadzbu %s" % key)
        base = r2(groups[key])
        tax = r2(dec(vat_in[key].get("tax", "0"), "vat tax"))
        calc = r2(base * D(key[1] or 0) / 100)
        reason = vat_in[key].get("reason")
        if key[0] in NULOVE:
            need(tax == 0, "kategória %s musí mať nulovú daň" % key[0])
            need(reason or key[0] == "Z", "kategória %s: chýba text dôvodu ('reason'), napr. podľa PDF alebo zákona" % key[0])
        need(abs(tax - calc) <= D("0.05"),
             "DPH %s %s %%: v PDF %s, zo základu %s vychádza %s - rozdiel je priveľký, skontroluj riadky" % (key[0], key[1], tax, base, calc))
        if tax != calc:
            warnings.append("DPH %s %s %%: v PDF %s, zo základu %s vychádza %s (rozdiel zo zaokrúhľovania; ponechaná hodnota z PDF)"
                            % (key[0], key[1], tax, base, calc))
        vat_sum += tax
        subtotals.append(E("cac:TaxSubtotal", A("cbc:TaxableAmount", base), A("cbc:TaxAmount", tax),
                           tax_category("cac:TaxCategory", key[0], key[1], reason)))
    extra = [k for k in vat_in if k not in groups]
    need(not extra, "pole 'vat' obsahuje kategóriu/sadzbu %s, ku ktorej nie je žiadny riadok" % (extra,))

    excl = line_sum - allow_sum + charge_sum
    incl = excl + vat_sum
    prepaid = r2(dec(doc.get("prepaid", "0"), "prepaid"))
    rounding = r2(dec(doc.get("rounding", "0"), "rounding"))
    payable = incl - prepaid + rounding

    # ---- kontrola voči sumám z PDF
    exp = doc.get("expect")
    need(isinstance(exp, dict), "chýba 'expect' so sumami z PDF (net, vat, gross, payable)")
    labels = {"net": "základ spolu", "vat": "DPH spolu", "gross": "spolu s DPH", "payable": "na úhradu"}
    for label, got in (("net", excl), ("vat", vat_sum), ("gross", incl), ("payable", payable)):
        need(label in exp, "v 'expect' chýba '%s'" % label)
        need(r2(dec(exp[label], "expect")) == r2(got),
             "%s: v PDF %s, z riadkov vychádza %s" % (labels[label], exp[label], amt(got)))

    # ---- hlavička
    head = [T("cbc:CustomizationID", CUSTOMIZATION_ID), T("cbc:ProfileID", PROFILE_ID),
            T("cbc:ID", doc["id"]), T("cbc:IssueDate", doc["issue"])]
    tpd = doc.get("tax_point") if doc.get("tax_point") != doc["issue"] else None
    # Peppol dovoľuje na úrovni dokladu jedinú poznámku (PEPPOL-EN16931-R002), preto sa texty spájajú do jednej
    doc_notes = doc.get("notes") or []
    if isinstance(doc_notes, str):
        doc_notes = [doc_notes]
    note_nodes = [T("cbc:Note", " | ".join(str(n).strip() for n in doc_notes if str(n).strip()))]
    type_code = str(doc.get("type_code") or ("381" if credit else "380"))
    if credit:
        head += [T("cbc:TaxPointDate", tpd), T("cbc:CreditNoteTypeCode", type_code)] + note_nodes
    else:
        head += [T("cbc:DueDate", doc.get("due")), T("cbc:InvoiceTypeCode", type_code)] + note_nodes
        head += [T("cbc:TaxPointDate", tpd)]
    order = doc.get("order") or {}
    buyer_ref = doc.get("buyer_ref")
    if not buyer_ref and not order.get("id"):
        buyer_ref = "NA"
        notes.append("PDF nemá číslo objednávky ani referenciu kupujúceho, BuyerReference = NA (vyžaduje PEPPOL-EN16931-R003).")
    tax_cur = doc.get("tax_currency")
    head += [T("cbc:DocumentCurrencyCode", cur), T("cbc:TaxCurrencyCode", tax_cur), T("cbc:BuyerReference", buyer_ref)]
    per = doc.get("period")
    if per:
        head.append(E("cac:InvoicePeriod", T("cbc:StartDate", per.get("start")), T("cbc:EndDate", per.get("end"))))
    if order.get("id"):
        head.append(E("cac:OrderReference", T("cbc:ID", order["id"]), T("cbc:SalesOrderID", order.get("sales_order_id"))))
    bref = doc.get("billing_ref") or {}
    if bref.get("id"):
        head.append(E("cac:BillingReference", E("cac:InvoiceDocumentReference",
                                                T("cbc:ID", bref["id"]), T("cbc:IssueDate", bref.get("date")))))
    elif credit:
        warnings.append("Dobropis nemá odkaz na pôvodnú faktúru (billing_ref) - v PDF sa nenašiel.")
    if doc.get("despatch"):
        head.append(E("cac:DespatchDocumentReference", T("cbc:ID", doc["despatch"])))
    if doc.get("contract"):
        head.append(E("cac:ContractDocumentReference", T("cbc:ID", doc["contract"])))
    for ad in doc.get("additional_docs", []):
        head.append(E("cac:AdditionalDocumentReference", T("cbc:ID", ad.get("id")), T("cbc:DocumentDescription", ad.get("desc"))))

    seller = resolve_seller(doc.get("seller") or {}, notes)
    buyer = resolve_buyer(doc.get("buyer"), buyer_override, notes)
    if any(k[0] != "O" for k in groups):
        need(seller.get("vat_id"), "predávajúci nemá IČ DPH, ale doklad má položky s DPH - neplatiteľ DPH patrí do kategórie O")
    head.append(E("cac:AccountingSupplierParty", party(seller)))
    head.append(E("cac:AccountingCustomerParty", party(buyer)))

    dl = doc.get("delivery")
    if dl:
        head.append(E("cac:Delivery", T("cbc:ActualDeliveryDate", dl.get("date")),
                      E("cac:DeliveryLocation", E("cac:Address", *address(dl))) if dl.get("country") else None,
                      E("cac:DeliveryParty", E("cac:PartyName", T("cbc:Name", dl.get("name")))) if dl.get("name") else None))

    for pm in doc.get("payment_means", []):
        need(pm.get("code"), "payment_means: chýba kód spôsobu platby")
        vs = pm.get("vs")
        if vs and not re.fullmatch(r"\d{1,10}", str(vs)):
            warnings.append("Variabilný symbol '%s' nie je číslo do 10 číslic." % vs)
        if str(pm["code"]) in ("49", "59"):
            need(pm.get("mandate"), "inkaso (kód 49/59) vyžaduje 'mandate' (PEPPOL-EN16931-R061)")
        iban = (pm.get("iban") or "").replace(" ", "")
        if str(pm["code"]) in ("30", "58"):
            need(iban, "prevod (kód 30/58) vyžaduje číslo účtu 'iban' (BR-61) - bez účtu použi iný kód platby")
        head.append(E("cac:PaymentMeans",
                      T("cbc:PaymentMeansCode", pm["code"], name=pm.get("name")),
                      T("cbc:PaymentDueDate", doc.get("due")) if credit else None,
                      T("cbc:PaymentID", vs),
                      E("cac:PayeeFinancialAccount", T("cbc:ID", iban), T("cbc:Name", pm.get("account_name")),
                        E("cac:FinancialInstitutionBranch", T("cbc:ID", pm.get("bic"))) if pm.get("bic") else None)
                      if iban else None,
                      E("cac:PaymentMandate", T("cbc:ID", pm.get("mandate"))) if pm.get("mandate") else None))
    if doc.get("payment_terms"):
        head.append(E("cac:PaymentTerms", T("cbc:Note", doc["payment_terms"])))
    has_due = doc.get("due") and (not credit or doc.get("payment_means"))
    need(payable <= 0 or has_due or doc.get("payment_terms"),
         "suma na úhradu je kladná, ale chýba dátum splatnosti aj platobné podmienky (BR-CO-25) - doplň 'payment_terms' textom z PDF"
         + (" (pri dobropise sa 'due' zapíše len spolu s 'payment_means')" if credit else ""))

    head += ac_nodes
    head.append(E("cac:TaxTotal", A("cbc:TaxAmount", vat_sum), *subtotals))
    if tax_cur:
        need(doc.get("tax_currency_vat") is not None, "'tax_currency' vyžaduje aj 'tax_currency_vat' (BR-53)")
        head.append(E("cac:TaxTotal", T("cbc:TaxAmount", amt(dec(doc["tax_currency_vat"], "tax_currency_vat")), currencyID=tax_cur)))
    head.append(E("cac:LegalMonetaryTotal",
                  A("cbc:LineExtensionAmount", line_sum), A("cbc:TaxExclusiveAmount", excl),
                  A("cbc:TaxInclusiveAmount", incl),
                  A("cbc:AllowanceTotalAmount", allow_sum) if allow_sum else None,
                  A("cbc:ChargeTotalAmount", charge_sum) if charge_sum else None,
                  A("cbc:PrepaidAmount", prepaid) if prepaid else None,
                  A("cbc:PayableRoundingAmount", rounding) if rounding else None,
                  A("cbc:PayableAmount", payable)))
    head += lines

    root = E(kind, *head)
    root["attrs"] = {
        "xmlns": "urn:oasis:names:specification:ubl:schema:xsd:%s-2" % kind,
        "xmlns:cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
        "xmlns:cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    }
    out = ['<?xml version="1.0" encoding="UTF-8"?>']
    comment = ["E-faktúra (Peppol BIS Billing 3.0, UBL 2.1) vytvorená z PDF: %s" % doc.get("pdf", "?")]
    comment += list(doc.get("comments", [])) + notes + warnings
    out.append("<!--\n  " + "\n  ".join(str(c).replace("--", "- -") for c in comment) + "\n-->")
    render(root, out)
    summary = {"kind": kind, "cur": cur, "net": amt(excl), "vat": amt(vat_sum), "gross": amt(incl), "payable": amt(payable)}
    return "\n".join(out) + "\n", summary, notes + warnings


def main():
    ap = argparse.ArgumentParser(description="JSON popisy dokladov -> XML e-faktúry (Peppol BIS Billing 3.0, SK)")
    ap.add_argument("data_dir", help="priečinok s *.json")
    ap.add_argument("out_dir", help="kam zapísať *.xml")
    ap.add_argument("--kupujuci", help="JSON s testovacím kupujúcim, ktorým sa prepíše kupujúci vo všetkých dokladoch")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    override = None
    if args.kupujuci:
        with open(args.kupujuci, encoding="utf-8-sig") as f:
            override = json.load(f)
    os.makedirs(args.out_dir, exist_ok=True)
    files = sorted(glob.glob(os.path.join(glob.escape(args.data_dir), "*.json")))
    if not files:
        print("V priečinku %s nie je žiadny *.json" % args.data_dir)
        return 2
    ok = bad = 0
    for path in files:
        base = os.path.splitext(os.path.basename(path))[0]
        try:
            with open(path, encoding="utf-8-sig") as f:
                doc = json.load(f)
            xml, s, msgs = build(doc, override)
            name = doc.get("file") or (os.path.splitext(doc["pdf"])[0] if doc.get("pdf") else base) + ".xml"
            with open(os.path.join(args.out_dir, name), "w", encoding="utf-8", newline="\n") as f:
                f.write(xml)
            ok += 1
            print("OK     %-44s %-10s %s  bez DPH %10s  DPH %8s  spolu %10s  na úhradu %10s"
                  % (name, s["kind"], s["cur"], s["net"], s["vat"], s["gross"], s["payable"]))
            for m in msgs:
                print("         - " + m)
        except (Chyba, KeyError, ValueError) as e:
            bad += 1
            print("CHYBA  %-44s %s" % (os.path.basename(path), e))
    print("\nVytvorené: %d, s chybou: %d, výstup: %s" % (ok, bad, args.out_dir))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
