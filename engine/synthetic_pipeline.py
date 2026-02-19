"""Pipeline E2E: génération factures -> SQLite -> extraction agent -> JSON workflow."""

from __future__ import annotations

import argparse
from pathlib import Path

from engine.llm_agent import extract_from_db_to_json
from engine.model_monitoring import ModelSessionTracker
from engine.pipeline_observability import PipelineTracer, export_pipeline_diagram
from engine.synthetic_invoices import generate_synthetic_invoices, init_invoice_db, save_invoices_to_db
from engine.workflow_runner import run_workflow_batch


def run_pipeline(
    db_path: str,
    extracted_output: str,
    workflow_output: str,
    invoice_count: int = 1000,
    seed: int = 42,
    trace_output: str = "output/pipeline_trace.json",
    diagram_output: str = "output/pipeline_diagram.mmd",
    model_trace_output: str = "output/model_session_trace.json",
) -> None:
    tracer = PipelineTracer()
    model_tracker = ModelSessionTracker(model_name="invoice-extraction-agent")

    tracer.start("init_sqlite")
    init_invoice_db(db_path)
    tracer.end("init_sqlite", details={"db_path": db_path})

    tracer.start("generate_invoices")
    invoices = generate_synthetic_invoices(count=invoice_count, seed=seed)
    tracer.end("generate_invoices", details={"invoice_count": len(invoices), "seed": seed})

    tracer.start("persist_invoices")
    inserted = save_invoices_to_db(db_path, invoices)
    tracer.end("persist_invoices", details={"inserted": inserted})

    Path(extracted_output).parent.mkdir(parents=True, exist_ok=True)
    Path(workflow_output).parent.mkdir(parents=True, exist_ok=True)

    tracer.start("extract_json")
    extracted = extract_from_db_to_json(db_path, extracted_output, tracker=model_tracker)
    tracer.end("extract_json", details={"records": len(extracted), "output": extracted_output})

    tracer.start("workflow_process")
    decisions = run_workflow_batch(extracted_output, workflow_output)
    tracer.end("workflow_process", details={"decisions": len(decisions), "output": workflow_output})

    tracer.start("export_observability")
    tracer.end("export_observability", details={"trace": trace_output, "diagram": diagram_output})
    tracer.export_json(trace_output)
    export_pipeline_diagram(diagram_output, detailed=True)
    model_tracker.export_json(model_trace_output)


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
    parser.add_argument("--trace-output", default="output/pipeline_trace.json", help="Trace d'exécution JSON")
    parser.add_argument("--diagram-output", default="output/pipeline_diagram.mmd", help="Diagramme Mermaid")
    parser.add_argument("--model-trace-output", default="output/model_session_trace.json", help="Trace session modèle")
    args = parser.parse_args()

    run_pipeline(
        db_path=args.db,
        extracted_output=args.extracted_output,
        workflow_output=args.workflow_output,
        invoice_count=args.count,
        seed=args.seed,
        trace_output=args.trace_output,
        diagram_output=args.diagram_output,
        model_trace_output=args.model_trace_output,
    )

    print(f"✅ Base SQLite créée: {args.db}")
    print(f"✅ JSON extrait: {args.extracted_output}")
    print(f"✅ Décisions workflow: {args.workflow_output}")
    print(f"✅ Trace pipeline: {args.trace_output}")
    print(f"✅ Diagramme pipeline: {args.diagram_output}")
    print(f"✅ Trace session modèle: {args.model_trace_output}")


if __name__ == "__main__":
    main()
