from engine.real_scenario import (
    generate_large_invoice_scenario,
    run_realtime_monitoring,
    run_realtime_monitoring_detailed,
    render_console_dashboard,
)


def test_generate_large_invoice_scenario_has_expected_volume():
    scenario = generate_large_invoice_scenario(num_invoices=1000, rejection_ratio=0.2, seed=1)

    assert len(scenario["factures"]) == 1000
    assert 120 <= len(scenario["rejets"]) <= 280


def test_run_realtime_monitoring_builds_progressive_snapshots():
    scenario = generate_large_invoice_scenario(num_invoices=300, rejection_ratio=0.3, seed=2)
    snapshots = run_realtime_monitoring(scenario["rejets"], batch_size=50)

    assert len(snapshots) >= 1
    assert snapshots[-1].processed == len(scenario["rejets"])
    assert snapshots[-1].total == len(scenario["rejets"])


def test_run_realtime_monitoring_detailed_contains_decision_rows():
    scenario = generate_large_invoice_scenario(num_invoices=300, rejection_ratio=0.25, seed=21)
    payload = run_realtime_monitoring_detailed(scenario["rejets"], batch_size=60)

    assert "snapshots" in payload
    assert "decisions" in payload
    assert len(payload["decisions"]) == len(scenario["rejets"])
    assert len(payload["snapshots"]) >= 1


def test_render_console_dashboard_contains_main_kpis():
    scenario = generate_large_invoice_scenario(num_invoices=200, rejection_ratio=0.2, seed=3)
    snapshots = run_realtime_monitoring(scenario["rejets"], batch_size=40)

    dashboard = render_console_dashboard(snapshots[-1])

    assert "DASHBOARD MONITORING TEMPS RÉEL" in dashboard
    assert "Progression" in dashboard
    assert "Top organismes" in dashboard
    assert "Incident technique" in dashboard
