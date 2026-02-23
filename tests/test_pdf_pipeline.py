import json
from pathlib import Path

from engine.model_monitoring import ModelSessionTracker
from engine.pdf_pipeline import build_pdf_architecture_dfd, process_pdf_batch


def test_pdf_architecture_dfd_contains_core_nodes():
    dfd = build_pdf_architecture_dfd()
    assert "P2 OCR/LLM Extraction Agent" in dfd
    assert "D1 Raw PDF Archive + SHA256" in dfd
    assert "D3 Workflow Decisions JSON" in dfd


def test_process_pdf_batch_archives_and_extracts_without_data_loss(tmp_path: Path):
    pdf_dir = tmp_path / "in"
    archive_dir = tmp_path / "archive"
    out_json = tmp_path / "out" / "extracted.json"
    pdf_dir.mkdir(parents=True, exist_ok=True)

    pdf_text = (
        "%PDF-1.4\n"
        "FACTURE=F0000999\n"
        "PATIENT=P0000123\n"
        "ORGANISME=CPAM\n"
        "TYPE_FLUX=RO\n"
        "MONTANT_TTC=129.4\n"
        "DATE_FACTURATION=2026-02-10\n"
        "DATE_SOINS=2026-02-09\n"
    )
    pdf_path = pdf_dir / "invoice_001.pdf"
    pdf_path.write_bytes(pdf_text.encode("latin-1"))

    processed = process_pdf_batch([str(pdf_path)], str(archive_dir), str(out_json))

    assert len(processed) == 1
    artifact = processed[0]
    assert artifact.sha256
    assert Path(artifact.archived_path).exists()
    assert artifact.extracted.invoice_id == "F0000999"
    assert artifact.rejet_payload["id_facture"] == "F0000999"

    exported = json.loads(out_json.read_text(encoding="utf-8"))
    assert exported[0]["size_bytes"] == len(pdf_text.encode("latin-1"))
    assert exported[0]["extracted"]["attributes"]["invoice_id"]["value"] == "F0000999"
    assert len(exported[0]["extracted"]["attributes"]["invoice_id"]["anchors"]) == 1


def test_process_pdf_batch_logs_model_session_events(tmp_path: Path):
    pdf_path = tmp_path / "invoice_002.pdf"
    pdf_path.write_bytes(("%PDF-1.4\nFACTURE=F0000111\nPATIENT=P0000222\nORGANISME=MGEN\nTYPE_FLUX=AMC\nMONTANT_TTC=15\nDATE_FACTURATION=2026-02-10\nDATE_SOINS=2026-02-09\n").encode("latin-1"))

    tracker = ModelSessionTracker(session_id="sess_pdf", model_name="pdf-agent")
    processed = process_pdf_batch([str(pdf_path)], str(tmp_path / "archive"), session_tracker=tracker)

    assert len(processed) == 1
    assert tracker.summary()["events"] == 1
    assert tracker.events[0].stage == "pdf_extract"
