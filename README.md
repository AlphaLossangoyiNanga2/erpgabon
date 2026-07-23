# ERPGabon

**ERPGabon** est une distribution d'ERP souveraine pour le Gabon et la zone CEMAC,
construite sur le socle open source **ERPNext / Frappe** (licence MIT) et enrichie
d'une couche de localisation gabonaise : le **ERPGabon**.

Démonstrateur réalisé dans le cadre du défi **Kimba Connect** —
« Progiciel de Gestion administrative ».

## Composants

| Dossier | Contenu |
|---|---|
| `erpgabon_connector.py` | **ERPGabon API Connector** (FastAPI) : fiscalité DGI (déclaration TVA, télédéclaration simulée + archivage), comptabilité OHADA (grand livre, balance), transactions, webhook Airtel Money |
| `data/` | Plan comptable **SYSCOHADA** (importable dans ERPNext), articles, clients et fournisseurs de démonstration (XAF) |
| `scripts/` | Script d'amorçage : création de factures de vente via l'API REST |
| `frappe_app/` | Squelette de l'application Frappe `erpgabon` — cible d'industrialisation (Phase 2) |
| `docs/` | Architecture et documentation |

## Démarrage rapide (connecteur)

```bash
pip install -r requirements.txt

export ERPNEXT_URL="https://votre-site.frappe.cloud"
export ERPNEXT_API_KEY="..."
export ERPNEXT_API_SECRET="..."

uvicorn erpgabon_connector:app --reload --port 8080
# Documentation interactive : http://localhost:8080/docs
```

## Déploiement public (Render.com, gratuit)

1. Pousser ce dépôt sur GitHub
2. render.com → **New → Web Service** → connecter le dépôt
3. Runtime : Python · Build : `pip install -r requirements.txt`
   · Start : `uvicorn erpgabon_connector:app --host 0.0.0.0 --port $PORT`
4. Onglet **Environment** : ajouter `ERPNEXT_URL`, `ERPNEXT_API_KEY`, `ERPNEXT_API_SECRET`
5. Deploy → l'API est publique sur `https://<nom>.onrender.com/docs`

*(Niveau gratuit : le service s'endort après inactivité — la première requête
peut prendre ~30 secondes.)*

## Architecture

```
Systèmes tiers (DGI, Airtel Money, banques, plateformes de l'État)
        ▲  ▼  (REST / JSON, jetons d'API)
┌────────────────────────────┐
│  ERPGabon API Connector    │  FastAPI — passerelle d'intégration
└────────────────────────────┘
        ▲  ▼  (API REST Frappe : /api/resource, /api/method)
┌────────────────────────────┐
│  ERPGabon (socle ERPNext)  │  Comptabilité SYSCOHADA · TVA 18% · XAF · FR
│  + app Frappe erpgabon  │  (Phase 2 : logique intégrée au cœur de l'ERP)
└────────────────────────────┘
```

## Feuille de route

- **Phase 1 (démonstrateur, ce dépôt)** : connecteur externe + configuration SYSCOHADA
- **Phase 2** : application Frappe `erpgabon` installable (DocTypes Déclaration TVA,
  workspace ERPGabon, hooks de validation SYSCOHADA, paie CNSS/CNAMGS, barème IRPP)
- **Phase 3** : connecteurs réels (plateforme de télédéclaration DGI, Airtel Money,
  Moov Money, banques locales), hébergement souverain au Gabon, programme de
  certification « Comptable Certifié ERPGabon »

## Équipe

**Challenges & Performances Consultants** (Libreville, Gabon)
— Albert Nanga, expert métier · Alpha Lossangoyi-Nanga, expert technique ERP/BI

## Licence

Code de ce dépôt : MIT. ERPNext et Frappe Framework sont des marques de
Frappe Technologies Pvt. Ltd. — ERPGabon est une distribution indépendante
construite sur ces logiciels open source.
