"""Contrôleur du DocType Declaration TVA (squelette Phase 2)."""

import frappe
from frappe.model.document import Document


class DeclarationTVA(Document):
    def validate(self):
        """Recalcule les montants depuis le Grand Livre avant sauvegarde."""
        # Phase 2 : reprendre calculer_declaration_tva() du connecteur
        pass

    def on_submit(self):
        """Transmet la déclaration à la plateforme DGI et enregistre l'accusé."""
        # Phase 2 : appel API DGI + statut_transmission = "Transmise"
        pass
