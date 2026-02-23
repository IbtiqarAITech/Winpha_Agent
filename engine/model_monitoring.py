"""Suivi sessionnel des performances modèle (style autolog) pour extraction IA."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
import json
from pathlib import Path
from statistics import mean
import time
from typing import Any, Dict, List, Optional


@dataclass
class ModelEvent:
    timestamp: str
    session_id: str
    model_name: str
    stage: str
    latency_ms: int
    confidence: float
    fallback_used: bool
    hallucination_risk: float
    metadata: Dict[str, Any] = field(default_factory=dict)


class ModelSessionTracker:
    """Tracker de session: latence, confiance, fallback, risque hallucination, régressions."""

    def __init__(self, session_id: Optional[str] = None, model_name: str = "unknown-model") -> None:
        self.session_id = session_id or f"sess_{datetime.utcnow().strftime('%Y%m%d_%H%M%S_%f')}"
        self.model_name = model_name
        self._start_times: Dict[str, float] = {}
        self.events: List[ModelEvent] = []

    def start(self, stage: str) -> None:
        self._start_times[stage] = time.perf_counter()

    def log(
        self,
        stage: str,
        confidence: float,
        fallback_used: bool,
        hallucination_risk: float,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        started = self._start_times.pop(stage, None)
        latency = int((time.perf_counter() - started) * 1000) if started is not None else 0
        self.events.append(
            ModelEvent(
                timestamp=datetime.utcnow().isoformat(timespec="seconds"),
                session_id=self.session_id,
                model_name=self.model_name,
                stage=stage,
                latency_ms=latency,
                confidence=confidence,
                fallback_used=fallback_used,
                hallucination_risk=hallucination_risk,
                metadata=metadata or {},
            )
        )

    def summary(self) -> Dict[str, Any]:
        if not self.events:
            return {
                "session_id": self.session_id,
                "model_name": self.model_name,
                "events": 0,
                "avg_latency_ms": 0,
                "avg_confidence": 0,
                "fallback_rate": 0,
                "hallucination_risk_avg": 0,
                "high_risk_events": 0,
            }

        return {
            "session_id": self.session_id,
            "model_name": self.model_name,
            "events": len(self.events),
            "avg_latency_ms": int(mean(e.latency_ms for e in self.events)),
            "avg_confidence": round(mean(e.confidence for e in self.events), 4),
            "fallback_rate": round(sum(1 for e in self.events if e.fallback_used) / len(self.events), 4),
            "hallucination_risk_avg": round(mean(e.hallucination_risk for e in self.events), 4),
            "high_risk_events": sum(1 for e in self.events if e.hallucination_risk >= 0.5),
        }

    def export_json(self, output_path: str) -> None:
        payload = {
            "generated_at": datetime.utcnow().isoformat(timespec="seconds"),
            "summary": self.summary(),
            "events": [asdict(e) for e in self.events],
        }
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
