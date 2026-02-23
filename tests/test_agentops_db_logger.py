from pathlib import Path

from engine.agentops_db import get_connection, init_agentops_db
from engine.agentops_logger import AgentOpsLogger


def test_agentops_schema_tables_exist(tmp_path: Path):
    db = tmp_path / "agentops.db"
    init_agentops_db(str(db))

    conn = get_connection(str(db))
    try:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    finally:
        conn.close()

    for expected in [
        "agent_sessions",
        "agent_events",
        "tool_calls",
        "safety_incidents",
        "mentoring_goals",
        "user_feedback",
    ]:
        assert expected in tables


def test_logger_writes_session_event_and_feedback(tmp_path: Path):
    db = tmp_path / "agentops.db"
    logger = AgentOpsLogger(str(db))

    logger.start_session("s1", "u1", "agent", "model", "v1")
    logger.log_event("s1", "reason", 0, True, 10, 5, 5, 1, "plan", 0.1, 0.9, "p", "r", "v1")
    logger.log_tool_call("s1", "db", True, 12)
    logger.log_safety_incident("s1", "low", "policy", "desc")
    logger.log_mentoring_goal("u1", "goal", 10, 5, "in_progress", "s1")
    logger.log_user_feedback("s1", "u1", 5, 9, True, "active", 0.2, 120)
    logger.end_session("s1", True, 4, 3, 0.9, 100, 0.001, 2, 1)

    conn = get_connection(str(db))
    try:
        assert conn.execute("SELECT COUNT(*) FROM agent_sessions").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM agent_events").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM tool_calls").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM safety_incidents").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM mentoring_goals").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM user_feedback").fetchone()[0] == 1
    finally:
        conn.close()
