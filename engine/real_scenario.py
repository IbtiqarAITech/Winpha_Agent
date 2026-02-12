"""Scénario réel : génération d'un grand volume de factures + monitoring temps réel.

Ce module propose trois sous-blocs :
1) Génération d'un dataset "proche terrain" (factures + rejets RO/AMC).
2) Exécution du workflow existant sur un flux progressif.
3) Dashboard temps réel en console pour piloter la charge opérationnelle.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
import json
from pathlib import Path
import random
import time
from typing import Any, Dict, Iterable, List

from engine.workflow import RejetWorkflowEngine


ORGANISMES = ["CPAM", "MGEN", "ALMERYS", "VIAMEDIS", "MALAKOFF"]
CODES_REJET = [
    ("201", "Droits non ouverts"),
    ("302", "Contrat AMC invalide"),
    ("500", "Erreur technique lot télétransmission"),
    ("411", "Prescription hors délai"),
    ("412", "Prescripteur introuvable"),
]


@dataclass
class DashboardSnapshot:
    """Capture un état instantané du traitement."""

    processed: int
    total: int
    accept_ready: int
    blocked: int
    waiting_patient: int
    waiting_organisme: int
    top_organismes: List[tuple[str, int]]
    updated_at: str


# --- SOUS-BLOC 1 : Génération de données massives ---------------------------------
def generate_large_invoice_scenario(
    num_invoices: int = 10000,
    rejection_ratio: float = 0.18,
    seed: int = 42,
) -> Dict[str, List[Dict[str, Any]]]:
    """Construit un scénario réaliste avec base volumineuse de factures et rejets.

    - num_invoices: taille de la base factures.
    - rejection_ratio: proportion de factures produisant un rejet RO/AMC.
    """
    rng = random.Random(seed)
    invoices: List[Dict[str, Any]] = []
    rejets: List[Dict[str, Any]] = []

    start_date = datetime(2026, 1, 1)

    for idx in range(1, num_invoices + 1):
        invoice_id = f"F{idx:07d}"
        patient_id = f"P{rng.randint(1, max(2, num_invoices // 3)):07d}"
        organisme = rng.choice(ORGANISMES)
        type_rejet = "RO" if rng.random() < 0.62 else "AMC"

        invoice = {
            "id_facture": invoice_id,
            "id_patient": patient_id,
            "organisme": organisme,
            "montant": round(rng.uniform(4.5, 420.0), 2),
            "date_facturation": (start_date + timedelta(days=rng.randint(0, 90))).date().isoformat(),
            "type_flux": type_rejet,
        }
        invoices.append(invoice)

        if rng.random() <= rejection_ratio:
            code, libelle = rng.choice(CODES_REJET)
            historique = rng.choices([0, 1, 2, 3, 4], weights=[50, 24, 14, 8, 4], k=1)[0]
            rejets.append(
                {
                    "id_rejet": f"R{idx:07d}",
                    "type": type_rejet,
                    "organisme": organisme,
                    "code_rejet": code,
                    "libelle": libelle,
                    "id_facture": invoice_id,
                    "id_patient": patient_id,
                    "historique_renvois": historique,
                    "historique_rejets": historique,
                    "piece_manquante": code == "302" and rng.random() < 0.45,
                    "attente_organisme": code == "302" and rng.random() < 0.22,
                    "renvois_techniques_sans_progres": historique if code == "500" else 0,
                    "motif_identique_apres_correction": historique >= 3,
                }
            )

    return {"factures": invoices, "rejets": rejets}


# --- SOUS-BLOC 2 : Traitement workflow par lot glissant ----------------------------
def _build_snapshot(results: Iterable[Dict[str, Any]], total: int) -> DashboardSnapshot:
    result_list = list(results)
    organisme_counter = Counter(row["organisme"] for row in result_list)

    return DashboardSnapshot(
        processed=len(result_list),
        total=total,
        accept_ready=sum(1 for row in result_list if row["statut"] == "Corrigé – Prêt à renvoyer"),
        blocked=sum(1 for row in result_list if "Bloqué" in row["statut"]),
        waiting_patient=sum(1 for row in result_list if "Attente patient" in row["statut"]),
        waiting_organisme=sum(1 for row in result_list if "Attente organisme" in row["statut"]),
        top_organismes=organisme_counter.most_common(3),
        updated_at=datetime.utcnow().isoformat(timespec="seconds"),
    )


def run_realtime_monitoring(
    rejets: List[Dict[str, Any]],
    batch_size: int = 250,
    refresh_delay_s: float = 0.0,
) -> List[DashboardSnapshot]:
    """Exécute le workflow existant en continu et retourne les snapshots temps réel."""
    engine = RejetWorkflowEngine()
    results: List[Dict[str, Any]] = []
    snapshots: List[DashboardSnapshot] = []

    for i in range(0, len(rejets), batch_size):
        batch = rejets[i : i + batch_size]
        for rejet in batch:
            plan = engine.process_rejet(rejet)
            results.append(
                {
                    "id_rejet": rejet["id_rejet"],
                    "organisme": rejet["organisme"],
                    "statut": plan.statut.value,
                }
            )

        snapshots.append(_build_snapshot(results, len(rejets)))
        if refresh_delay_s > 0:
            time.sleep(refresh_delay_s)

    return snapshots


# --- SOUS-BLOC 3 : Dashboard console temps réel -----------------------------------
def render_console_dashboard(snapshot: DashboardSnapshot) -> str:
    """Rend un mini dashboard lisible en console/terminal."""
    progression = (snapshot.processed / snapshot.total * 100) if snapshot.total else 0
    top_orga = ", ".join(f"{name}:{count}" for name, count in snapshot.top_organismes) or "N/A"
    return (
        "\n".join(
            [
                "=" * 72,
                "DASHBOARD MONITORING TEMPS RÉEL — REJETS FACTURATION",
                f"Horodatage UTC      : {snapshot.updated_at}",
                f"Progression         : {snapshot.processed}/{snapshot.total} ({progression:5.1f}%)",
                f"Prêts à renvoyer    : {snapshot.accept_ready}",
                f"Bloqués à arbitrer  : {snapshot.blocked}",
                f"Attente patient     : {snapshot.waiting_patient}",
                f"Attente organisme   : {snapshot.waiting_organisme}",
                f"Top organismes      : {top_orga}",
                "=" * 72,
            ]
        )
    )


def export_scenario_and_dashboard(
    output_dir: str = "output",
    num_invoices: int = 10000,
    rejection_ratio: float = 0.18,
    batch_size: int = 250,
) -> Dict[str, str]:
    """Pipeline complet: génère le scénario, exécute monitoring et exporte en JSON."""
    scenario = generate_large_invoice_scenario(num_invoices=num_invoices, rejection_ratio=rejection_ratio)
    snapshots = run_realtime_monitoring(scenario["rejets"], batch_size=batch_size)

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    scenario_path = output / "scenario_factures_massif.json"
    snapshots_path = output / "dashboard_snapshots.json"

    scenario_path.write_text(json.dumps(scenario, ensure_ascii=False, indent=2), encoding="utf-8")
    snapshots_path.write_text(
        json.dumps([s.__dict__ for s in snapshots], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    if snapshots:
        print(render_console_dashboard(snapshots[-1]))

    return {
        "scenario": str(scenario_path),
        "dashboard": str(snapshots_path),
        "total_factures": str(len(scenario["factures"])),
        "total_rejets": str(len(scenario["rejets"])),
    }


if __name__ == "__main__":
    export_scenario_and_dashboard()
