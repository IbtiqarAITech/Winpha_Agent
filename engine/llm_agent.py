"""Agent IA/LLM pour extraire et structurer des factures en objets JSON protocole projet."""

from __future__ import annotations

from datetime import datetime
import json
import re
from typing import Any, Dict, List, Optional

from engine.model_monitoring import ModelSessionTracker
from engine.synthetic_invoices import read_invoice_texts_from_db


class InvoiceExtractionAgent:
    """Agent d'extraction; backend heuristique local compatible contraintes offline.

    Le résultat est aligné avec le format utilisé par `engine.parsers.ParserBase._normaliser_rejet`.
    """

    def __init__(self, model_name: str = "heuristic-offline") -> None:
        self.model_name = model_name

    @staticmethod
    def _capture(text: str, key: str, default: str = "") -> str:
        match = re.search(rf"^{re.escape(key)}=(.*)$", text, flags=re.MULTILINE)
        return match.group(1).strip() if match else default

    def extract_structured_rejet(self, invoice_text: str, tracker: Optional[ModelSessionTracker] = None) -> Dict[str, Any]:
        """Transforme le texte facture en objet JSON normalisé pour le workflow rejet."""
        if tracker:
            tracker.start("llm_extract_invoice")

        invoice_id = self._capture(invoice_text, "FACTURE", "F_UNKNOWN")
        patient_id = self._capture(invoice_text, "PATIENT", "P_UNKNOWN")
        organisme = self._capture(invoice_text, "ORGANISME", "INCONNU")
        flux_type = self._capture(invoice_text, "TYPE_FLUX", "RO")
        date_soins = self._capture(invoice_text, "DATE_SOINS")
        date_facturation = self._capture(invoice_text, "DATE_FACTURATION")
        piece_flag = self._capture(invoice_text, "PIECE_MANQUANTE", "NON")
        montant_ttc = self._capture(invoice_text, "MONTANT_TTC", "0")

        try:
            montant = float(montant_ttc)
        except ValueError:
            montant = 0.0

        # Règles simples de simulation de rejet pour rester cohérent métier
        if piece_flag.upper() == "OUI":
            code_rejet, libelle = "302", "Contrat AMC invalide (pièce manquante)"
        elif montant > 250:
            code_rejet, libelle = "411", "Prescription hors délai / contrôle renforcé"
        else:
            code_rejet, libelle = "201", "Droits non ouverts"

        fallback_used = invoice_id == "F_UNKNOWN" or patient_id == "P_UNKNOWN"
        hallucination_risk = 0.7 if fallback_used else 0.1

        if tracker:
            tracker.log(
                stage="llm_extract_invoice",
                confidence=0.4 if fallback_used else 0.96,
                fallback_used=fallback_used,
                hallucination_risk=hallucination_risk,
                metadata={"organisme": organisme, "flux_type": flux_type},
            )

        suffix = invoice_id.replace("F", "") if invoice_id.startswith("F") else invoice_id
        return {
            "id_rejet": f"R{suffix}",
            "type": flux_type,
            "organisme": organisme,
            "code_rejet": code_rejet,
            "libelle": libelle,
            "id_facture": invoice_id,
            "id_patient": patient_id,
            "historique_renvois": 0,
            "date_rejet": datetime.utcnow().date().isoformat(),
            "famille_attendue": None,
            "raison_attendue": f"Extraction via {self.model_name}",
            "date_soins": date_soins,
            "date_facturation": date_facturation,
            "id_beneficiaire": patient_id,
            "piece_manquante": piece_flag.upper() == "OUI",
            "attente_organisme": False,
            "deja_acceptee": False,
            "deja_renvoyee_sans_changement": False,
            "historique_rejets": 0,
            "renvois_techniques_sans_progres": 0,
            "motif_identique_apres_correction": False,
        }


def extract_from_db_to_json(
    db_path: str,
    output_json_path: str,
    limit: int | None = None,
    tracker: Optional[ModelSessionTracker] = None,
) -> List[Dict[str, Any]]:
    """Lit les factures en base SQLite puis exporte les objets structurés JSON."""
    agent = InvoiceExtractionAgent()
    rows = read_invoice_texts_from_db(db_path, limit=limit)
    rejets = [agent.extract_structured_rejet(row["raw_invoice_text"], tracker=tracker) for row in rows]

    with open(output_json_path, "w", encoding="utf-8") as f:
        json.dump(rejets, f, indent=2, ensure_ascii=False)

    return rejets
