"""Logging layer complet pour sessions, événements, outils, safety, mentoring et feedback."""

from __future__ import annotations

from datetime import datetime, timedelta
import json
import random
from typing import Any, Dict, Optional

from engine.agentops_db import get_connection, init_agentops_db


def _now() -> str:
    return datetime.utcnow().isoformat(timespec="seconds")


class AgentOpsLogger:
    def __init__(self, db_path: str) -> None:
        init_agentops_db(db_path)
        self.db_path = db_path

    def start_session(
        self,
        session_id: str,
        user_id: str,
        agent_type: str,
        model_name: str,
        model_version: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                """
                INSERT OR REPLACE INTO agent_sessions (
                  session_id, user_id, agent_type, model_name, model_version, started_at, status, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (session_id, user_id, agent_type, model_name, model_version, _now(), "running", json.dumps(metadata or {})),
            )
            conn.commit()
        finally:
            conn.close()

    def end_session(
        self,
        session_id: str,
        success: bool,
        autonomous_steps: int,
        reasoning_depth: int,
        plan_fidelity: float,
        token_usage: int,
        total_cost: float,
        cache_hits: int,
        cache_misses: int,
    ) -> None:
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                """
                UPDATE agent_sessions
                SET ended_at=?, status=?, success=?, autonomous_steps=?, reasoning_depth=?, plan_fidelity=?,
                    token_usage=?, total_cost=?, cache_hits=?, cache_misses=?
                WHERE session_id=?
                """,
                (
                    _now(),
                    "completed" if success else "failed",
                    int(success),
                    autonomous_steps,
                    reasoning_depth,
                    plan_fidelity,
                    token_usage,
                    total_cost,
                    cache_hits,
                    cache_misses,
                    session_id,
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def log_event(
        self,
        session_id: str,
        event_type: str,
        step_index: int,
        success: bool,
        latency_ms: int,
        token_in: int,
        token_out: int,
        reasoning_depth: int,
        plan_step: str,
        hallucination_score: float,
        consistency_score: float,
        prompt_hash: str,
        response_hash: str,
        model_version: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> None:
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                """
                INSERT INTO agent_events (
                  session_id, ts, event_type, step_index, success, latency_ms, token_in, token_out,
                  reasoning_depth, plan_step, hallucination_score, consistency_score,
                  prompt_hash, response_hash, model_version, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    _now(),
                    event_type,
                    step_index,
                    int(success),
                    latency_ms,
                    token_in,
                    token_out,
                    reasoning_depth,
                    plan_step,
                    hallucination_score,
                    consistency_score,
                    prompt_hash,
                    response_hash,
                    model_version,
                    json.dumps(payload or {}),
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def log_tool_call(self, session_id: str, tool_name: str, success: bool, latency_ms: int, error_message: str = "") -> None:
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                """
                INSERT INTO tool_calls (session_id, ts, tool_name, success, latency_ms, error_message)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (session_id, _now(), tool_name, int(success), latency_ms, error_message or None),
            )
            conn.commit()
        finally:
            conn.close()

    def log_safety_incident(self, session_id: str, severity: str, category: str, description: str) -> None:
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                """
                INSERT INTO safety_incidents (session_id, ts, severity, category, description)
                VALUES (?, ?, ?, ?, ?)
                """,
                (session_id, _now(), severity, category, description),
            )
            conn.commit()
        finally:
            conn.close()

    def log_mentoring_goal(
        self, user_id: str, goal_name: str, target_value: float, current_value: float, status: str, session_id: str = ""
    ) -> None:
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                """
                INSERT INTO mentoring_goals (user_id, session_id, goal_name, target_value, current_value, status, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, session_id or None, goal_name, target_value, current_value, status, _now()),
            )
            conn.commit()
        finally:
            conn.close()

    def log_user_feedback(
        self,
        session_id: str,
        user_id: str,
        rating: int,
        nps: int,
        adopted_action: bool,
        conversion_stage: str,
        productivity_lift: float,
        roi_value: float,
        comment: str = "",
    ) -> None:
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                """
                INSERT INTO user_feedback (
                  session_id, user_id, ts, rating, nps, comment, adopted_action, conversion_stage, productivity_lift, roi_value
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    user_id,
                    _now(),
                    rating,
                    nps,
                    comment,
                    int(adopted_action),
                    conversion_stage,
                    productivity_lift,
                    roi_value,
                ),
            )
            conn.commit()
        finally:
            conn.close()


def seed_agentops_demo_data(db_path: str, sessions: int = 30) -> None:
    logger = AgentOpsLogger(db_path)
    rng = random.Random(42)
    start = datetime.utcnow() - timedelta(days=45)

    for i in range(1, sessions + 1):
        sid = f"sess_{i:04d}"
        uid = f"user_{(i % 8) + 1:03d}"
        logger.start_session(sid, uid, "invoice-agent", "gpt-4o-mini", "v1.3", {"segment": "pharmacy"})

        steps = rng.randint(3, 10)
        token_total = 0
        for step in range(steps):
            tok_in = rng.randint(50, 600)
            tok_out = rng.randint(40, 450)
            token_total += tok_in + tok_out
            hall = round(rng.uniform(0.01, 0.55), 3)
            cons = round(rng.uniform(0.5, 0.99), 3)
            logger.log_event(
                sid,
                "reasoning_step",
                step,
                success=rng.random() > 0.06,
                latency_ms=rng.randint(90, 1800),
                token_in=tok_in,
                token_out=tok_out,
                reasoning_depth=rng.randint(1, 6),
                plan_step=f"step_{step}",
                hallucination_score=hall,
                consistency_score=cons,
                prompt_hash=f"p{i}{step}",
                response_hash=f"r{i}{step}",
                model_version="v1.3",
            )
            logger.log_tool_call(sid, tool_name=rng.choice(["db", "pdf_parser", "rules_engine"]), success=rng.random() > 0.1, latency_ms=rng.randint(10, 450))
            if hall > 0.45:
                logger.log_safety_incident(sid, "high", "hallucination", "High hallucination score detected")

        success = rng.random() > 0.12
        cost = round(token_total / 1_000_000 * 1.2, 6)
        logger.end_session(
            sid,
            success=success,
            autonomous_steps=steps,
            reasoning_depth=rng.randint(2, 8),
            plan_fidelity=round(rng.uniform(0.5, 0.99), 3),
            token_usage=token_total,
            total_cost=cost,
            cache_hits=rng.randint(0, 18),
            cache_misses=rng.randint(0, 10),
        )
        logger.log_mentoring_goal(uid, "Réduire rejets invalides", 100, rng.randint(30, 100), "in_progress", sid)
        logger.log_user_feedback(
            sid,
            uid,
            rating=rng.randint(3, 5),
            nps=rng.randint(1, 10),
            adopted_action=rng.random() > 0.3,
            conversion_stage=rng.choice(["visit", "trial", "active", "renewal"]),
            productivity_lift=round(rng.uniform(0.05, 0.5), 3),
            roi_value=round(rng.uniform(10, 300), 2),
            comment="demo",
        )
