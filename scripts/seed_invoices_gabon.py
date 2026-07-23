"""
ERPGabon — Script d'amorçage : crée des factures de vente de démonstration
via l'API REST (SYSCOHADA : marchandises -> 701, services -> 706, TVA 18% -> 443).

Usage :
  export ERPNEXT_URL="https://votre-site.frappe.cloud"
  export ERPNEXT_API_KEY="..." ; export ERPNEXT_API_SECRET="..."
  python scripts/seed_invoices_gabon.py
"""

import os
import sys

import requests

ERPNEXT_URL = os.environ.get("ERPNEXT_URL", "").rstrip("/")
API_KEY = os.environ.get("ERPNEXT_API_KEY", "")
API_SECRET = os.environ.get("ERPNEXT_API_SECRET", "")

COMPANY = "Challenges et Performances Consultants (Démo)"
ABBR = "CPC"
TVA_ACCOUNT = f"443 - Etat TVA facturee - {ABBR}"
COST_CENTER = f"Principal - {ABBR}"
INCOME_GOODS = f"701 - Ventes de marchandises - {ABBR}"
INCOME_SERVICES = f"706 - Services vendus - {ABBR}"

HEADERS = {
    "Authorization": f"token {API_KEY}:{API_SECRET}",
    "Content-Type": "application/json",
}

# (client, [(article, quantité, prix_unitaire_xaf)], appliquer_tva)
INVOICES = [
    ("Hôtel Le Palmier Libreville",
     [("MAT-001", 2, 650000), ("SVC-004", 1, 200000)], True),
    ("Pharmacie de la Grâce",
     [("MAT-005", 1, 120000), ("SVC-003", 1, 150000)], True),
    ("École Les Manguiers",
     [("SVC-006", 2, 100000)], False),
]


def income_account(item_code: str) -> str:
    return INCOME_GOODS if item_code.startswith("MAT-") else INCOME_SERVICES


def api(method, path, **kwargs):
    r = requests.request(method, f"{ERPNEXT_URL}{path}", headers=HEADERS, timeout=30, **kwargs)
    if not r.ok:
        print(f"  ✗ HTTP {r.status_code}: {r.text[:500]}")
        sys.exit(1)
    return r.json()


def main():
    if not all([ERPNEXT_URL, API_KEY, API_SECRET]):
        sys.exit("Variables d'environnement manquantes : ERPNEXT_URL / ERPNEXT_API_KEY / ERPNEXT_API_SECRET")

    me = api("GET", "/api/method/frappe.auth.get_logged_user")
    print(f"Connecté en tant que : {me['message']}\n")

    for customer, items, apply_tva in INVOICES:
        doc = {
            "doctype": "Sales Invoice",
            "company": COMPANY,
            "customer": customer,
            "currency": "XAF",
            "items": [
                {"item_code": code, "qty": qty, "rate": rate,
                 "income_account": income_account(code), "cost_center": COST_CENTER}
                for code, qty, rate in items
            ],
        }
        if apply_tva:
            doc["taxes"] = [{
                "charge_type": "On Net Total",
                "account_head": TVA_ACCOUNT,
                "cost_center": COST_CENTER,
                "description": "TVA 18%",
                "rate": 18,
            }]

        created = api("POST", "/api/resource/Sales Invoice", json=doc)["data"]
        api("PUT", f"/api/resource/Sales Invoice/{created['name']}", json={"docstatus": 1})
        print(f"✓ {created['name']} — {customer} — {created.get('grand_total'):,.0f} XAF (comptabilisée)")

    print("\nTerminé. Vérifier : Accounting → Sales Invoice.")


if __name__ == "__main__":
    main()
