"""Pipeline E2E: génération factures -> SQLite -> extraction agent -> JSON workflow."""

from __future__ import annotations

import argparse
from pathlib import Path

from engine.llm_agent import extract_from_db_to_json
from engine.synthetic_invoices import generate_synthetic_invoices, init_invoice_db, save_invoices_to_db
from engine.workflow_runner import run_workflow_batch


def run_pipeline(
    db_path: str,
    extracted_output: str,
    workflow_output: str,
    invoice_count: int = 1000,
    seed: int = 42,
) -> None:
    init_invoice_db(db_path)
    invoices = generate_synthetic_invoices(count=invoice_count, seed=seed)
    save_invoices_to_db(db_path, invoices)

    Path(extracted_output).parent.mkdir(parents=True, exist_ok=True)
    Path(workflow_output).parent.mkdir(parents=True, exist_ok=True)

    extract_from_db_to_json(db_path, extracted_output)
    run_workflow_batch(extracted_output, workflow_output)


def main() -> None:
    parser = argparse.ArgumentParser(description="Pipeline factures synthétiques + extraction agent + workflow")
    parser.add_argument("--db", default="output/synthetic_invoices.db", help="Chemin base SQLite")
    parser.add_argument("--count", default=1000, type=int, help="Nombre de factures à générer")
    parser.add_argument("--seed", default=42, type=int, help="Seed de reproductibilité")
    parser.add_argument(
        "--extracted-output",
        default="output/extracted_rejets_from_invoices.json",
        help="JSON extrait par l'agent",
    )
    parser.add_argument(
        "--workflow-output",
        default="output/workflow_decisions_from_invoices.json",
        help="Décisions workflow sur les objets extraits",
    )
    args = parser.parse_args()

    run_pipeline(
        db_path=args.db,
        extracted_output=args.extracted_output,
        workflow_output=args.workflow_output,
        invoice_count=args.count,
        seed=args.seed,
    )

    print(f"✅ Base SQLite créée: {args.db}")
    print(f"✅ JSON extrait: {args.extracted_output}")
    print(f"✅ Décisions workflow: {args.workflow_output}")


if __name__ == "__main__":
    main()
