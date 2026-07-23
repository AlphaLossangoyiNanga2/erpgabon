"""
ERPGabon — API Connector v0.2.1
POC Kimba Connect « Progiciel de Gestion administrative »
=========================================================
Démarrage :
  pip install fastapi uvicorn requests
  $env:ERPNEXT_URL="https://erpnext-nanga-consulting.z.frappe.cloud"
  $env:ERPNEXT_API_KEY="..." ; $env:ERPNEXT_API_SECRET="..."
  uvicorn erpgabon_connector:app --reload --port 8080

Documentation interactive (Swagger) : http://localhost:8080/docs
"""

import json
import os
from calendar import monthrange
from datetime import date, timedelta
from pathlib import Path

import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

# ── Configuration ─────────────────────────────────────────────────────────
ERPNEXT_URL = os.environ.get("ERPNEXT_URL", "").rstrip("/")
API_KEY = os.environ.get("ERPNEXT_API_KEY", "")
API_SECRET = os.environ.get("ERPNEXT_API_SECRET", "")

COMPANY = "Challenges et Performances Consultants (Démo)"
ABBR = "CPC"
ACCOUNT_CLIENTS = "411 - Clients - CPC"
ACCOUNT_BANQUE = "521 - Banque BGFI - CPC"
ACCOUNT_TVA_COLLECTEE = "443 - Etat TVA facturee - CPC"
ACCOUNT_TVA_DEDUCTIBLE = "445 - Etat TVA recuperable - CPC"
INCOME_ACCOUNTS = [
    "701 - Ventes de marchandises - CPC",
    "706 - Services vendus - CPC",
    "707 - Produits accessoires - CPC",
]
TAUX_TVA_STANDARD = 0.18
MODE_OF_PAYMENT = os.environ.get("AIRTEL_MODE_OF_PAYMENT", "Airtel Money")
ARCHIVE_FILE = Path(__file__).parent / "archive_declarations.json"

HEADERS = {
    "Authorization": f"token {API_KEY}:{API_SECRET}",
    "Content-Type": "application/json",
}

app = FastAPI(
    title="ERPGabon — API Connector",
    version="0.2.1",
    openapi_tags=[
        {"name": "Système"},
        {"name": "DGI — Fiscalité"},
        {"name": "OHADA — Comptabilité"},
        {"name": "Transactions"},
        {"name": "Paiements Mobile Money"},
    ],
)


# ── Utilitaires ───────────────────────────────────────────────────────────
def erp(method: str, path: str, **kwargs):
    r = requests.request(method, f"{ERPNEXT_URL}{path}", headers=HEADERS, timeout=30, **kwargs)
    if not r.ok:
        raise HTTPException(status_code=502, detail=f"Backend {r.status_code}: {r.text[:400]}")
    return r.json()


def bornes_periode(periode: str):
    try:
        year, month = (int(x) for x in periode.split("-"))
        return date(year, month, 1), date(year, month, monthrange(year, month)[1])
    except (ValueError, IndexError):
        raise HTTPException(400, "Format de période invalide. Utilisez AAAA-MM, ex : 2026-07")


def gl_entries(periode: str, comptes: list[str] | None = None, fields=None):
    start, end = bornes_periode(periode)
    filters = [
        ["company", "=", COMPANY],
        ["posting_date", ">=", start.isoformat()],
        ["posting_date", "<=", end.isoformat()],
        ["is_cancelled", "=", 0],
    ]
    if comptes:
        filters.append(["account", "in", comptes])
    return erp(
        "GET",
        "/api/resource/GL Entry",
        params={
            "filters": json.dumps(filters),
            "fields": json.dumps(fields or ["account", "posting_date", "debit", "credit",
                                            "voucher_type", "voucher_no", "against", "remarks"]),
            "limit_page_length": 0,
            "order_by": "posting_date asc",
        },
    )["data"]


def calculer_declaration_tva(periode: str) -> dict:
    """Calcule le brouillon de déclaration de TVA depuis le Grand Livre SYSCOHADA."""
    start, end = bornes_periode(periode)

    rows_443 = gl_entries(periode, [ACCOUNT_TVA_COLLECTEE], ["debit", "credit"])
    rows_445 = gl_entries(periode, [ACCOUNT_TVA_DEDUCTIBLE], ["debit", "credit"])
    rows_ca = gl_entries(periode, INCOME_ACCOUNTS, ["debit", "credit"])

    tva_collectee = sum(r["credit"] - r["debit"] for r in rows_443)
    tva_deductible = sum(r["debit"] - r["credit"] for r in rows_445)
    ca_total = sum(r["credit"] - r["debit"] for r in rows_ca)
    base_taxable_18 = round(tva_collectee / TAUX_TVA_STANDARD) if tva_collectee else 0
    ca_exonere = max(ca_total - base_taxable_18, 0)
    tva_nette = tva_collectee - tva_deductible

    return {
        "declaration": "Déclaration de TVA — brouillon (démonstrateur)",
        "entreprise": COMPANY,
        "nif": "DEMO-NIF-000000",
        "periode": periode,
        "du": start.isoformat(),
        "au": end.isoformat(),
        "chiffre_affaires_total_xaf": ca_total,
        "operations_taxables": {
            "base_taxable_taux_18_xaf": base_taxable_18,
            "tva_collectee_taux_18_xaf": tva_collectee,
            "base_taxable_taux_10_xaf": 0,
            "tva_collectee_taux_10_xaf": 0,
            "base_taxable_taux_5_xaf": 0,
            "tva_collectee_taux_5_xaf": 0,
        },
        "operations_exonerees_xaf": ca_exonere,
        "tva_deductible": {
            "sur_biens_et_services_xaf": tva_deductible,
            "sur_immobilisations_xaf": 0,
            "total_xaf": tva_deductible,
        },
        "credit_tva_anterieur_xaf": 0,
        "tva_nette_a_payer_xaf": max(tva_nette, 0),
        "credit_de_tva_a_reporter_xaf": max(-tva_nette, 0),
        "nombre_ecritures_analysees": len(rows_443) + len(rows_445) + len(rows_ca),
        "source": "Grand Livre ERPGabon — comptes SYSCOHADA 443 / 445 / classe 70",
        "note": "Structure indicative à aligner sur le formulaire officiel DGI (CGI Gabon).",
    }


# ═══════════════════════════ 1. SYSTÈME ═══════════════════════════════════

@app.get("/connexion", tags=["Système"], summary="Connexion / statut du serveur ERPGabon")
def connexion():
    """Vérifie la connexion et l'authentification auprès du serveur ERPGabon."""
    user = erp("GET", "/api/method/frappe.auth.get_logged_user")["message"]
    return {"statut": "ok", "serveur": ERPNEXT_URL, "connecte_en_tant_que": user}


# ═════════════════════════ 2. DGI — FISCALITÉ ═════════════════════════════

@app.get("/dgi/tva-declaration", tags=["DGI — Fiscalité"],
         summary="Générer la déclaration mensuelle de la TVA")
def get_tva_declaration(periode: str = "2026-07"):
    """Calcule automatiquement le brouillon de déclaration mensuelle de TVA
    (format de période : AAAA-MM) à partir des écritures du Grand Livre ERPGabon —
    comptes SYSCOHADA 443 (TVA facturée), 445 (TVA récupérable) et classe 70 (ventes)."""
    return calculer_declaration_tva(periode)


class DemandeTeledeclaration(BaseModel):
    periode: str = Field(..., description="Période à déclarer (AAAA-MM)", examples=["2026-07"])


@app.post("/dgi/teledeclaration", tags=["DGI — Fiscalité"],
          summary="Télédéclarer la TVA (envoi simulé vers la plateforme DGI + archivage)")
def envoyer_teledeclaration(demande: DemandeTeledeclaration):
    """Génère la déclaration de TVA de la période, la transmet au simulateur de
    plateforme de télédéclaration DGI, puis archive la déclaration avec son
    accusé de réception. Démontre le flux SORTANT (ERPGabon → État)."""
    declaration = calculer_declaration_tva(demande.periode)
    accuse = _simulateur_dgi_depot(declaration)

    archives = json.loads(ARCHIVE_FILE.read_text(encoding="utf-8")) if ARCHIVE_FILE.exists() else []
    archives.append({"accuse": accuse, "declaration": declaration})
    ARCHIVE_FILE.write_text(json.dumps(archives, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "statut": "succès",
        "message": f"Déclaration de TVA {demande.periode} transmise et archivée.",
        "accuse_de_reception": accuse,
        "tva_nette_a_payer_xaf": declaration["tva_nette_a_payer_xaf"],
    }


@app.get("/dgi/teledeclarations", tags=["DGI — Fiscalité"],
         summary="Archives des déclarations TVA transmises")
def liste_teledeclarations():
    """Retourne l'archive des déclarations de TVA déjà transmises,
    avec leurs accusés de réception (exigence « archivage des déclarations »)."""
    if not ARCHIVE_FILE.exists():
        return {"nombre": 0, "declarations": []}
    archives = json.loads(ARCHIVE_FILE.read_text(encoding="utf-8"))
    return {"nombre": len(archives), "declarations": archives}


def _simulateur_dgi_depot(declaration: dict) -> dict:
    """Simulateur de la plateforme de télédéclaration de la DGI (accusé de réception)."""
    numero = f"DGI-{declaration['periode']}-{abs(hash(json.dumps(declaration, sort_keys=True))) % 100000:05d}"
    return {
        "plateforme": "Simulateur télédéclaration DGI (démonstrateur)",
        "numero_accuse": numero,
        "recu_le": date.today().isoformat(),
        "statut": "REÇU",
    }


# ── Calendrier fiscal — masqué pour la démo (décommenter pour réactiver) ──
# ECHEANCES_FISCALES = [
#     {"obligation": "Déclaration et paiement de la TVA", "frequence": "Mensuelle",
#      "jour_limite": 20, "organisme": "DGI"},
#     {"obligation": "Cotisations sociales CNSS", "frequence": "Mensuelle",
#      "jour_limite": 15, "organisme": "CNSS"},
#     {"obligation": "Retenues IRPP sur salaires", "frequence": "Mensuelle",
#      "jour_limite": 15, "organisme": "DGI"},
#     {"obligation": "Acompte d'impôt sur les sociétés (IS)", "frequence": "Trimestrielle",
#      "jour_limite": 30, "organisme": "DGI"},
#     {"obligation": "États financiers OHADA (DSF) et solde IS", "frequence": "Annuelle",
#      "date_limite": "30 avril", "organisme": "DGI / Greffe"},
# ]
#
# @app.get("/dgi/calendrier-fiscal", tags=["DGI — Fiscalité"],
#          summary="Calendrier fiscal gabonais (échéances à venir)")
# def calendrier_fiscal():
#     """Retourne le calendrier des obligations fiscales et sociales de l'entreprise,
#     avec calcul de la prochaine échéance pour chaque obligation mensuelle."""
#     aujourd_hui = date.today()
#     resultat = []
#     for e in ECHEANCES_FISCALES:
#         item = dict(e)
#         if e["frequence"] == "Mensuelle":
#             jour = e["jour_limite"]
#             prochaine = date(aujourd_hui.year, aujourd_hui.month, jour)
#             if prochaine < aujourd_hui:
#                 mois_suivant = (aujourd_hui.replace(day=1) + timedelta(days=32)).replace(day=jour)
#                 prochaine = mois_suivant
#             item["prochaine_echeance"] = prochaine.isoformat()
#             item["jours_restants"] = (prochaine - aujourd_hui).days
#         resultat.append(item)
#     return {
#         "entreprise": COMPANY,
#         "date_du_jour": aujourd_hui.isoformat(),
#         "avertissement": "Dates indicatives (démonstrateur) — à valider avec le CGI/DGI.",
#         "echeances": resultat,
#     }


# ═════════════════════ 3. OHADA — COMPTABILITÉ ════════════════════════════

@app.get("/ohada/grand-livre", tags=["OHADA — Comptabilité"],
         summary="Grand Livre (écritures de la période)")
def grand_livre(periode: str = "2026-07", compte: str | None = None):
    """Retourne les écritures du Grand Livre ERPGabon pour la période (AAAA-MM),
    optionnellement filtrées sur un compte SYSCOHADA (ex : '443 - Etat TVA facturee - CPC')."""
    rows = gl_entries(periode, [compte] if compte else None)
    return {
        "entreprise": COMPANY,
        "periode": periode,
        "compte": compte or "Tous les comptes",
        "nombre_ecritures": len(rows),
        "total_debit_xaf": sum(r["debit"] for r in rows),
        "total_credit_xaf": sum(r["credit"] for r in rows),
        "ecritures": rows,
    }


@app.get("/ohada/balance", tags=["OHADA — Comptabilité"],
         summary="Balance des comptes de la période")
def balance_des_comptes(periode: str = "2026-07"):
    """Calcule la balance des comptes (totaux débit/crédit et solde par compte
    SYSCOHADA) pour la période donnée — base des états financiers OHADA."""
    rows = gl_entries(periode, None, ["account", "debit", "credit"])
    comptes: dict[str, dict] = {}
    for r in rows:
        c = comptes.setdefault(r["account"], {"debit": 0.0, "credit": 0.0})
        c["debit"] += r["debit"]
        c["credit"] += r["credit"]
    balance = [
        {
            "compte": nom,
            "total_debit_xaf": v["debit"],
            "total_credit_xaf": v["credit"],
            "solde_debiteur_xaf": max(v["debit"] - v["credit"], 0),
            "solde_crediteur_xaf": max(v["credit"] - v["debit"], 0),
        }
        for nom, v in sorted(comptes.items())
    ]
    return {
        "entreprise": COMPANY,
        "periode": periode,
        "nombre_comptes_mouvementes": len(balance),
        "total_debit_xaf": sum(b["total_debit_xaf"] for b in balance),
        "total_credit_xaf": sum(b["total_credit_xaf"] for b in balance),
        "balance": balance,
    }


# ═══════════════════════ 4. TRANSACTIONS ══════════════════════════════════

@app.get("/transactions", tags=["Transactions"],
         summary="Liste des factures de vente")
def liste_transactions(statut: str | None = None):
    """Retourne les factures de vente de l'entreprise, optionnellement filtrées
    par statut (Paid, Unpaid, Overdue…). Flux en lecture (ERPGabon → système tiers)."""
    filters = [["company", "=", COMPANY], ["docstatus", "=", 1]]
    if statut:
        filters.append(["status", "=", statut])
    rows = erp(
        "GET",
        "/api/resource/Sales Invoice",
        params={
            "filters": json.dumps(filters),
            "fields": json.dumps(["name", "customer", "posting_date", "net_total",
                                  "total_taxes_and_charges", "grand_total",
                                  "outstanding_amount", "status"]),
            "limit_page_length": 0,
            "order_by": "posting_date asc",
        },
    )["data"]
    return {"entreprise": COMPANY, "nombre_factures": len(rows), "factures": rows}


class LigneFacture(BaseModel):
    article: str = Field(..., description="Code article ERPGabon", examples=["SVC-002"])
    quantite: float = Field(..., gt=0, examples=[1])
    prix_unitaire_xaf: float = Field(..., gt=0, examples=[35000])


class NouvelleFacture(BaseModel):
    client: str = Field(..., description="Nom du client ERPGabon", examples=["Quincaillerie du Port SARL"])
    lignes: list[LigneFacture]
    appliquer_tva: bool = Field(default=True, description="Appliquer la TVA 18 %")


@app.post("/transactions", tags=["Transactions"],
          summary="Créer et comptabiliser une facture de vente")
def creer_transaction(facture: NouvelleFacture):
    """Crée une facture de vente dans ERPGabon (ventilation SYSCOHADA automatique :
    marchandises → 701, services → 706), la soumet et retourne son état.
    Flux en écriture (système tiers → ERPGabon)."""
    doc = {
        "doctype": "Sales Invoice",
        "company": COMPANY,
        "customer": facture.client,
        "currency": "XAF",
        "items": [
            {
                "item_code": l.article,
                "qty": l.quantite,
                "rate": l.prix_unitaire_xaf,
                "income_account": (
                    f"701 - Ventes de marchandises - {ABBR}"
                    if l.article.startswith("MAT-")
                    else f"706 - Services vendus - {ABBR}"
                ),
                "cost_center": f"Principal - {ABBR}",
            }
            for l in facture.lignes
        ],
    }
    if facture.appliquer_tva:
        doc["taxes"] = [{
            "charge_type": "On Net Total",
            "account_head": ACCOUNT_TVA_COLLECTEE,
            "cost_center": f"Principal - {ABBR}",
            "description": "TVA 18%",
            "rate": 18,
        }]
    created = erp("POST", "/api/resource/Sales Invoice", json=doc)["data"]
    erp("PUT", f"/api/resource/Sales Invoice/{created['name']}", json={"docstatus": 1})
    return {
        "statut": "succès",
        "facture": created["name"],
        "client": facture.client,
        "total_ttc_xaf": created["grand_total"],
        "message": f"Facture {created['name']} créée et comptabilisée dans ERPGabon.",
    }


# ═══════════════════ 5. PAIEMENTS MOBILE MONEY ════════════════════════════

class NotificationAirtelMoney(BaseModel):
    """Simulation simplifiée d'une notification de paiement Airtel Money."""
    transaction_id: str = Field(..., description="Référence de la transaction Airtel Money",
                                examples=["AM-2026-000123"])
    msisdn: str = Field(..., description="Numéro de téléphone du payeur", examples=["+24107001122"])
    montant_xaf: float = Field(..., gt=0, examples=[318600])
    devise: str = Field(default="XAF")
    reference_facture: str = Field(..., description="Numéro de la facture ERPGabon",
                                   examples=["ACC-SINV-2026-00008"])


@app.post("/airtel-money/webhook", tags=["Paiements Mobile Money"],
          summary="Webhook Airtel Money — encaissement automatique d'une facture")
def webhook_airtel_money(notif: NotificationAirtelMoney):
    """Reçoit une notification de paiement Airtel Money (simulée), contrôle la facture,
    crée et comptabilise automatiquement l'écriture d'encaissement dans ERPGabon
    (411 Clients → 521 Banque). Rejette les doublons et les trop-perçus."""
    if notif.devise != "XAF":
        raise HTTPException(400, "Seule la devise XAF est acceptée.")

    inv = erp("GET", f"/api/resource/Sales Invoice/{notif.reference_facture}")["data"]
    if inv["docstatus"] != 1:
        raise HTTPException(400, f"Facture {notif.reference_facture} non comptabilisée.")
    solde = inv["outstanding_amount"]
    if solde <= 0:
        raise HTTPException(400, f"Facture {notif.reference_facture} déjà payée.")
    if notif.montant_xaf > solde:
        raise HTTPException(400, f"Montant {notif.montant_xaf:,.0f} XAF supérieur au solde dû {solde:,.0f} XAF.")

    payment = {
        "doctype": "Payment Entry",
        "payment_type": "Receive",
        "company": COMPANY,
        "posting_date": date.today().isoformat(),
        "party_type": "Customer",
        "party": inv["customer"],
        "paid_from": ACCOUNT_CLIENTS,
        "paid_to": ACCOUNT_BANQUE,
        "paid_amount": notif.montant_xaf,
        "received_amount": notif.montant_xaf,
        "source_exchange_rate": 1,
        "target_exchange_rate": 1,
        "reference_no": notif.transaction_id,
        "reference_date": date.today().isoformat(),
        "remarks": f"Paiement Airtel Money depuis {notif.msisdn}",
        "references": [{
            "reference_doctype": "Sales Invoice",
            "reference_name": notif.reference_facture,
            "allocated_amount": notif.montant_xaf,
        }],
    }
    if MODE_OF_PAYMENT:
        payment["mode_of_payment"] = MODE_OF_PAYMENT

    created = erp("POST", "/api/resource/Payment Entry", json=payment)["data"]
    erp("PUT", f"/api/resource/Payment Entry/{created['name']}", json={"docstatus": 1})
    inv_apres = erp("GET", f"/api/resource/Sales Invoice/{notif.reference_facture}")["data"]

    return {
        "statut": "succès",
        "message": f"Paiement Airtel Money {notif.transaction_id} comptabilisé.",
        "ecriture_de_paiement": created["name"],
        "facture": notif.reference_facture,
        "client": inv["customer"],
        "montant_xaf": notif.montant_xaf,
        "solde_restant_xaf": inv_apres["outstanding_amount"],
        "statut_facture": inv_apres["status"],
    }
