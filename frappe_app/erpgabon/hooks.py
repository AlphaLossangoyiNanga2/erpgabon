"""
erpgabon/hooks.py — points d'extension de l'application ERPGabon.
Injecte la logique gabonaise SANS modifier le code du cœur ERPNext
(garantie de mise à jour propre du socle).
"""

app_name = "erpgabon"
app_title = "ERPGabon"
app_publisher = "Challenges & Performances Consultants"
app_description = "Localisation gabonaise : SYSCOHADA, TVA/DGI, CNSS/CNAMGS, Mobile Money"
app_email = "a.lossangoyi@gmail.com"
app_license = "MIT"

# Événements de cycle de vie des documents (équivalent ALE/IDoc + BAdI)
doc_events = {
    "Sales Invoice": {
        # Contrôle de conformité SYSCOHADA avant comptabilisation
        "validate": "erpgabon.localization.validate_ventilation_syscohada",
        # Notification sortante (ex : plateforme DGI) après comptabilisation
        "on_submit": "erpgabon.integrations.dgi.notifier_facturation",
    },
    "Payment Entry": {
        "on_submit": "erpgabon.integrations.mobile_money.rapprocher_paiement",
    },
}

# Tâches planifiées (équivalent jobs SM36)
scheduler_events = {
    "monthly": [
        # Génération automatique du brouillon de déclaration TVA le 1er du mois
        "erpgabon.fiscalite.generer_brouillon_tva_mensuel",
    ],
    "daily": [
        # Alertes d'échéances du calendrier fiscal gabonais
        "erpgabon.fiscalite.alertes_calendrier_fiscal",
    ],
}

# Données de référence installées avec l'application
fixtures = [
    {"dt": "Custom Field", "filters": [["module", "=", "ERPGabon"]]},
    # Plan comptable SYSCOHADA, modèles TVA 18%, composantes de paie CNSS/CNAMGS
]
