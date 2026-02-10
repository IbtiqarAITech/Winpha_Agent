"""Utilities d'analyse pour l'exploration des rejets."""

from collections import Counter
from dataclasses import asdict, is_dataclass
from typing import Any, Dict, Iterable, List


def _to_dict(rejet: Any) -> Dict[str, Any]:
    """Convertit un rejet (dict/dataclass) en dictionnaire."""
    if isinstance(rejet, dict):
        return rejet
    if is_dataclass(rejet):
        return asdict(rejet)
    raise TypeError("Chaque rejet doit être un dict ou une dataclass")


def compute_renvoi_risk_distribution(rejets: Iterable[Any]) -> Dict[str, int]:
    """Classe les rejets selon leur niveau de risque de boucle de renvoi."""
    distribution = {"faible": 0, "moyen": 0, "élevé": 0}

    for rejet in rejets:
        rejet_dict = _to_dict(rejet)
        historique = int(rejet_dict.get("historique_renvois", 0))
        if historique <= 1:
            distribution["faible"] += 1
        elif historique == 2:
            distribution["moyen"] += 1
        else:
            distribution["élevé"] += 1

    return distribution


def detect_data_quality_issues(rejets: Iterable[Any]) -> Dict[str, List[str]]:
    """Détecte les problèmes de qualité qui compliquent le traitement métier."""
    normalized = [_to_dict(r) for r in rejets]

    missing_fields = [
        r.get("id_rejet", "UNKNOWN")
        for r in normalized
        if not r.get("organisme") or not r.get("id_facture") or not r.get("id_patient")
    ]

    facture_counter = Counter(r.get("id_facture") for r in normalized if r.get("id_facture"))
    duplicate_factures = [facture for facture, count in facture_counter.items() if count > 1]

    patient_counter = Counter(r.get("id_patient") for r in normalized if r.get("id_patient"))
    duplicate_patients = [patient for patient, count in patient_counter.items() if count > 1]

    return {
        "missing_required_fields": sorted(missing_fields),
        "duplicate_factures": sorted(duplicate_factures),
        "duplicate_patients": sorted(duplicate_patients),
    }


def build_exploration_report(rejets: Iterable[Any]) -> Dict[str, Any]:
    """Construit un rapport d'exploration global exploitable en JSON."""
    normalized = [_to_dict(r) for r in rejets]
    total = len(normalized)

    risk = compute_renvoi_risk_distribution(normalized)
    quality = detect_data_quality_issues(normalized)

    return {
        "total_rejets": total,
        "renvoi_risk_distribution": risk,
        "data_quality": quality,
        "requires_manual_review": bool(risk["élevé"] or quality["missing_required_fields"]),
    }
