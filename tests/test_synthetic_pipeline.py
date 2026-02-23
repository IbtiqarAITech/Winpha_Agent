import json
import sqlite3
from pathlib import Path

from engine.llm_agent import InvoiceExtractionAgent, extract_from_db_to_json
from engine.synthetic_invoices import generate_synthetic_invoices, init_invoice_db, save_invoices_to_db
from engine.pipeline_observability import (
    build_pipeline_dfd_mermaid,
    build_pipeline_execution_flowchart,
    build_pipeline_mermaid,
)
from engine.synthetic_pipeline import run_pipeline


def test_generate_synthetic_invoices_coherent_values():
    invoices = generate_synthetic_invoices(count=200, seed=7)
    assert len(invoices) == 200
    assert invoices[0].invoice_id.startswith("F")
    assert invoices[0].montant_ttc >= invoices[0].montant_ht
    assert "FACTURE=" in invoices[0].raw_invoice_text


def test_sqlite_storage_and_extraction(tmp_path: Path):
    db_path = tmp_path / "synthetic.db"
    out_json = tmp_path / "extracted.json"

    init_invoice_db(str(db_path))
    invoices = generate_synthetic_invoices(count=50, seed=11)
    inserted = save_invoices_to_db(str(db_path), invoices)
    assert inserted == 50

    conn = sqlite3.connect(db_path)
    try:
        count = conn.execute("SELECT COUNT(*) FROM synthetic_invoices").fetchone()[0]
    finally:
        conn.close()
    assert count == 50

    rejets = extract_from_db_to_json(str(db_path), str(out_json), limit=10)
    assert len(rejets) == 10

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload[0]["id_rejet"].startswith("R")
    assert "id_facture" in payload[0]


def test_invoice_extraction_agent_returns_protocol_keys():
    text = """FACTURE=F0000123
PATIENT=P0000456
ORGANISME=CPAM
TYPE_FLUX=RO
MONTANT_TTC=99.9
DATE_SOINS=2026-01-11
DATE_FACTURATION=2026-01-12
PIECE_MANQUANTE=NON"""
    agent = InvoiceExtractionAgent()
    rej = agent.extract_structured_rejet(text)

    expected_keys = {
        "id_rejet",
        "type",
        "organisme",
        "code_rejet",
        "libelle",
        "id_facture",
        "id_patient",
        "historique_renvois",
        "date_rejet",
        "date_soins",
        "date_facturation",
        "piece_manquante",
    }
    assert expected_keys.issubset(set(rej.keys()))


def test_run_pipeline_end_to_end(tmp_path: Path):
    db_path = tmp_path / "invoices.db"
    extracted_path = tmp_path / "extracted.json"
    workflow_path = tmp_path / "workflow.json"
    trace_path = tmp_path / "trace.json"
    diagram_path = tmp_path / "diagram.mmd"
    model_trace_path = tmp_path / "model_trace.json"
    agentops_db_path = tmp_path / "agentops.db"

    run_pipeline(
        db_path=str(db_path),
        extracted_output=str(extracted_path),
        workflow_output=str(workflow_path),
        invoice_count=120,
        seed=5,
        trace_output=str(trace_path),
        diagram_output=str(diagram_path),
        model_trace_output=str(model_trace_path),
        agentops_db_path=str(agentops_db_path),
    )

    assert db_path.exists()
    assert extracted_path.exists()
    assert workflow_path.exists()
    assert trace_path.exists()
    assert diagram_path.exists()
    assert model_trace_path.exists()
    assert agentops_db_path.exists()

    workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
    assert len(workflow) > 0
    assert "resultat" in workflow[0]

    trace_payload = json.loads(trace_path.read_text(encoding="utf-8"))
    assert trace_payload["summary"]["total_stages"] >= 6


def test_pipeline_mermaid_contains_all_blocks():
    diagram = build_pipeline_mermaid()
    assert "Génération factures synthétiques" in diagram
    assert "Agent IA/LLM extraction JSON" in diagram
    assert "Sorties: décisions + dashboard" in diagram


def test_pipeline_detailed_flowchart_contains_inputs_outputs_and_modules():
    diagram = build_pipeline_execution_flowchart()
    assert "Entrée: --count, --seed" in diagram
    assert "workflow_decisions_from_invoices.json" in diagram
    assert "app_streamlit.py" in diagram


def test_pipeline_dfd_contains_entities_processes_and_datastores():
    dfd = build_pipeline_dfd_mermaid()
    assert "External Entity: User / Operator" in dfd
    assert "P4 Rejection Workflow Processing" in dfd
    assert "D3 workflow_decisions_from_invoices.json" in dfd
