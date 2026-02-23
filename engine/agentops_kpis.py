"""KPI computation engine (realtime + historical windows) for AgentOps analytics."""

from __future__ import annotations

from datetime import datetime, timedelta
from functools import lru_cache
from typing import Any, Dict, List

from engine.agentops_db import get_connection

TOKEN_COST_PER_M = 1.2


def _to_iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


class AgentOpsKPIEngine:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def _scalar(self, query: str, params: tuple = ()) -> Any:
        conn = get_connection(self.db_path)
        try:
            row = conn.execute(query, params).fetchone()
            return row[0] if row else None
        finally:
            conn.close()

    def _rows(self, query: str, params: tuple = ()) -> List[Dict[str, Any]]:
        conn = get_connection(self.db_path)
        try:
            return [dict(r) for r in conn.execute(query, params).fetchall()]
        finally:
            conn.close()

    def compute_realtime_kpis(self, days: int = 7) -> Dict[str, Any]:
        since = _to_iso(datetime.utcnow() - timedelta(days=days))

        total_sessions = self._scalar("SELECT COUNT(*) FROM agent_sessions WHERE started_at >= ?", (since,)) or 0
        success_sessions = self._scalar(
            "SELECT COUNT(*) FROM agent_sessions WHERE started_at >= ? AND success = 1", (since,)
        ) or 0
        success_rate = (success_sessions / total_sessions) if total_sessions else 0.0

        avg_completion = self._scalar(
            """
            SELECT AVG((julianday(COALESCE(ended_at, started_at)) - julianday(started_at)) * 86400)
            FROM agent_sessions WHERE started_at >= ?
            """,
            (since,),
        ) or 0

        hallucination_rate = self._scalar(
            "SELECT AVG(hallucination_score) FROM agent_events WHERE ts >= ?", (since,)
        ) or 0.0
        error_rate = 1 - success_rate

        tool_total = self._scalar("SELECT COUNT(*) FROM tool_calls WHERE ts >= ?", (since,)) or 0
        tool_success = self._scalar("SELECT COUNT(*) FROM tool_calls WHERE ts >= ? AND success = 1", (since,)) or 0
        tool_failure = tool_total - tool_success

        avg_autonomous_steps = self._scalar(
            "SELECT AVG(autonomous_steps) FROM agent_sessions WHERE started_at >= ?", (since,)
        ) or 0
        avg_reasoning_depth = self._scalar(
            "SELECT AVG(reasoning_depth) FROM agent_sessions WHERE started_at >= ?", (since,)
        ) or 0
        avg_plan_fidelity = self._scalar(
            "SELECT AVG(plan_fidelity) FROM agent_sessions WHERE started_at >= ?", (since,)
        ) or 0

        session_duration = avg_completion
        retention_d7 = self._retention_rate(days=7)
        retention_d30 = self._retention_rate(days=30)

        mentoring_progress = self._scalar(
            "SELECT AVG(current_value / NULLIF(target_value, 0)) FROM mentoring_goals WHERE updated_at >= ?",
            (since,),
        ) or 0
        action_adoption = self._scalar(
            "SELECT AVG(adopted_action) FROM user_feedback WHERE ts >= ?", (since,)
        ) or 0
        satisfaction = self._scalar("SELECT AVG(rating) FROM user_feedback WHERE ts >= ?", (since,)) or 0
        nps = self._scalar("SELECT AVG(nps) FROM user_feedback WHERE ts >= ?", (since,)) or 0

        uptime = 1.0 - ((self._scalar("SELECT COUNT(*) FROM safety_incidents WHERE ts >= ?", (since,)) or 0) / max(1, total_sessions))
        safety_violations = self._scalar("SELECT COUNT(*) FROM safety_incidents WHERE ts >= ?", (since,)) or 0
        response_consistency = self._scalar(
            "SELECT AVG(consistency_score) FROM agent_events WHERE ts >= ?", (since,)
        ) or 0
        regression_drift = self._regression_drift(days)

        token_usage = self._scalar("SELECT SUM(token_usage) FROM agent_sessions WHERE started_at >= ?", (since,)) or 0
        cost = self._scalar("SELECT SUM(total_cost) FROM agent_sessions WHERE started_at >= ?", (since,)) or 0
        avg_latency = self._scalar("SELECT AVG(latency_ms) FROM agent_events WHERE ts >= ?", (since,)) or 0
        tool_efficiency = (tool_success / tool_total) if tool_total else 0
        cache_efficiency = self._scalar(
            "SELECT AVG(CAST(cache_hits AS REAL) / NULLIF(cache_hits + cache_misses, 0)) FROM agent_sessions WHERE started_at >= ?",
            (since,),
        ) or 0

        funnel = self._rows(
            "SELECT conversion_stage, COUNT(*) AS count FROM user_feedback WHERE ts >= ? GROUP BY conversion_stage",
            (since,),
        )
        productivity_lift = self._scalar("SELECT AVG(productivity_lift) FROM user_feedback WHERE ts >= ?", (since,)) or 0
        goal_completion = self._scalar(
            "SELECT AVG(CASE WHEN status='completed' THEN 1.0 ELSE 0.0 END) FROM mentoring_goals WHERE updated_at >= ?",
            (since,),
        ) or 0
        roi = self._scalar("SELECT AVG(roi_value) FROM user_feedback WHERE ts >= ?", (since,)) or 0

        return {
            "agent_performance": {
                "task_success_rate": success_rate,
                "task_completion_time_s": avg_completion,
                "error_rate": error_rate,
                "hallucination_rate": hallucination_rate,
                "tool_call_success": tool_success,
                "tool_call_failure": tool_failure,
                "autonomous_step_count_avg": avg_autonomous_steps,
                "reasoning_depth_avg": avg_reasoning_depth,
                "plan_fidelity_avg": avg_plan_fidelity,
            },
            "mentoring_outcomes": {
                "session_duration_s": session_duration,
                "retention_d7": retention_d7,
                "retention_d30": retention_d30,
                "mentoring_goal_progress": mentoring_progress,
                "action_adoption_rate": action_adoption,
                "satisfaction_rating": satisfaction,
                "nps": nps,
            },
            "reliability_safety": {
                "uptime": uptime,
                "safety_violations": safety_violations,
                "response_consistency": response_consistency,
                "regression_drift": regression_drift,
                "hallucination_scoring": hallucination_rate,
            },
            "cost_efficiency": {
                "token_usage_per_task": (token_usage / total_sessions) if total_sessions else 0,
                "cost_per_interaction": (cost / total_sessions) if total_sessions else 0,
                "latency_per_step_ms": avg_latency,
                "tool_call_efficiency": tool_efficiency,
                "caching_efficiency": cache_efficiency,
            },
            "business_value": {
                "conversion_funnel": funnel,
                "productivity_lift": productivity_lift,
                "goal_completion": goal_completion,
                "roi_metrics": roi,
            },
            "agentops_mlops": {
                "full_event_traces": self._scalar("SELECT COUNT(*) FROM agent_events WHERE ts >= ?", (since,)) or 0,
                "tool_call_logs": tool_total,
                "model_versions": self._rows(
                    "SELECT model_version, COUNT(*) AS count FROM agent_sessions WHERE started_at >= ? GROUP BY model_version",
                    (since,),
                ),
                "prompt_drift_detection": self._prompt_drift_score(days),
                "retrieval_quality_metrics": self._rows(
                    "SELECT AVG(consistency_score) AS consistency, AVG(hallucination_score) AS hallucination FROM agent_events WHERE ts >= ?",
                    (since,),
                )[0],
            },
        }

    def _retention_rate(self, days: int) -> float:
        cutoff = _to_iso(datetime.utcnow() - timedelta(days=days + 1))
        users_initial = self._scalar("SELECT COUNT(DISTINCT user_id) FROM agent_sessions WHERE started_at >= ?", (cutoff,)) or 0
        users_retained = self._scalar(
            "SELECT COUNT(DISTINCT user_id) FROM agent_sessions WHERE started_at >= ?", (_to_iso(datetime.utcnow() - timedelta(days=days)),)
        ) or 0
        return (users_retained / users_initial) if users_initial else 0.0

    def _regression_drift(self, days: int) -> float:
        mid = datetime.utcnow() - timedelta(days=days // 2)
        early = self._scalar("SELECT AVG(consistency_score) FROM agent_events WHERE ts < ?", (_to_iso(mid),)) or 0
        late = self._scalar("SELECT AVG(consistency_score) FROM agent_events WHERE ts >= ?", (_to_iso(mid),)) or 0
        return late - early

    def _prompt_drift_score(self, days: int) -> float:
        since = _to_iso(datetime.utcnow() - timedelta(days=days))
        distinct_prompts = self._scalar("SELECT COUNT(DISTINCT prompt_hash) FROM agent_events WHERE ts >= ?", (since,)) or 0
        total = self._scalar("SELECT COUNT(*) FROM agent_events WHERE ts >= ?", (since,)) or 0
        return (distinct_prompts / total) if total else 0.0

    def compute_historical_series(self, days: int = 30) -> List[Dict[str, Any]]:
        since = _to_iso(datetime.utcnow() - timedelta(days=days))
        return self._rows(
            """
            SELECT substr(started_at, 1, 10) AS day,
                   COUNT(*) AS sessions,
                   AVG(success) AS success_rate,
                   AVG(token_usage) AS avg_tokens,
                   AVG(total_cost) AS avg_cost,
                   AVG(plan_fidelity) AS plan_fidelity
            FROM agent_sessions
            WHERE started_at >= ?
            GROUP BY substr(started_at, 1, 10)
            ORDER BY day
            """,
            (since,),
        )
