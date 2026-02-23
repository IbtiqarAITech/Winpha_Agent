"""Lightweight REST API for AgentOps KPIs and traces (no external dependency)."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from urllib.parse import parse_qs, urlparse

from engine.agentops_db import get_connection, init_agentops_db
from engine.agentops_kpis import AgentOpsKPIEngine


class AgentOpsAPIHandler(BaseHTTPRequestHandler):
    db_path = "output/agentops.db"

    def _json(self, payload, code: int = 200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        q = parse_qs(parsed.query)
        engine = AgentOpsKPIEngine(self.db_path)

        if parsed.path == "/health":
            return self._json({"status": "ok"})
        if parsed.path == "/kpis/realtime":
            days = int(q.get("days", [7])[0])
            return self._json(engine.compute_realtime_kpis(days=days))
        if parsed.path == "/kpis/history":
            days = int(q.get("days", [30])[0])
            return self._json(engine.compute_historical_series(days=days))
        if parsed.path.startswith("/traces/session/"):
            session_id = parsed.path.split("/")[-1]
            conn = get_connection(self.db_path)
            try:
                events = [dict(r) for r in conn.execute("SELECT * FROM agent_events WHERE session_id=? ORDER BY event_id", (session_id,))]
                tools = [dict(r) for r in conn.execute("SELECT * FROM tool_calls WHERE session_id=? ORDER BY tool_call_id", (session_id,))]
            finally:
                conn.close()
            return self._json({"session_id": session_id, "events": events, "tool_calls": tools})

        return self._json({"error": "not_found"}, code=404)


def run_agentops_api(db_path: str = "output/agentops.db", host: str = "0.0.0.0", port: int = 8088) -> None:
    init_agentops_db(db_path)
    AgentOpsAPIHandler.db_path = db_path
    server = HTTPServer((host, port), AgentOpsAPIHandler)
    print(f"AgentOps API listening on http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run_agentops_api()
