# Application Frappe `erpgabon` — squelette (Phase 2)

Cible d'industrialisation du ERPGabon : la logique du connecteur externe
(FastAPI) migre **à l'intérieur** d'ERPGabon sous forme d'application Frappe
installable — l'équivalent d'un add-on SAP.

## Ce que l'application apportera une fois installée (`bench install-app erpgabon`)

- **DocType « Déclaration TVA »** : les déclarations deviennent des documents
  ERP à part entière — formulaire, liste, workflow (Brouillon → Transmise → Acceptée),
  archivage natif, piste d'audit. (Squelette JSON inclus.)
- **Workspace « ERPGabon »** : entrée de menu dédiée dans la barre latérale
  (raccourcis : Déclaration TVA, calendrier fiscal, paie CNSS).
- **Hooks de validation SYSCOHADA** (`hooks.py`) : contrôles automatiques à la
  soumission des factures (ventilation 701/706, TVA 443).
- **Endpoints API whitelistés** : `/api/method/erpgabon.api.generer_declaration_tva`
  — le modèle utilisé par ERPGulf (cf. `gauth_erpgulf.*`).

## Statut

Squelette illustratif (non exécutable tel quel) — sert de preuve d'architecture
dans le dossier Kimba Connect. Industrialisation prévue en Phase 2 sur un
environnement `bench` complet.
