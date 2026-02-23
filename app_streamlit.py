"""Dashboard GUI Streamlit pour monitoring temps réel des rejets facturation."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import time

import pandas as pd
import streamlit as st

from engine.agentops_db import get_connection, init_agentops_db
from engine.agentops_kpis import AgentOpsKPIEngine
from engine.pipeline_observability import (
    build_pipeline_dfd_mermaid,
    build_pipeline_execution_flowchart,
    build_pipeline_mermaid,
)
from engine.real_scenario import generate_large_invoice_scenario, run_realtime_monitoring_detailed


st.set_page_config(page_title="Dashboard Rejets RO/AMC", layout="wide")
st.title("📊 Dashboard temps réel — Rejets Facturation (RO/AMC)")
st.caption("Simulation réaliste (centaines à milliers de factures) + exécution workflow + KPI live")


st.subheader("🔗 Showcase pipeline de bout en bout")
st.markdown("Diagrammes de connexion entre les blocs, incluant entrées/sorties et DFD logique.")
col_compact, col_detail = st.columns(2)
with col_compact:
    st.markdown("**Vue compacte**")
    st.code(build_pipeline_mermaid(), language="mermaid")
with col_detail:
    st.markdown("**Vue détaillée (entrées/sorties)**")
    st.code(build_pipeline_execution_flowchart(), language="mermaid")

st.markdown("**Data Flow Diagram (DFD) — flux applicatif complet**")
st.code(build_pipeline_dfd_mermaid(), language="mermaid")

trace_path = Path("output/pipeline_trace.json")
if trace_path.exists():
    trace_payload = json.loads(trace_path.read_text(encoding="utf-8"))
    st.markdown("**Dernière trace d'exécution pipeline (si disponible)**")
    st.dataframe(pd.DataFrame(trace_payload.get("events", [])), use_container_width=True)

model_trace_path = Path("output/model_session_trace.json")
if model_trace_path.exists():
    model_trace_payload = json.loads(model_trace_path.read_text(encoding="utf-8"))
    st.markdown("**Suivi session modèle (autolog-like)**")
    st.json(model_trace_payload.get("summary", {}))
    st.dataframe(pd.DataFrame(model_trace_payload.get("events", [])), use_container_width=True)



st.header("🧠 AgentOps KPI Dashboards")
agentops_db_path = "output/agentops.db"
init_agentops_db(agentops_db_path)
kpi_engine = AgentOpsKPIEngine(agentops_db_path)

col_filters_a, col_filters_b = st.columns(2)
with col_filters_a:
    kpi_days = st.selectbox("Fenêtre KPI", [7, 30], index=0)
with col_filters_b:
    auto_refresh = st.checkbox("Auto-refresh (30s)", value=False)

kpis = kpi_engine.compute_realtime_kpis(days=int(kpi_days))
history = pd.DataFrame(kpi_engine.compute_historical_series(days=max(30, int(kpi_days))))

tab_perf, tab_mentoring, tab_cost, tab_safety, tab_business, tab_trace = st.tabs([
    "Agent Performance",
    "Mentoring Outcomes",
    "Cost & Efficiency",
    "Safety & Drift",
    "Business & ROI",
    "Trace Viewer",
])

with tab_perf:
    a = kpis["agent_performance"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Task success rate", f"{a['task_success_rate']*100:.1f}%")
    c2.metric("Completion time", f"{a['task_completion_time_s']:.1f}s")
    c3.metric("Error rate", f"{a['error_rate']*100:.1f}%")
    c4.metric("Hallucination rate", f"{a['hallucination_rate']:.3f}")
    st.bar_chart(pd.DataFrame({"metric": ["tool_success", "tool_failure"], "value": [a["tool_call_success"], a["tool_call_failure"]]}), x="metric", y="value")

with tab_mentoring:
    m = kpis["mentoring_outcomes"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Session duration", f"{m['session_duration_s']:.1f}s")
    c2.metric("Retention D7", f"{m['retention_d7']*100:.1f}%")
    c3.metric("Retention D30", f"{m['retention_d30']*100:.1f}%")
    c4.metric("Goal progress", f"{m['mentoring_goal_progress']*100:.1f}%")
    st.write({"action_adoption_rate": m["action_adoption_rate"], "satisfaction": m["satisfaction_rating"], "nps": m["nps"]})

with tab_cost:
    c = kpis["cost_efficiency"]
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Tokens/task", f"{c['token_usage_per_task']:.1f}")
    c2.metric("Cost/interaction", f"{c['cost_per_interaction']:.4f}")
    c3.metric("Latency/step", f"{c['latency_per_step_ms']:.1f}ms")
    c4.metric("Tool efficiency", f"{c['tool_call_efficiency']*100:.1f}%")
    c5.metric("Caching efficiency", f"{c['caching_efficiency']*100:.1f}%")

with tab_safety:
    s = kpis["reliability_safety"]
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Uptime", f"{s['uptime']*100:.1f}%")
    c2.metric("Safety violations", s["safety_violations"])
    c3.metric("Consistency", f"{s['response_consistency']:.3f}")
    c4.metric("Regression drift", f"{s['regression_drift']:.3f}")
    c5.metric("Hallucination score", f"{s['hallucination_scoring']:.3f}")

with tab_business:
    b = kpis["business_value"]
    c1, c2, c3 = st.columns(3)
    c1.metric("Productivity lift", f"{b['productivity_lift']*100:.1f}%")
    c2.metric("Goal completion", f"{b['goal_completion']*100:.1f}%")
    c3.metric("ROI", f"{b['roi_metrics']:.2f}")
    funnel_df = pd.DataFrame(b["conversion_funnel"])
    if not funnel_df.empty:
        st.bar_chart(funnel_df, x="conversion_stage", y="count")

with tab_trace:
    if not history.empty:
        st.line_chart(history.set_index("day")[["success_rate", "avg_tokens", "avg_cost", "plan_fidelity"]])
    conn = get_connection(agentops_db_path)
    try:
        sessions_df = pd.read_sql_query("SELECT session_id, user_id, started_at, status, success FROM agent_sessions ORDER BY started_at DESC LIMIT 200", conn)
        events_df = pd.read_sql_query("SELECT session_id, event_type, step_index, latency_ms, hallucination_score, consistency_score FROM agent_events ORDER BY event_id DESC LIMIT 500", conn)
        tools_df = pd.read_sql_query("SELECT session_id, tool_name, success, latency_ms FROM tool_calls ORDER BY tool_call_id DESC LIMIT 500", conn)
    finally:
        conn.close()
    st.dataframe(sessions_df, use_container_width=True)
    st.markdown("**Event timeline**")
    st.dataframe(events_df, use_container_width=True)
    st.markdown("**Tool-call waterfall (latency)**")
    st.dataframe(tools_df, use_container_width=True)

if auto_refresh:
    st.caption("Auto-refresh activé (rafraîchissez la page toutes les 30s).")

with st.sidebar:
    st.header("⚙️ Paramètres simulation")
    num_invoices = st.slider("Nombre de factures", min_value=200, max_value=50000, value=2000, step=100)
    rejection_ratio = st.slider("Taux de rejet", min_value=0.05, max_value=0.40, value=0.18, step=0.01)
    batch_size = st.select_slider("Taille batch workflow", options=[50, 100, 200, 300, 500, 1000], value=200)
    refresh_delay = st.slider("Délai visuel entre snapshots (s)", min_value=0.0, max_value=1.5, value=0.0, step=0.1)
    seed = st.number_input("Seed", value=42, min_value=1, max_value=99999)
    run_live = st.button("▶️ Lancer la simulation temps réel", type="primary")


def _render_metrics(snapshot: dict, total_rejets: int):
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Rejets traités", f"{snapshot['processed']}/{total_rejets}")
    c2.metric("Prêts à renvoyer", snapshot["accept_ready"])
    c3.metric("Bloqués", snapshot["blocked"])
    c4.metric("Attente patient", snapshot["waiting_patient"])
    c5.metric("Attente organisme", snapshot["waiting_organisme"])
    c6.metric("Incident technique", snapshot["technical_incident"])


if run_live:
    scenario = generate_large_invoice_scenario(
        num_invoices=int(num_invoices),
        rejection_ratio=float(rejection_ratio),
        seed=int(seed),
    )
    rejets = scenario["rejets"]

    st.success(
        f"Simulation générée : {len(scenario['factures'])} factures, {len(rejets)} rejets ({len(rejets)/max(1,len(scenario['factures']))*100:.1f}%)"
    )

    monitoring = run_realtime_monitoring_detailed(rejets, batch_size=int(batch_size), refresh_delay_s=0)
    snapshots = monitoring["snapshots"]
    decisions = monitoring["decisions"]

    progress_bar = st.progress(0)
    info_box = st.empty()
    metrics_box = st.empty()

    for idx, snapshot in enumerate(snapshots, start=1):
        pct = int(snapshot["processed"] / max(1, snapshot["total"]) * 100)
        progress_bar.progress(pct)
        info_box.info(f"Snapshot {idx}/{len(snapshots)} — mise à jour: {snapshot['updated_at']}")

        with metrics_box.container():
            _render_metrics(snapshot, len(rejets))

        if refresh_delay > 0:
            time.sleep(float(refresh_delay))

    st.subheader("📈 Visualisations détaillées")
    df_decisions = pd.DataFrame(decisions)
    df_snapshots = pd.DataFrame(snapshots)

    col_a, col_b = st.columns(2)
    with col_a:
        by_status = df_decisions.groupby("statut").size().reset_index(name="count").sort_values("count", ascending=False)
        st.markdown("**Répartition par statut**")
        st.bar_chart(by_status, x="statut", y="count")

    with col_b:
        by_orga = df_decisions.groupby("organisme").size().reset_index(name="count").sort_values("count", ascending=False)
        st.markdown("**Top organismes (volume de rejets)**")
        st.bar_chart(by_orga, x="organisme", y="count")

    col_c, col_d = st.columns(2)
    with col_c:
        by_famille = df_decisions.groupby("famille").size().reset_index(name="count").sort_values("count", ascending=False)
        st.markdown("**Répartition par famille de rejet**")
        st.dataframe(by_famille, use_container_width=True)

    with col_d:
        by_priorite = df_decisions.groupby("priorite").size().reset_index(name="count").sort_values("count", ascending=False)
        st.markdown("**Répartition par priorité opérationnelle**")
        st.dataframe(by_priorite, use_container_width=True)

    st.markdown("**Évolution KPI dans le temps (snapshots)**")
    if not df_snapshots.empty:
        st.line_chart(
            df_snapshots[["processed", "accept_ready", "blocked", "waiting_patient", "waiting_organisme", "technical_incident"]]
        )

    st.subheader("🧾 Détail complet des dossiers")
    quick_filter = st.text_input("Filtre id facture / id rejet / organisme")
    if quick_filter:
        mask = (
            df_decisions["id_facture"].str.contains(quick_filter, case=False, na=False)
            | df_decisions["id_rejet"].str.contains(quick_filter, case=False, na=False)
            | df_decisions["organisme"].str.contains(quick_filter, case=False, na=False)
        )
        st.dataframe(df_decisions[mask], use_container_width=True, height=420)
    else:
        st.dataframe(df_decisions, use_container_width=True, height=420)

    st.download_button(
        label="⬇️ Télécharger les décisions (CSV)",
        data=df_decisions.to_csv(index=False).encode("utf-8"),
        file_name=f"decisions_rejets_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv",
        mime="text/csv",
    )
else:
    st.info("Configurez les paramètres puis cliquez sur **Lancer la simulation temps réel**.")
