"""Runner utilitaire pour exécuter le workflow de qualification rejet sur un lot JSON."""

from __future__ import annotations

from dataclasses import asdict
import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

from engine.parsers import ParserFactory
from engine.workflow import RejetWorkflowEngine


def _serialize_action_plan(plan) -> Dict[str, Any]:
    payload = asdict(plan)
    payload["statut"] = plan.statut.value
    payload["famille"] = plan.famille.value
    payload["priorite"] = plan.priorite.value
    payload["audit_entries"] = [asdict(entry) for entry in plan.audit_entries]
    return payload


def run_workflow_batch(input_path: str, output_path: str) -> List[Dict[str, Any]]:
    """Exécute le workflow sur une liste de rejets JSON et écrit le résultat en sortie."""
    rejets = ParserFactory.parse(input_path, "json")
    engine = RejetWorkflowEngine()

    plans: List[Dict[str, Any]] = []
    for rejet in rejets:
        plan = engine.process_rejet(rejet)
        plans.append(
            {
                "id_rejet": rejet.get("id_rejet"),
                "id_facture": rejet.get("id_facture"),
                "organisme": rejet.get("organisme"),
                "resultat": _serialize_action_plan(plan),
            }
        )

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as f:
        json.dump(plans, f, indent=2, ensure_ascii=False)

    return plans


def main() -> None:
    parser = argparse.ArgumentParser(description="Exécuter le workflow rejets RO/AMC sur un lot JSON")
    parser.add_argument("--input", default="data/rejets_exemples.json", help="Chemin du lot de rejets JSON")
    parser.add_argument("--output", default="output/workflow_decisions.json", help="Chemin du résultat JSON")
    args = parser.parse_args()

    plans = run_workflow_batch(args.input, args.output)
    print(f"✅ Workflow exécuté: {len(plans)} rejets traités")
    print(f"✅ Résultat écrit dans: {args.output}")


if __name__ == "__main__":
    main()
