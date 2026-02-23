-- AgentOps / KPI analytics schema (SQLite-compatible)

CREATE TABLE IF NOT EXISTS agent_sessions (
  session_id TEXT PRIMARY KEY,
  user_id TEXT,
  agent_type TEXT,
  model_name TEXT,
  model_version TEXT,
  started_at TEXT NOT NULL,
  ended_at TEXT,
  status TEXT NOT NULL,
  success INTEGER NOT NULL DEFAULT 0,
  autonomous_steps INTEGER NOT NULL DEFAULT 0,
  reasoning_depth INTEGER NOT NULL DEFAULT 0,
  plan_fidelity REAL NOT NULL DEFAULT 0,
  token_usage INTEGER NOT NULL DEFAULT 0,
  total_cost REAL NOT NULL DEFAULT 0,
  cache_hits INTEGER NOT NULL DEFAULT 0,
  cache_misses INTEGER NOT NULL DEFAULT 0,
  metadata_json TEXT
);

CREATE TABLE IF NOT EXISTS agent_events (
  event_id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT NOT NULL,
  ts TEXT NOT NULL,
  event_type TEXT NOT NULL,
  step_index INTEGER,
  success INTEGER,
  latency_ms INTEGER,
  token_in INTEGER DEFAULT 0,
  token_out INTEGER DEFAULT 0,
  reasoning_depth INTEGER,
  plan_step TEXT,
  hallucination_score REAL,
  consistency_score REAL,
  prompt_hash TEXT,
  response_hash TEXT,
  model_version TEXT,
  payload_json TEXT,
  FOREIGN KEY(session_id) REFERENCES agent_sessions(session_id)
);

CREATE TABLE IF NOT EXISTS tool_calls (
  tool_call_id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT NOT NULL,
  ts TEXT NOT NULL,
  tool_name TEXT NOT NULL,
  success INTEGER NOT NULL,
  latency_ms INTEGER NOT NULL,
  input_size INTEGER DEFAULT 0,
  output_size INTEGER DEFAULT 0,
  error_message TEXT,
  payload_json TEXT,
  FOREIGN KEY(session_id) REFERENCES agent_sessions(session_id)
);

CREATE TABLE IF NOT EXISTS safety_incidents (
  incident_id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT NOT NULL,
  ts TEXT NOT NULL,
  severity TEXT NOT NULL,
  category TEXT NOT NULL,
  description TEXT,
  resolved INTEGER NOT NULL DEFAULT 0,
  FOREIGN KEY(session_id) REFERENCES agent_sessions(session_id)
);

CREATE TABLE IF NOT EXISTS mentoring_goals (
  goal_id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id TEXT NOT NULL,
  session_id TEXT,
  goal_name TEXT NOT NULL,
  target_value REAL NOT NULL,
  current_value REAL NOT NULL,
  status TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY(session_id) REFERENCES agent_sessions(session_id)
);

CREATE TABLE IF NOT EXISTS user_feedback (
  feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT NOT NULL,
  user_id TEXT,
  ts TEXT NOT NULL,
  rating INTEGER,
  nps INTEGER,
  comment TEXT,
  adopted_action INTEGER DEFAULT 0,
  conversion_stage TEXT,
  productivity_lift REAL,
  roi_value REAL,
  FOREIGN KEY(session_id) REFERENCES agent_sessions(session_id)
);
