from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, Iterable, List, Optional


class FamillePrioritaire(str, Enum):
    DROITS_FILIATION = "DROITS_FILIATION"
    ORGANISME = "ORGANISME"
    PRESCRIPTION = "PRESCRIPTION"
    TECHNIQUE = "TECHNIQUE"


class PrioriteOperationnelle(str, Enum):
    P1_CORRIGEABLE = "P1_CORRIGEABLE_IMMEDIAT"
    P2_ATTENTE_PATIENT = "P2_ATTENTE_PATIENT"
    P3_ATTENTE_ORGANISME = "P3_ATTENTE_ORGANISME"
    P4_INCIDENT_TECHNIQUE = "P4_INCIDENT_TECHNIQUE"


class StatutSuivi(str, Enum):
    NOUVEAU = "Nouveau rejet (à qualifier)"
    QUALIFIE_CORRIGEABLE = "Qualifié – Corrigeable"
    QUALIFIE_ATTENTE_PATIENT = "Qualifié – Attente patient"
    QUALIFIE_ATTENTE_ORGANISME = "Qualifié – Attente organisme"
    QUALIFIE_INCIDENT_TECHNIQUE = "Qualifié – Incident technique"
    CORRIGE_PRET_A_RENVOYER = "Corrigé – Prêt à renvoyer"
    RENVOYE_SUIVI = "Renvoyé – En suivi"
    ACCEPTE_CLOS = "Accepté – Clos"
    BLOQUE_ARBITRER = "Bloqué / Non régularisable – À arbitrer"


@dataclass
class AuditLogEntry:
    id_facture: str
    id_rejet: str
    champ: str
    avant: Any
    apres: Any
    raison: str
    horodatage: str = field(default_factory=lambda: datetime.utcnow().isoformat())


@dataclass
class ActionPlan:
    statut: StatutSuivi
    famille: FamillePrioritaire
    priorite: PrioriteOperationnelle
    prochaine_action: str
    date_relance: Optional[str]
    mini_compte_rendu: str
    can_resend: bool
    blocked_reason: Optional[str]
    alertes: List[str] = field(default_factory=list)
    audit_entries: List[AuditLogEntry] = field(default_factory=list)


class RejetWorkflowEngine:
    """Moteur de qualification/priorisation sécurisé pour les rejets RO/AMC."""

    DROITS_KEYWORDS = {"droit", "ouvr", "assuré", "ayant-droit", "filiation", "nir"}
    ORGANISME_KEYWORDS = {"caisse", "centre", "organisme", "mutuelle", "contrat", "convention", "amc"}
    PRESCRIPTION_KEYWORDS = {"ordonnance", "prescripteur", "rpps", "adeli", "prescription", "renouvellement"}
    TECH_KEYWORDS = {"lot", "accusé", "doublon", "transport", "serveur", "transmission", "technique"}

    def process_rejet(self, rejet: Dict[str, Any]) -> ActionPlan:
        famille = self._classify_famille(rejet)
        priorite = self._classify_priorite(rejet, famille)
        alertes = self._compute_alertes(rejet, famille)

        can_resend, blocked_reason = self._anti_doublon_and_blocking(rejet, priorite, alertes)
        statut = self._compute_statut(priorite, can_resend, alertes)
        prochaine_action = self._compute_action(priorite, famille, can_resend, blocked_reason)
        date_relance = self._compute_date_relance(priorite)
        mini_compte_rendu = (
            f"Famille={famille.value}; priorité={priorite.value}; décision={statut.value}; "
            f"action={prochaine_action}; alerte={', '.join(alertes) if alertes else 'aucune'}"
        )

        audit_entries = self._build_audit_entries(rejet, famille, priorite, statut, can_resend)

        return ActionPlan(
            statut=statut,
            famille=famille,
            priorite=priorite,
            prochaine_action=prochaine_action,
            date_relance=date_relance,
            mini_compte_rendu=mini_compte_rendu,
            can_resend=can_resend,
            blocked_reason=blocked_reason,
            alertes=alertes,
            audit_entries=audit_entries,
        )

    def rollback_patch(self, patch: Iterable[AuditLogEntry]) -> Dict[str, Any]:
        rollback_state: Dict[str, Any] = {}
        for entry in patch:
            rollback_state[entry.champ] = entry.avant
        return rollback_state

    def build_patient_message(self, piece: str, comment: str, delai: str, pharmacie: str) -> str:
        return (
            "Bonjour, suite à un retour Sécurité sociale/mutuelle, votre dossier est en attente "
            f"car il manque : {piece}. Peut-être nous l'envoyer ou la présenter : {comment} ? "
            f"Merci – {pharmacie}. Délai conseillé : {delai}."
        )

    def build_organisme_message(self, numero_facture: str, date_soins: str, code: str, libelle: str, demande: str) -> Dict[str, str]:
        return {
            "objet": f"Clarification dossier tiers payant {numero_facture}",
            "corps": (
                f"Références facture: {numero_facture}; date soins: {date_soins}; "
                f"motif rejet: {code} - {libelle}. Demande attendue: {demande}."
            ),
        }

    def _classify_famille(self, rejet: Dict[str, Any]) -> FamillePrioritaire:
        text = f"{rejet.get('code_rejet', '')} {rejet.get('libelle', '')}".lower()
        if any(k in text for k in self.DROITS_KEYWORDS):
            return FamillePrioritaire.DROITS_FILIATION
        if any(k in text for k in self.ORGANISME_KEYWORDS):
            return FamillePrioritaire.ORGANISME
        if any(k in text for k in self.PRESCRIPTION_KEYWORDS):
            return FamillePrioritaire.PRESCRIPTION
        if any(k in text for k in self.TECH_KEYWORDS):
            return FamillePrioritaire.TECHNIQUE
        # fallback guidé par l'émetteur
        return FamillePrioritaire.ORGANISME if rejet.get("type") == "AMC" else FamillePrioritaire.TECHNIQUE

    def _classify_priorite(self, rejet: Dict[str, Any], famille: FamillePrioritaire) -> PrioriteOperationnelle:
        missing_patient_piece = bool(rejet.get("piece_manquante"))
        waiting_organisme = bool(rejet.get("attente_organisme"))

        if famille == FamillePrioritaire.TECHNIQUE:
            return PrioriteOperationnelle.P4_INCIDENT_TECHNIQUE
        if waiting_organisme:
            return PrioriteOperationnelle.P3_ATTENTE_ORGANISME
        if missing_patient_piece:
            return PrioriteOperationnelle.P2_ATTENTE_PATIENT
        return PrioriteOperationnelle.P1_CORRIGEABLE

    def _compute_alertes(self, rejet: Dict[str, Any], famille: FamillePrioritaire) -> List[str]:
        alertes: List[str] = []
        renvois = int(rejet.get("historique_renvois", 0) or 0)
        rejets_repetes = int(rejet.get("historique_rejets", renvois) or 0)
        sans_progres = int(rejet.get("renvois_techniques_sans_progres", 0) or 0)

        if rejets_repetes >= 3:
            alertes.append("Rejet répété >= 3")
        if famille == FamillePrioritaire.TECHNIQUE and sans_progres > 3:
            alertes.append("Boucle renvoi technique > 3")
        if bool(rejet.get("motif_identique_apres_correction")):
            alertes.append("Motif identique après correction")

        return alertes

    def _anti_doublon_and_blocking(self, rejet: Dict[str, Any], priorite: PrioriteOperationnelle, alertes: List[str]) -> tuple[bool, Optional[str]]:
        if rejet.get("deja_acceptee"):
            return False, "Facture déjà acceptée"
        if rejet.get("deja_renvoyee_sans_changement"):
            return False, "Renvoi identique déjà effectué"
        if priorite in {PrioriteOperationnelle.P2_ATTENTE_PATIENT, PrioriteOperationnelle.P3_ATTENTE_ORGANISME}:
            return False, "Pièce ou clarification manquante"
        if any(a in {"Rejet répété >= 3", "Boucle renvoi technique > 3", "Motif identique après correction"} for a in alertes):
            return False, "Stop auto-renvoi: arbitrage requis"
        return True, None

    def _compute_statut(self, priorite: PrioriteOperationnelle, can_resend: bool, alertes: List[str]) -> StatutSuivi:
        if not can_resend and any("arbitr" in a.lower() or ">= 3" in a or "Boucle" in a for a in alertes):
            return StatutSuivi.BLOQUE_ARBITRER
        mapping = {
            PrioriteOperationnelle.P1_CORRIGEABLE: StatutSuivi.CORRIGE_PRET_A_RENVOYER if can_resend else StatutSuivi.QUALIFIE_CORRIGEABLE,
            PrioriteOperationnelle.P2_ATTENTE_PATIENT: StatutSuivi.QUALIFIE_ATTENTE_PATIENT,
            PrioriteOperationnelle.P3_ATTENTE_ORGANISME: StatutSuivi.QUALIFIE_ATTENTE_ORGANISME,
            PrioriteOperationnelle.P4_INCIDENT_TECHNIQUE: StatutSuivi.QUALIFIE_INCIDENT_TECHNIQUE if can_resend else StatutSuivi.BLOQUE_ARBITRER,
        }
        return mapping[priorite]

    def _compute_action(self, priorite: PrioriteOperationnelle, famille: FamillePrioritaire, can_resend: bool, blocked_reason: Optional[str]) -> str:
        if not can_resend:
            if priorite == PrioriteOperationnelle.P2_ATTENTE_PATIENT:
                return "Créer demande patient + planifier relances; ne pas renvoyer"
            if priorite == PrioriteOperationnelle.P3_ATTENTE_ORGANISME:
                return "Contacter organisme et ouvrir suivi; ne pas renvoyer"
            return f"Escalader pharmacien/support ({blocked_reason})"

        if famille == FamillePrioritaire.TECHNIQUE:
            return "Reconstituer lot et reprogrammer renvoi technique"
        if famille == FamillePrioritaire.PRESCRIPTION:
            return "Compléter conformité prescription et préparer renvoi"
        if famille == FamillePrioritaire.ORGANISME:
            return "Corriger rattachement organisme/contrat et renvoyer"
        return "Corriger droits/filiation puis renvoyer"

    def _compute_date_relance(self, priorite: PrioriteOperationnelle) -> Optional[str]:
        delay_days = {
            PrioriteOperationnelle.P1_CORRIGEABLE: 1,
            PrioriteOperationnelle.P2_ATTENTE_PATIENT: 2,
            PrioriteOperationnelle.P3_ATTENTE_ORGANISME: 3,
            PrioriteOperationnelle.P4_INCIDENT_TECHNIQUE: 1,
        }[priorite]
        return (datetime.utcnow() + timedelta(days=delay_days)).date().isoformat()

    def _build_audit_entries(
        self,
        rejet: Dict[str, Any],
        famille: FamillePrioritaire,
        priorite: PrioriteOperationnelle,
        statut: StatutSuivi,
        can_resend: bool,
    ) -> List[AuditLogEntry]:
        reason = f"Qualification {famille.value}/{priorite.value}"
        return [
            AuditLogEntry(
                id_facture=str(rejet.get("id_facture")),
                id_rejet=str(rejet.get("id_rejet")),
                champ="statut_suivi",
                avant=rejet.get("statut_suivi", StatutSuivi.NOUVEAU.value),
                apres=statut.value,
                raison=reason,
            ),
            AuditLogEntry(
                id_facture=str(rejet.get("id_facture")),
                id_rejet=str(rejet.get("id_rejet")),
                champ="auto_renvoi_autorise",
                avant=rejet.get("auto_renvoi_autorise", None),
                apres=can_resend,
                raison=reason,
            ),
        ]
