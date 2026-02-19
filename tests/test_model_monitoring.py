import json
from pathlib import Path

from engine.model_monitoring import ModelSessionTracker


def test_model_session_tracker_logs_and_exports(tmp_path: Path):
    tracker = ModelSessionTracker(session_id="sess_test", model_name="demo")
    tracker.start("extract")
    tracker.log(
        stage="extract",
        confidence=0.91,
        fallback_used=False,
        hallucination_risk=0.08,
        metadata={"count": 1},
    )

    summary = tracker.summary()
    assert summary["events"] == 1
    assert summary["model_name"] == "demo"

    output = tmp_path / "model_trace.json"
    tracker.export_json(str(output))
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["summary"]["session_id"] == "sess_test"
    assert payload["events"][0]["stage"] == "extract"
