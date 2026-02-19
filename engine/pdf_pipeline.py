"""Pipeline d'intégration PDF: ingestion sans perte, extraction agent, classification et sortie protocole."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import shutil
from typing import Any, Dict, Iterable, List, Optional

from engine.model_monitoring import ModelSessionTracker


@dataclass
class SourceAnchor:
    """Localisation de l'information extraite (traçabilité forte)."""

    page: int
    char_start: int
    char_end: int
    snippet: str


@dataclass
class ExtractedAttribute:
    """Valeur extraite + provenance pour minimiser le risque de perte d'information."""

    value: str
    confidence: float
    anchors: List[SourceAnchor] = field(default_factory=list)


@dataclass
class InvoiceExtractionResult:
    """Résultat complet d'extraction PDF."""

    invoice_id: str
    patient_id: str
    organisme: str
    flux_type: str
    amount_ttc: float
    date_facturation: str
    date_soins: str
    raw_text: str
    attributes: Dict[str, ExtractedAttribute]


@dataclass
class ProcessedPdfArtifact:
    """Artefact final traçable de bout en bout pour un PDF d'entrée."""

    pdf_path: str
    archived_path: str
    sha256: str
    size_bytes: int
    extracted: InvoiceExtractionResult
    classification: str
    rejet_payload: Dict[str, Any]


class SpecializedPdfExtractionAgent:
    """Agent d'extraction spécialisé PDF (backend déterministe, extensible OCR/LLM).

    Notes architecture:
    - Pas de perte d'information: les octets originaux sont archivés (copie binaire + hash SHA256).
    - Extraction intelligente: règles + localisation des champs.
    - Extensible: la méthode `extract` peut être remplacée par un backend OCR/LLM.
    """

    FIELD_PATTERNS = {
        "invoice_id": r"(?:FACTURE|INVOICE|N°_FACTURE)\s*[:=]\s*([A-Z0-9_-]+)",
        "patient_id": r"(?:PATIENT|ID_PATIENT)\s*[:=]\s*([A-Z0-9_-]+)",
        "organisme": r"(?:ORGANISME|ASSUREUR|PAYEUR)\s*[:=]\s*([A-Z0-9 _-]+)",
        "flux_type": r"(?:TYPE_FLUX|FLUX)\s*[:=]\s*(RO|AMC)",
        "amount_ttc": r"(?:MONTANT_TTC|TOTAL_TTC)\s*[:=]\s*([0-9]+(?:\.[0-9]+)?)",
        "date_facturation": r"(?:DATE_FACTURATION|DATE_FACTURE)\s*[:=]\s*([0-9]{4}-[0-9]{2}-[0-9]{2})",
        "date_soins": r"(?:DATE_SOINS|DATE_SERVICE)\s*[:=]\s*([0-9]{4}-[0-9]{2}-[0-9]{2})",
    }

    def extract(self, pdf_bytes: bytes, pdf_text: str, source_id: str) -> InvoiceExtractionResult:
        values: Dict[str, str] = {}
        attributes: Dict[str, ExtractedAttribute] = {}

        for field, pattern in self.FIELD_PATTERNS.items():
            match = re.search(pattern, pdf_text, flags=re.IGNORECASE)
            if match:
                val = match.group(1).strip()
                start, end = match.span(1)
                values[field] = val
                attributes[field] = ExtractedAttribute(
                    value=val,
                    confidence=0.99,
                    anchors=[SourceAnchor(page=1, char_start=start, char_end=end, snippet=pdf_text[start:end])],
                )

        # Fallback robuste pour conserver la continuité pipeline
        digest = hashlib.sha256(pdf_bytes).hexdigest()
        values.setdefault("invoice_id", f"F{digest[:7].upper()}")
        values.setdefault("patient_id", f"P{digest[7:14].upper()}")
        values.setdefault("organisme", "CPAM")
        values.setdefault("flux_type", "RO")
        values.setdefault("amount_ttc", "0")
        today = datetime.utcnow().date().isoformat()
        values.setdefault("date_facturation", today)
        values.setdefault("date_soins", today)

        for missing in [
            "invoice_id",
            "patient_id",
            "organisme",
            "flux_type",
            "amount_ttc",
            "date_facturation",
            "date_soins",
        ]:
            attributes.setdefault(
                missing,
                ExtractedAttribute(
                    value=str(values[missing]),
                    confidence=0.40,
                    anchors=[SourceAnchor(page=1, char_start=0, char_end=0, snippet=f"fallback:{source_id}")],
                ),
            )

        return InvoiceExtractionResult(
            invoice_id=str(values["invoice_id"]),
            patient_id=str(values["patient_id"]),
            organisme=str(values["organisme"]).strip(),
            flux_type=str(values["flux_type"]).upper(),
            amount_ttc=float(values["amount_ttc"]),
            date_facturation=str(values["date_facturation"]),
            date_soins=str(values["date_soins"]),
            raw_text=pdf_text,
            attributes=attributes,
        )


def build_pdf_architecture_dfd() -> str:
    """DFD spécialisé pour le flux PDF (entrée -> extraction -> workflow)."""
    return """flowchart LR
    E1[External Entity: Pharmacien / Backoffice]
    E2[External Entity: Batch Scheduler]

    P1((P1 PDF Intake & Archival))
    P2((P2 OCR/LLM Extraction Agent))
    P3((P3 Validation & No-Loss Controls))
    P4((P4 Rejection Workflow Engine))
    P5((P5 Monitoring & Audit))

    D1[(D1 Raw PDF Archive + SHA256)]
    D2[(D2 Extraction JSON + Provenance Anchors)]
    D3[(D3 Workflow Decisions JSON)]
    D4[(D4 Trace / Audit Logs)]

    E1 -->|upload PDFs| P1
    E2 -->|batch trigger| P1
    P1 -->|binary copy| D1
    D1 -->|PDF bytes + OCR text| P2
    P2 -->|field candidates + confidence| P3
    P3 -->|structured protocol JSON| D2
    D2 -->|normalized rejection objects| P4
    P4 -->|decisions and actions| D3
    P1 -->|timings, checksums| P5
    P2 -->|confidence and anchors| P5
    P4 -->|status and counts| P5
    P5 -->|trace + metrics| D4
"""


def _read_pdf_bytes(pdf_path: str) -> bytes:
    return Path(pdf_path).read_bytes()


def _pdf_bytes_to_text(pdf_bytes: bytes) -> str:
    """Fallback texte: extraction brute best-effort (compatible PDF texte natif).

    Pour OCR avancé en prod, brancher un backend dédié dans l'agent.
    """
    return pdf_bytes.decode("latin-1", errors="ignore")


def _compute_sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _archive_pdf(pdf_path: str, archive_dir: str, sha256: str) -> str:
    src = Path(pdf_path)
    dst_dir = Path(archive_dir)
    dst_dir.mkdir(parents=True, exist_ok=True)
    archived_name = f"{sha256}_{src.name}"
    dst = dst_dir / archived_name
    shutil.copyfile(src, dst)
    return str(dst)


def _classify_extraction(extracted: InvoiceExtractionResult) -> str:
    if extracted.amount_ttc > 250:
        return "PRESCRIPTION"
    if extracted.flux_type == "AMC":
        return "ORGANISME"
    return "DROITS"


def _to_rejet_protocol_payload(extracted: InvoiceExtractionResult, classification: str) -> Dict[str, Any]:
    code_rejet = "411" if classification == "PRESCRIPTION" else "302" if classification == "ORGANISME" else "201"
    libelle = (
        "Prescription hors délai / contrôle renforcé"
        if classification == "PRESCRIPTION"
        else "Contrat AMC invalide"
        if classification == "ORGANISME"
        else "Droits non ouverts"
    )

    return {
        "id_rejet": f"R{extracted.invoice_id.replace('F', '')}",
        "type": extracted.flux_type,
        "organisme": extracted.organisme,
        "code_rejet": code_rejet,
        "libelle": libelle,
        "id_facture": extracted.invoice_id,
        "id_patient": extracted.patient_id,
        "historique_renvois": 0,
        "date_rejet": datetime.utcnow().date().isoformat(),
        "famille_attendue": classification,
        "raison_attendue": "Extraction PDF via agent spécialisé",
        "date_soins": extracted.date_soins,
        "date_facturation": extracted.date_facturation,
        "id_beneficiaire": extracted.patient_id,
        "piece_manquante": False,
        "attente_organisme": classification == "ORGANISME",
        "deja_acceptee": False,
        "deja_renvoyee_sans_changement": False,
        "historique_rejets": 0,
        "renvois_techniques_sans_progres": 0,
        "motif_identique_apres_correction": False,
    }


def process_pdf_batch(
    pdf_paths: Iterable[str],
    archive_dir: str,
    extracted_output_json: Optional[str] = None,
    session_tracker: Optional[ModelSessionTracker] = None,
) -> List[ProcessedPdfArtifact]:
    """Pipeline PDF complet : ingestion, extraction agent, classification, protocole JSON."""
    agent = SpecializedPdfExtractionAgent()
    processed: List[ProcessedPdfArtifact] = []

    for pdf_path in pdf_paths:
        pdf_bytes = _read_pdf_bytes(pdf_path)
        sha256 = _compute_sha256(pdf_bytes)
        archived = _archive_pdf(pdf_path, archive_dir, sha256)
        text = _pdf_bytes_to_text(pdf_bytes)

        if session_tracker:
            session_tracker.start("pdf_extract")

        extracted = agent.extract(pdf_bytes, text, source_id=Path(pdf_path).name)

        attr_confidences = [a.confidence for a in extracted.attributes.values()]
        avg_conf = sum(attr_confidences) / max(1, len(attr_confidences))
        fallback_like = any(a.confidence < 0.6 for a in extracted.attributes.values())
        hallucination_risk = max(0.0, min(1.0, 1 - avg_conf))

        if session_tracker:
            session_tracker.log(
                stage="pdf_extract",
                confidence=avg_conf,
                fallback_used=fallback_like,
                hallucination_risk=hallucination_risk,
                metadata={"pdf": Path(pdf_path).name, "sha256": sha256[:12]},
            )

        classification = _classify_extraction(extracted)
        payload = _to_rejet_protocol_payload(extracted, classification)

        processed.append(
            ProcessedPdfArtifact(
                pdf_path=pdf_path,
                archived_path=archived,
                sha256=sha256,
                size_bytes=len(pdf_bytes),
                extracted=extracted,
                classification=classification,
                rejet_payload=payload,
            )
        )

    if extracted_output_json:
        Path(extracted_output_json).parent.mkdir(parents=True, exist_ok=True)
        Path(extracted_output_json).write_text(
            json.dumps(
                [
                    {
                        "pdf_path": p.pdf_path,
                        "archived_path": p.archived_path,
                        "sha256": p.sha256,
                        "size_bytes": p.size_bytes,
                        "classification": p.classification,
                        "rejet_payload": p.rejet_payload,
                        "extracted": {
                            "invoice_id": p.extracted.invoice_id,
                            "patient_id": p.extracted.patient_id,
                            "organisme": p.extracted.organisme,
                            "flux_type": p.extracted.flux_type,
                            "amount_ttc": p.extracted.amount_ttc,
                            "date_facturation": p.extracted.date_facturation,
                            "date_soins": p.extracted.date_soins,
                            "attributes": {
                                k: {
                                    "value": v.value,
                                    "confidence": v.confidence,
                                    "anchors": [asdict(a) for a in v.anchors],
                                }
                                for k, v in p.extracted.attributes.items()
                            },
                        },
                    }
                    for p in processed
                ],
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    return processed
