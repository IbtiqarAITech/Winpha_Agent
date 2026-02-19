"""Observabilité de la pipeline E2E: traces d'exécution et diagrammes de connexion blocs."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
import json
import time
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class PipelineEvent:
    stage: str
    status: str
    started_at: str
    ended_at: str
    duration_ms: int
    details: Dict[str, object] = field(default_factory=dict)


class PipelineTracer:
    """Enregistre les étapes, durées et états de la pipeline de bout en bout."""

    def __init__(self) -> None:
        self.events: List[PipelineEvent] = []
        self._active: Dict[str, float] = {}

    def start(self, stage: str) -> None:
        self._active[stage] = time.perf_counter()

    def end(self, stage: str, status: str = "ok", details: Optional[Dict[str, object]] = None) -> None:
        start = self._active.pop(stage, None)
        now = datetime.utcnow().isoformat(timespec="seconds")
        duration = 0
        if start is not None:
            duration = int((time.perf_counter() - start) * 1000)

        self.events.append(
            PipelineEvent(
                stage=stage,
                status=status,
                started_at=now,
                ended_at=now,
                duration_ms=duration,
                details=details or {},
            )
        )

    def to_payload(self) -> Dict[str, object]:
        return {
            "generated_at": datetime.utcnow().isoformat(timespec="seconds"),
            "events": [asdict(e) for e in self.events],
            "summary": {
                "total_stages": len(self.events),
                "total_duration_ms": sum(e.duration_ms for e in self.events),
                "failed_stages": [e.stage for e in self.events if e.status != "ok"],
            },
        }

    def export_json(self, path: str) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_payload(), f, indent=2, ensure_ascii=False)


def build_pipeline_mermaid() -> str:
    """Diagramme compact de connexion entre blocs (format Mermaid)."""
    return """flowchart LR
    A[1. Génération factures synthétiques]\n    B[2. Stockage SQLite]\n    C[3. Lecture texte facture]\n    D[4. Agent IA/LLM extraction JSON]\n    E[5. Workflow moteur de rejet]\n    F[6. Sorties: décisions + dashboard]\n
    A --> B --> C --> D --> E --> F
"""


def build_pipeline_execution_flowchart() -> str:
    """Flowchart détaillé E2E avec entrées/sorties de chaque bloc."""
    return """flowchart TD
    U[Utilisateur / CLI / Streamlit]\n
    subgraph S1 [Bloc 1 — Génération de données]\n      I1[(Entrée: --count, --seed)] --> C1[engine/synthetic_invoices.py\\n generate_synthetic_invoices]\n      C1 --> O1[(Sortie: List[SyntheticInvoice])]
    end

    subgraph S2 [Bloc 2 — Base de données]\n      O1 --> C2[engine/synthetic_invoices.py\\n init_invoice_db + save_invoices_to_db]\n      C2 --> O2[(SQLite: synthetic_invoices.db)]
    end

    subgraph S3 [Bloc 3 — Extraction IA/LLM]\n      O2 --> C3[engine/llm_agent.py\\n extract_from_db_to_json]\n      C3 --> O3[(JSON: extracted_rejets_from_invoices.json)]
    end

    subgraph S4 [Bloc 4 — Workflow métier]\n      O3 --> C4[engine/workflow_runner.py\\n run_workflow_batch]\n      C4 --> O4[(JSON: workflow_decisions_from_invoices.json)]
    end

    subgraph S5 [Bloc 5 — Observabilité]\n      C1 --> T1[engine/pipeline_observability.py\\n PipelineTracer.start/end]\n      C2 --> T1
      C3 --> T1
      C4 --> T1
      T1 --> O5[(JSON: pipeline_trace.json)]
      T1 --> O6[(Mermaid: pipeline_diagram.mmd)]
    end

    subgraph S6 [Bloc 6 — Visualisation]\n      O4 --> V1[app_streamlit.py\\n KPI + Table + Charts]\n      O5 --> V1
      O6 --> V1
      V1 --> O7[(Dashboard temps réel / showcase)]
    end

    U --> I1
    U --> V1
"""



def build_pipeline_dfd_mermaid() -> str:
    """Data Flow Diagram (DFD) logique de l'application complète."""
    return """flowchart LR
    E1[External Entity: User / Operator]
    E2[External Entity: CLI / Scheduler]

    P1((P1 Generate Synthetic Invoices))
    P2((P2 Persist Invoices in SQLite))
    P3((P3 LLM/Agent Extraction to Project JSON))
    P4((P4 Rejection Workflow Processing))
    P5((P5 Observability & Tracing))
    P6((P6 Dashboard Visualization))

    D1[(D1 SQLite synthetic_invoices.db)]
    D2[(D2 extracted_rejets_from_invoices.json)]
    D3[(D3 workflow_decisions_from_invoices.json)]
    D4[(D4 pipeline_trace.json)]
    D5[(D5 pipeline_diagram.mmd)]

    E1 -->|run/showcase params| P1
    E2 -->|CLI args: --count --seed --db| P1
    P1 -->|synthetic invoices list| P2
    P2 -->|insert/upsert rows| D1

    D1 -->|raw invoice text rows| P3
    P3 -->|structured protocol JSON| D2

    D2 -->|rejet objects| P4
    P4 -->|decisions JSON| D3

    P1 -->|timings + status| P5
    P2 -->|timings + status| P5
    P3 -->|timings + status| P5
    P4 -->|timings + status| P5
    P5 -->|execution trace| D4
    P5 -->|flowchart artifact| D5

    D3 -->|KPIs + rows| P6
    D4 -->|events timeline| P6
    D5 -->|diagram content| P6
    P6 -->|interactive charts/tables| E1
"""

def export_pipeline_diagram(path: str, detailed: bool = False) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    content = build_pipeline_execution_flowchart() if detailed else build_pipeline_mermaid()
    Path(path).write_text(content, encoding="utf-8")
