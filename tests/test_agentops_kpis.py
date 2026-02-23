from pathlib import Path

from engine.agentops_kpis import AgentOpsKPIEngine
from engine.agentops_logger import seed_agentops_demo_data


def test_kpi_engine_computes_all_sections(tmp_path: Path):
    db = tmp_path / "agentops.db"
    seed_agentops_demo_data(str(db), sessions=12)

    engine = AgentOpsKPIEngine(str(db))
    kpis = engine.compute_realtime_kpis(days=30)

    assert "agent_performance" in kpis
    assert "mentoring_outcomes" in kpis
    assert "reliability_safety" in kpis
    assert "cost_efficiency" in kpis
    assert "business_value" in kpis
    assert "agentops_mlops" in kpis
    assert 0 <= kpis["agent_performance"]["task_success_rate"] <= 1


def test_kpi_engine_historical_series_not_empty(tmp_path: Path):
    db = tmp_path / "agentops.db"
    seed_agentops_demo_data(str(db), sessions=8)

    engine = AgentOpsKPIEngine(str(db))
    history = engine.compute_historical_series(days=30)
    assert len(history) >= 1
